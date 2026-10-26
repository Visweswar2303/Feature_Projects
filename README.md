# Feature Projects — Learn Generative AI & Agentic AI

A hands-on learning resource for anyone who wants to **learn Generative AI and Agentic AI** from the ground up. It's a comprehensive collection of projects, runnable reference code, and documentation — spanning RAG pipelines, multi-agent orchestration, LangChain/LangGraph workflows, fine-tuning, evaluation, and a full enterprise reference application (a Pharma AI Intelligence Platform).

Whether you're starting from "hello LLM" or building production-grade agents, the projects here are structured as a **step-by-step learning ladder** so you can pick up concepts progressively and have working code to study and run at each stage.

**This repo is helpful if you want to:**
- Learn **Generative AI** — prompting, embeddings, RAG, fine-tuning, evaluation, structured output, and multimodal.
- Learn **Agentic AI** — tool use, memory, planning, multi-agent orchestration, autonomy, safety/HITL, and production patterns.
- See **real, runnable code** (not just theory) — 50 progressive projects plus a full reference application.
- Use it as a **study guide, portfolio reference, or prototyping starting point**.

> **Status:** Active. This repository contains working reference code, 100+ project folders across two 50-project ladders, and detailed documentation — all geared toward learning, prototyping, and portfolio reference.

---

## 1. What's in this repository

| Area | Folder | Description |
|---|---|---|
| **Pharma AI reference app** | `services/`, `db/`, `vector-store/`, `scripts/` | A working GenAI backend — FastAPI API, RAG agent, ChromaDB vector store, embeddings, and seed data (the Pharma AI Intelligence Platform, see §5). |
| **GenAI + Agentic 50-project code** | `GenAI_Agentic_50_Projects_Code/` | 50 runnable projects (`project_01` … `project_50`), a learning ladder from "hello Claude" through RAG, LangGraph, multi-agent, and production patterns. |
| **Gen AI Projects** | `Gen AI Projects/` | 50 project specs across 9 categories (RAG, LangChain, Agents & LangGraph, Multi-Agent, Fine-Tuning, Evaluation, Routing, Multimodal, Structured Output). |
| **Agentic AI Projects** | `Agentic AI Projects/` | 50 project specs across 9 categories (Fundamentals, Tool Use, Memory, Planning, Multi-Agent Orchestration, Autonomous, Evaluation, Safety/HITL, Production). |
| **FAQ** | `FAQ/` | Topic-by-topic Q&A (RAG, hybrid search, agents, data security, LLM accuracy, ingestion, FastAPI, embeddings). |
| **Architecture & docs** | `ARCHITECTURE_AND_ALGORITHMS.{md,html,pdf}`, `Project Modules Explanation.md`, `EXTERNAL_TOOLS.md` | Deep-dive design, algorithm, and tooling documentation. |

---

## 2. Technology Stack

| Area | Technology |
|---|---|
| LLM | OpenAI GPT-4 / Claude |
| Agent orchestration | LangGraph |
| Retrieval chains | LangChain (+ community) |
| Multi-agent | LangGraph / CrewAI patterns |
| Tool protocol | MCP (Model Context Protocol) |
| Vector database | ChromaDB |
| Embeddings | OpenAI embeddings, sentence-transformers |
| API backend | FastAPI + Uvicorn + Pydantic |
| Tokenization | tiktoken |
| Testing | pytest |

See `requirements.txt` for exact versions.

---

## 3. Repository layout

```
.
├── README.md
├── requirements.txt
├── .env.example                     # Config template (no secrets committed)
│
├── services/                        # Pharma AI reference backend
│   ├── api/main.py                  # FastAPI backend (routing, endpoints)
│   ├── agents/rag_agent.py          # RAG agent
│   ├── rag/vector_store.py          # ChromaDB retrieval
│   ├── embeddings/embedder.py       # Embedding pipeline
│   └── config.py
├── db/
│   └── seeds/                       # Sample pharmaceutical data for dev
├── vector-store/
│   └── chromadb/                    # ChromaDB collections (generated locally)
├── scripts/
│   ├── build_docs.py
│   └── run_demo.py
│
├── GenAI_Agentic_50_Projects_Code/  # 50 runnable projects (project_01 … project_50)
│   ├── DATA.md
│   └── data/
│
├── Gen AI Projects/                 # 50 GenAI project specs, 9 categories
│   └── 00_MASTER_CATALOGUE.md
├── Agentic AI Projects/             # 50 Agentic project specs, 9 categories
│   └── 00_MASTER_CATALOGUE.md
│
├── FAQ/                             # Topic Q&A docs
└── ARCHITECTURE_AND_ALGORITHMS.*    # Design & algorithm deep-dives
```

