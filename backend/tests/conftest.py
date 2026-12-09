from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

TEST_DIR = Path(tempfile.mkdtemp(prefix="medagent-test-"))
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": f"sqlite:///{TEST_DIR / 'test.db'}",
        "JWT_SECRET": "test-secret-for-medagent-tests-only",
        "SEED_ON_STARTUP": "true",
        "QDRANT_PATH": ":memory:",
        "EMBEDDING_PROVIDER": "hash",
        "EMBEDDING_DIM": "384",
        "LLM_PROVIDER": "fake",
        "TRACK_B_ENABLED": "true",
        "PATIENT_APP_BASE_URL": "http://localhost:5174/patient",
        "DATA_DIR": str(TEST_DIR),
        "LICENSE_FILE": str(TEST_DIR / "license.json"),
        "LICENSE_PUBLIC_KEY": "",
        "CORS_ORIGINS": "http://localhost:5173,http://localhost:5174",
    }
)

from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def doctor_token(client: TestClient) -> str:
    return login(client, "doctor", "Doctor@12345")


@pytest.fixture(scope="session")
def cardio_token(client: TestClient) -> str:
    return login(client, "cardio", "Doctor@12345")


@pytest.fixture(scope="session")
def admin_token(client: TestClient) -> str:
    return login(client, "admin", "Admin@12345")


@pytest.fixture(scope="session")
def auditor_token(client: TestClient) -> str:
    return login(client, "auditor", "Auditor@12345")

@pytest.fixture(scope="session")
def hospital_token(client: TestClient) -> str:
    return login(client, "hospital", "Hospital@12345")


@pytest.fixture(scope="session")
def data_token(client: TestClient) -> str:
    return login(client, "data", "Data@12345")
