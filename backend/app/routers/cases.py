from __future__ import annotations

import json
import queue
import threading
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..config import get_settings
from ..database import SessionLocal, get_db
from ..deps import ensure_department_access, get_current_user
from ..license_service import effective_track_b
from ..models import AuditEvent, ClinicalCase, ClinicalDraft, Department, Feedback, User
from ..runtime import get_runtime
from ..schemas import (
    AgentRunOut,
    AuditEventOut,
    CaseCreate,
    CaseDetailOut,
    CaseOut,
    ClinicalDraftModel,
    ClinicalDraftOut,
    FeedbackCreate,
    FinalizeRequest,
)
from ..services.orchestrator import run_analysis
from ..services.pii import redact_payload
from ..services.red_flags import evaluate_red_flags, triage_from_flags

router = APIRouter(prefix="/cases", tags=["cases"])


def _get_case(db: Session, case_id: str) -> ClinicalCase:
    case = db.get(ClinicalCase, case_id)
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="case not found")
    return case


def _ensure_case_access(user: User, case: ClinicalCase) -> None:
    if user.role in {"admin", "hospital_admin", "data_admin", "auditor"}:
        return
    if user.role != "doctor":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    if case.doctor_id == user.id:
        return
    ensure_department_access(user, case.department_id)


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(payload: CaseCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ClinicalCase:
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")
    department_id = payload.department_id or user.department_id
    if not department_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department is required")
    if user.role == "doctor" and department_id != user.department_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="cannot create case outside your department")
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="department not found")
    intake = payload.model_dump(exclude={"patient_ref", "department_id"})
    intake = redact_payload(intake)
    flags = evaluate_red_flags(intake)
    triage = triage_from_flags(flags, default_department=department.name)
    case = ClinicalCase(
        patient_ref=payload.patient_ref,
        department_id=department_id,
        doctor_id=user.id,
        status="intake_submitted",
        source="doctor_entry",
        chief_complaint=payload.chief_complaint[:500],
        data={"intake": intake, "red_flags": flags, "triage": triage},
    )
    db.add(case)
    db.flush()
    record_audit(
        db,
        action="case.created",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=department_id,
        payload={"patient_ref": payload.patient_ref, "source": "doctor_entry"},
    )
    db.commit()
    db.refresh(case)
    return case


@router.get("", response_model=list[CaseOut])
def list_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ClinicalCase]:
    stmt = select(ClinicalCase).order_by(ClinicalCase.created_at.desc()).limit(200)
    if user.role == "doctor":
        stmt = stmt.where(ClinicalCase.department_id == user.department_id)
    elif user.role not in {"admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    return list(db.execute(stmt).scalars())


def _case_detail(case: ClinicalCase) -> CaseDetailOut:
    latest_draft = max(case.drafts, key=lambda item: item.created_at, default=None)
    latest_run = max(case.runs, key=lambda item: item.started_at, default=None)
    return CaseDetailOut(
        id=case.id,
        patient_ref=case.patient_ref,
        department_id=case.department_id,
        doctor_id=case.doctor_id,
        status=case.status,
        source=case.source,
        chief_complaint=case.chief_complaint,
        data=case.data,
        created_at=case.created_at,
        updated_at=case.updated_at,
        latest_draft=ClinicalDraftOut.model_validate(latest_draft) if latest_draft else None,
        latest_run=AgentRunOut.model_validate(latest_run) if latest_run else None,
        department_name=case.department.name if case.department else None,
        doctor_name=case.doctor.display_name if case.doctor else None,
    )


@router.get("/{case_id}", response_model=CaseDetailOut)
def get_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CaseDetailOut:
    case = _get_case(db, case_id)
    _ensure_case_access(user, case)
    return _case_detail(case)


@router.post("/{case_id}/analyze")
def analyze_case(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StreamingResponse:
    case = _get_case(db, case_id)
    _ensure_case_access(user, case)
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")
    settings = get_settings()
    track_b_enabled = effective_track_b()
    runtime = get_runtime()
    user_id = user.id

    def event_stream():
        events: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()

        def callback(event: str, data: dict[str, Any]) -> None:
            events.put((event, data))

        def worker() -> None:
            with SessionLocal() as worker_db:
                try:
                    worker_case = worker_db.get(ClinicalCase, case_id)
                    worker_user = worker_db.get(User, user_id)
                    if worker_case is None or worker_user is None:
                        events.put(("run_failed", {"error": "case or user disappeared"}))
                        return
                    run_analysis(
                        worker_db,
                        case=worker_case,
                        actor=worker_user,
                        settings=settings,
                        store=runtime.store,
                        embedder=runtime.embedder,
                        llm=runtime.llm,
                        track_b_enabled=track_b_enabled,
                        event_cb=callback,
                    )
                except Exception as exc:  # noqa: BLE001
                    events.put(("run_failed", {"error": str(exc)}))
                finally:
                    events.put(None)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        while True:
            item = events.get()
            if item is None:
                break
            event, data = item
            yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.post("/{case_id}/finalize", response_model=ClinicalDraftOut)
def finalize_case(
    case_id: str,
    payload: FinalizeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClinicalDraft:
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")
    case = _get_case(db, case_id)
    _ensure_case_access(user, case)
    latest_run = max(case.runs, key=lambda item: item.started_at, default=None)
    if latest_run is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="case has not been analyzed")
    draft_model: ClinicalDraftModel = payload.draft
    draft = ClinicalDraft(
        case_id=case.id,
        run_id=latest_run.id,
        draft=draft_model.model_dump(),
        safety_passed=True,
        finalized_at=datetime.utcnow(),
        finalized_by=user.id,
    )
    db.add(draft)
    case.status = "finalized"
    db.add(
        Feedback(
            case_id=case.id,
            doctor_id=user.id,
            accepted=payload.accepted,
            rating=None,
            comment=payload.comment,
        )
    )
    db.flush()
    record_audit(
        db,
        action="case.finalized",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=case.department_id,
        trace_id=latest_run.trace_id,
        payload=draft_model.model_dump(),
        metadata={"accepted": payload.accepted},
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{case_id}/feedback")
def submit_feedback(
    case_id: str,
    payload: FeedbackCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if user.role not in {"doctor", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="doctor or admin required")
    case = _get_case(db, case_id)
    _ensure_case_access(user, case)
    feedback = Feedback(
        case_id=case.id,
        doctor_id=user.id,
        accepted=payload.accepted,
        rating=payload.rating,
        comment=payload.comment[:2000],
    )
    db.add(feedback)
    record_audit(
        db,
        action="case.feedback_submitted",
        resource_type="clinical_case",
        resource_id=case.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=case.department_id,
        payload=payload.model_dump(),
    )
    db.commit()
    return {"status": "ok", "feedback_id": feedback.id}


@router.get("/{case_id}/audit", response_model=list[AuditEventOut])
def case_audit(
    case_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditEvent]:
    case = _get_case(db, case_id)
    _ensure_case_access(user, case)
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.resource_type == "clinical_case", AuditEvent.resource_id == case_id)
        .order_by(AuditEvent.created_at.asc())
    )
    return list(db.execute(stmt).scalars())