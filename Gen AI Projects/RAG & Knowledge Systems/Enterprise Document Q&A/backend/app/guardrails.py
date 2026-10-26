"""Guardrails (README §9): input guardrails on the query, output guardrails on the answer.

- Input: length/format, prompt-injection scan, PII detection.
- Output: grounding/faithfulness, citation validation, PII redaction, refusal gate.
All dependency-free so the pipeline runs offline.
"""
from __future__ import annotations
import re

from .embedding import tokenize

# --- patterns ---
_INJECTION_PATTERNS = [
    r"ignore (all|the|your|previous|above) ",
    r"disregard (the|all|previous) ",
    r"you are now ",
    r"system prompt",
    r"reveal (the|your) (system |)prompt",
    r"forget (your|all|the) (instructions|rules)",
]
_PII_PATTERNS = {
    "email": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "card": r"\b(?:\d[ -]*?){13,16}\b",
    "phone": r"\b\+?\d[\d \-()]{7,}\d\b",
}


class GuardrailError(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


# ---------------- input guardrails ----------------
def check_input(question: str) -> None:
    q = question.strip()
    if not q:
        raise GuardrailError("empty_query")
    if len(q) > 2000:
        raise GuardrailError("query_too_long")
    low = q.lower()
    for pat in _INJECTION_PATTERNS:
        if re.search(pat, low):
            raise GuardrailError("prompt_injection_detected")


def detect_pii(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for name, pat in _PII_PATTERNS.items():
        hits = re.findall(pat, text)
        if hits:
            found[name] = hits
    return found


def redact_pii(text: str) -> str:
    out = text
    for name, pat in _PII_PATTERNS.items():
        out = re.sub(pat, f"[REDACTED_{name.upper()}]", out)
    return out


# ---------------- output guardrails ----------------
def faithfulness_score(answer: str, context: str) -> float:
    """Fraction of answer content-tokens that appear in the retrieved context.
    A cheap stand-in for NLI/judge grounding (README §9.3)."""
    ctx = set(tokenize(context))
    ans = [t for t in tokenize(answer) if len(t) > 3]
    if not ans:
        return 0.0
    supported = sum(1 for t in ans if t in ctx)
    return supported / len(ans)


def validate_citations(citations, retrieved_ids: set[str]):
    """Drop citations that don't map to a retrieved chunk (README §9.3 guardrail #7)."""
    return [c for c in citations if c["document_id"] in retrieved_ids]
