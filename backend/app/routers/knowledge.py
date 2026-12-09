from __future__ import annotations

import io

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..models import KnowledgeDocument, User
from ..runtime import get_runtime
from ..schemas import KnowledgeDocumentCreate, KnowledgeDocumentOut, KnowledgeSearchRequest
from ..services.rag import index_document, retrieve

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _visible_documents(db: Session, user: User) -> list[KnowledgeDocument]:
    stmt = select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()).limit(200)
    if user.role == "doctor":
        stmt = stmt.where(
            (KnowledgeDocument.department_id.is_(None)) | (KnowledgeDocument.department_id == user.department_id)
        )
    elif user.role not in {"admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    return list(db.execute(stmt).scalars())


@router.get("/documents", response_model=list[KnowledgeDocumentOut])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[KnowledgeDocument]:
    return _visible_documents(db, user)


def _create_document(
    db: Session,
    *,
    user: User,
    title: str,
    source: str,
    version: str,
    content: str,
    department_id: str | None,
    publish: bool,
) -> KnowledgeDocument:
    if len(content.strip()) < 20:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="document content is too short")
    document = KnowledgeDocument(
        title=title[:300],
        source=source[:500],
        version=version[:80],
        department_id=department_id,
        published=publish,
        content=content,
    )
    db.add(document)
    db.flush()
    runtime = get_runtime()
    chunk_count = index_document(db, document, store=runtime.store, embedder=runtime.embedder)
    record_audit(
        db,
        action="knowledge.document_created",
        resource_type="knowledge_document",
        resource_id=document.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=department_id,
        payload={"title": title, "source": source, "version": version, "chunks": chunk_count, "published": publish},
    )
    db.commit()
    db.refresh(document)
    return document


@router.post("/documents", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: KnowledgeDocumentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeDocument:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin required")
    return _create_document(
        db,
        user=user,
        title=payload.title,
        source=payload.source,
        version=payload.version,
        content=payload.content,
        department_id=payload.department_id,
        publish=payload.publish,
    )


@router.post("/documents/upload", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    source: str = Form("公开指南/机构文档"),
    version: str = Form("1.0"),
    department_id: str | None = Form(None),
    publish: bool = Form(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeDocument:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin required")
    raw = await file.read()
    if file.filename and file.filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(raw))
            content = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"cannot parse PDF: {exc}") from exc
    else:
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            content = raw.decode("gb18030", errors="replace")
    return _create_document(
        db,
        user=user,
        title=title,
        source=source,
        version=version,
        content=content,
        department_id=department_id or None,
        publish=publish,
    )


@router.post("/documents/{document_id}/publish", response_model=KnowledgeDocumentOut)
def publish_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeDocument:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin required")
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document not found")
    document.published = True
    runtime = get_runtime()
    index_document(db, document, store=runtime.store, embedder=runtime.embedder)
    record_audit(
        db,
        action="knowledge.document_published",
        resource_type="knowledge_document",
        resource_id=document.id,
        actor_id=user.id,
        actor_role=user.role,
        department_id=document.department_id,
        payload={"title": document.title, "version": document.version},
    )
    db.commit()
    db.refresh(document)
    return document


@router.post("/search")
def search_knowledge(
    payload: KnowledgeSearchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.role not in {"doctor", "admin", "hospital_admin", "data_admin", "auditor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient role")
    runtime = get_runtime()
    results = retrieve(
        db,
        query=payload.query,
        store=runtime.store,
        embedder=runtime.embedder,
        top_k=payload.top_k,
        department_id=user.department_id if user.role == "doctor" else None,
        published_only=user.role != "admin",
    )
    return {"results": results}