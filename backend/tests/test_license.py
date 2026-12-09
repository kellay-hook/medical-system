import base64
from datetime import datetime, timedelta, timezone

from app.license_service import canonical_json, verify_license_envelope
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def test_signed_license_verifies():
    private_key = Ed25519PrivateKey.generate()
    public_b64 = base64.b64encode(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode()
    payload = {
        "tenant_id": "tenant-test",
        "edition": "standard",
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat().replace("+00:00", "Z"),
        "features": {"track_a": True, "track_b": True},
    }
    envelope = {
        "payload": payload,
        "signature": base64.b64encode(private_key.sign(canonical_json(payload))).decode(),
    }
    valid, verified_payload, error = verify_license_envelope(envelope, public_b64)
    assert valid is True
    assert error is None
    assert verified_payload["tenant_id"] == "tenant-test"


def test_tampered_license_is_rejected():
    private_key = Ed25519PrivateKey.generate()
    public_b64 = base64.b64encode(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode()
    payload = {"tenant_id": "tenant-test", "expires_at": "2099-01-01T00:00:00Z"}
    signature = base64.b64encode(private_key.sign(canonical_json(payload))).decode()
    payload["tenant_id"] = "tampered"
    valid, _, error = verify_license_envelope({"payload": payload, "signature": signature}, public_b64)
    assert valid is False
    assert error