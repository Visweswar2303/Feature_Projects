"""A tiny LCEL-style Runnable abstraction (README §3): the same compose/parallel/branch/
fallback/retry semantics as LangChain Expression Language, dependency-free so the cookbook
runs offline. In production you would use langchain_core.runnables directly."""
from __future__ import annotations
import time
from typing import Any, Callable


class Runnable:
    """Base: implement invoke(). Compose with `|` (pipe)."""
    def invoke(self, x: Any) -> Any:  # pragma: no cover - overridden
        raise NotImplementedError

    def __or__(self, other: "Runnable") -> "Runnable":
        return Sequence(self, _coerce(other))

    def with_retry(self, tries: int = 2) -> "Runnable":
        return Retry(self, tries)

    def with_fallbacks(self, *alts: "Runnable") -> "Runnable":
        return Fallback(self, [_coerce(a) for a in alts])


def _coerce(x) -> Runnable:
    return x if isinstance(x, Runnable) else Lambda(x)


class Lambda(Runnable):
    def __init__(self, fn: Callable[[Any], Any]):
        self.fn = fn

    def invoke(self, x):
        return self.fn(x)


class Sequence(Runnable):
    def __init__(self, first: Runnable, second: Runnable):
        self.first, self.second = first, second

    def invoke(self, x):
        return self.second.invoke(self.first.invoke(x))


class Parallel(Runnable):
    """RunnableParallel: fan-out a dict of runnables over the same input, fan-in to a dict."""
    def __init__(self, mapping: dict[str, Runnable]):
        self.mapping = {k: _coerce(v) for k, v in mapping.items()}

    def invoke(self, x):
        return {k: r.invoke(x) for k, r in self.mapping.items()}


class Branch(Runnable):
    """RunnableBranch: (predicate, runnable) pairs + default."""
    def __init__(self, branches: list[tuple[Callable[[Any], bool], Runnable]], default: Runnable):
        self.branches = [(p, _coerce(r)) for p, r in branches]
        self.default = _coerce(default)

    def invoke(self, x):
        for pred, r in self.branches:
            if pred(x):
                return r.invoke(x)
        return self.default.invoke(x)


class Retry(Runnable):
    def __init__(self, inner: Runnable, tries: int):
        self.inner, self.tries = inner, tries

    def invoke(self, x):
        last = None
        for _ in range(self.tries):
            try:
                return self.inner.invoke(x)
            except Exception as e:
                last = e
                time.sleep(0.01)
        raise last


class Fallback(Runnable):
    def __init__(self, primary: Runnable, alts: list[Runnable]):
        self.primary, self.alts = primary, alts

    def invoke(self, x):
        for r in [self.primary, *self.alts]:
            try:
                return r.invoke(x)
            except Exception:
                continue
        raise RuntimeError("all fallbacks failed")
