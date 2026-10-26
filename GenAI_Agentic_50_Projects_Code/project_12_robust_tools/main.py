"""
Project 12 — Robust tools: validation, retries, and graceful failure.

Production-grade tools. We take a flaky "external API" (simulated) and make the
agent survive it: Pydantic-validated inputs, timeouts, retry/backoff, and errors
returned AS DATA the model can recover from — never raw exceptions that kill the
agent.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import random
import sys
import time

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError, field_validator

MODEL = "claude-opus-5-5"
MAX_ITERS = 6


# ── Validated tool inputs ─────────────────────────────────────────────
class ServiceStatusArgs(BaseModel):
    service: str

    @field_validator("service")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("service must not be blank")
        return v.strip()


# ── A flaky external call we must be resilient to ─────────────────────
def _flaky_service_status_api(service: str) -> dict:
    """Simulates a real status API: ~40% transient failure, occasional slowness."""
    roll = random.random()
    if roll < 0.4:
        raise ConnectionError("upstream 503")
    time.sleep(random.choice([0.05, 0.05, 0.4]))
    status = random.choice(["healthy", "degraded", "healthy"])
    return {"service": service, "status": status,
            "error_rate": round(random.uniform(0.0, 5.0), 2)}


def _retry(fn, *, attempts=3, base=0.2, timeout=1.0):
    """Tiny retry+backoff with a per-attempt deadline. Returns result or raises."""
    last = None
    for i in range(attempts):
        start = time.time()
        try:
            result = fn()
            if time.time() - start > timeout:
                raise TimeoutError("exceeded per-call timeout")
            return result
        except (ConnectionError, TimeoutError) as e:
            last = e
            time.sleep(base * (2 ** i) + random.uniform(0, 0.1))
    raise last


def tool_get_service_status(raw_input: dict) -> str:
    """Validate -> call with retry -> return data OR a structured error string."""
    try:
        args = ServiceStatusArgs(**raw_input)
    except ValidationError as e:
        # Bad input: tell the model exactly what was wrong so it can fix the call.
        return f"ERROR(validation): {e.errors()[0]['msg']}"

    try:
        data = _retry(lambda: _flaky_service_status_api(args.service))
    except Exception as e:
        # Transient failure after retries: recoverable error AS DATA.
        return f"ERROR(upstream): {e}. You may retry or tell the user it's unavailable."

    return f"{data['service']}: {data['status']}, error_rate={data['error_rate']}%"


TOOLS = [{
    "name": "get_service_status",
    "description": "Get current status for a Helios service (e.g. api-gateway, "
                   "orders-service). Returns health and error rate.",
    "input_schema": {
        "type": "object",
        "properties": {"service": {"type": "string"}},
        "required": ["service"],
    },
}]


def run_agent(client: anthropic.Anthropic, task: str) -> str:
    messages = [{"role": "user", "content": task}]
    for _ in range(MAX_ITERS):
        resp = client.messages.create(
            model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        results = []
        for block in resp.content:
            if block.type == "tool_use":
                out = tool_get_service_status(block.input)
                print(f"   get_service_status({block.input}) -> {out}")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": out,
                    # mark upstream failures as errors for the model
                    "is_error": out.startswith("ERROR"),
                })
        messages.append({"role": "user", "content": results})
    return "[stopped: MAX_ITERS]"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Resilient service-status agent. The backend fails ~40% of the time on purpose.")
    print("Try: 'What's the status of orders-service and auth-service? Compare them.'\n")
    while True:
        try:
            task = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if task.lower() in {"quit", "exit", "q"}:
            return
        if not task:
            continue
        print(f"\nclaude > {run_agent(client, task)}\n")


if __name__ == "__main__":
    main()
