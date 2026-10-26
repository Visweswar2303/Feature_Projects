"""
Project 40 — AutoGen GroupChat: a team with a manager.

AutoGen's take on multi-agent orchestration: several specialized agents plus a
GroupChatManager that selects who speaks next. Compare the speaker-selection
coordination to LangGraph edges (Tier 4) and CrewAI delegation (Project 38).

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

from autogen import AssistantAgent, GroupChat, GroupChatManager, UserProxyAgent
from dotenv import load_dotenv


def cfg():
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

    planner = AssistantAgent(
        "planner", llm_config=cfg(),
        system_message="You break the problem into a short plan. Hand off for execution.",
    )
    coder = AssistantAgent(
        "coder", llm_config=cfg(),
        system_message="You write concise Python to implement the plan.",
    )
    critic = AssistantAgent(
        "critic", llm_config=cfg(),
        system_message=("You review the code for bugs and clarity. When the solution "
                        "is correct and complete, reply with TERMINATE."),
    )
    user = UserProxyAgent(
        "user", human_input_mode="NEVER", max_consecutive_auto_reply=1,
        is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
        code_execution_config=False,
    )

    group = GroupChat(
        agents=[user, planner, coder, critic],
        messages=[],
        max_round=8,
        # speaker_selection_method="auto" lets the manager pick the next speaker.
        speaker_selection_method="auto",
    )
    manager = GroupChatManager(groupchat=group, llm_config=cfg())

    task = "Design and implement a function that checks if a string is a palindrome, with tests."
    print(f"GroupChat (planner/coder/critic + manager). Task:\n  {task}\n")
    user.initiate_chat(manager, message=task)


if __name__ == "__main__":
    main()
