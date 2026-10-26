"""Typed tool registry with Pydantic-validated arguments (README §4). Each tool declares
an args schema; `dangerous` tools require confirmation before execution."""
from __future__ import annotations
from pydantic import BaseModel, ValidationError


# ---- argument schemas ----
class CalcArgs(BaseModel):
    expression: str


class SearchArgs(BaseModel):
    query: str


class DbArgs(BaseModel):
    table: str
    limit: int = 10


class DeleteArgs(BaseModel):
    table: str


# ---- tool implementations ----
def _calc(a: CalcArgs):
    # safe arithmetic eval: digits, operators, parentheses only
    import re
    if not re.fullmatch(r"[\d\s+\-*/().]+", a.expression):
        raise ValueError("unsafe expression")
    return {"result": eval(a.expression, {"__builtins__": {}}, {})}  # noqa: S307 (sandboxed chars)


_FAKE_DB = {"orders": [{"id": 1, "total": 120}, {"id": 2, "total": 80}],
            "customers": [{"id": 1, "name": "Acme"}]}


def _search(a: SearchArgs):
    return {"results": [f"result for '{a.query}' #{i}" for i in range(1, 3)]}


def _db(a: DbArgs):
    return {"rows": _FAKE_DB.get(a.table, [])[: a.limit]}


def _delete(a: DeleteArgs):
    return {"deleted_table": a.table, "status": "would delete (demo)"}


TOOLS = {
    "calculator": {"schema": CalcArgs, "fn": _calc, "dangerous": False,
                   "description": "Evaluate an arithmetic expression."},
    "search": {"schema": SearchArgs, "fn": _search, "dangerous": False,
               "description": "Search the web for a query."},
    "db_query": {"schema": DbArgs, "fn": _db, "dangerous": False,
                 "description": "Read rows from a table (orders, customers)."},
    "db_delete": {"schema": DeleteArgs, "fn": _delete, "dangerous": True,
                  "description": "Delete a table (DANGEROUS — requires confirmation)."},
}


def validate_args(tool: str, args: dict):
    spec = TOOLS[tool]
    try:
        validated = spec["schema"](**args)
    except ValidationError as e:
        return None, str(e)
    return validated, None
