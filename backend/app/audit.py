from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .models import AuditEvent
from .security import stable_hash


def record_audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str,
    actor_id: str | None = None,
    actor_role: str = "system",
    department_id: str | None = None,
    trace_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    payload: Any | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        department_id=department_id,
        trace_id=trace_id or "",
        payload_hash=stable_hash(payload) if payload is not None else "",
        metadata_json=metadata or {},
    )
    db.add(event)
    db.flush()
    return event