# Project 49 — Deploy an agent as a service · Deep Walkthrough

> Ship the agent behind a **FastAPI** HTTP API that **streams tokens over
> Server-Sent Events**, keeps **per-session memory**, serves a tiny built-in web
> UI at `/`, and ships in a **Dockerfile** where the API key is injected at
> runtime — never baked into the image.

---

## 1. The mental model

A CLI agent runs on your machine for you. A *service* runs on a server for many
clients over the network. That shift forces four new concerns, each handled here:

- **An HTTP interface** — endpoints clients can POST to (`FastAPI`).
- **Streaming** — tokens should appear as they're generated, not after a long
  wait. Server-Sent Events (SSE) is a one-way `text/event-stream` of
  `data: ...\n\n` frames the browser reads incrementally.
- **Session memory** — the server must remember each client's conversation,
  keyed by a `session_id`.
- **Packaging** — a Docker image anyone can `docker run`, with the secret passed
  at runtime.

```
  browser (/ UI)                      FastAPI service                 Claude
      │  POST /chat {session_id,       │                               │
      │       message}                 │                               │
      ├───────────────────────────────▶ append msg to SESSIONS[sid]    │
      │                                 │  client.messages.stream(...) ─▶
      │                                 │                               │
      │  ◀── data: Hel\n\n ─────────────┤ ◀── token deltas ─────────────┤
      │  ◀── data: lo\n\n  ─────────────┤                               │
      │  ◀── data: [DONE]\n\n ──────────┤  append full reply to history │
      ▼                                 ▼                               ▼
  renders tokens live             StreamingResponse            stateless model
                                  (media_type text/event-stream)
```

---

## 2. Code walkthrough (block by block)

### App + session store
```python
load_dotenv()
MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()
app = FastAPI(title="Agent Service")

# In-memory session store. For real deployments use Redis or a DB (and a
# LangGraph checkpointer — Project 30 — for durable sessions).
SESSIONS: dict[str, list[dict]] = {}
```
- `app = FastAPI(...)` is the ASGI application `uvicorn` serves. `SESSIONS` maps a
  `session_id` → that client's message history. The comment is the honest caveat:
  an in-memory dict is lost on restart and doesn't survive multiple workers — real
  deployments use Redis/DB. It's enough to teach session isolation.

### The request schema + health check
```python
class ChatIn(BaseModel):
    session_id: str
    message: str

@app.get("/health")
def health():
    return {"status": "ok"}
```
- `ChatIn` is the typed, validated request body — FastAPI rejects malformed JSON
  automatically. `/health` returns a trivial `{"status": "ok"}`; it's what the
  Dockerfile's `HEALTHCHECK` and any load balancer poll to know the service is up.

### The streaming chat endpoint — the core
```python
@app.post("/chat")
def chat(body: ChatIn):
    history = SESSIONS.setdefault(body.session_id, [])
    history.append({"role": "user", "content": body.message})

    def event_stream():
        collected = []
        with client.messages.stream(
            model=MODEL, max_tokens=1024,
            system="You are a helpful assistant.",
            messages=history,
        ) as stream:
            for delta in stream.text_stream:
                collected.append(delta)
                # SSE frame per token.
                yield f"data: {delta}\n\n"
        history.append({"role": "assistant", "content": "".join(collected)})
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
```
- **Session memory:** `setdefault` fetches this client's history (creating an empty
  list on first contact), then appends the new user turn. Because `messages=history`
  is sent every call, the model sees the whole conversation — different
  `session_id`s stay isolated.
- **Streaming:** `client.messages.stream(...)` yields `stream.text_stream` deltas
  as they arrive. `event_stream` is a **generator** — each `yield` is one SSE frame
  `data: <delta>\n\n` (the blank line terminates a frame). `StreamingResponse` with
  `media_type="text/event-stream"` turns that generator into a streaming HTTP body.
- **Closing the turn:** deltas are collected so the *full* assistant reply is
  appended back to `history` after the stream ends — otherwise the next turn would
  forget what the assistant just said. The final `data: [DONE]\n\n` is the sentinel
  the client watches for to stop reading.

