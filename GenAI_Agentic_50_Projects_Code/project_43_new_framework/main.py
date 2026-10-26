"""
Project 43 — Explore a newer framework (Pydantic-AI).

The skill is learning a NEW agent framework fast by mapping it onto concepts you
already own (agent, tools, structured output, run loop). Here we port the
research-brief task to Pydantic-AI — a lightweight, type-first agent framework
with first-class Claude support and structured results.

Mapping to what you know:
  - Agent(...)                 ~ your system prompt + model
  - @agent.tool                ~ a tool (Projects 8-12)
  - result_type=BriefModel     ~ structured output (Project 4)
  - agent.run_sync(prompt)     ~ the run loop

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py "how tides are caused"
"""

import os
import sys

from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent


# Structured result — the framework validates the model's output into this.
class Brief(BaseModel):
    summary: str
    key_points: list[str]


# Pydantic-AI model string for Claude: "anthropic:claude-opus-5-5".
agent = Agent(
    "anthropic:claude-opus-5-5",
    output_type=Brief,
    system_prompt=("Research the user's topic from your knowledge and return a short "
                   "summary plus 3-5 key points."),
)


# A tool, mapped from the concept you learned in Tier 2. Pydantic-AI handles the
# tool-call loop for you (like LangChain's AgentExecutor).
@agent.tool_plain
def word_budget(target_words: int) -> str:
    """Return guidance on how long the summary should be."""
    return f"Keep the summary around {target_words} words."


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    topic = sys.argv[1] if len(sys.argv) > 1 else "why the sky is blue"
    print(f"Pydantic-AI research agent. Topic: {topic!r}\n")

    result = agent.run_sync(f"Topic: {topic}. Aim for ~100 words.")
    brief: Brief = result.output
    print(f"SUMMARY:\n{brief.summary}\n")
    print("KEY POINTS:")
    for kp in brief.key_points:
        print(f"  - {kp}")


if __name__ == "__main__":
    main()
