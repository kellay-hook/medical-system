from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy.orm import Session

from ..config import Settings
from ..models import ClinicalCase
from .embeddings import EmbeddingProvider
from .llm import LLMProvider
from .pii import redact_payload, redact_text
from .rag import retrieve
from .red_flags import _contains_affirmed, evaluate_red_flags, triage_from_flags
from .vector_store import VectorStore


@dataclass
class AgentContext:
    db: Session
    case: ClinicalCase
    intake: dict[str, Any]
    department_name: str
    settings: Settings
    store: VectorStore
    embedder: EmbeddingProvider
    llm: LLMProvider
    trace_id: str


@dataclass(frozen=True)
class DifferentialRule:
    keywords: tuple[str, ...]
    condition: str
    likelihood: str
    tests: tuple[str, ...]
    evidence_terms: tuple[str, ...]
    min_matches: int = 1


DIFFERENTIAL_RULES: tuple[DifferentialRule, ...] = (
    DifferentialRule(
        keywords=("胸痛", "胸闷", "压榨", "放射", "大汗"),
        condition="急性冠脉综合征",
        likelihood="high",
        tests=("心电图", "肌钙蛋白", "血常规、电解质、肾功能", "床旁超声心动图"),
        evidence_terms=("急性冠脉综合征", "胸痛", "肌钙蛋白", "心电图"),
    ),
    DifferentialRule(
        keywords=("胸痛", "呼吸困难", "咯血", "胸闷"),
        condition="肺栓塞",
        likelihood="medium",
        tests=("D-二聚体", "肺动脉CT血管造影", "下肢静脉超声", "血气分析"),
        evidence_terms=("肺栓塞", "D-二聚体", "肺动脉", "胸痛"),
    ),
    DifferentialRule(
        keywords=("胸痛", "撕裂", "放射", "血压"),
        condition="主动脉夹层",
        likelihood="medium",
        tests=("双上肢血压", "主动脉CTA", "床旁超声", "镇痛与血压控制评估"),
        evidence_terms=("主动脉夹层", "撕裂", "CTA", "血压"),
    ),
    DifferentialRule(
        keywords=("胸痛", "反酸", "烧心", "餐后"),
        condition="胃食管反流病",
        likelihood="low",
        tests=("问诊与体格检查", "必要时胃镜", "心电图排除心源性胸痛"),
        evidence_terms=("胃食管反流", "反酸", "烧心", "胸痛"),
    ),
    DifferentialRule(
        keywords=("呼吸困难", "喘息", "喘不上气"),
        condition="哮喘/COPD急性加重",
        likelihood="high",
        tests=("血氧饱和度", "肺功能", "胸部影像", "支气管舒张试验"),
        evidence_terms=("哮喘", "COPD", "呼吸困难", "喘息"),
    ),
    DifferentialRule(
        keywords=("呼吸困难", "水肿", "不能平卧", "心悸"),
        condition="心力衰竭",
        likelihood="medium",
        tests=("BNP/NT-proBNP", "心电图", "超声心动图", "胸部影像"),
        evidence_terms=("心力衰竭", "BNP", "水肿", "呼吸困难"),
    ),
    DifferentialRule(
        keywords=("发热", "咳嗽", "咳痰", "胸痛"),
        condition="社区获得性肺炎",
        likelihood="high",
        tests=("胸部X线/CT", "血常规", "C反应蛋白", "血氧饱和度"),
        evidence_terms=("社区获得性肺炎", "肺炎", "发热", "咳嗽"),
    ),
    DifferentialRule(
        keywords=("发热", "咽痛", "流涕", "咳嗽"),
        condition="上呼吸道感染/流感",
        likelihood="medium",
        tests=("体格检查", "流感抗原/核酸", "血常规", "必要时胸部影像"),
        evidence_terms=("上呼吸道感染", "流感", "发热", "咽痛"),
    ),
    DifferentialRule(
        keywords=("腹痛", "腹泻", "恶心", "呕吐"),
        condition="急性胃肠炎",
        likelihood="high",
        tests=("腹部查体", "血常规", "电解质", "大便常规/培养"),
        evidence_terms=("急性胃肠炎", "腹泻", "腹痛", "补液"),
    ),
    DifferentialRule(
        keywords=("腹痛", "右下腹", "转移性", "压痛"),
        condition="急性阑尾炎",
        likelihood="medium",
        tests=("腹部查体", "血常规", "腹部超声/CT", "外科会诊"),
        evidence_terms=("阑尾炎", "右下腹", "转移性", "腹痛"),
    ),
    DifferentialRule(
        keywords=("腹痛", "右上腹", "油腻", "黄疸"),
        condition="急性胆囊炎/胆石症",
        likelihood="medium",
        tests=("腹部超声", "肝功能", "血常规", "外科评估"),
        evidence_terms=("胆囊炎", "胆石", "右上腹", "黄疸"),
    ),
    DifferentialRule(
        keywords=("头痛", "胀痛", "压力", "紧张"),
        condition="紧张型头痛",
        likelihood="medium",
        tests=("神经系统查体", "血压", "必要时头颅影像"),
        evidence_terms=("紧张型头痛", "头痛", "神经系统"),
    ),
    DifferentialRule(
        keywords=("头痛", "搏动", "恶心", "畏光"),
        condition="偏头痛",
        likelihood="medium",
        tests=("神经系统查体", "头痛日记", "必要时头颅影像"),
        evidence_terms=("偏头痛", "搏动", "畏光", "头痛"),
    ),
    DifferentialRule(
        keywords=("头痛", "突发", "剧烈", "爆炸"),
        condition="蛛网膜下腔出血",
        likelihood="high",
        tests=("急诊头颅CT", "腰穿（必要时）", "脑血管影像", "急诊评估"),
        evidence_terms=("蛛网膜下腔出血", "突发", "剧烈头痛", "头颅CT"),
    ),
    DifferentialRule(
        keywords=("头晕", "眩晕", "转头", "耳鸣"),
        condition="良性阵发性位置性眩晕",
        likelihood="medium",
        tests=("Dix-Hallpike试验", "神经系统查体", "耳科评估"),
        evidence_terms=("良性阵发性位置性眩晕", "眩晕", "Dix-Hallpike"),
    ),
    DifferentialRule(
        keywords=("头晕", "站立", "血压", "乏力"),
        condition="体位性低血压",
        likelihood="medium",
        tests=("卧位/立位血压", "血常规", "心电图", "用药核对"),
        evidence_terms=("体位性低血压", "站立", "血压", "头晕"),
    ),
    DifferentialRule(
        keywords=("水肿", "气短", "夜间", "心悸"),
        condition="心源性水肿/心力衰竭",
        likelihood="medium",
        tests=("BNP/NT-proBNP", "超声心动图", "肾功能", "尿常规"),
        evidence_terms=("心力衰竭", "水肿", "BNP", "气短"),
    ),
    DifferentialRule(
        keywords=("乏力", "面色苍白", "心悸", "头晕"),
        condition="贫血",
        likelihood="medium",
        tests=("血常规", "铁代谢", "大便隐血", "网织红细胞"),
        evidence_terms=("贫血", "血红蛋白", "乏力", "面色苍白"),
    ),
    DifferentialRule(
        keywords=("皮疹", "瘙痒", "风团", "过敏"),
        condition="荨麻疹/过敏性皮炎",
        likelihood="medium",
        tests=("皮肤科查体", "过敏原评估", "血常规", "停用可疑药物"),
        evidence_terms=("荨麻疹", "皮疹", "瘙痒", "过敏"),
    ),

)

