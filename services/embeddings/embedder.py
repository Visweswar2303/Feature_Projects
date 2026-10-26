"""Embedding providers.

Two implementations behind one interface:
- OpenAIEmbedder   — real embeddings via the OpenAI API.
- FakeEmbedder     — deterministic hash-based vectors for offline/demo/testing.

`get_embedder()` picks based on settings.offline_mode.
"""
from __future__ import annotations

import hashlib
import math
from typing import Protocol

from services.config import settings


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalEmbedder:
    """Real semantic embeddings from a local sentence-transformers model.

    Runs fully offline (no API key) once the model is cached. Default
    all-MiniLM-L6-v2 is small (~80 MB) and gives genuine semantic retrieval.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        vecs = self.model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vecs]


class FakeEmbedder:
    """Deterministic hash-based fallback when no model can be loaded.

    Not semantically meaningful, but stable — used only if LocalEmbedder
    fails to initialize (e.g. no model download available).
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = text.lower().split()
        for tok in tokens:
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class OpenAIEmbedder:
    def __init__(self, model: str, api_key: str) -> None:
        from openai import OpenAI

        self.model = model
        self.client = OpenAI(api_key=api_key)

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self.client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in resp.data]


def get_embedder() -> Embedder:
    if settings.offline_mode or not settings.openai_api_key:
        try:
            return LocalEmbedder()
        except Exception:
            return FakeEmbedder()
    return OpenAIEmbedder(settings.openai_embed_model, settings.openai_api_key)
