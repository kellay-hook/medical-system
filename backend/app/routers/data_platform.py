from __future__ import annotations

import random
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..models import (
    DataSource,
    IngestionJob,
    KnowledgeGraphEdge,
    KnowledgeGraphNode,
    ModelEvaluation,
    ModelVersion,
    User,
)
from ..schemas_ext import (
    DataSourceOut,
    IngestionJobOut,
    KnowledgeGraphEdgeOut,
    KnowledgeGraphNodeOut,
    KnowledgeGraphOut,
    ModelEvaluationOut,
    ModelVersionOut,
)

router = APIRouter(prefix="/data", tags=["data-platform"])


def _require_data_read(user: User) -> None:
    if user.role not in {"admin", "data_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="data platform access denied")


def _require_data_write(user: User) -> None:
    if user.role not in {"admin", "data_admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="data platform write access denied")


@router.get("/sources", response_model=list[DataSourceOut])
def sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[DataSource]:
    _require_data_read(user)
    return list(db.execute(select(DataSource).order_by(DataSource.name)).scalars())


@router.post("/sources/{source_id}/sync", response_model=IngestionJobOut, status_code=status.HTTP_201_CREATED)
def sync_source(
    source_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngestionJob:
    _require_data_write(user)
    source = db.get(DataSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="data source not found")
    if source.status == "disconnected":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="data source is disconnected")
    now = datetime.utcnow()
    job = IngestionJob(
        source_id=source.id,
        status="completed",
        started_at=now,
        finished_at=now,
        records=random.randint(20, 500),
        errors={"count": 0, "samples": []},
    )
    source.last_sync_at = now
    db.add(job)
    db.flush()
    record_audit(
        db,
        action="data.source_synced",
        resource_type="data_source",
        resource_id=source.id,
        actor_id=user.id,
        actor_role=user.role,
        metadata={"source_type": source.source_type, "records": job.records},
    )
    db.commit()
    db.refresh(job)
    return job


@router.get("/ingestion-jobs", response_model=list[IngestionJobOut])
def ingestion_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[IngestionJob]:
    _require_data_read(user)
    return list(db.execute(select(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(100)).scalars())


@router.get("/knowledge-graph", response_model=KnowledgeGraphOut)
def knowledge_graph(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> KnowledgeGraphOut:
    _require_data_read(user)
    nodes = list(db.execute(select(KnowledgeGraphNode).order_by(KnowledgeGraphNode.node_type, KnowledgeGraphNode.name)).scalars())
    edges = list(db.execute(select(KnowledgeGraphEdge).limit(500)).scalars())
    return KnowledgeGraphOut(
        nodes=[KnowledgeGraphNodeOut.model_validate(node) for node in nodes],
        edges=[KnowledgeGraphEdgeOut.model_validate(edge) for edge in edges],
        node_count=len(nodes),
        edge_count=len(edges),
    )


@router.get("/models", response_model=list[ModelVersionOut])
def models(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ModelVersion]:
    _require_data_read(user)
    return list(db.execute(select(ModelVersion).order_by(ModelVersion.created_at.desc())).scalars())


@router.post("/models/{model_id}/activate", response_model=ModelVersionOut)
def activate_model(
    model_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ModelVersion:
    _require_data_write(user)
    model = db.get(ModelVersion, model_id)
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="model not found")
    for other in db.execute(select(ModelVersion).where(ModelVersion.name == model.name)).scalars():
        if other.status == "active":
            other.status = "retired"
    model.status = "active"
    record_audit(
        db,
        action="data.model_activated",
        resource_type="model_version",
        resource_id=model.id,
        actor_id=user.id,
        actor_role=user.role,
        metadata={"name": model.name, "version": model.version},
    )
    db.commit()
    db.refresh(model)
    return model


@router.get("/evaluations", response_model=list[ModelEvaluationOut])
def evaluations(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ModelEvaluation]:
    _require_data_read(user)
    return list(db.execute(select(ModelEvaluation).order_by(ModelEvaluation.created_at.desc()).limit(100)).scalars())