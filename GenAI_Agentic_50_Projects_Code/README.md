# GenAI + Agentic AI — 50 Projects (Code)

Runnable code for the 50-project learning ladder. Companion to the guide:
`../GenAI_Agentic_50_Projects.html`.

Each `project_NN_*/` folder is self-contained: `main.py` (or several files),
`requirements.txt`, and a `README.md` explaining what it teaches and how to run it.

## Tiers

| Tier | Projects | Theme |
|------|----------|-------|
| 1 | 01–08 | GenAI Foundations (Claude API direct) |
| 2 | 09–18 | First Agents (ReAct, LangChain, tools, memory) |
| 3 | 19–26 | Agentic RAG & Retrieval |
| 4 | 27–36 | Multi-Agent with LangGraph |
| 5 | 37–44 | Multi-Agent with CrewAI / AutoGen / others |
| 6 | 45–50 | Production Agentic Systems |

## Setup (once)

```bash
# 1. Python 3.11+ and a virtualenv
python -m venv .venv
source .venv/Scripts/activate   # Git Bash on Windows
# (PowerShell: .venv\Scripts\Activate.ps1)

# 2. API key — never hard-code it
export ANTHROPIC_API_KEY="sk-ant-..."   # or put it in a .env file (see .env.example)

# 3. Install per project
cd project_01_hello_claude
pip install -r requirements.txt
python main.py
```

## Model conventions used throughout

- **Default / planning model:** `claude-opus-5-5`
- **Cheap / fast inner-loop model:** `claude-haiku-5-5`
- Current-generation models think adaptively; we don't set `budget_tokens`.
- Secrets come from the environment (`ANTHROPIC_API_KEY`), loaded via `python-dotenv`.

## Notes

- Code is written to be read and learned from — comments explain *why*, not just *what*.
- Later tiers reuse earlier building blocks; follow them in order.
- Anything that executes model-generated code is sandboxed (see Projects 16, 39).
