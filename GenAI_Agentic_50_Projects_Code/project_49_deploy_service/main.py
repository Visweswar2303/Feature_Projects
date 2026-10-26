"""
Project 49 — Deploy an agent as a service (FastAPI + SSE streaming).

Ship an agent behind a streaming HTTP API with per-session memory. Includes a
tiny built-in web UI at '/'. Dockerfile included for containerization.

Endpoints:
  GET  /            -> minimal chat web page
  POST /chat        -> {session_id, message} -> Server-Sent Events token stream
  GET  /health      -> health check

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    uvicorn main:app --reload --port 8000
    # then open http://localhost:8000
"""

import os

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

load_dotenv()
MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()
app = FastAPI(title="Agent Service")

# In-memory session store. For real deployments use Redis or a DB (and a
# LangGraph checkpointer — Project 30 — for durable sessions).
SESSIONS: dict[str, list[dict]] = {}


class ChatIn(BaseModel):
    session_id: str
    message: str


@app.get("/health")
def health():
    return {"status": "ok"}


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


INDEX = """
<!doctype html><html><head><meta charset="utf-8"><title>Agent</title></head>
<body style="font-family:sans-serif;max-width:640px;margin:2rem auto">
<h2>Agent Service</h2>
<div id="log" style="white-space:pre-wrap;border:1px solid #ccc;padding:1rem;min-height:200px"></div>
<input id="msg" style="width:80%" placeholder="type a message"/>
<button onclick="send()">Send</button>
<script>
const sid = Math.random().toString(36).slice(2);
async function send(){
  const m = document.getElementById('msg').value;
  document.getElementById('msg').value='';
  const log = document.getElementById('log');
  log.textContent += "\\nyou: " + m + "\\nclaude: ";
  const res = await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},
    body: JSON.stringify({session_id: sid, message: m})});
  const reader = res.body.getReader(); const dec = new TextDecoder();
  while(true){ const {done,value} = await reader.read(); if(done) break;
    dec.decode(value).split('\\n\\n').forEach(line=>{
      if(line.startsWith('data: ')){ const t=line.slice(6);
        if(t!=='[DONE]') log.textContent += t; }});
  }
}
</script></body></html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX
