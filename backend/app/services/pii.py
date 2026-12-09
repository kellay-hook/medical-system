from __future__ import annotations

import re
from typing import Any

_ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_LABELED_NAME_RE = re.compile(r"(姓名|患者姓名|病人姓名)\s*[:：]\s*[\u4e00-\u9fa5A-Za-z·]{2,20}")
_ADDRESS_RE = re.compile(r"(住址|家庭住址|地址)\s*[:：]\s*[^\n，。;；]{4,80}")


def redact_text(text: str) -> str:
    if not text:
        return ""
    text = _ID_RE.sub("[身份证号已脱敏]", text)
    text = _PHONE_RE.sub("[手机号已脱敏]", text)
    text = _EMAIL_RE.sub("[邮箱已脱敏]", text)
    text = _LABELED_NAME_RE.sub(lambda m: f"{m.group(1)}：[姓名已脱敏]", text)
    text = _ADDRESS_RE.sub(lambda m: f"{m.group(1)}：[地址已脱敏]", text)
    return text


def redact_payload(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact_payload(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_payload(item) for key, item in value.items()}
    return value