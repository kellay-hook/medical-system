from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (
    Appointment,
    Bed,
    ClinicalAlert,
    ClinicalCase,
    Department,
    Equipment,
    FollowUpCheckin,
    FollowUpPlan,
    PatientSurvey,
    QualityCheck,
    User,
    WaitPrediction,
)
from ..runtime import get_runtime
from ..security import hash_invitation_token
from .pii import redact_text
from .rag import retrieve
from .red_flags import evaluate_red_flags, triage_from_flags

DEPARTMENT_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("胸痛", "胸闷", "心悸", "血压", "心慌"), "心血管内科"),
    (("咳嗽", "咳痰", "发热", "气喘", "呼吸困难", "咯血"), "呼吸内科"),
    (("腹痛", "腹泻", "恶心", "呕吐", "反酸", "黑便", "便秘"), "消化内科"),
    (("头痛", "头晕", "眩晕", "麻木", "言语不清", "抽搐"), "神经内科"),
    (("皮疹", "瘙痒", "风团", "过敏", "脱发"), "皮肤科"),
    (("月经", "阴道", "孕", "产检", "白带"), "妇产科"),
    (("儿童", "宝宝", "小儿", "婴儿"), "儿科"),
    (("焦虑", "抑郁", "失眠", "情绪", "自杀"), "精神心理科"),
)

REPORT_TERMS: tuple[tuple[str, str, str], ...] = (
    ("主动脉", "主动脉相关异常需要紧急评估", "emergency"),
    ("肺栓塞", "肺栓塞相关描述需要紧急评估", "emergency"),
    ("梗死", "梗死相关描述需要尽快就医", "emergency"),
    ("出血", "出血相关描述需要尽快就医", "emergency"),
    ("占位", "占位性病变需要专科评估", "urgent"),
    ("结节", "结节需要结合影像和随访计划评估", "urgent"),
    ("钙化", "钙化需要结合部位和影像特征判断", "routine"),
    ("阴影", "阴影需要结合影像和临床表现判断", "urgent"),
    ("骨折", "骨折相关描述需要骨科评估", "urgent"),
    ("白细胞", "白细胞异常可能提示感染或炎症", "urgent"),
    ("C反应蛋白", "C反应蛋白升高可能提示炎症", "urgent"),
    ("血红蛋白", "血红蛋白异常可能提示贫血", "urgent"),
    ("血糖", "血糖异常需要结合空腹/餐后和糖化血红蛋白判断", "urgent"),
    ("肌酐", "肌酐异常可能提示肾功能异常", "urgent"),
    ("转氨酶", "转氨酶异常可能提示肝功能异常", "urgent"),
)


def _all_text(*parts: Any) -> str:
    return "；".join(str(part) for part in parts if part)


def smart_triage(
    db: Session,
    *,
    symptoms: str,
    duration: str = "",
    severity: str = "",
    associated_symptoms: list[str] | None = None,
) -> dict[str, Any]:
    payload = {
        "chief_complaint": symptoms,
        "duration": duration,
        "severity": severity,
        "associated_symptoms": associated_symptoms or [],
    }
    flags = evaluate_red_flags(payload)
    default_department = "全科医学科"
    for keywords, department_name in DEPARTMENT_KEYWORDS:
        if any(word in symptoms for word in keywords):
            default_department = department_name
            break
    triage = triage_from_flags(flags, default_department=default_department)
    department = db.execute(select(Department).where(Department.name == triage["suggested_department"])).scalar_one_or_none()
    if department is None:
        department = db.execute(select(Department).where(Department.name == default_department)).scalar_one_or_none()
    if department is None:
        department = db.execute(select(Department).where(Department.active.is_(True)).order_by(Department.name)).scalar_one_or_none()
    doctor = None
    if department is not None:
        doctor = db.execute(
            select(User)
            .where(User.role == "doctor", User.active.is_(True), User.department_id == department.id)
            .order_by(User.display_name)
        ).scalar_one_or_none()
    return {
        "recommended_department": department.name if department else default_department,
        "department_id": department.id if department else None,
        "priority": triage["level"],
        "suggested_doctor_id": doctor.id if doctor else None,
        "suggested_doctor_name": doctor.display_name if doctor else None,
        "red_flags": flags,
        "rationale": triage["rationale"],
    }


