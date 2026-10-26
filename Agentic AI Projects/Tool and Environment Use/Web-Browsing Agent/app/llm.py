"""Real OpenAI-backed LLM client (with a mock fallback so the app still boots
without a key).

Behavior:
- If OPENAI_API_KEY is set (via environment or a local .env) and `openai` is
  installed, ALL calls go to the real OpenAI API, including native tool-calling.
- Otherwise the client runs in MOCK mode: deterministic offline text, so the
  server still starts and smoke tests pass without credentials.

Every project in the catalogue copies this file so each app is self-contained.

Configure: create a `.env` in the project folder with:
    OPENAI_API_KEY=sk-...
    LLM_MODEL=gpt-4o-mini   # optional
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


def _load_dotenv() -> None:
    """Minimal .env loader (no external dependency). Searches cwd and the
    project root (two levels up from this file)."""
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"]
    for p in candidates:
        if p.is_file():
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


@dataclass
class LLMResult:
    text: str
    tool_calls: list[dict]      # [{id, name, arguments(dict)}]
    prompt_tokens: int = 0
    completion_tokens: int = 0
    mock: bool = True
    raw: Any = None


class LLMClient:
    def __init__(self, model: str | None = None, temperature: float = 0.0) -> None:
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.temperature = temperature
        self._client = None
        if os.getenv("OPENAI_API_KEY"):
            try:
                from openai import OpenAI

                self._client = OpenAI()
            except Exception as e:  # pragma: no cover
                print(f"[llm] OpenAI init failed ({e}); using mock mode")
                self._client = None

    @property
    def mode(self) -> str:
        return "real" if self._client else "mock"

    # -- plain completion ---------------------------------------------------
    def complete(self, system: str, user: str, **kw: Any) -> LLMResult:
        if self._client:
            resp = self._client.chat.completions.create(
                model=self.model,
                temperature=kw.get("temperature", self.temperature),
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            m = resp.choices[0].message
            u = resp.usage
            return LLMResult(
                text=m.content or "",
                tool_calls=[],
                prompt_tokens=getattr(u, "prompt_tokens", 0),
                completion_tokens=getattr(u, "completion_tokens", 0),
                mock=False,
                raw=resp,
            )
        return self._mock(system, user)

    # -- native tool-calling ------------------------------------------------
    def complete_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        **kw: Any,
    ) -> LLMResult:
        """messages: standard OpenAI chat messages.
        tools: OpenAI tool specs [{type:'function', function:{name,description,parameters}}]."""
        if self._client:
            resp = self._client.chat.completions.create(
                model=self.model,
                temperature=kw.get("temperature", self.temperature),
                messages=messages,
                tools=tools or None,
                tool_choice=kw.get("tool_choice", "auto") if tools else None,
            )
            m = resp.choices[0].message
            calls = []
            for tc in (m.tool_calls or []):
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except Exception:
                    args = {}
                calls.append({"id": tc.id, "name": tc.function.name, "arguments": args})
            u = resp.usage
            return LLMResult(
                text=m.content or "",
                tool_calls=calls,
                prompt_tokens=getattr(u, "prompt_tokens", 0),
                completion_tokens=getattr(u, "completion_tokens", 0),
                mock=False,
                raw=resp,
            )
        # mock tool-calling: call the first tool once with best-effort args, then stop
        return self._mock_tools(messages, tools)

    # -- deterministic mocks ------------------------------------------------
    def _mock(self, system: str, user: str) -> LLMResult:
        seed = hashlib.sha256((system + "\n" + user).encode()).hexdigest()[:8]
        txt = (f"[MOCK:{seed}] Offline response. Set OPENAI_API_KEY in .env for "
               f"real OpenAI output.")
        return LLMResult(text=txt, tool_calls=[],
                         prompt_tokens=len((system + user).split()),
                         completion_tokens=len(txt.split()), mock=True)

    def _mock_tools(self, messages: list[dict], tools: list[dict]) -> LLMResult:
        # If the last message is a tool result, stop with a summary; else call first tool.
        last = messages[-1] if messages else {}
        if last.get("role") == "tool":
            return LLMResult(text="[MOCK] Done (summarized tool results).",
                             tool_calls=[], mock=True)
        if tools:
            t = tools[0]["function"]
            name = t["name"]
            props = (t.get("parameters", {}) or {}).get("properties", {})
            # best-effort args from the latest user text
            user_text = ""
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    user_text = msg.get("content") or ""
                    break
            args = {k: user_text for k in list(props)[:1]} if props else {}
            return LLMResult(text="", tool_calls=[{"id": "mock_1", "name": name,
                             "arguments": args}], mock=True)
        return LLMResult(text="[MOCK] no tools", tool_calls=[], mock=True)


# ---------------------------------------------------------------------------
# Tool execution loop helper (shared by tool-using agents)
# ---------------------------------------------------------------------------
def run_tool_loop(
    llm: "LLMClient",
    system: str,
    user: str,
    tools: list[dict],
    registry: dict[str, Callable[..., Any]],
    max_rounds: int = 6,
) -> dict:
    """Standard OpenAI function-calling loop with a REAL tool registry.

    tools: OpenAI tool specs. registry: name -> python callable(**kwargs).
    Returns {answer, steps, llm_mode}.
    """
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": user}]
    steps: list[Any] = []
    answer = None
    for _ in range(max_rounds):
        res = llm.complete_with_tools(messages, tools)
        if not res.tool_calls:
            answer = res.text or "(no content)"
            break
        # record the assistant tool-call turn
        messages.append({
            "role": "assistant",
            "content": res.text or None,
            "tool_calls": [{"id": c["id"], "type": "function",
                            "function": {"name": c["name"],
                                         "arguments": json.dumps(c["arguments"])}}
                           for c in res.tool_calls],
        })
        for call in res.tool_calls:
            fn = registry.get(call["name"])
            if fn is None:
                out = f"error: unknown tool {call['name']}"
            else:
                try:
                    out = fn(**call["arguments"])
                except Exception as e:  # tool errors become observations
                    out = f"error: {e}"
            out = str(out)
            steps.append({"tool": call["name"], "args": call["arguments"],
                          "result": out[:500]})
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": out})
    if answer is None:
        answer = "(stopped at max_rounds)"
    return {"answer": answer, "steps": steps, "llm_mode": llm.mode}
