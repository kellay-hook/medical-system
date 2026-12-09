from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from ..config import Settings


class VectorStore(Protocol):
    def ensure_collection(self) -> None: ...

    def upsert(self, points: list[dict[str, Any]]) -> None: ...

    def search(
        self,
        query_vector: list[float],
        *,
        top_k: int = 6,
        department_id: str | None = None,
        published_only: bool = True,
    ) -> list[dict[str, Any]]: ...

    def delete_document(self, doc_id: str) -> None: ...

    def health(self) -> str: ...


class QdrantVectorStore:
    def __init__(self, settings: Settings, dim: int) -> None:
        self.settings = settings
        self.collection = settings.qdrant_collection
        self.dim = dim
        if settings.qdrant_url:
            self.client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)
        elif settings.qdrant_path == ":memory:":
            self.client = QdrantClient(":memory:")
        else:
            Path(settings.qdrant_path).mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=settings.qdrant_path)

    def ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection):
            return
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=models.VectorParams(size=self.dim, distance=models.Distance.COSINE),
        )
        if not self.settings.qdrant_url:
            # Local mode supports filtering without payload indexes; creating them only emits a warning.
            return
        for field_name, schema in (
            ("published", models.PayloadSchemaType.BOOL),
            ("department_id", models.PayloadSchemaType.KEYWORD),
            ("doc_id", models.PayloadSchemaType.KEYWORD),
            ("source_type", models.PayloadSchemaType.KEYWORD),
        ):
            try:
                self.client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field_name,
                    field_schema=schema,
                )
            except Exception:
                # Local mode may not support every payload index feature.
                pass

    def upsert(self, points: list[dict[str, Any]]) -> None:
        self.ensure_collection()
        qdrant_points = []
        for point in points:
            point_id = point.get("id") or str(uuid5(NAMESPACE_URL, f"{point['payload']['doc_id']}:{point['payload']['chunk_id']}"))
            qdrant_points.append(
                models.PointStruct(id=point_id, vector=point["vector"], payload=point["payload"])
            )
        if qdrant_points:
            self.client.upsert(collection_name=self.collection, points=qdrant_points)

    def _filter(self, department_id: str | None, published_only: bool) -> models.Filter:
        must: list[Any] = []
        if published_only:
            must.append(models.FieldCondition(key="published", match=models.MatchValue(value=True)))
        if department_id:
            must.append(
                models.Filter(
                    should=[
                        models.IsNullCondition(is_null=models.PayloadField(key="department_id")),
                        models.FieldCondition(key="department_id", match=models.MatchValue(value=department_id)),
                    ]
                )
            )
        return models.Filter(must=must)

    def search(
        self,
        query_vector: list[float],
        *,
        top_k: int = 6,
        department_id: str | None = None,
        published_only: bool = True,
    ) -> list[dict[str, Any]]:
        self.ensure_collection()
        qfilter = self._filter(department_id, published_only)
        if hasattr(self.client, "query_points"):
            response = self.client.query_points(
                collection_name=self.collection,
                query=query_vector,
                query_filter=qfilter,
                limit=top_k,
                with_payload=True,
            )
            hits = response.points
        else:  # pragma: no cover - older qdrant-client
            hits = self.client.search(
                collection_name=self.collection,
                query_vector=query_vector,
                query_filter=qfilter,
                limit=top_k,
                with_payload=True,
            )
        return [
            {
                "id": str(hit.id),
                "score": float(hit.score),
                "payload": dict(hit.payload or {}),
            }
            for hit in hits
        ]

    def delete_document(self, doc_id: str) -> None:
        self.ensure_collection()
        flt = models.Filter(
            must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))]
        )
        try:
            self.client.delete(
                collection_name=self.collection,
                points_selector=models.FilterSelector(filter=flt),
            )
        except Exception:
            # Qdrant local mode has historically accepted a raw Filter here.
            self.client.delete(collection_name=self.collection, points_selector=flt)

    def health(self) -> str:
        try:
            self.ensure_collection()
            return "ok"
        except Exception as exc:  # pragma: no cover - depends on external service
            return f"error: {exc}"

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass


def get_vector_store(settings: Settings, dim: int) -> VectorStore:
    return QdrantVectorStore(settings, dim)