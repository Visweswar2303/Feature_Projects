"""
Project 18 — Capstone agent: a personal research assistant.

Combines everything in Tier 2 into ONE single agent:
  - plan subtopics (Project 14)
  - gather with web search/fetch (Project 11)
  - draft, then reflect + revise (Project 13)
  - persist findings to vector memory (Project 15)

Output: a cited research brief. Proves you own the single-agent layer before
going multi-agent in Tier 4.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import json
import os
import sys
from pathlib import Path

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
STORE_DIR = Path(__file__).parent / "brief_memory"
STORE_DIR.mkdir(exist_ok=True)

WEB_TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 5},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3},
]


class Plan(BaseModel):
    subtopics: list[str]


class Critique(BaseModel):
    passed: bool
    issues: list[str]


class ResearchAssistant:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.embedder = SentenceTransformer(EMBED_MODEL)
        self.dim = self.embedder.get_sentence_embedding_dimension()
        self.index = faiss.IndexFlatIP(self.dim)
        self.facts: list[str] = []

    # ── 1. Plan ────────────────────────────────────────────────────
    def plan(self, topic: str) -> list[str]:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=400,
            system="Break the research topic into 3-4 focused subtopics.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\nReturn JSON subtopics[]."}],
            output_config={"format": {"type": "json_schema",
                                      "schema": Plan.model_json_schema()}},
        )
        raw = "".join(b.text for b in resp.content if b.type == "text")
        return Plan.model_validate_json(raw).subtopics

    # ── 2. Gather (web tools) ──────────────────────────────────────
    def gather(self, subtopic: str) -> str:
        messages = [{"role": "user",
                     "content": f"Research this and summarize key facts with sources: {subtopic}"}]
        while True:
            resp = self.client.messages.create(
                model=MODEL, max_tokens=1500,
                system="Use web tools, then give a factual summary with a Sources: list.",
                tools=WEB_TOOLS, messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason == "pause_turn":
                continue
            return "".join(b.text for b in resp.content if b.type == "text")

    # ── 3. Draft ───────────────────────────────────────────────────
    def draft(self, topic: str, findings: str) -> str:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=1500,
            system="Write a concise, well-structured research brief with citations.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nFINDINGS:\n{findings}"}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    # ── 4. Reflect + revise ────────────────────────────────────────
    def refine(self, topic: str, brief: str) -> str:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=400,
            system="Critique the brief for accuracy, completeness, clarity. JSON: passed+issues.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nBRIEF:\n{brief}"}],
            output_config={"format": {"type": "json_schema",
                                      "schema": Critique.model_json_schema()}},
        )
        crit = Critique.model_validate_json(
            "".join(b.text for b in resp.content if b.type == "text"))
        if crit.passed:
            return brief
        print(f"   [refining — issues: {crit.issues}]")
        resp = self.client.messages.create(
            model=MODEL, max_tokens=1500,
            system="Revise the brief to fix every listed issue.",
            messages=[{"role": "user",
                       "content": f"BRIEF:\n{brief}\n\nFIX:\n{chr(10).join(crit.issues)}"}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    # ── 5. Remember ────────────────────────────────────────────────
    def remember(self, topic: str, brief: str):
        fact = f"Researched '{topic}'. Summary: {brief[:300]}"
        vec = self.embedder.encode([fact], normalize_embeddings=True)
        self.index.add(np.asarray(vec, dtype="float32"))
        self.facts.append(fact)
        (STORE_DIR / "facts.json").write_text(json.dumps(self.facts), encoding="utf-8")

    def run(self, topic: str) -> str:
        subs = self.plan(topic)
        print(f"   plan: {subs}")
        findings = ""
        for s in subs:
            print(f"   gathering: {s}")
            findings += f"\n## {s}\n{self.gather(s)}\n"
        brief = self.draft(topic, findings)
        brief = self.refine(topic, brief)
        self.remember(topic, brief)
        return brief


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    assistant = ResearchAssistant()
    print("Personal research assistant (plan + gather + draft + reflect + remember).")
    print("Give it a topic. Try: 'The current state of solid-state batteries.'\n")
    while True:
        try:
            topic = input("topic > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if topic.lower() in {"quit", "exit", "q"}:
            return
        if not topic:
            continue
        print("\n" + "=" * 60)
        print(assistant.run(topic))
        print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
