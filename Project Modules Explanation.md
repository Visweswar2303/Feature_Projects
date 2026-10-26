# Project Modules Explanation

**Pharma AI Intelligence Platform — Deep Technical Guide to Every Module**

This document explains every technology and module used in the Pharma AI Intelligence Platform, from beginner to research level. Each module is taught assuming you are new to it, following a consistent 8-section structure:

1. Brief Introduction
2. Core Concepts
3. Syntax and Code Examples
4. Hands-On Projects
5. Advanced and Research-Level Understanding
6. Comparison and Practical Guidance
7. Learning Roadmap
8. Teaching Notes

**Modules covered in this document:**

| # | Module | Role in this project |
|---|--------|---------------------|
| 1 | FastAPI | REST API backend exposing all platform endpoints |
| 2 | Pydantic & Pydantic-Settings | Request validation + configuration management |
| 3 | Embeddings | Converting pharma text into vectors for semantic search |
| 4 | Vector Stores (ChromaDB) | Storing and searching embeddings |
| 5 | RAG (Retrieval-Augmented Generation) | Grounding answers in real pharma data |
| 6 | LangChain | The framework gluing retrieval + LLM together |
| 7 | LangGraph | Orchestrating the multi-step agent (retrieve → validate → answer) |
| 8 | OpenAI / LLMs | The reasoning and synthesis engine (GPT-4) |

> **Environment baseline for all code:** Python 3.11+ (project tested on 3.14). Install with `pip install -r requirements.txt`. Set configuration via a `.env` file (copy from `.env.example`). The project runs fully offline (`OFFLINE_MODE=true`) using a local embedding model, or online with an `OPENAI_API_KEY`.

---
---

# MODULE 1 — FastAPI

## 1. Brief Introduction

**What is FastAPI?**
FastAPI is a modern Python web framework for building APIs (Application Programming Interfaces). An API is the "front door" of your application — it lets other programs (a web page, a mobile app, another service) send requests and get structured responses, usually as JSON.

**What problem does it solve?**
Before FastAPI, building a Python web API meant either heavyweight frameworks (Django) or minimal ones (Flask) where you wrote a lot of validation and documentation by hand. FastAPI solves three problems at once: (a) automatic request validation, (b) automatic interactive documentation, and (c) high performance using Python's async capabilities.

**Why was it developed?**
It was created (by Sebastián Ramírez, first released 2018) to combine the speed of Node.js/Go-style async servers with Python's ease, while using Python type hints to eliminate boilerplate.

**What is its purpose in LLM-based applications?**
In an AI platform, FastAPI is the layer that receives a user's question over HTTP, calls the RAG pipeline and the LLM agent, and returns the grounded answer. It is the bridge between the outside world and your AI logic.

**Simple-language explanation with a real-world example:**
Think of a restaurant. The *kitchen* is your AI logic (RAG + LLM). FastAPI is the *waiter*: it takes the customer's order (an HTTP request), checks the order makes sense (validation), carries it to the kitchen, and brings back the finished dish (the JSON response). It also prints the menu automatically (interactive docs at `/docs`).

**In THIS project:** `services/api/main.py` defines endpoints `/health`, `/ingest`, `/search`, `/ask`, and `/drugs/{name}/interactions`. The `/ask` endpoint is the main entry point — it receives a clinician's question and routes it through the LangGraph agent.

## 2. Core Concepts

### Path operations (routes)
- **Definition:** A function bound to an HTTP method + URL path (e.g. `GET /health`).
- **Why needed:** Each distinct action your API offers needs its own address.
- **How it works internally:** FastAPI builds a routing table; when a request arrives, it matches the method+path, parses inputs, calls your function, and serializes the return value to JSON.
- **Use case here:** `POST /ask` triggers the agent; `GET /health` is a liveness check for monitoring.
- **Syntax:** `@app.get("/path")` / `@app.post("/path")` decorators on a function.

### Request body models (Pydantic)
- **Definition:** A class describing the expected JSON input; FastAPI validates incoming data against it.
- **Why needed:** You must reject malformed input before it reaches your AI logic.
- **How it works internally:** FastAPI reads the type hint, uses Pydantic to parse/validate, and returns a 422 error automatically if the body is wrong.
- **Use case here:** `AskRequest(BaseModel)` with fields `question: str` and `collection: str | None`.

### Path and query parameters
- **Definition:** Values taken from the URL itself (`/drugs/{name}/interactions`) or the query string (`?top_k=5`).
- **Why needed:** Lightweight inputs that don't warrant a full JSON body.
- **Use case here:** `/drugs/{name}/interactions` reads `name` from the path.

### Automatic documentation (OpenAPI / Swagger)
- **Definition:** FastAPI generates an interactive API spec and UI automatically.
- **Why needed:** Lets teammates and testers explore and call endpoints without extra tooling.
- **How it works internally:** FastAPI builds an OpenAPI JSON schema from your routes + models, served at `/openapi.json`, rendered at `/docs` (Swagger UI) and `/redoc`.

