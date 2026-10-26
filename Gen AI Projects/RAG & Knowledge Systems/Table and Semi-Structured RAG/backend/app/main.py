"""FastAPI Table RAG: /ingest (load a table), /ask (find table → text-to-SQL → execute →
validated answer). Guardrails: read-only SQL enforcement, numeric answer from execution
(not the model), injection scan, refusal when no table matches (README §9)."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .tables import store
from .sqlgen import generate_sql
from .embedding import embedding_mode

app = FastAPI(title="Table and Semi-Structured RAG", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IngestRequest(BaseModel):
    name: str
    columns: list[str]
    rows: list[list]
    caption: str = ""


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "rule-based-sql",
            "embeddings": embedding_mode(), "tables": list(store.tables.keys())}


@app.post("/ingest")
def ingest(req: IngestRequest):
    sql_name = store.add_table(req.name, req.columns, req.rows, req.caption)
    return {"table": sql_name, "columns": req.columns, "rows": len(req.rows)}


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")

    table = store.find_table(req.question)
    if not table:
        return {"answer": "I couldn't find a relevant table.", "refused": True}

    sql = generate_sql(req.question, table["sql_name"], table["columns"])

    # read-only guardrail
    if not store.is_read_only(sql):
        raise HTTPException(422, "SQL guardrail: only read-only SELECT queries are allowed")

    try:
        cols, rows = store.run_sql(sql)
    except Exception as e:
        return {"answer": f"Query failed: {e}", "refused": True, "sql": sql}

    # numeric answer comes from execution, not the model
    if len(rows) == 1 and len(cols) == 1:
        answer = f"{cols[0]}: {rows[0][0]}"
    elif rows:
        answer = "; ".join(" / ".join(f"{c}={v}" for c, v in zip(cols, row)) for row in rows[:5])
    else:
        answer = "No rows matched."

    return {
        "answer": answer, "refused": False, "mode": "sql",
        "table": table["name"], "sql": sql,
        "result": {"columns": cols, "rows": [list(r) for r in rows[:settings.max_rows]]},
    }