### The built-in web UI
```python
INDEX = """..."""   # a self-contained HTML page

@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX
```
- `/` serves a one-file HTML chat page so you can try the service in a browser with
  no separate frontend. Its JavaScript generates a random `session_id`, POSTs to
  `/chat`, reads the response body with a streaming `reader`, splits on `\n\n`,
  strips the `data: ` prefix, and appends each token live — skipping the `[DONE]`
  sentinel. It's a minimal reference client for the SSE contract above.

### The Dockerfile — packaging with runtime secrets
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .

# ANTHROPIC_API_KEY is injected at runtime (never baked into the image):
#   docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 agent-service
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```
- **Runtime secret injection is the security lesson.** The key is *never* `COPY`d
  or `ENV`d into the image — anyone who pulled the image could read a baked-in
  secret. It arrives only via `docker run -e ANTHROPIC_API_KEY=...`, so the image
  is safe to share.
- `--host 0.0.0.0` binds all interfaces so the container is reachable from outside
  (localhost-only would be invisible past the container wall). `HEALTHCHECK` hits
  `/health` so the orchestrator knows the container is live; `requirements.txt` is
  copied and installed *before* `main.py` so the dependency layer caches across
  code changes.

---

## 3. Running it

### Locally
```bash
cd project_49_deploy_service
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

uvicorn main:app --reload --port 8000
# open http://localhost:8000  for the built-in web UI
```

Talk to it over HTTP directly:
```bash
# health check
curl -s http://localhost:8000/health
# -> {"status":"ok"}

# streaming chat — -N / --no-buffer shows tokens as they arrive
curl -N -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"abc","message":"Say hello in one short sentence."}'

# same session_id remembers context:
curl -N -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"abc","message":"What did I just ask you?"}'
```

### In Docker
```bash
docker build -t agent-service .
docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 agent-service
# then the same curl / browser commands against localhost:8000
```

---

## 4. Expected output (illustrative)

> Illustrative only — hand-written to show the SSE *shape*. No live run was made
> (no API key here). Wording and token boundaries vary.

Health:
```
{"status":"ok"}
```

A `POST /chat` response is a stream of SSE frames (one per token-ish delta),
ending with the `[DONE]` sentinel:
```
data: Hello

data: ,

data:  how

data:  can

data:  I

data:  help

data: ?

data: [DONE]
```

In the browser UI the same stream renders as:
```
you: Say hello in one short sentence.
claude: Hello, how can I help?
```

### What to notice
- Each `data: ...` is a **separate SSE frame** separated by a blank line; the
  client concatenates the payloads to rebuild the sentence as it streams — that's
  why text appears token-by-token, not all at once.
- `[DONE]` is an application-level sentinel (not part of SSE itself); the client
  stops on it and the server has by then appended the full reply to the session.
- Re-POSTing with the **same `session_id`** proves memory: the second question
  ("what did I just ask?") can only be answered because `history` was threaded
  back in.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `uvicorn: command not found` | deps not installed / wrong venv | `pip install -r requirements.txt` in the active env |
| `[Errno 48] address already in use` | port 8000 taken by another process | use `--port 8001`, or stop the other process |
| Response arrives all at once, not streamed | client buffering | add `curl -N`; in browsers read `res.body.getReader()` incrementally |
| 401 / `AuthenticationError` in logs | key missing in the container | pass `docker run -e ANTHROPIC_API_KEY=...`, don't bake it in |
| Container healthcheck stays "unhealthy" | app bound to localhost, not `0.0.0.0` | keep `--host 0.0.0.0`; check `/health` responds |
| Context forgotten between turns | different `session_id` each request, or in-memory store lost on restart | reuse the same `session_id`; use Redis/DB for durability |

---

## 6. Experiments (make it yours)

1. **Add a `GET /sessions/{id}` endpoint** that returns the stored history, so you
   can inspect what the server remembers for a client.
2. **Swap the store for Redis.** Replace the `SESSIONS` dict with a Redis-backed
   store so sessions survive restarts and multiple workers — the production note
   made real.
3. **Add API-key auth + a rate limit.** Require an `Authorization` header and cap
   requests per session before you'd ever expose this publicly.

## 7. Mastered when…
Someone else can `docker run` your image, open the URL, and chat with your agent
live over the network — tokens streaming, session remembered — and your API key
is nowhere inside the image. Next: **Project 50** ties the whole ladder into one
deployable, observable, guard-railed platform.
