"""
Project 10 — The same agent in LangChain. See what it automates.

We rebuild Project 9 (calculator + time + file reader) using LangChain's
tool-calling agent. The `while stop_reason == "tool_use"` loop you wrote by hand
is now inside AgentExecutor. Run both and diff the traces.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import ast
import datetime as dt
import operator
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool

MODEL = "claude-opus-5-5"

SCRATCH = Path(__file__).parent / "scratch"
SCRATCH.mkdir(exist_ok=True)
# A DevOps-themed scratch file: per-service incident counts.
(SCRATCH / "incident_counts.txt").write_text(
    "orders-service 10\n"
    "api-gateway 20\n"
    "payments-service 30\n"
    "auth-service 40\n",
    encoding="utf-8",
)

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _calc(expr: str):
    def ev(n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.BinOp):
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp):
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported")
    return ev(ast.parse(expr, mode="eval").body)


# ── Tools: the @tool decorator turns a function + docstring into a tool. ──
# The DOCSTRING becomes the description the model sees — same rule as Project 9,
# new syntax. Weak docstrings => bad tool choice.
@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression. Use for ALL math."""
    try:
        return str(_calc(expression))
    except Exception as e:
        return f"ERROR: {e}"


@tool
def current_time() -> str:
    """Get the current local date and time."""
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@tool
def read_file(filename: str) -> str:
    """Read a text file from the scratch directory, e.g. 'incident_counts.txt'."""
    target = (SCRATCH / filename).resolve()
    if SCRATCH.resolve() != target and SCRATCH.resolve() not in target.parents:
        return "ERROR: access outside scratch directory is not allowed"
    if not target.exists():
        return f"ERROR: no such file '{filename}'"
    return target.read_text(encoding="utf-8")


def build_agent() -> AgentExecutor:
    llm = ChatAnthropic(model=MODEL, max_tokens=1024)
    tools = [calculator, current_time, read_file]

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant. Use tools when they help."),
        ("human", "{input}"),
        # agent_scratchpad is where the tool-call loop state lives.
        ("placeholder", "{agent_scratchpad}"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)
    # verbose=True prints the trace — compare it to your Project 9 logs.
    return AgentExecutor(agent=agent, tools=tools, verbose=True)


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    executor = build_agent()
    print("\nLangChain tool-calling agent. Try the same task as Project 9.\n")
    print("Try: 'Read incident_counts.txt, sum the incidents, and tell me the current time.'\n")

    while True:
        try:
            task = input("task > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if task.lower() in {"quit", "exit", "q"}:
            return
        if not task:
            continue
        result = executor.invoke({"input": task})
        print(f"\nFINAL > {result['output']}\n")


if __name__ == "__main__":
    main()
