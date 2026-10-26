"""
Project 14 — Plan-and-execute agent.

Separate THINKING from DOING. A strong planner model breaks the goal into steps;
a cheaper/faster executor model runs each step with tools. If a step produces a
surprising result, we re-plan the remaining steps. First explicit MODEL TIERING.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import ast
import operator
import os
import sys

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

PLANNER_MODEL = "claude-opus-5-5"     # stronger: planning/decomposition
EXECUTOR_MODEL = "claude-haiku-5-5"   # cheaper/faster: run individual steps
MAX_REPLANS = 2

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


CALC_TOOL = [{
    "name": "calculator",
    "description": "Evaluate an arithmetic expression.",
    "input_schema": {"type": "object",
                     "properties": {"expression": {"type": "string"}},
                     "required": ["expression"]},
}]


class Plan(BaseModel):
    steps: list[str]


def make_plan(client, goal: str, note: str = "") -> list[str]:
    extra = f"\nReconsider given this result:\n{note}" if note else ""
    resp = client.messages.create(
        model=PLANNER_MODEL, max_tokens=600,
        system="You are a planner. Break the goal into 3-6 concrete, ordered steps.",
        messages=[{"role": "user", "content": f"GOAL: {goal}{extra}\nReturn JSON steps[]."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Plan.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Plan.model_validate_json(raw).steps


def execute_step(client, step: str, context: str) -> str:
    """Executor runs one step, using the calculator tool if needed (manual loop)."""
    messages = [{
        "role": "user",
        "content": f"CONTEXT SO FAR:\n{context}\n\nDO THIS STEP ONLY: {step}",
    }]
    for _ in range(4):
        resp = client.messages.create(
            model=EXECUTOR_MODEL, max_tokens=512, tools=CALC_TOOL, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                try:
                    out = str(_calc(b.input["expression"]))
                except Exception as e:
                    out = f"ERROR: {e}"
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        messages.append({"role": "user", "content": results})
    return "[step did not finish]"


def plan_and_execute(client, goal: str) -> str:
    steps = make_plan(client, goal)
    print(f"   plan: {steps}")
    context, replans = "", 0
    i = 0
    while i < len(steps):
        step = steps[i]
        result = execute_step(client, step, context)
        print(f"   [{i+1}/{len(steps)}] {step}\n        -> {result}")
        context += f"\nStep: {step}\nResult: {result}\n"

        if "ERROR" in result and replans < MAX_REPLANS:
            replans += 1
            print("        ! step failed — re-planning remaining work")
            steps = steps[: i + 1] + make_plan(client, goal, note=result)
        i += 1

    # Final synthesis by the planner model.
    resp = client.messages.create(
        model=PLANNER_MODEL, max_tokens=600,
        system="Synthesize a final answer from the executed steps.",
        messages=[{"role": "user", "content": f"GOAL: {goal}\n\nWORK LOG:\n{context}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Plan-and-execute agent (strong planner + cheap executor).")
    print("Try: 'Compute the total cost of 3 items at $12.50, 2 at $4, plus 8% tax.'\n")
    while True:
        try:
            goal = input("goal > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if goal.lower() in {"quit", "exit", "q"}:
            return
        if not goal:
            continue
        print(f"\nFINAL > {plan_and_execute(client, goal)}\n")


if __name__ == "__main__":
    main()