_MIN_MATCHES = {
    "肺栓塞": 2,
    "主动脉夹层": 2,
    "胃食管反流病": 2,
    "心力衰竭": 2,
    "社区获得性肺炎": 2,
    "上呼吸道感染/流感": 2,
    "急性胃肠炎": 2,
    "急性阑尾炎": 2,
    "急性胆囊炎/胆石症": 2,
    "紧张型头痛": 2,
    "偏头痛": 2,
    "蛛网膜下腔出血": 2,
    "良性阵发性位置性眩晕": 2,
    "体位性低血压": 2,
    "心源性水肿/心力衰竭": 2,
    "贫血": 2,
    "荨麻疹/过敏性皮炎": 2,
}
DIFFERENTIAL_RULES = tuple(
    replace(rule, min_matches=_MIN_MATCHES.get(rule.condition, rule.min_matches)) for rule in DIFFERENTIAL_RULES
)


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "、".join(str(item) for item in value)
    if isinstance(value, dict):
        return "；".join(f"{key}:{val}" for key, val in value.items())
    return str(value)


def _case_text(intake: dict[str, Any]) -> str:
    parts = [
        _text(intake.get("chief_complaint")),
        _text(intake.get("duration")),
        _text(intake.get("severity")),
        _text(intake.get("associated_symptoms")),
        _text(intake.get("past_history")),
        _text(intake.get("medications")),
        _text(intake.get("allergies")),
        _text(intake.get("notes")),
    ]
    return "；".join(part for part in parts if part)


