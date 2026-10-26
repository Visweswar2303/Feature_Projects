"""Table store: loads tables into an in-memory SQLite DB (real SQL execution) and builds
a summary-embedding index to find the right table (README §8). Read-only enforcement is
done by parsing the generated SQL (only SELECT) — defense in depth beyond the LLM."""
from __future__ import annotations
import re
import sqlite3
import numpy as np

from .config import settings
from .embedding import embed, tokenize


class TableStore:
    def __init__(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.tables: dict[str, dict] = {}     # sql_name -> {columns, dtypes, summary, vector}

    def reset(self):
        for name in list(self.tables):
            self.conn.execute(f"DROP TABLE IF EXISTS {name}")
        self.tables.clear()

    def add_table(self, name: str, columns: list[str], rows: list[list], caption: str = ""):
        sql_name = re.sub(r"\W+", "_", name.lower()).strip("_")
        col_defs = ", ".join(f'"{c}"' for c in columns)
        self.conn.execute(f"DROP TABLE IF EXISTS {sql_name}")
        self.conn.execute(f"CREATE TABLE {sql_name} ({col_defs})")
        ph = ",".join("?" * len(columns))
        self.conn.executemany(f"INSERT INTO {sql_name} VALUES ({ph})", rows)
        self.conn.commit()
        summary = f"{caption or name}. Columns: {', '.join(columns)}. {len(rows)} rows."
        self.tables[sql_name] = {
            "name": name, "sql_name": sql_name, "columns": columns,
            "summary": summary, "vector": embed(summary + " " + " ".join(columns)),
        }
        return sql_name

    def find_table(self, question: str):
        """Summary-index retrieval: pick the most relevant table for the question."""
        if not self.tables:
            return None
        qv = embed(question)
        best, best_score = None, -1e9
        for t in self.tables.values():
            s = float(t["vector"] @ qv)
            if s > best_score:
                best, best_score = t, s
        # relevance floor: bge embeddings give any text moderate similarity, so require
        # a clear match (0.45) before claiming a table answers the question.
        return best if best_score > 0.45 else None

    def is_read_only(self, sql: str) -> bool:
        s = sql.strip().rstrip(";").lower()
        if not s.startswith("select"):
            return False
        forbidden = ["insert", "update", "delete", "drop", "alter", "create", "attach", "pragma", ";"]
        # allow a single statement only; no stacked queries or DDL/DML keywords
        return not any(re.search(rf"\b{kw}\b", s) for kw in forbidden[:-1]) and ";" not in sql.strip().rstrip(";")

    def run_sql(self, sql: str):
        cur = self.conn.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(settings.max_rows)
        return cols, rows


store = TableStore()
