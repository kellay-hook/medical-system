from app.services.pii import redact_payload, redact_text


def test_redacts_phone_id_email_and_labeled_name():
    text = "患者姓名：张三，手机13800138000，身份证110101199001011234，邮箱test@example.com"
    redacted = redact_text(text)
    assert "13800138000" not in redacted
    assert "110101199001011234" not in redacted
    assert "test@example.com" not in redacted
    assert "张三" not in redacted


def test_redacts_nested_payload():
    payload = {"chief_complaint": "胸痛", "notes": ["电话 13900139000"], "nested": {"name": "姓名：李四"}}
    redacted = redact_payload(payload)
    assert "13900139000" not in str(redacted)
    assert "李四" not in str(redacted)
