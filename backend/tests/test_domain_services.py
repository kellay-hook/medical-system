from __future__ import annotations

from datetime import datetime, timedelta

from conftest import auth_headers


def test_patient_triage_appointment_and_navigation(client):
    departments = client.get("/api/v1/patient/services/departments")
    assert departments.status_code == 200
    department_id = departments.json()[0]["id"]

    triage = client.post(
        "/api/v1/patient/services/triage",
        json={"symptoms": "胸痛2小时，伴大汗", "duration": "2小时", "severity": "严重"},
    )
    assert triage.status_code == 200, triage.text
    assert triage.json()["priority"] == "emergency"
    assert triage.json()["recommended_department"] == "急诊科"

    appointment = client.post(
        "/api/v1/patient/services/appointments",
        json={
            "patient_ref": "P-API-001",
            "patient_name": "测试患者",
            "department_id": department_id,
            "scheduled_at": (datetime.utcnow() + timedelta(days=1)).isoformat(),
        },
    )
    assert appointment.status_code == 201, appointment.text
    access_code = appointment.json()["access_code"]
    fetched = client.get(f"/api/v1/patient/services/appointments/{access_code}")
    assert fetched.status_code == 200
    cancelled = client.post(f"/api/v1/patient/services/appointments/{access_code}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    navigation = client.get(f"/api/v1/patient/services/navigation/{department_id}")
    assert navigation.status_code == 200
    assert navigation.json()["building"]


def test_report_interpretation_and_health_qa(client):
    report = client.post(
        "/api/v1/patient/services/reports/interpret",
        json={"report_type": "胸部CT", "raw_text": "右下肺可见约8mm磨玻璃结节，建议随访。"},
    )
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["risk_level"] in {"urgent", "emergency"}
    assert body["abnormal_items"]
    assert "不构成诊断" in body["disclaimer"]

    qa = client.post(
        "/api/v1/patient/services/qa",
        json={"question": "胸痛伴大汗怎么办？"},
    )
    assert qa.status_code == 200, qa.text
    assert qa.json()["emergency"] is True


def test_questionnaire_risk(client):
    response = client.post(
        "/api/v1/patient/services/questionnaires",
        json={"questionnaire_type": "hypertension", "answers": {"systolic": 185, "diastolic": 112}},
    )
    assert response.status_code == 201, response.text
    assert response.json()["risk_level"] == "high"


def test_doctor_clinical_tools(client, doctor_token):
    headers = auth_headers(doctor_token)
    cases = client.get("/api/v1/cases", headers=headers).json()
    demo = next(item for item in cases if item["patient_ref"] == "DEMO-001")

    quality = client.post(f"/api/v1/doctor/cases/{demo['id']}/quality-check", headers=headers)
    assert quality.status_code == 200, quality.text
    assert quality.json()["score"] >= 0

    document = client.post(
        f"/api/v1/doctor/cases/{demo['id']}/documents",
        headers=headers,
        json={"doc_type": "outpatient_note"},
    )
    assert document.status_code == 201, document.text
    assert "门诊记录草稿" in document.json()["content"]

    imaging = client.get("/api/v1/doctor/imaging/studies", headers=headers)
    assert imaging.status_code == 200
    assert imaging.json()
    study_id = imaging.json()[0]["id"]
    draft = client.post(f"/api/v1/doctor/imaging/studies/{study_id}/report-draft", headers=headers, json={"findings": {"肺结节": "约8mm"}})
    assert draft.status_code == 200, draft.text
    assert "AI辅助草稿" in draft.json()["report_draft"]

    critical = client.get("/api/v1/doctor/critical-values", headers=headers)
    assert critical.status_code == 200
    assert critical.json()

    plan = client.post(
        f"/api/v1/doctor/cases/{demo['id']}/followup-plan",
        headers=headers,
        json={"patient_ref": "DEMO-001", "plan_type": "respiratory", "duration_days": 30},
    )
    assert plan.status_code == 201, plan.text
    assert plan.json()["patient_url"]


def test_patient_followup_checkin_creates_alert(client):
    plan = client.get("/api/v1/patient/services/followups/demo-followup-token")
    assert plan.status_code == 200, plan.text
    assert plan.json()["tasks"]["items"]

    checkin = client.post(
        "/api/v1/patient/services/followups/demo-followup-token/checkins",
        json={"metrics": {"systolic": 190, "diastolic": 115, "oxygen": 90}, "symptoms": "头晕气促"},
    )
    assert checkin.status_code == 200, checkin.text
    assert checkin.json()["abnormal"] is True


def test_ops_dashboard_and_rbac(client, hospital_token, doctor_token):
    forbidden = client.get("/api/v1/ops/dashboard", headers=auth_headers(doctor_token))
    assert forbidden.status_code == 403
    dashboard = client.get("/api/v1/ops/dashboard", headers=auth_headers(hospital_token))
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["appointments_today"] >= 1
    beds = client.get("/api/v1/ops/beds", headers=auth_headers(hospital_token))
    assert beds.status_code == 200
    equipment = client.get("/api/v1/ops/equipment", headers=auth_headers(hospital_token))
    assert equipment.status_code == 200


def test_data_platform_and_rbac(client, data_token, doctor_token):
    forbidden = client.get("/api/v1/data/sources", headers=auth_headers(doctor_token))
    assert forbidden.status_code == 403
    sources = client.get("/api/v1/data/sources", headers=auth_headers(data_token))
    assert sources.status_code == 200, sources.text
    assert len(sources.json()) >= 1
    graph = client.get("/api/v1/data/knowledge-graph", headers=auth_headers(data_token))
    assert graph.status_code == 200
    assert graph.json()["node_count"] >= 1
    models = client.get("/api/v1/data/models", headers=auth_headers(data_token))
    assert models.status_code == 200
    assert models.json()
    sync = client.post(f"/api/v1/data/sources/{sources.json()[0]['id']}/sync", headers=auth_headers(data_token))
    assert sync.status_code == 201, sync.text
    assert sync.json()["records"] > 0


def test_patient_knowledge_search_returns_sources(client):
    response = client.post(
        "/api/v1/patient/services/knowledge/search",
        json={"query": "咳嗽发热 注意事项", "top_k": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["results"]
    assert "不构成诊断" in body["disclaimer"]
    assert body["results"][0]["title"]


def test_doctor_and_data_knowledge_search(client, doctor_token, data_token):
    doctor = client.post(
        "/api/v1/knowledge/search",
        headers=auth_headers(doctor_token),
        json={"query": "胸痛 肌钙蛋白", "top_k": 3},
    )
    assert doctor.status_code == 200, doctor.text
    assert doctor.json()["results"]

    data = client.post(
        "/api/v1/knowledge/search",
        headers=auth_headers(data_token),
        json={"query": "肺炎 指南", "top_k": 3},
    )
    assert data.status_code == 200, data.text
    assert data.json()["results"]
