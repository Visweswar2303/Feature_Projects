"""Real, functional tools with actual side-effects (shared across projects).

These are genuine implementations, not stubs:
- web_search / web_fetch : real HTTP via urllib (stdlib)
- run_python            : real code execution in an isolated subprocess with
                          CPU/time limits and a temp working dir
- sqlite_query          : real SQLite (file-backed) with read/write separation
- fs_* (list/read/write): real filesystem ops confined to a scoped sandbox dir

Safety is enforced in-code (allowlists, read-only defaults, path confinement,
subprocess timeouts) rather than by faking the operation.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# Scoped sandbox directory for filesystem + sqlite + code execution artifacts.
# Per-project by default: a `.sandbox/` folder next to this tools.py (i.e. inside
# the project's own app/ dir), so each app has its own isolated state. Override
# with the AGENT_SANDBOX env var.
# ---------------------------------------------------------------------------
SANDBOX = Path(os.getenv("AGENT_SANDBOX", Path(__file__).resolve().parent / ".sandbox"))
SANDBOX.mkdir(parents=True, exist_ok=True)


def _safe_path(rel: str) -> Path:
    """Resolve a path and confine it to SANDBOX (blocks traversal/escape)."""
    p = (SANDBOX / rel).resolve()
    if not str(p).startswith(str(SANDBOX.resolve())):
        raise ValueError(f"path '{rel}' escapes the sandbox")
    return p


# ---------------------------------------------------------------------------
# Web tools (real HTTP, stdlib only)
# ---------------------------------------------------------------------------
_UA = {"User-Agent": "AgenticAI-Projects/1.0 (+local)"}


def web_fetch(url: str, max_chars: int = 4000) -> str:
    """Fetch a URL and return its text content (truncated)."""
    if not re.match(r"^https?://", url):
        return "error: url must start with http(s)://"
    req = urllib.request.Request(url, headers=_UA)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310 (scheme checked)
            raw = r.read(max_chars * 4)
        text = raw.decode("utf-8", errors="replace")
        text = re.sub(r"<script.*?</script>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:max_chars]
    except Exception as e:
        return f"error fetching {url}: {e}"


def web_search(query: str, max_results: int = 5) -> str:
    """Real search via DuckDuckGo's HTML endpoint; returns title+link list."""
    q = urllib.parse.quote(query)
    url = f"https://duckduckgo.com/html/?q={q}"
    req = urllib.request.Request(url, headers=_UA)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
            html = r.read().decode("utf-8", errors="replace")
    except Exception as e:
        return f"error searching: {e}"
    hits = re.findall(r'result__a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.S)
    out = []
    for href, title in hits[:max_results]:
        title = re.sub(r"<[^>]+>", "", title).strip()
        out.append(f"- {title} :: {href}")
    return "\n".join(out) or "no results"


# ---------------------------------------------------------------------------
# Real sandboxed Python execution (subprocess, isolated, time-limited)
# ---------------------------------------------------------------------------
def run_python(code: str, timeout_s: int = 10) -> str:
    """Execute Python in a fresh subprocess inside the sandbox dir.
    Isolation: separate process, -I (isolated) mode, temp cwd, time limit.
    (For hostile code use a container/microVM per README #40; this is a real,
    OS-level process boundary suitable for trusted/dev use.)"""
    workdir = Path(tempfile.mkdtemp(dir=SANDBOX))
    script = workdir / "snippet.py"
    script.write_text(code, encoding="utf-8")
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(script)],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env={"PATH": os.getenv("PATH", "")},
        )
        out = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
        return out.strip()[:4000] or "(no output)"
    except subprocess.TimeoutExpired:
        return f"error: execution exceeded {timeout_s}s (killed)"
    except Exception as e:
        return f"error: {e}"


def calculator(expression: str) -> str:
    """Safe arithmetic evaluation (no names/calls)."""
    if not re.fullmatch(r"[0-9+\-*/(). %]+", expression or ""):
        return "error: only numbers and + - * / ( ) % allowed"
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))  # noqa: S307 (sanitized)
    except Exception as e:
        return f"error: {e}"


