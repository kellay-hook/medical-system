from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import KnowledgeChunk, KnowledgeDocument
from .embeddings import EmbeddingProvider
from .vector_store import VectorStore


def chunk_text(text: str, max_chars: int = 700, overlap: int = 80) -> list[str]:
    normalized = re.sub(r"\r\n?", "\n", text).strip()
    if not normalized:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(paragraph):
                chunks.append(paragraph[start : start + max_chars].strip())
                start += max(1, max_chars - overlap)
            continue
        if len(current) + len(paragraph) + 1 <= max_chars:
            current = f"{current}\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current.strip())
            current = paragraph
    if current:
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk]


def _point_id(doc_id: str, chunk_index: int) -> str:
    from uuid import NAMESPACE_URL, uuid5

    return str(uuid5(NAMESPACE_URL, f"{doc_id}:{chunk_index}"))


def index_document(
    db: Session,
    document: KnowledgeDocument,
    *,
    store: VectorStore,
    embedder: EmbeddingProvider,
) -> int:
    store.delete_document(document.id)
    for chunk in list(document.chunks):
        db.delete(chunk)
    db.flush()

    chunks = chunk_text(document.content)
    if not chunks:
        return 0
    vectors = embedder.embed_texts(chunks)
    points: list[dict[str, Any]] = []
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        point_id = _point_id(document.id, index)
        metadata = {
            "doc_id": document.id,
            "chunk_id": f"{document.id}:{index}",
            "title": document.title,
            "source": document.source,
            "version": document.version,
            "department_id": document.department_id,
            "source_type": "guideline",
            "published": document.published,
            "chunk_index": index,
        }
        db.add(
            KnowledgeChunk(
                document_id=document.id,
                chunk_index=index,
                text=chunk,
                metadata_json=metadata,
                qdrant_point_id=point_id,
            )
        )
        points.append(
            {
                "id": point_id,
                "vector": vector,
                "payload": {
                    "doc_id": document.id,
                    "chunk_id": metadata["chunk_id"],
                    "title": document.title,
                    "source": document.source,
                    "version": document.version,
                    "department_id": document.department_id,
                    "source_type": "guideline",
                    "published": document.published,
                    "text": chunk,
                },
            }
        )
    try:
        store.upsert(points)
    except Exception:
        # Keyword fallback remains available if Qdrant is temporarily down.
        pass
    return len(chunks)


def _keyword_fallback(
    db: Session,
    query: str,
    *,
    top_k: int,
    department_id: str | None,
    published_only: bool,
) -> list[dict[str, Any]]:
    stmt = select(KnowledgeChunk).join(KnowledgeDocument)
    if published_only:
        stmt = stmt.where(KnowledgeDocument.published.is_(True))
    if department_id:
        stmt = stmt.where(
            (KnowledgeDocument.department_id.is_(None)) | (KnowledgeDocument.department_id == department_id)
        )
    rows = db.execute(stmt.limit(500)).scalars().all()
    query_chars = set(ch for ch in query if "\u4e00" <= ch <= "\u9fff") | set(re.findall(r"[A-Za-z0-9]+", query.lower()))
    scored: list[tuple[float, KnowledgeChunk]] = []
    for chunk in rows:
        chunk_chars = set(ch for ch in chunk.text if "\u4e00" <= ch <= "\u9fff") | set(
            re.findall(r"[A-Za-z0-9]+", chunk.text.lower())
        )
        if not query_chars or not chunk_chars:
            continue
        score = len(query_chars & chunk_chars) / max(1, len(query_chars))
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, chunk in scored[:top_k]:
        doc = db.get(KnowledgeDocument, chunk.document_id)
        if doc is None:
            continue
        results.append(
            {
                "doc_id": doc.id,
                "chunk_id": f"{doc.id}:{chunk.chunk_index}",
                "title": doc.title,
                "source": doc.source,
                "quote": chunk.text,
                "score": float(score),
            }
        )
    return results


def retrieve(
    db: Session,
    *,
    query: str,
    store: VectorStore,
    embedder: EmbeddingProvider,
    top_k: int = 6,
    department_id: str | None = None,
    published_only: bool = True,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        vector = embedder.embed_text(query)
        hits = store.search(
            vector,
            top_k=top_k,
            department_id=department_id,
            published_only=published_only,
        )
        for hit in hits:
            payload = hit["payload"]
            results.append(
                {
                    "doc_id": payload.get("doc_id", ""),
                    "chunk_id": payload.get("chunk_id", ""),
                    "title": payload.get("title", ""),
                    "source": payload.get("source", ""),
                    "quote": payload.get("text", "")[:1200],
                    "score": hit.get("score", 0.0),
                }
            )
    except Exception:
        results = []
    if not results:
        results = _keyword_fallback(
            db,
            query,
            top_k=top_k,
            department_id=department_id,
            published_only=published_only,
        )
    return results