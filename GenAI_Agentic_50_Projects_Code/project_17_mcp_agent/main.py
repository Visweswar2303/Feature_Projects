"""
Project 17 — Connect real tools via MCP (Model Context Protocol).

Instead of hand-wrapping every tool, connect the agent to an MCP SERVER so tools
are standardized and reusable. This example runs a local stdio MCP server
(the official filesystem server) as a subprocess and drives it with the Python
MCP SDK, letting Claude call its tools through a manual tool-use loop.

Prereqs:
  - Node.js installed (for the filesystem MCP server via npx).
  - pip install -r requirements.txt

Run:
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import asyncio
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = "claude-opus-5-5"

# The directory the filesystem MCP server is allowed to touch. Scope it tightly —
# never hand an MCP server your whole drive.
SANDBOX = Path(__file__).parent / "mcp_sandbox"
SANDBOX.mkdir(exist_ok=True)
(SANDBOX / "todo.txt").write_text("- buy milk\n- read MCP spec\n", encoding="utf-8")

# Launch the official filesystem MCP server over stdio.
SERVER = StdioServerParameters(
    command="npx",
    args=["-y", "@modelcontextprotocol/server-filesystem", str(SANDBOX)],
)


def mcp_tools_to_anthropic(mcp_tools) -> list[dict]:
    """Translate MCP tool definitions into Anthropic tool schemas."""
    return [
        {"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
        for t in mcp_tools
    ]


async def run(task: str) -> str:
    client = anthropic.Anthropic()

    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Discover tools from the server — not hard-coded by us.
            listed = await session.list_tools()
            tools = mcp_tools_to_anthropic(listed.tools)
            print(f"   [MCP server exposes {len(tools)} tools: "
                  f"{', '.join(t['name'] for t in tools)}]")

            messages = [{"role": "user", "content": task}]
            for _ in range(8):
                resp = client.messages.create(
                    model=MODEL, max_tokens=1024, tools=tools, messages=messages
                )
                messages.append({"role": "assistant", "content": resp.content})
                if resp.stop_reason != "tool_use":
                    return "".join(b.text for b in resp.content if b.type == "text")

                results = []
                for b in resp.content:
                    if b.type == "tool_use":
                        print(f"   [call] {b.name}({b.input})")
                        # Execute the tool THROUGH the MCP server.
                        mcp_result = await session.call_tool(b.name, b.input)
                        text = "".join(
                            c.text for c in mcp_result.content if c.type == "text"
                        )
                        results.append({"type": "tool_result",
                                        "tool_use_id": b.id, "content": text})
                messages.append({"role": "user", "content": results})
            return "[stopped: too many steps]"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    print("MCP filesystem agent. The agent uses tools discovered from the server.")
    print("Try: 'List the files in the sandbox and read todo.txt, then add a line "
          "to it saying \"- try project 18\".'\n")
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
        answer = asyncio.run(run(task))
        print(f"\nclaude > {answer}\n")


if __name__ == "__main__":
    main()
