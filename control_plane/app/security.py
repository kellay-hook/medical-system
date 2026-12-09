from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import Header, HTTPException, status

from .config import get_settings


def canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _key_paths() -> tuple[Path, Path]:
    settings = get_settings()
    data_dir = Path(settings.control_data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    private_path = Path(settings.control_license_private_key) if settings.control_license_private_key else data_dir / "license_private.pem"
    public_path = Path(settings.control_license_public_key) if settings.control_license_public_key else data_dir / "license_public.pem"
    return private_path, public_path


def get_signing_key() -> Ed25519PrivateKey:
    private_path, public_path = _key_paths()
    if private_path.exists():
        return serialization.load_pem_private_key(private_path.read_bytes(), password=None)  # type: ignore[return-value]
    private_key = Ed25519PrivateKey.generate()
    private_path.parent.mkdir(parents=True, exist_ok=True)
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    public_path.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return private_key


def get_public_key_b64() -> str:
    private_key = get_signing_key()
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def sign_payload(payload: dict[str, Any]) -> dict[str, Any]:
    private_key = get_signing_key()
    signature = private_key.sign(canonical_json(payload))
    return {"payload": payload, "signature": base64.b64encode(signature).decode("ascii")}


async def require_admin(x_control_admin_token: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if not x_control_admin_token or x_control_admin_token != settings.control_admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid control plane admin token")