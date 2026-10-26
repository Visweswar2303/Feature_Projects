"""Chunking + real neural embeddings via sentence-transformers.

Primary path: a local sentence-transformers bi-encoder (default BAAI/bge-small-en-v1.5),
loaded once and cached. No API key, runs locally after a one-time model download.

Fallback path: if the model can't be loaded (not downloaded / offline / missing dep),
we fall back to a deterministic hashed bag-of-words vector so the pipeline still runs.
The active mode is reported at /health.
"""
from __future__ import annotations
import re
import hashlib
import numpy as np

from .config import settings

_WORD = re.compile(r"[a-z0-9]+")

# ---- lazy singleton model ----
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


def embedding_dim() -> int:
    m = _get_model()
    if m is not None:
        return m.get_sentence_embedding_dimension()
    return settings.fallback_dim


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def chunk_text(text: str, target_tokens: int = 120, overlap: int = 24) -> list[str]:
    """Sentence-aware windowing into ~target_tokens chunks with overlap."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for s in sentences:
        n = len(tokenize(s))
        if cur and cur_len + n > target_tokens:
            chunks.append(" ".join(cur))
            carried = " ".join(cur).split()[-overlap:]
            cur = [" ".join(carried)] if carried else []
            cur_len = len(carried)
        cur.append(s)
        cur_len += n
    if cur:
        chunks.append(" ".join(cur).strip())
    return [c for c in chunks if c]


def _hashed_embed(text: str) -> np.ndarray:
    dim = settings.fallback_dim
    vec = np.zeros(dim, dtype=np.float32)
    for tok in tokenize(text):
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def embed(text: str) -> np.ndarray:
    """Real embedding if the model is available, else deterministic hashed fallback.
    Output is always L2-normalized so dot product = cosine similarity."""
    m = _get_model()
    if m is None:
        return _hashed_embed(text)
    v = m.encode(text, normalize_embeddings=True)
    return np.asarray(v, dtype=np.float32)
