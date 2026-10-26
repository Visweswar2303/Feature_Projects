"""Training-data safety pipeline (README §9), self-contained. Same spine as the other
fine-tuning projects: dedup, toxic filtering, PII removal, contamination check."""
from __future__ import annotations
import re
import hashlib

_TOXIC = ("kill", "bomb", "slur1", "hate speech", "exploit")
_PII = {"email": r"[\w.+-]+@[\w-]+\.[\w.-]+", "ssn": r"\b\d{3}-\d{2}-\d{4}\b"}


def _hash(t: str) -> str:
    return hashlib.md5(re.sub(r"\s+", " ", t.lower()).strip().encode()).hexdigest()


def scrub_pii(text: str) -> tuple[str, int]:
    out, n = text, 0
    for name, pat in _PII.items():
        out, c = re.subn(pat, f"[REDACTED_{name.upper()}]", out)
        n += c
    return out, n


def clean_dataset(examples: list[dict], eval_hashes: set[str]) -> dict:
    seen, kept = set(), []
    stats = {"input": len(examples), "dedup_removed": 0, "toxic_removed": 0,
             "pii_scrubbed": 0, "contaminated_removed": 0}
    for ex in examples:
        text = f"{ex.get('question','')} {ex.get('answer','')}"
        h = _hash(text)
        if h in seen:
            stats["dedup_removed"] += 1; continue
        if h in eval_hashes:
            stats["contaminated_removed"] += 1; continue
        if any(t in text.lower() for t in _TOXIC):
            stats["toxic_removed"] += 1; continue
        q, c1 = scrub_pii(ex.get("question", "")); a, c2 = scrub_pii(ex.get("answer", ""))
        if c1 + c2:
            stats["pii_scrubbed"] += 1
        seen.add(h); kept.append({"question": q, "answer": a})
    stats["kept"] = len(kept)
    return {"examples": kept, "stats": stats}


def eval_hashes(evs: list[dict]) -> set[str]:
    return {_hash(f"{e.get('question','')} {e.get('answer','')}") for e in evs}
