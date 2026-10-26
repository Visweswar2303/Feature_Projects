"""FastAPI SQL Agent: /ask → schema retrieval → text-to-SQL → read-only validation →
execute (with bounded self-correction on error). Guardrails: read-only enforcement
(no DML/DDL/stacked), row limit, injection scan, refusal on repeated failure (README §9)."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .db import db
from .sqlgen import generate_sql
from .embedding import embedding_mode

app = FastAPI(title="SQL Agent (Text-to-SQL)", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "rule-based",
            "embeddings": embedding_mode(), "tables": list(db.schema.keys())}


@app.get("/schema")
def schema():
    return {t: s["columns"] for t, s in db.schema.items()}


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")

    tables = db.relevant_tables(req.question)
    schema_text = "\n".join(f"{t['table']}({', '.join(t['columns'])})" for t in tables)

    error = None
    sql = None
    for attempt in range(settings.max_repairs + 1):
        sql = generate_sql(req.question, schema_text, error)
        # read-only guardrail (defense in depth beyond the generator)
        if not db.is_read_only(sql):
            raise HTTPException(422, "SQL guardrail: only read-only SELECT allowed")
        try:
            cols, rows = db.run(sql)
            answer = _summarize(cols, rows)
            return {"answer": answer, "sql": sql, "repaired": attempt > 0,
                    "relevant_tables": [t["table"] for t in tables],
                    "result": {"columns": cols, "rows": rows}}
        except Exception as e:
            error = str(e)

    return {"answer": f"Could not answer (SQL kept failing: {error}).", "refused": True,
            "sql": sql, "repaired": True}


def _summarize(cols, rows):
    if len(rows) == 1 and len(cols) == 1:
        return f"{cols[0]}: {rows[0][0]}"
    return f"{len(rows)} row(s): " + "; ".join(str(dict(zip(cols, r))) for r in rows[:5])
