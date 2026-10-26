"""AST-aware symbol chunking + symbol/def-ref index + hybrid retrieval (README §8).

Uses Python's built-in `ast` module to split code into symbol-aware chunks (one per
function/class, with signature + docstring), and builds a definition/reference index
for structural queries ('where defined', 'who calls X'). No external parser needed.
"""
from __future__ import annotations
import ast
import uuid
import numpy as np
from rank_bm25 import BM25Okapi

from .embedding import embed, tokenize


class Symbol:
    def __init__(self, name, kind, path, code, docstring, line_start, line_end):
        self.id = "s_" + uuid.uuid4().hex[:8]
        self.name = name
        self.kind = kind            # function | class | method
        self.path = path
        self.code = code
        self.docstring = docstring or ""
        self.line_start = line_start
        self.line_end = line_end
        self.vector = embed(f"{name}\n{docstring}\n{code}")


class CodeIndex:
    def __init__(self):
        self.symbols: list[Symbol] = []
        self.references: list[dict] = []     # {name, path, line}
        self._bm25 = None
        self._matrix = None

    def add_file(self, path: str, source: str):
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return {"symbols": 0, "error": "syntax"}
        lines = source.splitlines()
        added = 0
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                end = getattr(node, "end_lineno", node.lineno)
                code = "\n".join(lines[node.lineno - 1:end])
                self.symbols.append(Symbol(node.name, kind, path, code,
                                           ast.get_docstring(node), node.lineno, end))
                added += 1
            # record call references (who calls what)
            if isinstance(node, ast.Call):
                fn = node.func
                name = getattr(fn, "id", None) or getattr(fn, "attr", None)
                if name:
                    self.references.append({"name": name, "path": path,
                                            "line": getattr(node, "lineno", 0)})
        self._rebuild()
        return {"symbols": added}

    def _rebuild(self):
        if not self.symbols:
            self._bm25, self._matrix = None, None
            return
        self._bm25 = BM25Okapi([tokenize(s.name + " " + s.code) for s in self.symbols])
        self._matrix = np.vstack([s.vector for s in self.symbols])

    def definition(self, name: str):
        return [s for s in self.symbols if s.name == name]

    def callers(self, name: str):
        return [r for r in self.references if r["name"] == name]

    def search(self, query: str, k: int = 5):
        if not self.symbols:
            return []
        bm25 = self._bm25.get_scores(tokenize(query))
        dense = self._matrix @ embed(query)
        idxs = list(range(len(self.symbols)))
        lex_rank = sorted(idxs, key=lambda i: bm25[i], reverse=True)
        den_rank = sorted(idxs, key=lambda i: dense[i], reverse=True)
        fused = {i: 0.0 for i in idxs}
        for r, i in enumerate(lex_rank):
            fused[i] += 1.0 / (60 + r)
        for r, i in enumerate(den_rank):
            fused[i] += 1.0 / (60 + r)
        top = sorted(idxs, key=lambda i: fused[i], reverse=True)[:k]
        out = []
        for i in top:
            s = self.symbols[i]
            out.append({"symbol": s.name, "kind": s.kind, "path": s.path,
                        "line_start": s.line_start, "line_end": s.line_end,
                        "code": s.code, "docstring": s.docstring,
                        "score": round(fused[i], 4), "score_dense": round(float(dense[i]), 4)})
        return out


index = CodeIndex()
