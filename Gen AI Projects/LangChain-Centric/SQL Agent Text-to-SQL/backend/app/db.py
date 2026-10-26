"""SQLite-backed database with schema linking (retrieve relevant tables for a question)
and read-only SQL enforcement (README §8/§9). Seeds a small demo schema on startup."""
from __future__ import annotations
import re
import sqlite3
import numpy as np

from .config import settings
from .embedding import embed, tokenize


class DB:
    def __init__(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.schema: dict[str, dict] = {}     # table -> {columns, vector}
        self._seed()

    def _seed(self):
        cur = self.conn
        cur.execute("CREATE TABLE customers (id INTEGER, name TEXT, country TEXT)")
        cur.executemany("INSERT INTO customers VALUES (?,?,?)",
                        [(1, "Acme", "US"), (2, "Globex", "UK"), (3, "Initech", "US")])
        cur.execute("CREATE TABLE orders (id INTEGER, customer_id INTEGER, amount REAL, status TEXT)")
        cur.executemany("INSERT INTO orders VALUES (?,?,?,?)",
                        [(1, 1, 120.0, "paid"), (2, 1, 80.0, "paid"), (3, 2, 200.0, "pending"),
                         (4, 3, 50.0, "paid")])
        self.conn.commit()
        self._index_schema()

    def _index_schema(self):
        for (name,) in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            cols = [r[1] for r in self.conn.execute(f"PRAGMA table_info({name})")]
            text = f"table {name} columns {' '.join(cols)}"
            self.schema[name] = {"columns": cols, "vector": embed(text)}

    def relevant_tables(self, question: str, k: int = 2):
        qv = embed(question)
        scored = sorted(self.schema.items(), key=lambda kv: float(kv[1]["vector"] @ qv), reverse=True)
        return [{"table": n, "columns": s["columns"]} for n, s in scored[:k]]

    def is_read_only(self, sql: str) -> bool:
        s = sql.strip().rstrip(";")
        if ";" in s:                       # no stacked statements
            return False
        if not re.match(r"(?is)^\s*select\b", s):
            return False
        return not re.search(r"(?is)\b(insert|update|delete|drop|alter|create|attach|pragma|replace)\b", s)

    def run(self, sql: str):
        cur = self.conn.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(settings.max_rows)
        return cols, [list(r) for r in rows]


db = DB()