### Dependency injection
- **Definition:** A way to supply shared resources (a DB client, the vector store) to routes.
- **Why needed:** Avoids re-creating expensive objects on every request.
- **Use case here:** The `store()` helper lazily creates one shared `VectorStore` and reuses it.

### Async vs sync
- **Definition:** `async def` routes can pause (`await`) while waiting on I/O without blocking other requests.
- **Why needed:** LLM/API calls are slow I/O; async lets the server handle many at once.
- **Best practice:** Use `async def` when awaiting network I/O; plain `def` runs in a threadpool (fine for CPU/blocking libs).

## 3. Syntax and Code Examples

**Packages / setup:**
```bash
pip install "fastapi>=0.115.0" "uvicorn[standard]>=0.30.0"
```
`uvicorn` is the ASGI server that actually runs the app.

**Minimal app explained line by line:**
```python
from fastapi import FastAPI          # import the framework class
from pydantic import BaseModel       # for request-body validation

app = FastAPI(title="Demo", version="0.1.0")   # create the app object

class AskRequest(BaseModel):         # define expected JSON input
    question: str                    # required string field
    collection: str | None = None    # optional field, defaults to None

@app.get("/health")                  # bind GET /health to this function
def health() -> dict:                # return type -> serialized to JSON
    return {"status": "ok"}          # becomes {"status":"ok"}

@app.post("/ask")                    # bind POST /ask
def ask(req: AskRequest) -> dict:    # req is auto-parsed & validated
    return {"you_asked": req.question}
```

**Run it:**
```bash
uvicorn main:app --reload            # --reload restarts on code change
# open http://localhost:8000/docs
```

**Expected output** — a GET to `/health` returns:
```json
{"status": "ok"}
```

## 4. Hands-On Projects

**Project A — Hello API:** one `/health` route; run with uvicorn; confirm JSON in browser.

**Project B — Echo with validation:** add `POST /echo` taking `{"text": "..."}`; send an invalid body (missing `text`) and observe the automatic 422 error.

**Project C (this project's shape):** build `/search` and `/ask`:
```python
@app.post("/search")
def search(req: SearchRequest) -> dict:
    results = store().search(req.query, top_k=req.top_k)
    return {"query": req.query, "count": len(results), "results": results}
```
Folder structure, dependencies, and run command mirror `services/api/main.py`. Debugging tip: if `/docs` doesn't load, you likely have an import error — run `python -c "from services.api.main import app"` to see the traceback.

## 5. Advanced and Research-Level Understanding

- **ASGI architecture:** FastAPI is an ASGI app; uvicorn/hypercorn are ASGI servers. Scaling means running multiple worker processes (e.g. `uvicorn ... --workers 4`) behind a reverse proxy.
- **Concurrency model:** async routes share one event loop; blocking calls inside an `async def` stall the whole loop — offload with `run_in_threadpool` or make the call truly async.
- **Observability:** add middleware for request timing, structured logging, and request IDs; essential for a regulated (GxP) audit trail.
- **Security:** validate at the boundary (Pydantic does this); add auth (JWT/OAuth2), rate limiting, and never echo secrets. For AI endpoints specifically, treat the user's question as untrusted input to downstream prompts (see prompt-injection in the LangChain/LLM modules).
- **Design recommendation (not a hard fact):** keep routes thin — they should parse input, call a service function, and return. All AI logic lives in `services/`, not in the route body.

## 6. Comparison and Practical Guidance

| Framework | Strengths | Weaknesses | Use when |
|---|---|---|---|
| FastAPI | Async, auto-docs, type validation, fast | Younger ecosystem than Django | APIs, especially AI/ML services (our case) |
| Flask | Simple, huge ecosystem | Manual validation/docs, sync by default | Small apps, quick scripts |
| Django (+DRF) | Batteries included, admin, ORM | Heavy, opinionated | Full web apps with lots of CRUD/admin |
| Direct WSGI | Full control | You build everything | Rarely — learning only |

**Guidance:** For an LLM backend, FastAPI is the strong default because async suits slow LLM I/O and auto-docs speed up team integration.

## 7. Learning Roadmap

1. **Beginner:** install, write `/health`, understand path operations and JSON responses.
2. **Intermediate:** Pydantic request/response models, path/query params, status codes, error handling.
3. **Advanced:** dependency injection, async I/O, middleware, auth, background tasks.
4. **Research/production:** multi-worker deployment, observability, load testing, streaming responses (for token-by-token LLM output).

Progress criterion for each stage: you can build the next project without copying code.

## 8. Teaching Notes

FastAPI's superpower is that *type hints do double duty* — they validate input AND generate docs. If you already know Python type hints, you already know most of FastAPI's "magic." The one concept beginners miss: the difference between a **path parameter** (`/drugs/{name}`) and a **request body** (JSON) — use path/query for small identifiers, bodies for structured payloads.

---
---

# MODULE 2 — Pydantic & Pydantic-Settings

(see full section below)

---
