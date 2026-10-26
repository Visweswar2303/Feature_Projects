"""
Project 37 — CrewAI basics: role-based agents & tasks.

A crew of role-defined agents (researcher, writer, editor) executing sequential
tasks. CrewAI's mental model is role/goal/backstory + task — compare it to
LangGraph's state/nodes.

CrewAI talks to Claude via LiteLLM, so the model string is
"anthropic/claude-opus-5-5" and it reads ANTHROPIC_API_KEY from the env.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py "the benefits of strength training for runners"
"""

import os
import sys

from crewai import Agent, Crew, Process, Task
from dotenv import load_dotenv

LLM = "anthropic/claude-opus-5-5"


def build_crew(topic: str) -> Crew:
    researcher = Agent(
        role="Researcher",
        goal=f"Gather accurate, concrete facts about: {topic}",
        backstory="A meticulous analyst who values primary facts over fluff.",
        llm=LLM,
        verbose=True,
    )
    writer = Agent(
        role="Writer",
        goal="Turn research into a clear, engaging 150-word summary",
        backstory="A crisp explainer who writes for a general audience.",
        llm=LLM,
        verbose=True,
    )
    editor = Agent(
        role="Editor",
        goal="Tighten the writing and fix any inaccuracies",
        backstory="A ruthless editor who cuts filler and checks claims.",
        llm=LLM,
        verbose=True,
    )

    research_task = Task(
        description=f"Produce 5 key, verifiable facts about: {topic}",
        expected_output="A bullet list of 5 facts.",
        agent=researcher,
    )
    write_task = Task(
        description="Write a ~150-word summary using the research.",
        expected_output="A single ~150-word paragraph.",
        agent=writer,
    )
    edit_task = Task(
        description="Edit the summary for clarity, concision, and accuracy.",
        expected_output="The final polished summary.",
        agent=editor,
    )

    return Crew(
        agents=[researcher, writer, editor],
        tasks=[research_task, write_task, edit_task],
        process=Process.sequential,   # tasks run in order; outputs chain forward
        verbose=True,
    )


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    topic = sys.argv[1] if len(sys.argv) > 1 else "why sleep improves memory"
    print(f"Running a 3-role CrewAI crew on: {topic!r}\n")
    result = build_crew(topic).kickoff()
    print("\n=== FINAL ===\n")
    print(result)


if __name__ == "__main__":
    main()
