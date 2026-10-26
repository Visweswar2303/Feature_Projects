"""
Shared data access for all 50 projects.

Every project imports from here instead of hard-coding toy data, so the whole
course runs on ONE realistic DevOps dataset — and you can swap in your own real
files by editing the data/ folder without touching any project code.

Usage inside a project:
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
    from data.devops_data import load_documents, load_chunks, db_path, DB_PATH

The repo root is the folder that contains this data/ package and the
project_NN_* folders.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
DOCS_DIR = DATA_DIR / "docs"
RUNBOOKS_DIR = DATA_DIR / "runbooks"
DB_PATH = DATA_DIR / "devops.db"


def load_documents() -> dict[str, str]:
    """Return {relative_filename: text} for every doc + runbook (.md/.txt)."""
    docs: dict[str, str] = {}
    for folder in (DOCS_DIR, RUNBOOKS_DIR):
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*")):
            if path.suffix.lower() in {".md", ".txt"}:
                docs[f"{folder.name}/{path.name}"] = path.read_text(encoding="utf-8")
    return docs


def load_corpus() -> list[str]:
    """All document texts as a flat list (convenience for quick demos)."""
    return list(load_documents().values())


def chunk_text(text: str, size: int = 500, overlap: int = 80) -> list[str]:
    """Split text into overlapping chunks, ending on a boundary where possible."""
    text = " ".join(text.split())
    out, start, step = [], 0, size - overlap
    while start < len(text):
        end = min(start + size, len(text))
        boundary = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
        if boundary > start and end < len(text):
            end = boundary + 1
        out.append(text[start:end].strip())
        start += step
    return [c for c in out if c]


def load_chunks(size: int = 500, overlap: int = 80) -> list[dict]:
    """Return chunked docs as [{'text':..., 'source':filename}] for RAG."""
    chunks: list[dict] = []
    for source, text in load_documents().items():
        for piece in chunk_text(text, size, overlap):
            chunks.append({"text": piece, "source": source})
    return chunks


def db_path() -> str:
    """Path to the seeded SQLite DB. Raises a clear error if not seeded yet."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"{DB_PATH} not found. Seed it first:  python data/seed_db.py"
        )
    return str(DB_PATH)


def db_connect(read_only: bool = True) -> sqlite3.Connection:
    """Open the DevOps DB. read_only=True opens a read-only connection (safe for
    text-to-SQL projects where the model writes the query)."""
    p = db_path()
    if read_only:
        return sqlite3.connect(f"file:{p}?mode=ro", uri=True, check_same_thread=False)
    return sqlite3.connect(p, check_same_thread=False)


def db_schema() -> str:
    """Human/LLM-readable schema string for text-to-SQL prompts."""
    return (
        "services(name TEXT, team TEXT, language TEXT, replicas INT, slo REAL)\n"
        "incidents(id INT, service TEXT, severity INT, opened TEXT, closed TEXT, summary TEXT)\n"
        "metrics(service TEXT, day TEXT, error_rate REAL, p95_latency_ms INT, requests INT)\n"
        "tickets(id INT, service TEXT, priority TEXT, status TEXT, title TEXT)"
    )


if __name__ == "__main__":
    docs = load_documents()
    print(f"documents: {len(docs)} -> {list(docs)}")
    print(f"chunks (500/80): {len(load_chunks())}")
    print(f"db: {DB_PATH} exists={DB_PATH.exists()}")
    print("schema:\n" + db_schema())
