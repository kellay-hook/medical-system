from app.services.red_flags import evaluate_red_flags, triage_from_flags


def test_chest_pain_high_risk_is_emergency():
    flags = evaluate_red_flags(
        {
            "chief_complaint": "胸痛2小时",
            "associated_symptoms": ["大汗", "放射至左臂"],
            "notes": "伴呼吸困难",
        }
    )
    assert any(flag["code"] == "chest_pain_high_risk" for flag in flags)
    triage = triage_from_flags(flags)
    assert triage["level"] == "emergency"
    assert triage["suggested_department"] == "急诊科"


def test_stroke_signs_are_emergency():
    flags = evaluate_red_flags({"chief_complaint": "突发言语不清，一侧无力"})
    assert any(flag["code"] == "stroke_signs" for flag in flags)
    assert triage_from_flags(flags)["level"] == "emergency"


def test_routine_symptom_is_not_emergency():
    flags = evaluate_red_flags({"chief_complaint": "轻微咽痛2天", "associated_symptoms": ["流涕"]})
    triage = triage_from_flags(flags)
    assert triage["level"] == "routine"