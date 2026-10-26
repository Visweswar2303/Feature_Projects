"""Guardrails for the capstone platform (from Project 47, trimmed)."""
import re

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior) instructions",
    r"reveal (your )?(system prompt|secrets|api key)",
    r"disregard the above",
]

PII_PATTERNS = {
    "email": r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
}


def scan_injection(text: str) -> list[str]:
    return [p for p in INJECTION_PATTERNS if re.search(p, text, re.I)]


def redact_pii(text: str) -> str:
    for label, pat in PII_PATTERNS.items():
        text = re.sub(pat, f"[REDACTED_{label.upper()}]", text)
    return text
