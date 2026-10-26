"""Real neural embeddings via sentence-transformers, with a deterministic hashed
fallback if the model can't load. Self-contained to this project."""
from __future__ import annotations
import re
import hashlib
import numpy as np

from .config import settings

_WORD = re.compile(r"[a-z0-9]+")
_model = None
_model_failed = False


def _get_model():
    global _model, _model_failed
    if _model is not None or _model_failed:
        return _model
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(settings.embedding_model)
    except Exception:
        _model_failed = True
        _model = None
    return _model


def embedding_mode() -> str:
    return "sentence-transformers" if _get_model() is not None else "hashed-fallback"


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _hashed_embed(text: str) -> np.ndarray:
    dim = settings.fallback_dim
    vec = np.zeros(dim, dtype=np.float32)
    for tok in tokenize(text):
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    n = np.linalg.norm(vec)
    return vec / n if n > 0 else vec


def embed(text: str) -> np.ndarray:
    m = _get_model()
    if m is None:
        return _hashed_embed(text)
    return np.asarray(m.encode(text, normalize_embeddings=True), dtype=np.float32)
