"""FastAPI: /ingest (build hierarchy), /summarize (map-reduce + coverage + faithfulness),
/ask (small-to-big retrieval + grounded answer). Guardrails: faithfulness vs source,
coverage check, injection scan (README §9)."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import HierarchicalDoc
from .embedding import tokenize, embedding_mode
from . import generation as gen

app = FastAPI(title="Long-Document Summarizer", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DOC = HierarchicalDoc()          # single-document demo store
_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IngestRequest(BaseModel):
    text: str = Field(min_length=1)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    k: int = 6


def _faithfulness(text: str, source: str) -> float:
    src = set(tokenize(source))
    toks = [t for t in tokenize(text) if len(t) > 3]
    return sum(1 for t in toks if t in src) / len(toks) if toks else 0.0


def _coverage(summary: str, sections: list[dict]) -> float:
    """Fraction of sections whose key terms appear in the summary."""
    s_toks = set(tokenize(summary))
    hit = 0
    for sec in sections:
        key = {t for t in tokenize(sec["content"]) if len(t) > 5}
        if key and len(key & s_toks) / len(key) > 0.05:
            hit += 1
    return hit / len(sections) if sections else 0.0


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "extractive-fallback",
            "embeddings": embedding_mode(), "parents": len(DOC.parents)}


@app.post("/ingest")
def ingest(req: IngestRequest):
    DOC.build(req.text)
    return {"parents": len(DOC.parents), "children": len(DOC.children)}


@app.post("/summarize")
def summarize():
    if not DOC.parents:
        raise HTTPException(400, "ingest a document first")
    section_summaries = [gen.map_summarize(p.text) for p in DOC.parents]
    overall = gen.reduce_summarize(section_summaries)
    source = " ".join(p.text for p in DOC.parents)
    faith = _faithfulness(overall, source)
    cov = _coverage(overall, DOC.all_sections())
    return {
        "summary": overall,
        "sections": [{"section": p.section, "summary": s}
                     for p, s in zip(DOC.parents, section_summaries)],
        "faithfulness": round(faith, 3),
        "coverage": round(cov, 3),
        "warnings": ([] if faith >= settings.faithfulness_threshold else ["low_faithfulness"])
                    + ([] if cov >= 0.5 else ["low_coverage"]),
    }


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")
    if not DOC.parents:
        raise HTTPException(400, "ingest a document first")
    parents = DOC.retrieve(req.question, req.k)
    if not parents:
        return {"answer": "I couldn't find this in the document.", "refused": True, "citations": []}
    # lexical-overlap floor: an unrelated question to a small doc must still refuse
    q_terms = {t for t in tokenize(req.question) if len(t) > 3}
    top = parents[0]["content"]
    overlap = (len(q_terms & set(tokenize(top))) / len(q_terms)) if q_terms else 1.0
    if overlap < 0.10:
        return {"answer": "I couldn't find this in the document.", "refused": True, "citations": []}
    answer = gen.answer_question(req.question, parents)
    faith = _faithfulness(answer, " ".join(p["content"] for p in parents))
    if faith < settings.faithfulness_threshold:
        return {"answer": "I couldn't find this in the document.", "refused": True,
                "faithfulness": round(faith, 3), "citations": []}
    return {
        "answer": answer, "refused": False, "faithfulness": round(faith, 3),
        "citations": [{"n": i + 1, "section": p["section"], "snippet": p["content"][:160]}
                      for i, p in enumerate(parents)],
    }
