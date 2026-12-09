from __future__ import annotations

from conftest import auth_headers


def _create_invitation(client, token: str) -> str:
    response = client.post(
        "/api/v1/invitations",
        headers=auth_headers(token),
        json={"expires_hours": 24},
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]


def _submit_patient_intake(client, token: str, payload: dict) -> dict:
    response = client.post(
        f"/api/v1/patient/intake/{token}",
        json={"consent": True, "payload": payload},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_full_emergency_workflow_and_rbac(client, doctor_token, cardio_token, auditor_token):
    invitation_token = _create_invitation(client, doctor_token)
    result = _submit_patient_intake(
        client,
        invitation_token,
        {
            "age": 62,
            "sex": "男",
            "chief_complaint": "胸痛2小时",
            "duration": "2小时",
            "severity": "严重",
            "associated_symptoms": ["大汗", "呼吸困难"],
            "past_history": "高血压",
            "medications": "氨氯地平",
            "allergies": "无",
            "vitals": {"血压": "150/95 mmHg"},
            "notes": "疼痛放射至左臂",
            "red_flag_answers": {"胸痛": True},
        },
    )
    assert result["emergency"] is True
    assert result["suggested_department"] == "急诊科"
    case_id = result["case_id"]

    detail = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(doctor_token))
    assert detail.status_code == 200, detail.text
    assert detail.json()["source"] == "patient_h5"

    # Cross-department doctor cannot read the case.
    forbidden = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(cardio_token))
    assert forbidden.status_code == 403

    # Auditor can read but cannot analyze or finalize.
    audit_read = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(auditor_token))
    assert audit_read.status_code == 200
    audit_write = client.post(f"/api/v1/cases/{case_id}/analyze", headers=auth_headers(auditor_token))
    assert audit_write.status_code == 403

    analysis = client.post(f"/api/v1/cases/{case_id}/analyze", headers=auth_headers(doctor_token))
    assert analysis.status_code == 200, analysis.text
    assert "event: run_completed" in analysis.text or "event: run_failed" in analysis.text

    final_detail = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(doctor_token)).json()
    draft = final_detail["latest_draft"]["draft"]
    assert draft["red_flags"]
    assert draft["triage"]["level"] == "emergency"
    assert draft["differentials"] == []
    assert final_detail["latest_run"]["status"] == "completed"


def test_non_emergency_case_generates_cited_differentials(client, doctor_token):
    response = client.post(
        "/api/v1/cases",
        headers=auth_headers(doctor_token),
        json={
            "patient_ref": "门诊-呼吸-001",
            "chief_complaint": "发热咳嗽咳痰3天",
            "age": 35,
            "sex": "女",
            "duration": "3天",
            "associated_symptoms": ["发热", "咳嗽", "咳痰"],
            "past_history": "无",
            "medications": "无",
            "allergies": "无",
            "vitals": {"体温": "38.5 ℃"},
            "notes": "无明显呼吸困难",
        },
    )
    assert response.status_code == 201, response.text
    case_id = response.json()["id"]

    analysis = client.post(f"/api/v1/cases/{case_id}/analyze", headers=auth_headers(doctor_token))
    assert analysis.status_code == 200, analysis.text
    detail = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(doctor_token)).json()
    draft = detail["latest_draft"]["draft"]
    assert draft["triage"]["level"] in {"routine", "urgent"}
    assert draft["differentials"], "expected differential candidates"
    conditions = {item["condition"] for item in draft["differentials"]}
    assert "社区获得性肺炎" in conditions
    cited = [item for item in draft["differentials"] if item["citations"]]
    assert cited, "expected at least one differential with citations"

    finalize = client.post(
        f"/api/v1/cases/{case_id}/finalize",
        headers=auth_headers(doctor_token),
        json={"draft": draft, "accepted": True, "comment": "医生确认"},
    )
    assert finalize.status_code == 200, finalize.text
    assert finalize.json()["finalized_at"] is not None


def test_invitation_cannot_be_reused(client, doctor_token):
    invitation_token = _create_invitation(client, doctor_token)
    payload = {
        "chief_complaint": "头痛1天",
        "age": 30,
        "sex": "女",
        "duration": "1天",
        "associated_symptoms": ["头痛"],
        "past_history": "无",
        "medications": "无",
        "allergies": "无",
        "vitals": {},
        "notes": "",
        "red_flag_answers": {},
    }
    first = client.post(
        f"/api/v1/patient/intake/{invitation_token}",
        json={"consent": True, "payload": payload},
    )
    assert first.status_code == 200
    second = client.post(
        f"/api/v1/patient/intake/{invitation_token}",
        json={"consent": True, "payload": payload},
    )
    assert second.status_code == 409


def test_health_and_audit(client, admin_token):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"
    assert health.json()["qdrant"] == "ok"

    audit = client.get("/api/v1/admin/audit", headers=auth_headers(admin_token))
    assert audit.status_code == 200
    assert isinstance(audit.json(), list)

def test_negated_dyspnea_does_not_create_false_positive_differential(client, doctor_token):
    response = client.post(
        "/api/v1/cases",
        headers=auth_headers(doctor_token),
        json={
            "patient_ref": "门诊-呼吸-002",
            "chief_complaint": "发热咳嗽咳痰2天",
            "age": 41,
            "sex": "女",
            "duration": "2天",
            "associated_symptoms": ["发热", "咳嗽", "咳痰"],
            "past_history": "无",
            "medications": "无",
            "allergies": "无",
            "vitals": {"体温": "38.4 ℃"},
            "notes": "无明显呼吸困难",
        },
    )
    assert response.status_code == 201, response.text
    case_id = response.json()["id"]
    client.post(f"/api/v1/cases/{case_id}/analyze", headers=auth_headers(doctor_token))
    detail = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers(doctor_token)).json()
    draft = detail["latest_draft"]["draft"]
    conditions = {item["condition"] for item in draft["differentials"]}
    assert "社区获得性肺炎" in conditions
    assert "肺栓塞" not in conditions
    assert "哮喘/COPD急性加重" not in conditions
