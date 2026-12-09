from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..models import Bed, DoctorSchedule, Equipment, QualityCheck, User, WaitPrediction
from ..schemas_ext import (
    BedOut,
    DoctorScheduleOut,
    EquipmentOut,
    OpsDashboardOut,
    QualityCheckOut,
    WaitPredictionOut,
)
from ..services.domain import ops_dashboard

router = APIRouter(prefix="/ops", tags=["operations"])


def _require_ops_read(user: User) -> None:
    if user.role not in {"admin", "hospital_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="operations access denied")


def _require_ops_write(user: User) -> None:
    if user.role not in {"admin", "hospital_admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="operations write access denied")


@router.get("/dashboard", response_model=OpsDashboardOut)
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> OpsDashboardOut:
    _require_ops_read(user)
    return OpsDashboardOut(**ops_dashboard(db))


@router.get("/schedules", response_model=list[DoctorScheduleOut])
def schedules(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[DoctorSchedule]:
    _require_ops_read(user)
    return list(db.execute(select(DoctorSchedule).order_by(DoctorSchedule.schedule_date, DoctorSchedule.shift)).scalars())


@router.get("/beds", response_model=list[BedOut])
def beds(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Bed]:
    _require_ops_read(user)
    return list(db.execute(select(Bed).order_by(Bed.department_id, Bed.bed_no)).scalars())


@router.post("/beds/{bed_id}/status", response_model=BedOut)
def update_bed_status(
    bed_id: str,
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Bed:
    _require_ops_write(user)
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="bed not found")
    new_status = str(payload.get("status", "")).strip()
    if new_status not in {"available", "occupied", "reserved", "cleaning"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid bed status")
    bed.status = new_status
    bed.patient_ref = str(payload.get("patient_ref", ""))[:120]
    record_audit(
        db,
        action="ops.bed_status_updated",
        resource_type="bed",
        resource_id=bed.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=bed.department_id,
        metadata={"status": new_status},
    )
    db.commit()
    db.refresh(bed)
    return bed


@router.get("/equipment", response_model=list[EquipmentOut])
def equipment(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Equipment]:
    _require_ops_read(user)
    return list(db.execute(select(Equipment).order_by(Equipment.modality, Equipment.name)).scalars())


@router.get("/wait-predictions", response_model=list[WaitPredictionOut])
def wait_predictions(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[WaitPrediction]:
    _require_ops_read(user)
    return list(db.execute(select(WaitPrediction).order_by(WaitPrediction.hour)).scalars())


@router.get("/quality-metrics")
def quality_metrics(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    _require_ops_read(user)
    checks = list(db.execute(select(QualityCheck).order_by(QualityCheck.created_at.desc()).limit(50)).scalars())
    scores = [item.score for item in checks]
    return {
        "average_score": round(sum(scores) / len(scores), 1) if scores else 0,
        "checks": [QualityCheckOut.model_validate(item).model_dump(mode="json") for item in checks],
    }