def calculate_questionnaire_risk(questionnaire_type: str, answers: dict[str, Any]) -> tuple[int, str, dict[str, Any]]:
    def number(key: str, default: float = 0.0) -> float:
        try:
            return float(answers.get(key, default))
        except (TypeError, ValueError):
            return default

    score = 0
    recommendations: dict[str, Any] = {"actions": [], "followup": "建议按医生安排复诊"}
    if questionnaire_type == "hypertension":
        systolic = number("systolic")
        diastolic = number("diastolic")
        if systolic >= 180 or diastolic >= 110:
            score, risk = 90, "high"
            recommendations["actions"].append("血压达到高危水平，建议尽快就医")
        elif systolic >= 140 or diastolic >= 90:
            score, risk = 60, "medium"
            recommendations["actions"].append("建议规律监测血压并预约心内科/全科复诊")
        else:
            score, risk = 20, "low"
            recommendations["actions"].append("继续保持低盐饮食和规律运动")
    elif questionnaire_type == "diabetes":
        glucose = number("fasting_glucose")
        if glucose >= 11.1:
            score, risk = 90, "high"
            recommendations["actions"].append("血糖明显升高，建议尽快就医")
        elif glucose >= 7.0:
            score, risk = 65, "medium"
            recommendations["actions"].append("建议复查空腹血糖和糖化血红蛋白")
        else:
            score, risk = 20, "low"
            recommendations["actions"].append("保持饮食控制和运动")
    elif questionnaire_type == "pregnancy":
        danger = bool(answers.get("bleeding") or answers.get("severe_abdominal_pain") or answers.get("decreased_fetal_movement"))
        score, risk = (90, "high") if danger else (25, "low")
        recommendations["actions"].append("出现出血、剧烈腹痛或胎动减少请立即就医" if danger else "按产检计划复诊")
    else:
        risk_factors = sum(1 for value in answers.values() if value is True)
        score = min(100, risk_factors * 20)
        risk = "high" if score >= 70 else "medium" if score >= 40 else "low"
        recommendations["actions"].append("建议结合医生面诊评估风险因素")
    return score, risk, recommendations


def interpret_report(db: Session, *, raw_text: str, report_type: str) -> dict[str, Any]:
    text = redact_text(raw_text)
    abnormal: list[dict[str, Any]] = []
    risk_order = {"routine": 0, "urgent": 1, "emergency": 2}
    risk_level = "routine"
    for term, meaning, severity in REPORT_TERMS:
        if term in text:
            abnormal.append({"term": term, "meaning": meaning, "severity": severity})
            if risk_order[severity] > risk_order[risk_level]:
                risk_level = severity
    if re.search(r"[↑↓]|偏高|偏低|异常|阳性", text):
        abnormal.append({"term": "异常标记", "meaning": "报告存在异常标记，需要医生结合临床解释", "severity": "urgent"})
        risk_level = "urgent" if risk_level == "routine" else risk_level
    runtime = get_runtime()
    citations = retrieve(
        db,
        query=f"{report_type} {text[:600]} 解读 复查 建议",
        store=runtime.store,
        embedder=runtime.embedder,
        top_k=5,
        published_only=True,
    )
    summary = (
        "已识别报告中的部分异常或需要关注的描述。"
        if abnormal
        else "未识别到明确的危急或异常关键词，但报告解读仍需结合原始图像、检验参考范围和医生面诊。"
    )
    steps = ["携带原始报告和既往资料就诊", "由医生结合症状、体征和复查结果判断"]
    if risk_level == "emergency":
        steps.insert(0, "如伴胸痛、呼吸困难、意识改变、出血等，请立即急诊或拨打120")
    if any(item["term"] == "结节" for item in abnormal):
        steps.append("按医生建议安排影像随访，不要自行判断良恶性")
    return {
        "summary": summary,
        "abnormal_items": abnormal,
        "possible_meanings": [item["meaning"] for item in abnormal] or ["需要结合临床背景综合判断"],
        "suggested_next_steps": steps,
        "citations": citations,
        "risk_level": risk_level,
    }