def run_intake_agent(ctx: AgentContext) -> dict[str, Any]:
    intake = ctx.intake or {}
    missing: list[str] = []
    if not intake.get("age"):
        missing.append("年龄")
    if not intake.get("sex"):
        missing.append("性别")
    if not intake.get("duration"):
        missing.append("症状持续时间")
    if not intake.get("severity"):
        missing.append("症状严重程度")
    if not intake.get("associated_symptoms"):
        missing.append("伴随症状")
    if not intake.get("past_history"):
        missing.append("既往史")
    if not intake.get("medications"):
        missing.append("用药史")
    if not intake.get("allergies"):
        missing.append("过敏史")

    structured = {
        "age": intake.get("age"),
        "sex": intake.get("sex"),
        "chief_complaint": redact_text(_text(intake.get("chief_complaint"))),
        "duration": redact_text(_text(intake.get("duration"))),
        "severity": redact_text(_text(intake.get("severity"))),
        "associated_symptoms": [redact_text(str(item)) for item in intake.get("associated_symptoms", [])],
        "past_history": redact_text(_text(intake.get("past_history"))),
        "medications": redact_text(_text(intake.get("medications"))),
        "allergies": redact_text(_text(intake.get("allergies"))),
        "vitals": redact_payload(intake.get("vitals") or {}),
        "notes": redact_text(_text(intake.get("notes"))),
        "missing_information": missing,
    }
    hpi_parts = [
        f"患者{structured['age'] or '年龄不详'}岁" if structured.get("age") else "患者年龄不详",
        f"{structured['sex']}性" if structured.get("sex") else "",
        f"主诉：{structured['chief_complaint']}",
        f"持续时间：{structured['duration']}" if structured.get("duration") else "",
        f"严重程度：{structured['severity']}" if structured.get("severity") else "",
        f"伴随症状：{'、'.join(structured['associated_symptoms'])}" if structured.get("associated_symptoms") else "",
        f"既往史：{structured['past_history']}" if structured.get("past_history") else "",
        f"用药：{structured['medications']}" if structured.get("medications") else "",
        f"过敏：{structured['allergies']}" if structured.get("allergies") else "",
    ]
    structured["hpi"] = "；".join(part for part in hpi_parts if part) + "。"

    if ctx.llm.name != "fake":
        try:
            llm_result = ctx.llm.complete_json(
                system=(
                    "你是病历结构化助手。只能整理输入中已有的信息，不得推断诊断或补造事实。"
                    "输出 JSON：{chief_complaint, hpi, pertinent_negatives, missing_information, safety_notes}。"
                ),
                user=str(redact_payload(intake)),
            )
            if isinstance(llm_result.get("hpi"), str) and llm_result["hpi"].strip():
                structured["hpi"] = llm_result["hpi"].strip()[:1200]
            if isinstance(llm_result.get("pertinent_negatives"), list):
                structured["pertinent_negatives"] = [str(item)[:120] for item in llm_result["pertinent_negatives"]][:10]
        except Exception:
            structured["llm_note"] = "LLM intake refinement failed; deterministic extraction used."
    else:
        structured["pertinent_negatives"] = []
    return structured


