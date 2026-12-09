from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    Appointment,
    Bed,
    ClinicalAlert,
    ClinicalCase,
    ClinicalDocument,
    CriticalValue,
    DataSource,
    Department,
    DepartmentLocation,
    DoctorSchedule,
    Equipment,
    FamilyLink,
    FollowUpCheckin,
    FollowUpPlan,
    HealthQaLog,
    HealthQuestionnaire,
    HealthRecordEntry,
    ImagingStudy,
    IngestionJob,
    KnowledgeGraphEdge,
    KnowledgeGraphNode,
    ModelEvaluation,
    ModelVersion,
    OpsMetric,
    PatientSurvey,
    QualityCheck,
    ReportInterpretation,
    TriageSession,
    User,
    WaitPrediction,
)
from .security import hash_invitation_token


def _empty(db: Session, model) -> bool:
    return db.execute(select(func.count(model.id))).scalar_one() == 0


def seed_domain_data(db: Session, departments: dict[str, Department]) -> None:
    general = departments["general"]
    respiratory = departments["respiratory"]
    cardiology = departments["cardiology"]
    emergency = departments["emergency"]
    doctor = db.execute(select(User).where(User.username == "doctor")).scalar_one_or_none()
    cardio = db.execute(select(User).where(User.username == "cardio")).scalar_one_or_none()

    if _empty(db, DepartmentLocation):
        locations = [
            (general, "门诊楼", "2F", "A区 201-208", "大厅取号后前往A区候诊。"),
            (respiratory, "门诊楼", "3F", "B区 301-306", "肺功能检查在同一楼层东侧。"),
            (cardiology, "门诊楼", "3F", "C区 310-316", "心电图室在C区走廊尽头。"),
            (emergency, "急诊楼", "1F", "抢救区/诊室1-6", "从急诊入口进入，先分诊后挂号。"),
        ]
        for department, building, floor, room, instructions in locations:
            db.add(DepartmentLocation(department_id=department.id, building=building, floor=floor, room=room, instructions=instructions))

    if _empty(db, Appointment):
        now = datetime.utcnow()
        demo_appointments = [
            ("APT-DEMO-001", "P-1001", "王女士", general, doctor, now + timedelta(hours=1), "booked", "Q08"),
            ("APT-DEMO-002", "P-1002", "李先生", respiratory, doctor, now + timedelta(hours=2), "checked_in", "Q12"),
            ("APT-DEMO-003", "P-1003", "赵先生", cardiology, cardio, now + timedelta(hours=3), "booked", "Q05"),
            ("APT-DEMO-004", "P-1004", "陈女士", general, doctor, now + timedelta(days=1), "booked", "Q01"),
        ]
        for code, patient_ref, name, department, doctor_row, scheduled_at, status, queue in demo_appointments:
            db.add(Appointment(access_code=code, patient_ref=patient_ref, patient_name=name, department_id=department.id, doctor_id=doctor_row.id if doctor_row else None, scheduled_at=scheduled_at, status=status, queue_no=queue, source="seed"))

    if _empty(db, DoctorSchedule):
        now = datetime.utcnow().replace(hour=8, minute=0, second=0, microsecond=0)
        for offset in range(3):
            day = now + timedelta(days=offset)
            if doctor:
                db.add(DoctorSchedule(doctor_id=doctor.id, department_id=general.id, schedule_date=day, shift="am", capacity=30, booked=18 + offset * 3))
                db.add(DoctorSchedule(doctor_id=doctor.id, department_id=general.id, schedule_date=day, shift="pm", capacity=25, booked=10 + offset))
            if cardio:
                db.add(DoctorSchedule(doctor_id=cardio.id, department_id=cardiology.id, schedule_date=day, shift="am", capacity=20, booked=12 + offset))

    if _empty(db, Bed):
        for department, prefix in ((general, "A"), (respiratory, "B"), (cardiology, "C")):
            for index in range(1, 5):
                db.add(Bed(department_id=department.id, bed_no=f"{prefix}{index:02d}", status="occupied" if index <= 2 else "available", patient_ref=f"P-{department.code[:2].upper()}{index:02d}" if index <= 2 else ""))

    if _empty(db, Equipment):
        now = datetime.utcnow()
        equipment_rows = [
            ("CT-1", "CT", "影像科", "available", now + timedelta(minutes=20), 0.82),
            ("MRI-1", "MRI", "影像科", "busy", now + timedelta(hours=2), 0.91),
            ("US-1", "超声", "超声科", "available", now + timedelta(minutes=10), 0.66),
            ("ENDO-1", "内镜", "消化内科", "cleaning", now + timedelta(minutes=35), 0.74),
            ("XRAY-1", "X光", "影像科", "available", now + timedelta(minutes=5), 0.58),
        ]
        for name, modality, dept_name, status, next_available, utilization in equipment_rows:
            db.add(Equipment(name=name, modality=modality, department_id=None if dept_name in {"影像科", "超声科"} else general.id, status=status, next_available=next_available, utilization=utilization))

    if _empty(db, WaitPrediction):
        today = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        for hour, wait, confidence in ((8, 12, 0.82), (9, 25, 0.86), (10, 38, 0.89), (11, 30, 0.84), (13, 18, 0.78), (14, 28, 0.83), (15, 35, 0.81), (16, 20, 0.76)):
            db.add(WaitPrediction(department_id=general.id, prediction_date=today, hour=hour, predicted_wait_minutes=wait, confidence=confidence))

    if _empty(db, OpsMetric):
        today = datetime.utcnow()
        for name, value, unit in (("outpatient_volume", 386, "人次"), ("followup_completion", 0.86, "%"), ("patient_satisfaction", 4.6, "分"), ("bed_occupancy", 0.72, "%")):
            db.add(OpsMetric(metric_date=today, department_id=general.id, metric_name=name, value=value, unit=unit))

    if _empty(db, DataSource):
        for name, source_type, owner in (("HIS 门诊系统", "HIS", "信息科"), ("LIS 检验系统", "LIS", "检验科"), ("PACS 影像系统", "PACS", "影像科"), ("EMR 电子病历", "EMR", "医务科"), ("可穿戴设备平台", "wearable", "慢病中心"), ("患者 H5", "patient", "互联网医院")):
            source = DataSource(name=name, source_type=source_type, status="connected", last_sync_at=datetime.utcnow() - timedelta(minutes=15), config={"mode": "read_only", "contains_phi": source_type not in {"patient"}}, owner=owner)
            db.add(source)
            db.flush()
            db.add(IngestionJob(source_id=source.id, status="completed", started_at=datetime.utcnow() - timedelta(minutes=20), finished_at=datetime.utcnow() - timedelta(minutes=15), records=120 if source_type != "PACS" else 18, errors={"count": 0, "samples": []}))

    if _empty(db, KnowledgeGraphNode):
        nodes = {
            "胸痛": KnowledgeGraphNode(node_type="symptom", name="胸痛", properties={"urgency": "high"}),
            "急性冠脉综合征": KnowledgeGraphNode(node_type="disease", name="急性冠脉综合征", properties={"specialty": "心血管内科"}),
            "心肌肌钙蛋白": KnowledgeGraphNode(node_type="exam", name="心肌肌钙蛋白", properties={"type": "lab"}),
            "阿司匹林": KnowledgeGraphNode(node_type="drug", name="阿司匹林", properties={"class": "antiplatelet"}),
            "社区获得性肺炎": KnowledgeGraphNode(node_type="disease", name="社区获得性肺炎", properties={"specialty": "呼吸内科"}),
            "咳嗽": KnowledgeGraphNode(node_type="symptom", name="咳嗽", properties={}),
        }
        for node in nodes.values():
            db.add(node)
        db.flush()
        db.add_all([
            KnowledgeGraphEdge(source_node_id=nodes["胸痛"].id, target_node_id=nodes["急性冠脉综合征"].id, relation="可能提示", weight=0.72),
            KnowledgeGraphEdge(source_node_id=nodes["急性冠脉综合征"].id, target_node_id=nodes["心肌肌钙蛋白"].id, relation="建议检查", weight=0.9),
            KnowledgeGraphEdge(source_node_id=nodes["急性冠脉综合征"].id, target_node_id=nodes["阿司匹林"].id, relation="治疗相关", weight=0.6),
            KnowledgeGraphEdge(source_node_id=nodes["咳嗽"].id, target_node_id=nodes["社区获得性肺炎"].id, relation="可能提示", weight=0.68),
        ])

    if _empty(db, ModelVersion):
        llm = ModelVersion(name="qwen2.5-14b-instruct", version="2026.05", provider="local-ollama", status="active", metrics={"red_flag_recall": 0.96, "top3_recall": 0.74, "unsupported_claim_rate": 0.03}, artifact_hash="demo-model-hash-qwen-14b")
        old = ModelVersion(name="qwen2.5-14b-instruct", version="2026.03", provider="local-ollama", status="retired", metrics={"red_flag_recall": 0.93, "top3_recall": 0.69}, artifact_hash="demo-model-hash-qwen-14b-old")
        embedding = ModelVersion(name="bge-small-zh-v1.5", version="1.5", provider="sentence-transformers", status="active", metrics={"dim": 384, "language": "zh"}, artifact_hash="demo-model-hash-bge")
        db.add_all([llm, old, embedding])
        db.flush()
        db.add_all([
            ModelEvaluation(model_version_id=llm.id, dataset="CMB-Clin-44", metrics={"red_flag_recall": 0.96, "top3_recall": 0.74}),
            ModelEvaluation(model_version_id=old.id, dataset="CMB-Clin-44", metrics={"red_flag_recall": 0.93, "top3_recall": 0.69}),
        ])

    if _empty(db, ImagingStudy):
        now = datetime.utcnow()
        db.add_all([
            ImagingStudy(patient_ref="P-1001", modality="CT", body_part="胸部", study_date=now - timedelta(hours=2), priority="urgent", status="pending", findings={"肺结节": "右下肺约8mm磨玻璃结节", "建议": "3个月复查"}, ai_confidence=0.81),
            ImagingStudy(patient_ref="P-1002", modality="X光", body_part="胸部", study_date=now - timedelta(hours=4), priority="routine", status="reported", findings={"肺炎": "右下肺片状阴影"}, report_draft="右下肺片状阴影，考虑感染性病变，请结合临床。", ai_confidence=0.76),
            ImagingStudy(patient_ref="P-1003", modality="MRI", body_part="头颅", study_date=now - timedelta(hours=1), priority="critical", status="pending", findings={"出血": "左侧基底节区可疑出血灶"}, ai_confidence=0.88),
            ImagingStudy(patient_ref="P-1004", modality="超声", body_part="腹部", study_date=now - timedelta(days=1), priority="routine", status="reported", findings={"胆囊": "胆囊壁毛糙，可疑小结石"}, report_draft="胆囊壁毛糙，建议结合临床。", ai_confidence=0.7),
        ])

    if _empty(db, CriticalValue):
        db.add_all([
            CriticalValue(patient_ref="P-1005", value_type="血钾", value="6.8 mmol/L", severity="critical", status="open"),
            CriticalValue(patient_ref="P-1006", value_type="肌钙蛋白", value="2.4 ng/mL", severity="high", status="open"),
            CriticalValue(patient_ref="P-1007", value_type="血氧", value="88%", severity="critical", status="open"),
        ])

    case = db.execute(select(ClinicalCase).where(ClinicalCase.patient_ref == "DEMO-001")).scalar_one_or_none()
    if case is None:
        case = ClinicalCase(patient_ref="DEMO-001", department_id=general.id, doctor_id=doctor.id if doctor else "", status="analyzed", source="seed", chief_complaint="发热咳嗽咳痰3天", data={"intake": {"age": 45, "sex": "女", "chief_complaint": "发热咳嗽咳痰3天", "duration": "3天", "severity": "中等", "associated_symptoms": ["发热", "咳嗽", "咳痰"], "past_history": "高血压", "medications": "氨氯地平", "allergies": "无", "vitals": {"体温": "38.6 ℃", "血氧": "96%"}, "notes": "无明显呼吸困难"}, "triage": {"level": "routine", "suggested_department": "全科医学科", "rationale": "未命中红旗规则"}, "red_flags": []})
        db.add(case)
        db.flush()
    if _empty(db, QualityCheck):
        db.add(QualityCheck(case_id=case.id, score=82, issues={"items": [{"code": "missing_vitals", "message": "缺少部分生命体征", "severity": "low"}], "summary": "病历质控完成"}, created_by=doctor.id if doctor else None))
    if _empty(db, ClinicalDocument):
        db.add(ClinicalDocument(case_id=case.id, doc_type="outpatient_note", content="门诊记录草稿：发热咳嗽咳痰3天，建议完善胸部影像和血常规。", created_by=doctor.id if doctor else None))

    if _empty(db, FollowUpPlan):
        plan = FollowUpPlan(case_id=case.id, patient_ref="DEMO-001", doctor_id=doctor.id if doctor else None, plan_type="respiratory", start_date=datetime.utcnow() - timedelta(days=2), end_date=datetime.utcnow() + timedelta(days=28), tasks={"items": [{"day": 3, "task": "体温和咳嗽打卡"}, {"day": 7, "task": "复诊/复查"}, {"day": 30, "task": "满意度调查"}], "checkin_frequency": "weekly"}, access_token_hash=hash_invitation_token("demo-followup-token"))
        db.add(plan)
        db.flush()
        db.add(FollowUpCheckin(plan_id=plan.id, patient_ref="DEMO-001", metrics={"temperature": 37.2, "oxygen": 97, "systolic": 128, "diastolic": 82}, symptoms="咳嗽减轻", abnormal=False))
        db.add(FollowUpCheckin(plan_id=plan.id, patient_ref="DEMO-001", metrics={"temperature": 39.2, "oxygen": 91, "systolic": 185, "diastolic": 112}, symptoms="发热加重、气促", abnormal=True))
        db.add(ClinicalAlert(patient_ref="DEMO-001", case_id=case.id, alert_type="followup_checkin", severity="high", message="血压达到高危水平；血氧低于92%"))

    if _empty(db, PatientSurvey):
        db.add(PatientSurvey(patient_ref="DEMO-001", case_id=case.id, satisfaction=5, comments="预问诊节省了排队时间"))
    if _empty(db, HealthRecordEntry):
        db.add(HealthRecordEntry(patient_ref="DEMO-001", entry_type="followup_checkin", data={"temperature": 37.2, "oxygen": 97}, source="patient_h5"))
    if _empty(db, FamilyLink):
        db.add(FamilyLink(patient_ref="DEMO-001", family_name="王女士", relationship="女儿", permissions={"view_records": True, "receive_alerts": True}))

    if _empty(db, TriageSession):
        db.add(TriageSession(patient_ref="P-1001", symptoms="咳嗽发热3天", duration="3天", severity="中等", recommended_department="呼吸内科", priority="routine", red_flags={"items": []}, suggested_doctor_id=doctor.id if doctor else None))
    if _empty(db, HealthQuestionnaire):
        db.add(HealthQuestionnaire(patient_ref="DEMO-001", questionnaire_type="hypertension", answers={"systolic": 142, "diastolic": 92}, score=60, risk_level="medium", recommendations={"actions": ["建议规律监测血压并预约复诊"]}))
    if _empty(db, ReportInterpretation):
        db.add(ReportInterpretation(patient_ref="DEMO-001", report_type="胸部CT", raw_text="右下肺可见约8mm磨玻璃结节，建议随访。", result={"summary": "发现肺结节，需要按医生建议随访", "risk_level": "urgent"}, risk_level="urgent"))
    if _empty(db, HealthQaLog):
        db.add(HealthQaLog(patient_ref="DEMO-001", question="咳嗽期间需要注意什么？", answer="注意休息、补水和观察呼吸困难等红旗症状，具体请咨询医生。", risk_level="routine", citations={"items": []}))

    db.commit()