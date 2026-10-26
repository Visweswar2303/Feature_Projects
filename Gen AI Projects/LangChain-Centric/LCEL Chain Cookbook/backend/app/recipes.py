"""Concrete Runnables: PromptTemplate, Model (Claude or offline echo), parsers, retriever.
Plus the cookbook recipes that compose them (README §4/§8)."""
from __future__ import annotations
import json
import re
import httpx

from .config import settings
from .lcel import Runnable, Lambda, Parallel, Branch


class PromptTemplate(Runnable):
    def __init__(self, template: str):
        self.template = template

    def invoke(self, x: dict) -> str:
        return self.template.format(**x)


class Model(Runnable):
    """Live Claude when LLM_API_KEY set; offline deterministic echo otherwise (so recipes run)."""
    def __init__(self, model: str | None = None):
        self.model = model or settings.llm_model

    def invoke(self, prompt: str) -> str:
        if not settings.llm_api_key:
            return f"[echo:{self.model}] " + prompt.strip()[:200]
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": self.model, "max_tokens": 400,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=40,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip()


class StrOutputParser(Runnable):
    def invoke(self, x: str) -> str:
        return x.strip()


class JsonOutputParser(Runnable):
    """Parse JSON; raise on failure so .with_retry / auto-fix can react."""
    def invoke(self, x: str) -> dict:
        m = re.search(r"\{.*\}", x, re.S)
        if not m:
            raise ValueError("no JSON found")
        return json.loads(m.group(0))


class FakeRetriever(Runnable):
    """Stand-in retriever Runnable — returns canned context for a query string."""
    _CORPUS = {
        "refund": "The refund window is 30 days.",
        "vpn": "Reset your VPN token in the security portal.",
    }

    def invoke(self, query: str) -> list[str]:
        q = query.lower()
        return [v for k, v in self._CORPUS.items() if k in q] or ["(no context found)"]


# ---------- recipes ----------
def recipe_simple() -> Runnable:
    return PromptTemplate("Answer briefly: {question}") | Model() | StrOutputParser()


def recipe_route() -> Runnable:
    math_chain = Lambda(lambda x: f"[math] computing: {x['question']}")
    general = PromptTemplate("Answer: {question}") | Model() | StrOutputParser()
    return Branch([(lambda x: any(c.isdigit() for c in x["question"]), math_chain)], general)


def recipe_fallback() -> Runnable:
    class Flaky(Runnable):
        def invoke(self, x):
            raise RuntimeError("primary down")
    backup = Lambda(lambda x: "served by backup")
    return Flaky().with_fallbacks(backup)


def recipe_parallel() -> Runnable:
    return Parallel({
        "context": Lambda(lambda x: x["question"]) | FakeRetriever(),
        "question": Lambda(lambda x: x["question"]),
    })


def recipe_rag() -> Runnable:
    assemble = Parallel({
        "context": Lambda(lambda x: x["question"]) | FakeRetriever(),
        "question": Lambda(lambda x: x["question"]),
    })
    prompt = Lambda(lambda d: f"Context: {d['context']}\nQuestion: {d['question']}\nAnswer:")
    return assemble | prompt | Model() | StrOutputParser()


RECIPES = {
    "simple": recipe_simple,
    "route": recipe_route,
    "fallback": recipe_fallback,
    "parallel": recipe_parallel,
    "rag": recipe_rag,
}
