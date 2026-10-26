"""
Project 39 — AutoGen: two-agent conversation.

AutoGen's core pattern: an AssistantAgent (the "brain") and a UserProxyAgent
(which can execute code) converse to solve a task. The conversation IS the
protocol: assistant proposes, proxy runs/replies, repeat until TERMINATE.

AutoGen reaches Claude via its Anthropic client config (api_type="anthropic").

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

from autogen import AssistantAgent, UserProxyAgent
from dotenv import load_dotenv

# AutoGen config: one entry per model. api_type "anthropic" uses the Claude API.
def llm_config():
    return {
        "config_list": [{
            "model": "claude-opus-5-5",
            "api_type": "anthropic",
            "api_key": os.environ["ANTHROPIC_API_KEY"],
        }],
        "cache_seed": None,
    }


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    assistant = AssistantAgent(
        name="assistant",
        llm_config=llm_config(),
        system_message=(
            "You are a helpful AI assistant. Solve the task, writing Python when "
            "useful. When the task is fully done, reply with the word TERMINATE."
        ),
    )

    # The UserProxyAgent can execute code the assistant writes, in a local dir.
    # human_input_mode="NEVER" makes it fully autonomous for the demo.
    user_proxy = UserProxyAgent(
        name="user_proxy",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=5,
        is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
        code_execution_config={"work_dir": "coding", "use_docker": False},
    )

    task = (
        "Compute the first 10 Fibonacci numbers and their sum using Python, "
        "then report the result."
    )
    print(f"Two-agent AutoGen chat. Task:\n  {task}\n")
    user_proxy.initiate_chat(assistant, message=task)


if __name__ == "__main__":
    main()
