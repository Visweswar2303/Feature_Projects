"""CrewAI implementation for the bake-off: researcher -> writer, sequential."""
from crewai import Agent, Crew, Process, Task

LLM = "anthropic/claude-opus-5-5"


def run(topic: str) -> str:
    researcher = Agent(
        role="Researcher", goal=f"Find 5 key facts about: {topic}",
        backstory="A careful fact-finder.", llm=LLM, verbose=False,
    )
    writer = Agent(
        role="Writer", goal="Write a ~120-word cited brief",
        backstory="A crisp explainer.", llm=LLM, verbose=False,
    )
    t1 = Task(description=f"List 5 key facts about: {topic}",
              expected_output="5 bullet facts.", agent=researcher)
    t2 = Task(description="Write a ~120-word brief with a 'Key points:' line.",
              expected_output="A short brief.", agent=writer)
    crew = Crew(agents=[researcher, writer], tasks=[t1, t2],
                process=Process.sequential, verbose=False)
    return str(crew.kickoff())