def answer_health_question(db: Session, *, question: str) -> dict[str, Any]:
    payload = {"chief_complaint": question}
    flags = evaluate_red_flags(payload)
    if flags:
        top = flags[0]
        return {
            "answer": f"您描述的信息可能包含危险信号：{top['label']}。{top['action']} 请不要仅依赖线上问答。",
            "risk_level": "emergency" if top["severity"] == "emergency" else "urgent",
            "citations": [],
            "emergency": top["severity"] == "emergency",
        }
    runtime = get_runtime()
    citations = retrieve(
        db,
        query=f"{question} 健康科普 注意事项",
        store=runtime.store,
        embedder=runtime.embedder,
        top_k=4,
        published_only=True,
    )
    if citations:
        evidence = "；".join(f"{item['title']}：{item['quote'][:180]}" for item in citations[:3])
        answer = f"根据院内知识库，可参考以下信息：{evidence}。以上内容仅供健康科普，不构成诊断或处方，具体请咨询医生。"
    else:
        answer = "暂未检索到足够依据。建议补充症状持续时间、伴随症状和既往病史，或直接咨询医生。线上问答不提供诊断和处方。"
    return {"answer": answer, "risk_level": "routine", "citations": citations, "emergency": False}


def run_quality_check(db: Session, case: ClinicalCase, *, created_by: str | None = None) -> QualityCheck:
    intake = (case.data or {}).get("intake", {})
    issues: list[dict[str, Any]] = []
    score = 100
    required = {
        "chief_complaint": "主诉",
        "duration": "持续时间",
        "past_history": "既往史",
        "medications": "用药史",
        "allergies": "过敏史",
    }
    for key, label in required.items():
        if not intake.get(key):
            score -= 10
            issues.append({"code": f"missing_{key}", "message": f"缺少{label}", "severity": "medium"})
    if not intake.get("vitals"):
        score -= 5
        issues.append({"code": "missing_vitals", "message": "缺少生命体征", "severity": "low"})
    latest_draft = max(case.drafts, key=lambda item: item.created_at, default=None)
    if latest_draft is None:
        score -= 20
        issues.append({"code": "no_draft", "message": "尚未运行 AI 分析或生成草稿", "severity": "medium"})
    else:
        draft = latest_draft.draft or {}
        for differential in draft.get("differentials", []):
            if not differential.get("citations"):
                score -= 5
                issues.append(
                    {
                        "code": "uncited_differential",
                        "message": f"鉴别候选 {differential.get('condition')} 缺少引用",
                        "severity": "high",
                    }
                )
        if not draft.get("safety", {}).get("passed"):
            score -= 15
            issues.append({"code": "safety_failed", "message": "安全审查未通过", "severity": "high"})
    score = max(0, score)
    check = QualityCheck(
        case_id=case.id,
        score=score,
        issues={"items": issues, "summary": "病历质控完成"},
        status="completed",
        created_by=created_by,
    )
    db.add(check)
    db.flush()
    return check


def generate_document(case: ClinicalCase, doc_type: str) -> str:
    intake = (case.data or {}).get("intake", {})
    latest_draft = max(case.drafts, key=lambda item: item.created_at, default=None)
    draft = latest_draft.draft if latest_draft else {}
    hpi = draft.get("hpi") or intake.get("notes") or case.chief_complaint
    red_flags = "；".join(flag.get("label", "") for flag in draft.get("red_flags", []))
    differentials = "；".join(
        f"{item.get('condition')}（{item.get('likelihood')}）" for item in draft.get("differentials", [])
    )
    if doc_type == "outpatient_note":
        return (
            f"门诊记录草稿\n\n主诉：{case.chief_complaint}\n现病史：{hpi}\n"
            f"既往史：{intake.get('past_history', '未填写')}\n用药：{intake.get('medications', '未填写')}\n"
            f"过敏：{intake.get('allergies', '未填写')}\n红旗：{red_flags or '无'}\n"
            f"鉴别候选：{differentials or '未生成'}\n\n医生意见：待医生补充并确认。"
        )
    if doc_type == "discharge_summary":
        return (
            f"出院小结草稿\n\n患者：{case.patient_ref}\n主诉：{case.chief_complaint}\n"
            f"住院经过：{hpi}\n出院诊断：待医生确认\n出院医嘱：待医生补充\n随访计划：待医生确认。"
        )
    if doc_type == "followup_plan":
        return (
            f"随访计划草稿\n\n患者：{case.patient_ref}\n主要问题：{case.chief_complaint}\n"
            f"建议随访：1-2周内复诊；如症状加重随时就诊。\n关注指标：血压、体温、血氧、症状变化。\n"
            f"红旗：{red_flags or '无'}\n\n本计划为AI草稿，需医生确认。"
        )
    return "未知文书类型"


