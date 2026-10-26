"""Training-data pipeline with the data-safety guardrails from README §9:
dedup, toxic-sample filtering, PII removal, and train/eval contamination check.
This is REAL data-processing logic (not simulated) — the part that matters for safety."""
from __future__ import annotations
import re
import hashlib

_TOXIC = ("kill", "bomb", "slur1", "hate speech", "exploit")   # demo denylist
_PII = {"email": r"[\w.+-]+@[\w-]+\.[\w.-]+", "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "phone": r"\b\+?\d[\d \-()]{7,}\d\b"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _hash(text: str) -> str:
    return hashlib.md5(_norm(text).encode()).hexdigest()


def scrub_pii(text: str) -> tuple[str, int]:
    out, n = text, 0
    for name, pat in _PII.items():
        out, c = re.subn(pat, f"[REDACTED_{name.upper()}]", out)
        n += c
    return out, n


def is_toxic(text: str) -> bool:
    low = text.lower()
    return any(t in low for t in _TOXIC)


def clean_dataset(examples: list[dict], eval_hashes: set[str]) -> dict:
    """examples: [{instruction, output}]. Returns kept examples + a safety report."""
    seen: set[str] = set()
    kept, stats = [], {"input": len(examples), "dedup_removed": 0, "toxic_removed": 0,
                       "pii_scrubbed": 0, "contaminated_removed": 0}
    for ex in examples:
        text = f"{ex.get('instruction','')} {ex.get('output','')}"
        h = _hash(text)
        if h in seen:
            stats["dedup_removed"] += 1
            continue
        if h in eval_hashes:                      # contamination: in eval set
            stats["contaminated_removed"] += 1
            continue
        if is_toxic(text):
            stats["toxic_removed"] += 1
            continue
        instr, c1 = scrub_pii(ex.get("instruction", ""))
        outp, c2 = scrub_pii(ex.get("output", ""))
        if c1 + c2:
            stats["pii_scrubbed"] += 1
        seen.add(h)
        kept.append({"instruction": instr, "output": outp})
    stats["kept"] = len(kept)
    return {"examples": kept, "stats": stats}


def eval_hashes(eval_examples: list[dict]) -> set[str]:
    return {_hash(f"{e.get('instruction','')} {e.get('output','')}") for e in eval_examples}
