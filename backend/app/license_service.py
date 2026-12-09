from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .config import get_settings


def canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _load_public_key(value: str) -> Ed25519PublicKey | None:
    if not value:
        return None
    raw = value
    path = Path(value)
    if path.exists():
        raw = path.read_text(encoding="utf-8")
    if "BEGIN PUBLIC KEY" in raw:
        from cryptography.hazmat.primitives import serialization

        return serialization.load_pem_public_key(raw.encode("utf-8"))  # type: ignore[return-value]
    try:
        return Ed25519PublicKey.from_public_bytes(base64.b64decode(raw))
    except Exception:
        return None


def verify_license_envelope(envelope: dict[str, Any], public_key_value: str) -> tuple[bool, dict[str, Any], str | None]:
    public_key = _load_public_key(public_key_value)
    if public_key is None:
        return False, {}, "license public key is not configured"
    try:
        payload = envelope["payload"]
        signature = base64.b64decode(envelope["signature"])
        public_key.verify(signature, canonical_json(payload))
    except (KeyError, InvalidSignature, ValueError, TypeError) as exc:
        return False, {}, f"invalid license signature: {exc}"
    expires_at = payload.get("expires_at")
    if expires_at:
        try:
            expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires < datetime.now(timezone.utc):
                return False, payload, "license expired"
        except ValueError:
            return False, payload, "invalid license expiry"
    return True, payload, None


def get_license_status() -> dict[str, Any]:
    settings = get_settings()
    path = Path(settings.license_file)
    if not path.exists():
        return {
            "present": False,
            "valid": settings.app_env == "dev",
            "tenant_id": None,
            "edition": "development",
            "expires_at": None,
            "features": {"track_b": settings.track_b_enabled},
            "error": None if settings.app_env == "dev" else "license file not found",
        }
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "present": True,
            "valid": False,
            "tenant_id": None,
            "edition": None,
            "expires_at": None,
            "features": {},
            "error": f"cannot read license: {exc}",
        }
    valid, payload, error = verify_license_envelope(envelope, settings.license_public_key)
    return {
        "present": True,
        "valid": valid,
        "tenant_id": payload.get("tenant_id"),
        "edition": payload.get("edition"),
        "expires_at": payload.get("expires_at"),
        "features": payload.get("features", {}),
        "error": error,
    }


def license_allows(feature: str) -> bool:
    status = get_license_status()
    if not status["valid"]:
        return False
    features = status.get("features") or {}
    return bool(features.get(feature, False))

def effective_track_b() -> bool:
    settings = get_settings()
    if not settings.track_b_enabled:
        return False
    if settings.app_env in {"dev", "test"}:
        return True
    return license_allows("track_b")