def run_red_flag_agent(ctx: AgentContext, structured: dict[str, Any]) -> dict[str, Any]:
    flags = evaluate_red_flags({**ctx.intake, **structured})
    triage = triage_from_flags(flags, default_department=ctx.department_name)
    return {"red_flags": flags, "triage": triage}


def run_evidence_agent(ctx: AgentContext, structured: dict[str, Any], query_suffix: str = "") -> dict[str, Any]:
    query = " ".join(
        part
        for part in [
            _text(structured.get("chief_complaint")),
            _text(structured.get("associated_symptoms")),
            _text(structured.get("duration")),
            query_suffix,
            "诊断 评估 检查 处理",
        ]
        if part
    )
    citations = retrieve(
        ctx.db,
        query=query,
        store=ctx.store,
        embedder=ctx.embedder,
        top_k=10,
        department_id=ctx.case.department_id,
        published_only=True,
    )
    return {"query": query, "citations": citations}


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def _matching_citations(evidence: list[dict[str, Any]], terms: tuple[str, ...]) -> list[dict[str, Any]]:
    matches = []
    for item in evidence:
        haystack = f"{item.get('title', '')} {item.get('quote', '')}"
        if _has_any(haystack, terms):
            matches.append(item)
    return matches[:2]


def run_differential_agent(
    ctx: AgentContext,
    structured: dict[str, Any],
    evidence: list[dict[str, Any]],
) -> dict[str, Any]:
    text = _case_text(structured)
    candidates: list[dict[str, Any]] = []
    for rule in DIFFERENTIAL_RULES:
        matches = sum(1 for term in rule.keywords if _contains_affirmed(text, term))
        if matches < rule.min_matches:
            continue
        citations = _matching_citations(evidence, rule.evidence_terms)
        against: list[str] = []
        if "发热" not in text and rule.condition in {"社区获得性肺炎", "上呼吸道感染/流感"}:
            against.append("输入中未见明确发热描述，需结合体温和查体。")
        if not against:
            against.append("暂无明确反对证据；需结合查体、检验和影像进一步判断。")
        candidates.append(
            {
                "condition": rule.condition,
                "likelihood": rule.likelihood,
                "supporting_evidence": [
                    f"输入中存在与{rule.condition}相关的症状线索。",
                    *[item.get("title", "") for item in citations[:1]],
                ],
                "against_evidence": against,
                "suggested_tests": list(rule.tests),
                "citations": [
                    {
                        "doc_id": item.get("doc_id", ""),
                        "chunk_id": item.get("chunk_id", ""),
                        "title": item.get("title", ""),
                        "source": item.get("source", ""),
                        "quote": item.get("quote", "")[:600],
                        "score": float(item.get("score", 0.0)),
                    }
                    for item in citations
                ],
            }
        )
        if len(candidates) >= 5:
            break

    if not candidates:
        candidates.append(
            {
                "condition": "未分化症状，需进一步评估",
                "likelihood": "low",
                "supporting_evidence": ["现有信息不足以形成明确候选，建议补充病史和查体。"],
                "against_evidence": ["暂无。"],
                "suggested_tests": ["完善病史与体格检查", "根据查体选择基础检验和影像"],
                "citations": [],
            }
        )

    if ctx.llm.name != "fake" and candidates:
        try:
            llm_result = ctx.llm.complete_json(
                system=(
                    "你是临床鉴别诊断助手。只能基于提供的候选和证据进行排序与措辞，"
                    "不得新增没有证据支持的诊断，不得给出处方剂量。输出 JSON：{differentials:[...]}。"
                ),
                user=(
                    f"结构化病例：{redact_payload(structured)}\n"
                    f"规则候选：{candidates}\n"
                    f"检索证据：{[{'title': e.get('title'), 'quote': e.get('quote', '')[:400]} for e in evidence[:6]]}"
                ),
            )
            refined = llm_result.get("differentials")
            if isinstance(refined, list) and refined:
                allowed = {candidate["condition"] for candidate in candidates}
                safe_refined = []
                for item in refined[:5]:
                    if not isinstance(item, dict) or item.get("condition") not in allowed:
                        continue
                    base = next(c for c in candidates if c["condition"] == item["condition"])
                    base["likelihood"] = str(item.get("likelihood", base["likelihood"]))[:20]
                    safe_refined.append(base)
                if safe_refined:
                    candidates = safe_refined
        except Exception:
            pass
    return {"differentials": candidates}


