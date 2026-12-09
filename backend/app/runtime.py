from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .config import get_settings
from .services.embeddings import EmbeddingProvider, get_embedding_provider
from .services.llm import LLMProvider, get_llm_provider
from .services.vector_store import VectorStore, get_vector_store


@dataclass
class Runtime:
    embedder: EmbeddingProvider
    store: VectorStore
    llm: LLMProvider


@lru_cache
def get_runtime() -> Runtime:
    settings = get_settings()
    embedder = get_embedding_provider(settings)
    store = get_vector_store(settings, embedder.dim)
    llm = get_llm_provider(settings)
    return Runtime(embedder=embedder, store=store, llm=llm)