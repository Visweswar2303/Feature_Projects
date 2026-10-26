"""AutoGen implementation for the bake-off: assistant + proxy, two turns."""
import os

from autogen import AssistantAgent, UserProxyAgent


def _cfg():
    return {
        "config_list": [{
            "model": "claude-opus-5-5",
            "api_type": "anthropic",
            "api_key": os.environ["ANTHROPIC_API_KEY"],
        }],
        "cache_seed": None,
    }


def run(topic: str) -> str:
    assistant = AssistantAgent(
        "writer", llm_config=_cfg(),
        system_message=("Research the topic (from your knowledge), then write a "
                        "~120-word brief with a 'Key points:' line. End with TERMINATE."),
    )
    proxy = UserProxyAgent(
        "user", human_input_mode="NEVER", max_consecutive_auto_reply=0,
        is_termination_msg=lambda m: True,  # single assistant turn is enough here
        code_execution_config=False,
    )
    proxy.initiate_chat(assistant, message=f"Topic: {topic}")
    # Pull the assistant's last message as the brief.
    history = assistant.chat_messages[proxy]
    for msg in reversed(history):
        if msg.get("role") != "user" and msg.get("content"):
            return msg["content"].replace("TERMINATE", "").strip()
    return "[no output]"
