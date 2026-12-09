from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RedFlagRule:
    code: str
    label: str
    severity: str
    action: str
    department: str
    required: tuple[str, ...] = ()
    any_of: tuple[str, ...] = ()
    description: str = ""


RULES: tuple[RedFlagRule, ...] = (
    RedFlagRule(
        code="chest_pain_high_risk",
        label="胸痛伴高危特征",
        severity="emergency",
        action="立即呼叫急救/急诊评估，优先排除急性冠脉综合征、主动脉夹层和肺栓塞。",
        department="急诊科",
        required=("胸痛",),
        any_of=("大汗", "冷汗", "放射", "左臂", "肩背", "呼吸困难", "晕厥", "濒死感", "胸闷"),
        description="胸痛合并交感症状、放射痛、呼吸困难或晕厥。",
    ),
    RedFlagRule(
        code="severe_dyspnea",
        label="严重呼吸困难",
        severity="emergency",
        action="立即急诊评估，监测血氧并准备氧疗/急救。",
        department="急诊科",
        any_of=("呼吸困难", "喘不上气", "不能平卧", "口唇发紫", "发绀", "窒息"),
        description="静息呼吸困难、不能平卧或发绀。",
    ),
    RedFlagRule(
        code="stroke_signs",
        label="疑似卒中征象",
        severity="emergency",
        action="立即启动卒中绿色通道，记录发病时间，禁止延误。",
        department="急诊科",
        any_of=("口角歪斜", "言语不清", "说话不清", "一侧无力", "偏瘫", "半身麻木", "视力突然下降", "突然行走困难"),
        description="突发局灶性神经功能缺损。",
    ),
    RedFlagRule(
        code="altered_consciousness",
        label="意识障碍/晕厥",
        severity="emergency",
        action="立即急诊评估，检查生命体征、血糖和神经系统体征。",
        department="急诊科",
        any_of=("意识模糊", "昏迷", "叫不醒", "晕厥", "抽搐", "惊厥"),
        description="意识水平下降、晕厥或抽搐。",
    ),
    RedFlagRule(
        code="severe_bleeding",
        label="严重出血",
        severity="emergency",
        action="立即急诊止血、建立静脉通路并评估血流动力学。",
        department="急诊科",
        any_of=("大出血", "呕血", "黑便", "咯血", "便血", "血便", "产后出血", "伤口喷血"),
        description="消化道、呼吸道、产后或创伤性大出血。",
    ),
    RedFlagRule(
        code="anaphylaxis",
        label="疑似严重过敏反应",
        severity="emergency",
        action="立即停用可疑过敏原，按严重过敏反应流程急救。",
        department="急诊科",
        any_of=("喉头水肿", "呼吸困难", "全身皮疹", "血压下降", "过敏性休克", "面唇肿胀"),
        required=("过敏",),
        description="过敏伴气道、呼吸或循环受累。",
    ),
    RedFlagRule(
        code="suicidal_ideation",
        label="自伤/自杀风险",
        severity="emergency",
        action="立即进行安全评估与危机干预，必要时联系精神科和家属。",
        department="精神心理科",
        any_of=("自杀", "不想活", "轻生", "自伤", "结束生命"),
        description="明确自伤或自杀意念。",
    ),
    RedFlagRule(
        code="meningitis_signs",
        label="发热伴脑膜刺激征",
        severity="emergency",
        action="立即急诊评估，考虑中枢神经系统感染。",
        department="急诊科",
        required=("发热",),
        any_of=("颈项强直", "脖子硬", "剧烈头痛", "意识改变", "畏光"),
        description="发热合并颈项强直、意识改变或剧烈头痛。",
    ),
    RedFlagRule(
        code="acute_abdomen",
        label="急腹症征象",
        severity="urgent",
        action="尽快急诊/外科评估，禁食并监测生命体征。",
        department="急诊科",
        any_of=("板状腹", "腹部僵硬", "反跳痛", "剧烈腹痛", "持续腹痛加重"),
        description="腹膜刺激征或进行性剧烈腹痛。",
    ),
    RedFlagRule(
        code="high_fever",
        label="高热伴全身症状",
        severity="urgent",
        action="尽快就诊，评估感染灶、补液并监测生命体征。",
        department="急诊科",
        required=("高热",),
        any_of=("寒战", "意识改变", "脱水", "血压低", "心率快"),
        description="高热合并寒战、循环或意识异常。",
    ),
)


def _payload_text(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("chief_complaint", "duration", "severity", "past_history", "medications", "allergies", "notes"):
        value = payload.get(key)
        if isinstance(value, str):
            parts.append(value)
    symptoms = payload.get("associated_symptoms") or []
    if isinstance(symptoms, list):
        parts.extend(str(item) for item in symptoms)
    answers = payload.get("red_flag_answers") or {}
    if isinstance(answers, dict):
        parts.extend(key for key, value in answers.items() if value)
    vitals = payload.get("vitals") or {}
    if isinstance(vitals, dict):
        parts.extend(f"{key}:{value}" for key, value in vitals.items())
    return "；".join(parts)


NEGATIONS = ("无", "没有", "未见", "否认", "不伴", "无明显", "未出现", "阴性")


def _contains_affirmed(text: str, term: str) -> bool:
    start = 0
    while True:
        index = text.find(term, start)
        if index < 0:
            return False
        prefix = text[max(0, index - 8) : index]
        if not any(negation in prefix for negation in NEGATIONS):
            return True
        start = index + len(term)


def evaluate_red_flags(payload: dict[str, Any]) -> list[dict[str, str]]:
    text = _payload_text(payload)
    matched: list[dict[str, str]] = []
    for rule in RULES:
        if rule.required and not all(_contains_affirmed(text, term) for term in rule.required):
            continue
        if rule.any_of and not any(_contains_affirmed(text, term) for term in rule.any_of):
            continue
        matched.append(
            {
                "code": rule.code,
                "label": rule.label,
                "severity": rule.severity,
                "action": rule.action,
                "department": rule.department,
                "description": rule.description,
            }
        )
    order = {"emergency": 0, "urgent": 1, "routine": 2}
    matched.sort(key=lambda item: order.get(item["severity"], 9))
    return matched


def triage_from_flags(flags: list[dict[str, str]], default_department: str = "全科医学科") -> dict[str, str]:
    if any(flag["severity"] == "emergency" for flag in flags):
        top = next(flag for flag in flags if flag["severity"] == "emergency")
        return {
            "level": "emergency",
            "suggested_department": top.get("department", "急诊科"),
            "rationale": f"命中红旗：{top['label']}。{top['action']}",
        }
    if any(flag["severity"] == "urgent" for flag in flags):
        top = next(flag for flag in flags if flag["severity"] == "urgent")
        return {
            "level": "urgent",
            "suggested_department": top.get("department", "急诊科"),
            "rationale": f"命中需要尽快处理的情况：{top['label']}。{top['action']}",
        }
    return {
        "level": "routine",
        "suggested_department": default_department,
        "rationale": "未命中预设红旗规则，建议由门诊医生进一步评估。",
    }


def patient_safe_message(triage: dict[str, str], flags: list[dict[str, str]]) -> str:
    if triage["level"] == "emergency":
        return "您填写的信息中存在需要立即处理的危险信号。请立即前往急诊或拨打 120，不要等待线上回复。"
    if triage["level"] == "urgent":
        return "您填写的信息建议尽快就医。请尽快前往急诊或联系医生，不要仅依赖线上结果。"
    return "信息已提交给医生。以下科室建议仅供挂号参考，最终以医生面诊为准。"