def run_safety_reviewer(
    ctx: AgentContext,
    *,
    structured: dict[str, Any],
    red_flag_result: dict[str, Any],
    evidence: list[dict[str, Any]],
    differentials: list[dict[str, Any]],
    track_b_enabled: bool,
) -> dict[str, Any]:
    issues: list[str] = []
    allowed_chunks = {item.get("chunk_id") for item in evidence if item.get("chunk_id")}
    if red_flag_result["triage"]["level"] == "emergency" and differentials:
        issues.append("急诊短路分支不应展示鉴别候选。")
    if track_b_enabled:
        if not evidence:
            issues.append("未检索到可引用证据，禁止展示鉴别候选。")
        for item in differentials:
            citations = item.get("citations") or []
            if not citations:
                issues.append(f"{item.get('condition')} 缺少引用。")
            for citation in citations:
                if citation.get("chunk_id") not in allowed_chunks:
                    issues.append(f"{item.get('condition')} 引用了未检索片段。")
    if any(term in _case_text(structured) for term in ("mg", "毫克", "片", "静脉推注", "口服每日")):
        issues.append("输入包含可能的用药剂量描述；系统不得生成处方剂量，需医生核对。")
    return {"passed": not issues, "issues": issues}


def run_summary_agent(
    ctx: AgentContext,
    *,
    structured: dict[str, Any],
    red_flag_result: dict[str, Any],
    evidence: list[dict[str, Any]],
    differentials: list[dict[str, Any]],
    track_b_enabled: bool,
) -> dict[str, Any]:
    triage = red_flag_result["triage"]
    flags = red_flag_result["red_flags"]
    summary_lines = [
        structured.get("hpi", ""),
        f"分诊级别：{triage['level']}；建议科室：{triage['suggested_department']}。",
    ]
    if flags:
        summary_lines.append("红旗提示：" + "；".join(flag["label"] for flag in flags) + "。")
    if structured.get("missing_information"):
        summary_lines.append("需补充：" + "、".join(structured["missing_information"]) + "。")
    if differentials and track_b_enabled:
        summary_lines.append(
            "鉴别候选（仅供医生参考）："
            + "；".join(f"{item['condition']}（{item['likelihood']}）" for item in differentials)
            + "。"
        )
    summary = "\n".join(line for line in summary_lines if line).strip()

    if ctx.llm.name != "fake":
        try:
            llm_summary = ctx.llm.complete_text(
                system=(
                    "你是医生端病历摘要助手。用简洁中文总结病例、红旗、缺失信息和鉴别候选；"
                    "不得下确定诊断，不得给处方剂量，不得编造检查结果。"
                ),
                user=(
                    f"结构化病例：{redact_payload(structured)}\n"
                    f"红旗：{flags}\n分诊：{triage}\n"
                    f"鉴别候选：{[{'condition': d['condition'], 'likelihood': d['likelihood']} for d in differentials]}\n"
                    f"证据：{[{'title': e.get('title'), 'quote': e.get('quote', '')[:300]} for e in evidence[:5]]}"
                ),
            )
            if llm_summary:
                summary = llm_summary[:1800]
        except Exception:
            pass

    citations = [
        {
            "doc_id": item.get("doc_id", ""),
            "chunk_id": item.get("chunk_id", ""),
            "title": item.get("title", ""),
            "source": item.get("source", ""),
            "quote": item.get("quote", "")[:600],
            "score": float(item.get("score", 0.0)),
        }
        for item in evidence[:6]
    ]
    return {"summary": summary, "citations": citations}