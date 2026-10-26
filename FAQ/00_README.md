# FAQ — Pharma AI Intelligence Platform

> **Updated 2026-10-26 · 732 questions across 12 topic files.** For a clickable list of every
> question, see **[`INDEX.md`](INDEX.md)** (the master index, regenerated as the FAQ grows).

Questions and answers about this platform, from general concepts to advanced,
research-level engineering. Every answer is tied to **how it is actually built in
this project** — the code lives in `services/`, `vector-store/`, `db/`, and config
lives in `.env.example` and `requirements.txt`.

## How this FAQ is organized

| File | Topic | Level |
|---|---|---|
| `01_General_Overview.md` | What the platform is, who uses it, why RAG | General |
| `02_RAG_Pipeline.md` | RAG, ChromaDB, chunking, re-ranking, MMR, RAGAS | General → Advanced |
| `03_Keyword_Search_BM25_Hybrid.md` | BM25, keyword vs vector, **hybrid search** | Advanced |
| `04_Agents_and_MultiAgent.md` | LangGraph, CrewAI, **when multi-agent kicks in** | Advanced |
| `05_Data_Security.md` | **Securing data** at rest/in transit, secrets, RBAC, audit | Advanced |
| `06_LLM_Wrong_Answers_and_Fixes.md` | **Wrong/hallucinated answers — detect & fix** | Advanced |
| `07_Data_and_Ingestion.md` | PySpark, SSIS, SQL Server, Oracle, Athena | General → Advanced |
| `08_FastAPI_Backend.md` | API design, async, dependency injection | General → Advanced |
| `09_LLM_and_Embeddings.md` | GPT-4, embeddings, fine-tuning, prompt engineering | General → Advanced |
| `10_Compliance_and_Regulatory.md` | GxP, GMP, CDSCO, FDA, audit reproducibility | Advanced |
| `11_DevOps_MCP_PowerBI.md` | Docker, CI/CD, MCP tools, Power BI reporting | General → Advanced |
| `12_System_Design_Interview.md` | End-to-end design, scaling, hard research Q&A | Research |

## Reading guide

- **New to the project?** Start with `01`, then `02`, then `08`.
- **Preparing for an interview or review?** Read `03`, `04`, `05`, `06`, `12`.
- **Each "Implemented in this project" box** points to the exact file / env var / config
  that realizes the concept, so you can go from the answer to the code in one step.
