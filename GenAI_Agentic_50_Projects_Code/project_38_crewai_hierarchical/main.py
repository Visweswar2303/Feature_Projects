"""
Project 38 — CrewAI hierarchical process + custom tools.

CrewAI's answer to the supervisor pattern: a MANAGER agent delegates tasks
dynamically (Process.hierarchical). We also add a custom tool so you see how
CrewAI exposes tools to agents. Compare the manager's delegation to your
hand-built LangGraph supervisor (Project 29).

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py "plan a simple 3-day Lisbon itinerary"
"""

import os
import sys

from crewai import Agent, Crew, Process, Task
from crewai.tools import tool
from dotenv import load_dotenv

MANAGER_LLM = "anthropic/claude-opus-5-5"
WORKER_LLM = "anthropic/claude-haiku-5-5"


# ── A custom CrewAI tool ──────────────────────────────────────────────
@tool("distance_estimator")
def distance_estimator(city_a: str, city_b: str) -> str:
    """Roughly estimate travel feasibility between two place names (demo stub)."""
    # A real tool would call a maps API. This demonstrates the tool interface.
    return (f"Estimated travel between {city_a} and {city_b}: walkable if same "
            "district, else ~15-30 min by metro.")


def build_crew() -> Crew:
    planner = Agent(
        role="Trip Planner",
        goal="Design a realistic, enjoyable itinerary",
        backstory="A seasoned travel planner who sequences activities sensibly.",
        llm=WORKER_LLM,
        tools=[distance_estimator],
        verbose=True,
    )
    local = Agent(
        role="Local Expert",
        goal="Add authentic local recommendations and practical tips",
        backstory="A long-time resident who knows the non-touristy spots.",
        llm=WORKER_LLM,
        verbose=True,
    )

    task = Task(
        description="Produce a day-by-day itinerary with timing and local tips. {input}",
        expected_output="A clear day-by-day plan with practical notes.",
    )

    # Process.hierarchical: CrewAI auto-creates a manager (manager_llm) that
    # decides which agent does what — no task.agent assignment needed.
    return Crew(
        agents=[planner, local],
        tasks=[task],
        process=Process.hierarchical,
        manager_llm=MANAGER_LLM,
        verbose=True,
    )


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    prompt = sys.argv[1] if len(sys.argv) > 1 else "plan a 2-day Rome food tour"
    print(f"Hierarchical CrewAI (manager delegates). Request: {prompt!r}\n")
    result = build_crew().kickoff(inputs={"input": prompt})
    print("\n=== FINAL ===\n")
    print(result)


if __name__ == "__main__":
    main()
