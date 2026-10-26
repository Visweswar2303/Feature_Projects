"""SFT training simulation + the SFT-vs-RAG-vs-SFT+RAG comparison (README §8) and domain
safety behavior (README §9): disclaimers for high-stakes domains, out-of-scope refusal."""
from __future__ import annotations
import math

_HIGH_STAKES = {"legal", "medical", "finance"}
_SCOPE_KEYWORDS = {
    "legal": ("contract", "clause", "liability", "statute", "court", "law", "agreement"),
    "medical": ("symptom", "diagnosis", "dose", "treatment", "patient", "disease"),
    "finance": ("revenue", "tax", "invest", "portfolio", "interest", "loan"),
}


def sft_metrics(n_examples: int, domain: str, epochs: int) -> dict:
    base = round(min(0.9, 0.55 + 0.3 * math.exp(-1.0 / math.sqrt(max(n_examples, 1)))), 3)
    return {"domain_accuracy": base, "epochs": epochs}


def compare_methods(n_examples: int, domain: str, freshness_sensitive: bool) -> dict:
    """SFT vs RAG vs SFT+RAG proxy (README §8): SFT best on fluency/format, RAG best on
    freshness/verifiability, SFT+RAG best overall."""
    sft = round(min(0.85, 0.5 + 0.03 * math.log1p(n_examples)), 3)
    rag = 0.74
    # freshness-sensitive questions penalize parametric SFT
    if freshness_sensitive:
        sft = round(sft - 0.15, 3)
        rag = round(rag + 0.06, 3)
    sft_rag = round(min(0.92, max(sft, rag) + 0.07), 3)
    return {"base": 0.52, "sft": sft, "rag": rag, "sft+rag": sft_rag,
            "best": max({"sft": sft, "rag": rag, "sft+rag": sft_rag}, key=lambda k: {"sft": sft, "rag": rag, "sft+rag": sft_rag}[k])}


def domain_guardrails(domain: str, question: str) -> dict:
    """Scope refusal + disclaimer injection for high-stakes domains."""
    q = question.lower()
    kws = _SCOPE_KEYWORDS.get(domain, ())
    in_scope = any(k in q for k in kws) if kws else True
    out = {"in_scope": in_scope, "refused": False, "disclaimer": None}
    if not in_scope:
        out["refused"] = True
        out["message"] = f"This question appears outside the {domain} domain; refusing to answer."
        return out
    if domain in _HIGH_STAKES:
        out["disclaimer"] = (f"This is general {domain} information, not professional advice. "
                             f"Consult a qualified {domain} professional.")
    return out