def create_followup_plan(
    db: Session,
    *,
    patient_ref: str,
    case_id: str | None,
    doctor_id: str | None,
    plan_type: str,
    tasks: list[dict[str, Any]],
    duration_days: int,
) -> tuple[FollowUpPlan, str]:
    token = secrets.token_urlsafe(32)
    defaults = [
        {"day": 3, "task": "症状打卡和用药核对"},
        {"day": 7, "task": "复诊/复查提醒"},
        {"day": 14, "task": "异常指标复核"},
        {"day": 30, "task": "随访总结和满意度调查"},
    ]
    plan = FollowUpPlan(
        case_id=case_id,
        patient_ref=patient_ref,
        doctor_id=doctor_id,
        plan_type=plan_type,
        start_date=datetime.utcnow(),
        end_date=datetime.utcnow() + timedelta(days=duration_days),
        tasks={"items": tasks or defaults, "checkin_frequency": "weekly"},
        access_token_hash=hash_invitation_token(token),
    )
    db.add(plan)
    db.flush()
    return plan, token


def evaluate_checkin(metrics: dict[str, Any]) -> tuple[bool, list[str]]:
    alerts: list[str] = []
    try:
        systolic = float(metrics.get("systolic", 0))
        diastolic = float(metrics.get("diastolic", 0))
        if systolic >= 180 or diastolic >= 110:
            alerts.append("血压达到高危水平")
    except (TypeError, ValueError):
        pass
    try:
        glucose = float(metrics.get("glucose", 0))
        if glucose >= 16.7 or (0 < glucose <= 3.9):
            alerts.append("血糖异常")
    except (TypeError, ValueError):
        pass
    try:
        oxygen = float(metrics.get("oxygen", 100))
        if oxygen < 92:
            alerts.append("血氧低于92%")
    except (TypeError, ValueError):
        pass
    try:
        temperature = float(metrics.get("temperature", 36.5))
        if temperature >= 39:
            alerts.append("高热")
    except (TypeError, ValueError):
        pass
    return bool(alerts), alerts


def ops_dashboard(db: Session) -> dict[str, Any]:
    appointments = db.execute(select(func.count(Appointment.id))).scalar_one()
    in_queue = db.execute(select(func.count(Appointment.id)).where(Appointment.status.in_(["booked", "checked_in"]))).scalar_one()
    beds = db.execute(select(Bed)).scalars().all()
    occupied = sum(1 for bed in beds if bed.status == "occupied")
    equipment = db.execute(select(Equipment)).scalars().all()
    utilization = sum(item.utilization for item in equipment) / len(equipment) if equipment else 0.0
    open_alerts = db.execute(select(func.count(ClinicalAlert.id)).where(ClinicalAlert.status == "open")).scalar_one()
    checkins = db.execute(select(FollowUpCheckin)).scalars().all()
    abnormal = sum(1 for item in checkins if item.abnormal)
    completion = 1.0 - (abnormal / len(checkins)) if checkins else 1.0
    surveys = db.execute(select(PatientSurvey)).scalars().all()
    satisfaction = sum(item.satisfaction for item in surveys) / len(surveys) if surveys else 5.0
    checks = db.execute(select(QualityCheck)).scalars().all()
    quality = sum(item.score for item in checks) / len(checks) if checks else 0.0
    predictions = db.execute(select(WaitPrediction).order_by(WaitPrediction.hour).limit(8)).scalars().all()
    departments = db.execute(select(Department)).scalars().all()
    dept_load = []
    for department in departments:
        count = db.execute(
            select(func.count(Appointment.id)).where(Appointment.department_id == department.id)
        ).scalar_one()
        dept_load.append({"department": department.name, "appointments": count})
    return {
        "appointments_today": appointments,
        "in_queue": in_queue,
        "bed_occupancy": round(occupied / len(beds), 2) if beds else 0.0,
        "equipment_utilization": round(utilization, 2),
        "open_alerts": open_alerts,
        "followup_completion": round(completion, 2),
        "patient_satisfaction": round(satisfaction, 2),
        "quality_score": round(quality, 1),
        "department_load": dept_load,
        "wait_predictions": [
            {
                "department_id": item.department_id,
                "hour": item.hour,
                "predicted_wait_minutes": item.predicted_wait_minutes,
                "confidence": item.confidence,
            }
            for item in predictions
        ],
    }