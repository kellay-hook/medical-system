from __future__ import annotations

from typing import Any


def validate_draft_citations(draft: dict[str, Any], evidence: list[dict[str, Any]]) -> list[str]:
    issues: list[str] = []
    allowed = {item.get("chunk_id") for item in evidence if item.get("chunk_id")}
    for differential in draft.get("differentials", []):
        citations = differential.get("citations") or []
        if not citations:
            issues.append(f"{differential.get('condition')} 缺少引用")
        for citation in citations:
            if citation.get("chunk_id") not in allowed:
                issues.append(f"{differential.get('condition')} 引用了未检索片段")
    return issues