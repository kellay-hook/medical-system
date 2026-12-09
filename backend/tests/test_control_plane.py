from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.license_service import verify_license_envelope
from fastapi.testclient import TestClient

from control_plane.app.main import app

ADMIN_HEADERS = {"X-Control-Admin-Token": "dev-control-token"}


def test_issue_and_verify_license():
    with TestClient(app) as client:
        tenant = client.post(
            "/control/v1/tenants",
            headers=ADMIN_HEADERS,
            json={"name": "测试医院", "contact": "qa@example.com"},
        )
        assert tenant.status_code == 201, tenant.text
        tenant_id = tenant.json()["id"]

        expires_at = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
        issued = client.post(
            "/control/v1/licenses/issue",
            headers=ADMIN_HEADERS,
            json={
                "tenant_id": tenant_id,
                "edition": "pilot",
                "seats": 20,
                "expires_at": expires_at,
                "features": {"track_a": True, "track_b": False},
            },
        )
        assert issued.status_code == 201, issued.text
        envelope = issued.json()["envelope"]

        public_key = client.get("/control/v1/public-key").json()["public_key_b64"]
        valid, payload, error = verify_license_envelope(envelope, public_key)
        assert valid is True, error
        assert payload["tenant_id"] == tenant_id
        assert payload["features"]["track_b"] is False