> **Note:** Generated artifacts — the ChromaDB vector store (`vector-store/chromadb/`), local databases (`*.db`, `*.sqlite3`), and Python caches — are git-ignored and regenerated at runtime. See `.gitignore`.

---

## 4. The two 50-project ladders

**Gen AI Projects** (50 specs, 9 categories):

| Category | Projects |
|---|---|
| RAG & Knowledge Systems | 10 |
| Agents & LangGraph | 8 |
| Fine-Tuning | 8 |
| LangChain-Centric | 8 |
| Evaluation & LLM-as-Judge | 4 |
| Multi-Agent Systems | 4 |
| Multimodal | 3 |
| Structured Output & Extraction | 3 |
| Routing & Optimization | 2 |

**Agentic AI Projects** (50 specs, 9 categories):

| Category | Projects |
|---|---|
| Agent Fundamentals | 7 |
| Tool and Environment Use | 7 |
| Multi-Agent Orchestration | 7 |
| Memory and State | 6 |
| Planning and Reasoning | 6 |
| Autonomous and Long-Horizon | 5 |
| Safety Guardrails and HITL | 5 |
| Agent Evaluation | 4 |
| Production and Observability | 3 |

The runnable code for a combined ladder lives in **`GenAI_Agentic_50_Projects_Code/`** (`project_01_hello_claude` through `project_50`), progressing from basics → RAG → LangGraph → multi-agent → production.

See each folder's `00_MASTER_CATALOGUE.md` for the full index.

---

## 5. Pharma AI Intelligence Platform (reference app)

The `services/`, `db/`, and `vector-store/` code implements an enterprise-grade GenAI reference application for pharmaceutical operations — research, manufacturing, quality assurance, medical affairs, and enterprise knowledge management.

**Capabilities:**
- Semantic retrieval over drug formulations, SOPs, dossiers, and regulatory documents via ChromaDB.
- A RAG agent that grounds answers in enterprise knowledge (reduces hallucination).
- FastAPI backend exposing the retrieval and agent endpoints.
- Designed with GxP / GMP / CDSCO / FDA compliance considerations in mind.

**Example — regulatory document Q&A:**
```
QA Specialist asks:
  "What are the GMP requirements for a Batch XYZ manufacturing deviation?"

1. RAG      → search ChromaDB for GMP guidelines + deviation SOPs
2. Agent    → combine batch context + regulatory knowledge
3. GPT-4    → generate a grounded, cited answer referencing source documents
```

---

## 6. Getting started

```bash
# 1. Create a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env               # add your API keys (never commit .env)

# 4. Run the demo
python scripts/run_demo.py

# 5. Or start the API
uvicorn services.api.main:app --reload
```

Individual projects under `GenAI_Agentic_50_Projects_Code/` are self-contained — see each `project_NN_*/` folder and `DATA.md`.

---

## 7. Documentation

- **`ARCHITECTURE_AND_ALGORITHMS.md`** — architecture and algorithm deep-dive (also available as HTML and PDF).
- **`Project Modules Explanation.md`** — module-by-module walkthrough.
- **`EXTERNAL_TOOLS.md`** — external tools and integrations.
- **`FAQ/`** — focused Q&A on RAG, hybrid search, agents, security, ingestion, FastAPI, and embeddings.

---

## 8. Compliance & security notes

- **No secrets in code** — all credentials and API keys via environment variables; `.env` is git-ignored.
- **Pharma reference app** — any AI-generated output related to drug safety, dosage, or regulatory compliance is for decision support only and must be reviewed by qualified professionals. It does not replace expert judgment or constitute a certified regulatory submission system.

---

*This repository is a living portfolio of GenAI and Agentic AI work. Contributions, refactors, and new projects are added incrementally.*
