"""
Project 50 — GRAND CAPSTONE: a production multi-agent platform.

Ties the WHOLE ladder together into one deployable system:
  - agentic RAG over your own data            (Tier 3)
  - a LangGraph multi-agent core (supervisor)  (Tier 4)
  - guardrails on input + untrusted context    (Project 47)
  - cost routing (cheap->strong cascade)        (Project 48)
  - observability (per-node cost/latency trace) (Project 46)
  - served behind a FastAPI streaming API       (Project 49)

Modules:
  guardrails.py   - input/injection/PII guards
  tracing.py      - span recorder + cost table
  graph.py        - the LangGraph multi-agent core (retrieve -> reason -> write)
  main.py         - FastAPI service wiring it together

Run the API:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    uvicorn main:app --reload --port 8000
    # POST /ask {"question": "..."}  ·  GET /health  ·  GET /trace/{id}
"""

import os
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

from graph import build_platform_graph
from guardrails import scan_injection
from tracing import Tracer

load_dotenv()
app = FastAPI(title="Agentic Platform (Capstone)")

# One compiled graph, reused across requests.
GRAPH = build_platform_graph()
# Keep the last trace per request id so you can inspect cost/latency after.
TRACES: dict[str, list[dict]] = {}


class AskIn(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(body: AskIn):
    # Input guard first.
    if scan_injection(body.question):
        return {"error": "request blocked by input guardrail"}

    req_id = uuid.uuid4().hex[:8]
    tracer = Tracer()
    # The graph threads the tracer through every node via state.
    result = GRAPH.invoke({"question": body.question, "tracer": tracer,
                           "docs": [], "trace": []})
    TRACES[req_id] = tracer.spans
    return {
        "request_id": req_id,
        "answer": result["answer"],
        "cost_usd": round(sum(s["cost"] for s in tracer.spans), 5),
        "nodes": [s["node"] for s in tracer.spans],
    }


@app.get("/trace/{req_id}")
def get_trace(req_id: str):
    return {"request_id": req_id, "spans": TRACES.get(req_id, [])}


if __name__ == "__main__":
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ERROR: set ANTHROPIC_API_KEY.")
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