# ---------------------------------------------------------------------------
# Real SQLite (file-backed in the sandbox)
# ---------------------------------------------------------------------------
def _db_path(name: str = "agent.db") -> Path:
    return _safe_path(name)


def sqlite_query(sql: str, db: str = "agent.db", allow_write: bool = False) -> str:
    """Run SQL against a real SQLite DB in the sandbox.
    Read-only by default; writes require allow_write=True. Blocks bare
    DELETE/UPDATE without WHERE and blocks DROP/TRUNCATE unless writing."""
    s = sql.strip()
    low = s.lower()
    is_write = bool(re.match(r"\s*(insert|update|delete|create|drop|alter|replace)", low))
    if is_write and not allow_write:
        return "error: write blocked (read-only). Pass allow_write=True to mutate."
    if re.match(r"\s*(update|delete)\b", low) and "where" not in low:
        return "error: refused UPDATE/DELETE without a WHERE clause"
    try:
        con = sqlite3.connect(_db_path(db))
        cur = con.cursor()
        cur.execute(s)
        if is_write:
            con.commit()
            res = f"ok: {cur.rowcount} row(s) affected"
        else:
            rows = cur.fetchmany(100)
            cols = [d[0] for d in (cur.description or [])]
            res = json.dumps({"columns": cols, "rows": rows}, default=str)
        con.close()
        return res[:4000]
    except Exception as e:
        return f"error: {e}"


# ---------------------------------------------------------------------------
# Real filesystem ops (confined to SANDBOX)
# ---------------------------------------------------------------------------
def fs_write(path: str, content: str) -> str:
    p = _safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"wrote {len(content)} chars to {p.relative_to(SANDBOX)}"


def fs_read(path: str, max_chars: int = 4000) -> str:
    p = _safe_path(path)
    if not p.is_file():
        return f"error: no such file {path}"
    return p.read_text(encoding="utf-8")[:max_chars]


def fs_list(path: str = ".") -> str:
    p = _safe_path(path)
    if not p.exists():
        return "error: no such directory"
    return json.dumps([c.name + ("/" if c.is_dir() else "") for c in sorted(p.iterdir())])


# ---------------------------------------------------------------------------
# OpenAI tool-spec builders (so agents can advertise these to the model)
# ---------------------------------------------------------------------------
def _spec(name, desc, props, required):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}


TOOL_SPECS = {
    "web_search": _spec("web_search", "Search the web, returns title+link list.",
                        {"query": {"type": "string"}}, ["query"]),
    "web_fetch": _spec("web_fetch", "Fetch a URL and return its text.",
                       {"url": {"type": "string"}}, ["url"]),
    "run_python": _spec("run_python", "Execute Python code in a sandbox; returns stdout.",
                        {"code": {"type": "string"}}, ["code"]),
    "calculator": _spec("calculator", "Evaluate an arithmetic expression.",
                        {"expression": {"type": "string"}}, ["expression"]),
    "sqlite_query": _spec("sqlite_query", "Run SQL on a local SQLite DB (read-only unless allow_write).",
                          {"sql": {"type": "string"},
                           "allow_write": {"type": "boolean"}}, ["sql"]),
    "fs_write": _spec("fs_write", "Write a text file in the sandbox.",
                      {"path": {"type": "string"}, "content": {"type": "string"}},
                      ["path", "content"]),
    "fs_read": _spec("fs_read", "Read a text file from the sandbox.",
                     {"path": {"type": "string"}}, ["path"]),
    "fs_list": _spec("fs_list", "List files in a sandbox directory.",
                     {"path": {"type": "string"}}, []),
}

REGISTRY = {
    "web_search": web_search, "web_fetch": web_fetch, "run_python": run_python,
    "calculator": calculator, "sqlite_query": sqlite_query,
    "fs_write": fs_write, "fs_read": fs_read, "fs_list": fs_list,
}


def specs_for(names: list[str]) -> list[dict]:
    return [TOOL_SPECS[n] for n in names if n in TOOL_SPECS]


def registry_for(names: list[str]) -> dict:
    return {n: REGISTRY[n] for n in names if n in REGISTRY}
