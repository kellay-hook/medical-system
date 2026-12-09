from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from ..config import Settings
from ..models import AgentRun, AgentStep, ClinicalCase, ClinicalDraft, User
from .agents import (
    AgentContext,
    run_differential_agent,
    run_evidence_agent,
    run_intake_agent,
    run_red_flag_agent,
    run_safety_reviewer,
    run_summary_agent,
)
from .embeddings import EmbeddingProvider
from .llm import LLMProvider
from .vector_store import VectorStore

EventCallback = Callable[[str, dict[str, Any]], None]


def _noop(_event: str, _data: dict[str, Any]) -> None:
    return None


def _run_step(
    db: Session,
    run: AgentRun,
    *,
    agent_name: str,
    fn: Callable[[], dict[str, Any]],
    event_cb: EventCallback,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    event_cb("agent_started", {"run_id": run.id, "agent": agent_name})
    step = AgentStep(
        run_id=run.id,
        agent_name=agent_name,
        status="running",
        input=payload or {},
    )
    db.add(step)
    db.flush()
    try:
        output = fn()
        step.status = "completed"
        step.output = output
    except Exception as exc:  # noqa: BLE001 - record and fail the step safely
        step.status = "failed"
        step.output = {"error": str(exc)}
        step.finished_at = __import__("datetime").datetime.utcnow()
        step.latency_ms = int((time.perf_counter() - started) * 1000)
        db.flush()
        event_cb("agent_completed", {"run_id": run.id, "agent": agent_name, "status": "failed", "error": str(exc)})
        raise
    step.finished_at = __import__("datetime").datetime.utcnow()
    step.latency_ms = int((time.perf_counter() - started) * 1000)
    db.flush()
    event_cb(
        "agent_completed",
        {
            "run_id": run.id,
            "agent": agent_name,
            "status": "completed",
            "latency_ms": step.latency_ms,
        },
    )
    return output


def run_analysis(
    db: Session,
    *,
    case: ClinicalCase,
    actor: User,
    settings: Settings,
    store: VectorStore,
    embedder: EmbeddingProvider,
    llm: LLMProvider,
    track_b_enabled: bool | None = None,
    event_cb: EventCallback | None = None,
) -> ClinicalDraft:
    event_cb = event_cb or _noop
    track_b = settings.track_b_enabled if track_b_enabled is None else track_b_enabled
    trace_id = uuid4().hex
    started = time.perf_counter()
    run = AgentRun(
        case_id=case.id,
        status="running",
        provider=llm.name,
        model=llm.model,
        trace_id=trace_id,
    )
    db.add(run)
    db.flush()
    event_cb("run_started", {"run_id": run.id, "case_id": case.id, "trace_id": trace_id})

    context = AgentContext(
        db=db,
        case=case,
        intake=case.data.get("intake", case.data),
        department_name=case.department.name if case.department else "全科医学科",
        settings=settings,
        store=store,
        embedder=embedder,
        llm=llm,
        trace_id=trace_id,
    )

    try:
        structured = _run_step(
            db,
            run,
            agent_name="intake",
            fn=lambda: run_intake_agent(context),
            event_cb=event_cb,
            payload={"case_id": case.id},
        )
        red_flag_result = _run_step(
            db,
            run,
            agent_name="red_flag",
            fn=lambda: run_red_flag_agent(context, structured),
            event_cb=event_cb,
        )
        emergency = red_flag_result["triage"]["level"] == "emergency"

        if emergency:
            evidence_result = _run_step(
                db,
                run,
                agent_name="evidence",
                fn=lambda: run_evidence_agent(context, structured, "急诊 处理 红旗 指南"),
                event_cb=event_cb,
            )
            differentials: list[dict[str, Any]] = []
        else:
            evidence_result = _run_step(
                db,
                run,
                agent_name="evidence",
                fn=lambda: run_evidence_agent(context, structured),
                event_cb=event_cb,
            )
            if track_b:
                differential_result = _run_step(
                    db,
                    run,
                    agent_name="differential",
                    fn=lambda: run_differential_agent(context, structured, evidence_result["citations"]),
                    event_cb=event_cb,
                )
                differentials = differential_result["differentials"]
            else:
                differentials = []

        evidence = evidence_result.get("citations", [])
        safety_result = _run_step(
            db,
            run,
            agent_name="safety_reviewer",
            fn=lambda: run_safety_reviewer(
                context,
                structured=structured,
                red_flag_result=red_flag_result,
                evidence=evidence,
                differentials=differentials,
                track_b_enabled=track_b,
            ),
            event_cb=event_cb,
        )
        if not safety_result["passed"]:
            differentials = []
            safety_result["issues"].append("鉴别候选已被安全审查拦截，仅保留摘要与红旗。")

        summary_result = _run_step(
            db,
            run,
            agent_name="summary",
            fn=lambda: run_summary_agent(
                context,
                structured=structured,
                red_flag_result=red_flag_result,
                evidence=evidence,
                differentials=differentials,
                track_b_enabled=track_b,
            ),
            event_cb=event_cb,
        )

        draft_payload = {
            "summary": summary_result.get("summary", ""),
            "hpi": structured.get("hpi", ""),
            "pertinent_negatives": structured.get("pertinent_negatives", []),
            "missing_information": structured.get("missing_information", []),
            "red_flags": red_flag_result.get("red_flags", []),
            "triage": red_flag_result.get("triage", {}),
            "differentials": differentials,
            "citations": summary_result.get("citations", evidence),
            "safety": safety_result,
            "disclaimer": "本内容为AI辅助草稿，仅供医生参考，不构成诊断或治疗建议，最终由医生确认。",
        }
        draft = ClinicalDraft(
            case_id=case.id,
            run_id=run.id,
            draft=draft_payload,
            safety_passed=bool(safety_result.get("passed")),
        )
        db.add(draft)
        case.status = "analyzed"
        run.status = "completed"
        run.finished_at = __import__("datetime").datetime.utcnow()
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        db.flush()
        event_cb(
            "run_completed",
            {
                "run_id": run.id,
                "draft_id": draft.id,
                "safety_passed": safety_result.get("passed", False),
                "emergency": red_flag_result["triage"]["level"] == "emergency",
                "latency_ms": run.latency_ms,
            },
        )
        db.commit()
        db.refresh(draft)
        return draft
    except Exception as exc:  # noqa: BLE001 - fail closed but retain an auditable run
        run.status = "failed"
        run.error = str(exc)
        run.finished_at = __import__("datetime").datetime.utcnow()
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        case.status = "analysis_failed"
        draft = ClinicalDraft(
            case_id=case.id,
            run_id=run.id,
            draft={
                "summary": "分析失败，请医生人工评估。",
                "hpi": "",
                "pertinent_negatives": [],
                "missing_information": [],
                "red_flags": [],
                "triage": {"level": "unknown", "suggested_department": "", "rationale": ""},
                "differentials": [],
                "citations": [],
                "safety": {"passed": False, "issues": [str(exc)]},
                "disclaimer": "本内容为AI辅助草稿，仅供医生参考，不构成诊断或治疗建议。",
            },
            safety_passed=False,
        )
        db.add(draft)
        db.commit()
        event_cb("run_failed", {"run_id": run.id, "error": str(exc)})
        db.refresh(draft)
        return draft