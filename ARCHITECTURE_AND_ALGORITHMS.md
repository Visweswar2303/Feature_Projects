claud# Pharma AI Intelligence Platform — Architecture & Algorithms Guide

A deep, formula-level reference for the Pharma AI Intelligence Platform: every algorithm explained with its **definition, origin, structure, formula, and the dimensions/options available**, plus how **this** project uses it — with diagrams and direct answers to the 13 core questions at the end.

---

## Legend: what is built vs. what is designed

This repository contains a **working subset** of a larger designed architecture. To keep this document honest (and interview-safe), every component is tagged:

- **`[IMPLEMENTED]`** — real, running code in this repo. A `file:line` citation is given.
- **`[DESIGNED]`** — part of the architecture and documented, but **not yet in code**. Built as the target design; today it is described, not executed.

| Capability | Status |
|---|---|
| FastAPI backend (5 endpoints) | `[IMPLEMENTED]` `services/api/main.py` |
| LangGraph agent (retrieve→validate→answer) | `[IMPLEMENTED]` `services/agents/rag_agent.py` |
| ChromaDB vector store + HNSW | `[IMPLEMENTED]` `services/rag/vector_store.py` |
| Local embeddings (MiniLM, 384-dim) + offline mode | `[IMPLEMENTED]` `services/embeddings/embedder.py` |
| MMR re-ranking | `[IMPLEMENTED]` `vector_store.py:84` |
| Grounding gate + abstention + cite-sources prompt | `[IMPLEMENTED]` `rag_agent.py:39,75` |
| GPT-4 synthesis at temperature 0.1 | `[IMPLEMENTED]` `rag_agent.py:72` |
| Seed dataset (21 pharma docs) | `[IMPLEMENTED]` `db/seeds/pharma_seed.py` |
| BM25 / hybrid search / RRF fusion | `[DESIGNED]` |
| Cross-encoder re-ranking | `[DESIGNED]` |
| RAGAS evaluation | `[DESIGNED]` |
| Semantic caching | `[DESIGNED]` |
| CrewAI multi-agent crews | `[DESIGNED]` |
| MCP servers / tools | `[DESIGNED]` |
| Agent Foundry (Azure AI Foundry) runtime | `[DESIGNED]` |
| RBAC / authorization / audit log | `[DESIGNED]` |
| PySpark / SSIS ingestion | `[DESIGNED]` |
| SQL Server / Oracle / Athena | `[DESIGNED]` |
| Power BI dashboards | `[DESIGNED]` |

---

## 1. Executive overview

The platform answers natural-language questions from pharma staff (R&D, QA, manufacturing, regulatory, medical affairs, sales) by **retrieving** relevant enterprise documents and **grounding** an LLM answer in them — so responses are cited, not hallucinated. The pattern is **Retrieval-Augmented Generation (RAG)** driven by a **LangGraph agent**.

The core request path that exists today:

```
User question ──HTTP──▶ FastAPI /ask ──▶ LangGraph agent
      ┌───────────────────────────────────────────────┐
      │  retrieve → validate (grounding gate) → answer  │
      └───────────────────────────────────────────────┘
                 │                               │
          ChromaDB (vectors)           GPT-4 (temp 0.1)  OR  offline template
```

Everything else (hybrid search, multi-agent crews, MCP tools, RBAC, data pipelines, BI) is the designed extension around this spine.

---

## 2. System architecture

### 2.1 Diagram (Mermaid)

```mermaid
flowchart TD
    U["Enterprise Users<br/>R&D · QA · Mfg · Regulatory · Medical · Sales"]
    U -->|HTTPS| API["FastAPI Backend<br/>/health /ingest /search /ask /drugs"]

    subgraph AUTH["Authorization [DESIGNED]"]
      RBAC["RBAC check<br/>role → allowed collections"]
    end
    API --> RBAC

    subgraph AGENT["LangGraph Agent [IMPLEMENTED]"]
      R["retrieve_node"] --> V["validate_node<br/>grounding gate: distance < 1.5"]
      V --> A["answer_node"]
    end
    RBAC --> R

    R <--> VS["ChromaDB Vector Store<br/>HNSW · 4 collections · 384-dim"]
    A -->|online| LLM["OpenAI GPT-4<br/>temperature = 0.1"]
    A -->|offline| TMP["Templated answer<br/>from top context"]

    subgraph DESIGNED["Designed extensions [DESIGNED]"]
      CREW["CrewAI crews"]
      MCP["MCP servers<br/>ERP · QMS · regulatory tools"]
      FOUNDRY["Agent Foundry (Azure)"]
      RAGAS["RAGAS eval"]
      SQL["SQL Server · Oracle · Athena"]
      SPARK["PySpark · SSIS pipelines"]
      BI["Power BI dashboards"]
    end

    AGENT -.-> CREW
    AGENT -.-> MCP
    AGENT -.-> FOUNDRY
    A -.-> RAGAS
    SPARK -.-> VS
    SQL -.-> API
    VS -.-> BI
```

### 2.2 Diagram (ASCII twin)

```
                    ┌──────────────────────────────────────────┐
                    │              Enterprise Users              │
                    └───────────────────┬──────────────────────┘
                                        │ HTTPS
                    ┌───────────────────▼──────────────────────┐
                    │        FastAPI  [IMPLEMENTED]              │
                    │  /health /ingest /search /ask /drugs       │
                    └───────────────────┬──────────────────────┘
                                        │
                 ┌──────────────────────▼───────────────────┐
                 │   RBAC authorization gate   [DESIGNED]    │
                 │   role ──► allowed collections (filter)   │
                 └──────────────────────┬───────────────────┘
                                        │
   ┌────────────────────────────────────▼────────────────────────────────┐
   │              LangGraph agent   [IMPLEMENTED]                           │
   │   retrieve ──► validate (distance < 1.5?) ──► answer ──► END           │
   └──────┬──────────────────────────────┬──────────────────────┬─────────┘
          │                              │                       │
   ┌──────▼───────┐              ┌───────▼────────┐      ┌───────▼────────┐
   │  ChromaDB    │              │  GPT-4 (0.1)   │      │  Offline        │
   │  HNSW, 384-d │              │  online path   │      │  templated path │
   │  4 colls     │              └────────────────┘      └────────────────┘
   └──────────────┘

   Designed around the spine:  CrewAI · MCP tools · Agent Foundry · RAGAS ·
                               SQL/Oracle/Athena · PySpark/SSIS · Power BI
```

**Narration.** A request enters FastAPI. In the target design an RBAC gate narrows which collections the user may see. The LangGraph agent then **retrieves** candidate chunks from ChromaDB, **validates** that at least one is close enough (the grounding gate), and **answers** — either by calling GPT-4 (online) or returning a templated extract (offline). The dashed boxes are the designed enterprise extensions.

---

## 3. Embeddings

### 3.1 Definition
An **embedding** is a fixed-length vector of floating-point numbers that represents the *meaning* of a piece of text. Texts with similar meaning land close together in the vector space, which is what makes semantic search possible.

### 3.2 Origin
The idea traces to **distributional semantics** ("you shall know a word by the company it keeps," J.R. Firth, 1957). Modern neural embeddings come from **word2vec** (Mikolov et al., Google, 2013), then sentence/document embeddings from **Sentence-BERT** (Reimers & Gurevych, 2019), which fine-tunes BERT with a siamese network so whole sentences can be compared with a cheap cosine similarity.

### 3.3 Structure
A transformer encoder reads the tokens, produces per-token hidden states, and **pools** them (mean-pooling for MiniLM) into one vector. The vector is usually **L2-normalized** so that cosine similarity reduces to a dot product.

### 3.4 Formula (cosine similarity)
For two embedding vectors **a** and **b**:

```
                a · b              Σ aᵢbᵢ
cos(a, b) = ───────────── = ─────────────────────
             ‖a‖ · ‖b‖       √(Σaᵢ²) · √(Σbᵢ²)
```

If both are normalized (‖a‖=‖b‖=1), then `cos(a,b) = a · b` — a plain dot product. That is exactly why the code normalizes: it makes MMR's dot products meaningful.

### 3.5 Dimensions — available options
| Model | Dimension | Where used | Notes |
|---|---|---|---|
| `all-MiniLM-L6-v2` (sentence-transformers) | **384** | **Offline / default, actually built the store** `[IMPLEMENTED]` | ~80 MB, runs locally, no API key |
| `text-embedding-3-small` (OpenAI) | **1536** | Online embed model in config | `OPENAI_EMBED_MODEL` |
| `text-embedding-3-large` (OpenAI) | **3072** | Available upgrade | Higher accuracy, higher cost |
| `FakeEmbedder` (md5 hash) | **256** | Fallback only if model load fails | Not semantic; deterministic |

**Why dimension matters.** More dimensions ≈ more capacity to separate fine-grained meaning, but more storage, slower distance math, and (past a point) diminishing returns. 384-dim MiniLM is the sweet spot for a local demo; 1536/3072 OpenAI dims are for production accuracy. **You cannot mix dimensions in one collection** — the store here is 384-dim throughout, so switching to OpenAI embeddings requires re-ingesting everything.

### 3.6 How this project uses it
`services/embeddings/embedder.py:29` loads `all-MiniLM-L6-v2` with `normalize_embeddings=True` (`:35`). `get_embedder()` (`:74`) picks local/offline vs OpenAI based on `offline_mode` / key presence.

---

## 4. Vector store & semantic search

### 4.1 Definition
A **vector store** indexes embeddings so you can find the nearest vectors to a query vector fast. This project uses **ChromaDB** with an **HNSW** index.

### 4.2 HNSW — origin & structure
**HNSW = Hierarchical Navigable Small World** (Malkov & Yashunin, 2016). It is a multi-layer proximity graph:

- Each vector is a node connected to its near neighbors.
- Upper layers are sparse (long-range "highways"); lower layers are dense (local streets).
- Search starts at the top, greedily hops toward the query, then descends — giving **approximate nearest-neighbor (ANN)** search in roughly `O(log N)` instead of `O(N)` brute force.

```mermaid
flowchart LR
    subgraph L2["Layer 2 (sparse)"]
      a2((A)) --- c2((C))
    end
    subgraph L1["Layer 1"]
      a1((A)) --- b1((B)) --- c1((C)) --- d1((D))
    end
    subgraph L0["Layer 0 (all nodes, dense)"]
      a0((A)) --- b0((B)) --- c0((C)) --- d0((D)) --- e0((E))
    end
    a2 -.descend.-> a1 -.descend.-> a0
```

### 4.3 top_k vs fetch_k
- **`fetch_k` (20)** — how many candidates to pull from the index before re-ranking. A wide net.
- **`top_k` (5)** — how many survive re-ranking and go into the prompt. The final set.

Pulling 20 then trimming to 5 (with MMR) gives the re-ranker room to improve diversity/precision. Set in `services/config.py:19-20`.

### 4.4 Distance
Chroma returns a **distance** (lower = closer). The agent's grounding gate treats `distance < 1.5` as "close enough to trust" (`rag_agent.py:43`).

### 4.5 How this project uses it
`services/rag/vector_store.py:14` opens a `PersistentClient`; 4 collections (`:9`): `drug_formulations`, `sops`, `regulatory_docs`, `enterprise_knowledge`. `search()` (`:43`) pulls `fetch_k` per collection, pools, sorts by distance, then applies MMR.

---

## 5. BM25 & hybrid search `[DESIGNED]`

> Not in code today. This is the planned upgrade for exact-term matching (drug codes, batch IDs, SOP numbers) where pure semantic search can miss literal strings.

### 5.1 Definition
**BM25 (Best Matching 25)** is a bag-of-words ranking function scoring a document by how often the query terms appear in it, dampened by term frequency saturation and document length.

### 5.2 Origin
Developed in the **Okapi** information-retrieval system at **City University London** in the 1980s-90s by **Stephen Robertson** and **Karen Spärck Jones** (building on her 1972 IDF work). "BM25" is the 25th iteration of their best-matching experiments — hence "Okapi BM25."

### 5.3 Structure & formula
For a query `Q = {q₁…qₙ}` and document `D`:

```
                    n                    f(qᵢ, D) · (k₁ + 1)
BM25(D, Q) =  Σ  IDF(qᵢ) · ─────────────────────────────────────────────
                   i=1       f(qᵢ, D) + k₁ · (1 − b + b · |D|/avgdl)

where   IDF(qᵢ) = ln( (N − n(qᵢ) + 0.5) / (n(qᵢ) + 0.5) + 1 )
```

- `f(qᵢ,D)` — term frequency of `qᵢ` in `D`
- `|D|` — document length; `avgdl` — average length across the corpus
- `k₁` (typ. **1.2–2.0**) — term-frequency saturation (how fast extra occurrences stop helping)
- `b` (typ. **0.75**) — length normalization strength (0 = none, 1 = full)
- `N` — total docs; `n(qᵢ)` — docs containing `qᵢ`

### 5.4 Hybrid = BM25 + vectors, fused by RRF
**Reciprocal Rank Fusion** combines two ranked lists without needing comparable scores:

```
RRF(d) = Σ   1 / (k + rankₗ(d)) ,   k ≈ 60
         lists l
```

A document ranked high in *either* list bubbles up. In LangChain this is `EnsembleRetriever([BM25Retriever, vector_retriever], weights=[0.4, 0.6])`.

### 5.5 Why pharma needs it
Semantic search is great for "kidney dosing for metformin" but can fail on exact tokens like `SOP-QA-014`, `BATCH-2026-0417`, or `ICH Q7`. BM25 nails literal matches; the hybrid gets both.

---

## 6. MMR re-ranking `[IMPLEMENTED]`

### 6.1 Definition
**Maximal Marginal Relevance** re-orders candidates to balance **relevance to the query** against **diversity** (avoiding near-duplicate chunks).

### 6.2 Origin
**Carbonell & Goldstein, 1998** ("The Use of MMR, Diversity-Based Reranking…"), originally for summarization and IR.

### 6.3 Formula
Iteratively pick the next document `dᵢ` that maximizes:

```
MMR = argmax [ λ · Sim(dᵢ, Q) − (1 − λ) · max Sim(dᵢ, dⱼ) ]
       dᵢ∈R\S                              dⱼ∈S
```

- `λ` (**mmr_lambda = 0.5**) — 1.0 = pure relevance, 0.0 = pure diversity
- `S` — already-selected set; `R` — candidate pool
- `Sim` — here a **dot product** of normalized embeddings (= cosine)

### 6.4 How this project uses it
`services/rag/vector_store.py:84` `_mmr()` implements exactly this: `score = λ·relevance − (1−λ)·diversity` (`:102`), where `relevance = _dot(query, cand)` and `diversity = max dot(cand, selected)`. Toggle via `RAG_USE_MMR`, tune via `RAG_MMR_LAMBDA`.

---

## 7. Cross-encoder re-ranking `[DESIGNED]`

### 7.1 Bi-encoder vs cross-encoder
- **Bi-encoder** (what embeddings do): encode query and doc **separately**, compare vectors. Fast, approximate.
- **Cross-encoder**: feed **query + doc together** into one transformer that outputs a single relevance score. Much more accurate, much slower — so it's used only to re-rank the top ~20 candidates, not the whole corpus.

```
Bi-encoder:   [query] → vec_q  ;  [doc] → vec_d  ;  score = cos(vec_q, vec_d)
Cross-encoder: [CLS query SEP doc SEP] → transformer → score   (joint attention)
```

### 7.2 Structure & use
Typically a model like `cross-encoder/ms-marco-MiniLM-L-6-v2`. Pipeline: vector search → top 20 → cross-encoder rescoring → top 5. Trades latency for precision; worth it for regulated answers.

---

## 8. RAG pipeline

### 8.1 What RAG is & why a knowledge base
**Retrieval-Augmented Generation** injects retrieved documents into the LLM prompt so the model answers from *your* data instead of its parametric memory. A **knowledge base** is used because:
1. **Grounding** — answers cite real SOPs/dossiers, not hallucinations.
2. **Freshness** — update docs without retraining the model.
3. **Access control** — you can restrict what's retrievable per user.
4. **Compliance** — every answer is traceable to a source ID.

### 8.2 Sequence (Mermaid)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI /ask
    participant G as LangGraph agent
    participant VS as ChromaDB
    participant LLM as GPT-4 (0.1)
    U->>API: POST /ask {question}
    API->>G: ask(question)
    G->>VS: embed(question) → ANN search (fetch_k=20)
    VS-->>G: candidates + distances
    G->>G: MMR re-rank → top_k=5
    G->>G: validate: any distance < 1.5 ?
    alt grounded
        G->>LLM: context + question (cite IDs, temp 0.1)
        LLM-->>G: grounded answer
    else not grounded
        G-->>API: abstention message
    end
    G-->>API: answer + sources
    API-->>U: JSON {answer, grounded, sources}
```

### 8.3 Chunking `[DESIGNED]` detail
Target strategy (FAQ 02): SOPs 300–500 tokens/chunk, literature 800–1000, ~10–15% overlap. The current seed docs are short and ingested whole; chunking activates when real long documents land.

---

## 9. Multi-agent workflows

### 9.1 What exists `[IMPLEMENTED]` — a LangGraph state machine
LangGraph models the agent as a **graph of nodes** sharing a typed state (`AgentState`). Today it is **linear**:

```mermaid
stateDiagram-v2
    [*] --> retrieve
    retrieve --> validate
    validate --> answer
    answer --> [*]
```

- `retrieve_node` → vector search (`rag_agent.py:33`)
- `validate_node` → grounding gate (`:39`)
- `answer_node` → GPT-4 or offline template (`:47`)

### 9.2 The designed multi-agent extension `[DESIGNED]`
Real "multi-agent" means several specialized agents collaborating. Two tools:
- **CrewAI** — a *crew* of role-playing agents (e.g. *Researcher* drafts, *Reviewer* checks compliance, *Writer* formats) that pass work between them. Good for **separation of duties** (draft vs. review), which maps cleanly to GxP's "second-person review."
- **Agent Foundry (Azure AI Foundry)** — a hosted runtime to deploy/scale agents with managed identity.

The designed graph adds a loop and escalation (dashed = designed):

```mermaid
flowchart TD
    R[retrieve] --> V[validate]
    V -->|grounded| A[answer / draft]
    V -->|not grounded| ESC[escalate to human]
    A -.->|RAGAS faithfulness low| R
    A --> REV[reviewer agent]
    REV -.->|reject| R
    REV -->|approve| AUD[audit log]
    AUD --> OUT[respond]
```

### 9.3 When multi-agent is worth it
Multiple domains in one query, draft+review separation, heavy tool orchestration, or long pipelines. A single Q&A does **not** need a crew — the linear graph is correct for it.

---

## 10. LLM control & temperature

### 10.1 What temperature is
When an LLM predicts the next token it produces a score (logit) per candidate. **Temperature `T`** rescales those logits before the softmax turns them into probabilities:

```
                exp(zᵢ / T)
P(tokenᵢ) = ───────────────────
             Σⱼ exp(zⱼ / T)
```

- **T → 0**: the top token dominates → near-deterministic, repeatable (what we want for regulated answers).
- **T = 1**: raw distribution → balanced.
- **T > 1**: flattens the distribution → more random/creative.

### 10.2 How this project uses it
`rag_agent.py:81` hardcodes **`temperature=0.1`** — deliberately low so the same question yields a stable, conservative, source-faithful answer. For GxP you log the model id + temperature so a result is reproducible (FAQ 10).

### 10.3 Other response controls
- **`top_p`** (nucleus sampling) — sample only from the smallest set of tokens whose probability sums to `p`. Often used *instead of* temperature.
- **`max_tokens`** — cap answer length.
- **System prompt** — the strongest practical lever here: *"Answer ONLY from the provided context. Cite source IDs. If insufficient, say so. Remind the user a professional must review."* (`rag_agent.py:75`).
- **Grounding gate** — refuses to answer when retrieval is weak (`:43`).
- **Context selection** — top_k/MMR decide *what the model is even allowed to see*.

**"How do we control the LLM's responses?"** → temperature 0.1 + top_p + max_tokens + a strict system prompt + the grounding gate + controlling the retrieved context. Those are the knobs.

---

## 11. Trust & correctness — how we know the answer is right, and where it's enforced

### 11.1 The controls in code `[IMPLEMENTED]`
1. **Grounding gate** (`rag_agent.py:43`): if no retrieved chunk is within `distance < 1.5`, the agent **abstains** instead of guessing.
2. **Cite-sources system prompt** (`:75`): the model must answer only from context and cite source IDs — making every claim checkable.
3. **Abstention message** (`:49`): explicit "I don't have grounded information" rather than a fabricated answer.
4. **Sources returned** (`ask()` `:114`): the API hands back the source IDs + distances so the caller can verify.

**This is the "fail-safe" property:** when unsure, it declines. That's the single most important safety behavior.

### 11.2 The designed evaluation layer `[DESIGNED]` — RAGAS
**RAGAS** scores a RAG system on four metrics (all 0–1):

| Metric | Question it answers | Intuition |
|---|---|---|
| **Faithfulness** | Is the answer supported by the retrieved context? | fraction of answer claims entailed by context |
| **Answer relevance** | Does the answer address the question? | similarity of generated-question(s) to the original |
| **Context precision** | Are the top contexts actually relevant? | relevant items ranked high |
| **Context recall** | Did we retrieve everything needed? | fraction of ground-truth covered |

Faithfulness roughly:

```
faithfulness = (# answer claims supported by context) / (total answer claims)
```

In the target design, RAGAS runs in CI as a **regression gate** — if a prompt/model change drops faithfulness below a threshold, the build fails.

### 11.3 Where correctness is *restricted* (enforced)
- **Before generation:** retrieval quality + grounding gate (`validate_node`).
- **During generation:** low temperature + strict system prompt.
- **After generation `[DESIGNED]`:** RAGAS faithfulness check, a reviewer agent, PII/output scan, and human sign-off for regulated use.
- **Always:** the disclaimer that a qualified professional must review (baked into the prompt and the README).

---

## 12. MCP vs. APIs

### 12.1 What MCP is `[DESIGNED]`
**MCP = Model Context Protocol** — an open standard (introduced by Anthropic, Nov 2024) that lets an LLM/agent **discover and call tools** through a uniform JSON-RPC interface. An **MCP server** exposes a set of tools (and resources/prompts); an **MCP client** (the model's runtime) lists them and calls them on the model's behalf.

```mermaid
flowchart LR
    LLM["LLM / Agent (MCP client)"] -->|list tools| S1["MCP Server: ERP"]
    LLM -->|call get_batch| S1
    LLM -->|list tools| S2["MCP Server: QMS"]
    LLM -->|call search_regs| S3["MCP Server: Regulatory"]
    S1 --> ERP[(SAP / ERP)]
    S2 --> QMS[(QMS)]
    S3 --> REG[(Reg DB)]
```

### 12.2 Designed MCP servers for this platform
> None are named in the repo yet; these are the designed targets:
`erp-batch` (batch/material lookup), `qms-deviations` (deviation/CAPA records), `regulatory-search` (ICH/FDA/CDSCO guideline retrieval), `lims-results` (lab results). Each wraps an enterprise system as callable tools.

### 12.3 API vs. MCP — the difference
| | **REST API** | **MCP server** |
|---|---|---|
| Caller | Any HTTP client / app | An LLM/agent runtime |
| Interface | Endpoints you design per app | **Standardized** tool list the model auto-discovers |
| Shape | `POST /ask {json}` | `tools/list`, `tools/call` over JSON-RPC |
| Purpose | Serve *your* app | Let *any* MCP-aware model use your tools |
| Example here | FastAPI `/ask` `[IMPLEMENTED]` | `erp-batch` tool `[DESIGNED]` |

**In short:** the FastAPI endpoints are *your app's* front door for humans/apps; MCP servers are a *model's* standardized toolbox. FastAPI is how a user asks; MCP is how the agent reaches into ERP/QMS to fetch facts mid-answer.

### 12.4 How GPT-4 / GitHub Copilot connect to MCP
The model's runtime acts as the MCP client: it calls `tools/list` to see available tools, then `tools/call` when it decides a tool is needed (ReAct-style). **GitHub Copilot** (and GitHub's own MCP server) connect the same way — Copilot can call MCP tools to read repos/issues. So "LLM and GitHub responses connecting to MCP" = both the GPT-4 agent and Copilot act as MCP clients talking to MCP servers; the protocol is identical.

---

## 13. Authorization in the pipeline `[DESIGNED]`

### 13.1 Where authorization is restricted
Authorization is enforced **before retrieval**, not after generation — you must never let a user's answer be synthesized from documents they can't see.

```mermaid
flowchart TD
    U[User + role] --> API[FastAPI]
    API --> AUTHN["Authenticate (JWT/OAuth2)"]
    AUTHN --> AUTHZ["Authorize: role → allowed collections / metadata filter"]
    AUTHZ -->|permitted scope| RET["retrieve (filtered)"]
    AUTHZ -->|denied| REJ["403 / empty scope"]
    RET --> ANS[answer]
```

### 13.2 The layers
1. **Authentication** — who are you (JWT/OAuth2). `[DESIGNED]`
2. **Authorization / RBAC** — your `role` (scientist/QA/regulatory/sales/admin) maps to allowed **collections** and **metadata filters** applied to the Chroma query, so retrieval only returns permitted chunks. `[DESIGNED]`
3. **Secrets** — API keys/DB creds via env vars / vault (Azure Key Vault), never in code. Today: `.env` + `OPENAI_API_KEY` placeholder; `OFFLINE_MODE` avoids needing a key at all.
4. **Audit log** — who asked what, which sources, when. `[DESIGNED]`

**Where do you restrict authorization?** At the gate between FastAPI and retrieval — the metadata filter on the vector query is the enforcement point.

---

## 14. Data storage & security

### 14.1 Where data lives
- **Vectors** `[IMPLEMENTED]` — ChromaDB on local disk at `./vector-store/chromadb` (`chroma.sqlite3` + HNSW segment files), 4 collections, 21 docs today.
- **Structured data** `[DESIGNED]` — SQL Server / Oracle (ERP, QMS, LIMS, batches) and **AWS Athena** for large ad-hoc queries.
- **Documents** `[DESIGNED]` — object storage with extracted text feeding the embedding pipeline.

### 14.2 How it's stored securely
- **Encryption at rest** `[DESIGNED]` — DB TDE, encrypted Chroma volume.
- **Encryption in transit** `[DESIGNED]` — TLS everywhere.
- **Access control** `[DESIGNED]` — RBAC + metadata filters (§13).
- **Secrets** — env/vault, never committed (README §8 enforces "no secrets in code").
- **Audit trail** `[DESIGNED]` — ALCOA+ aligned log (who/what/when/sources).
- **PII handling** `[DESIGNED]` — output scan before returning.

---

## 15. Adding new data to an already-populated pipeline

**Question:** data already exists — how do I add more without breaking it?

### 15.1 The mechanism — idempotent upsert `[IMPLEMENTED]`
`VectorStore.ingest()` (`vector_store.py:21`) calls `col.upsert(ids, documents, embeddings, metadatas)`. `upsert` means:
- **New id** → inserted.
- **Existing id** → **overwritten** (re-embedded). So re-ingesting the same doc updates it; it does not duplicate.

### 15.2 Step-by-step

```mermaid
flowchart LR
    NEW["New/updated doc<br/>{id, collection, text, metadata}"] --> EMB["Embed with SAME model<br/>(must match 384-dim)"]
    EMB --> UP["col.upsert(id, ...)"]
    UP --> IDX["HNSW index updates"]
    IDX --> Q["Immediately searchable"]
```

1. Format the record like `pharma_seed.all_documents()` items: `{id, collection, text, metadata}`.
2. Route to the right collection (`drug_formulations` / `sops` / `regulatory_docs` / `enterprise_knowledge`).
3. **Embed with the same model** that built the store (384-dim MiniLM) — mixing dimensions breaks the collection.
4. `upsert` — new ids add, existing ids replace.
5. Call `POST /ingest`, or `store().ingest(new_docs)`, or re-run `python -m scripts.run_demo`.

### 15.3 Versioning superseded docs `[DESIGNED]`
For regulated content (e.g. a new SOP revision), keep the old chunk with a `status: superseded` + `effective_date` in metadata rather than deleting, so historical answers remain auditable, and filter retrieval to `status: active` by default.

### 15.4 Caveat on the embedding model
If you switch to OpenAI embeddings (1536-dim) you must **re-ingest the entire corpus** — you can't add 1536-dim vectors to a 384-dim collection.

---

## 16. Deployment — where it runs & how the model is triggered

### 16.1 How the model is triggered `[IMPLEMENTED]`
```
POST /ask {question}
  → main.py ask()           (services/api/main.py:63)
  → rag_agent.ask()          (services/agents/rag_agent.py:102)
  → graph.invoke(state)      runs retrieve → validate → answer
  → answer_node: if online & key → OpenAI GPT-4 (temp 0.1); else templated
  → returns {answer, grounded, sources}
```
The LLM call fires **only** in `answer_node`, **only** when grounded, and **only** online — otherwise a deterministic offline template answers. That's the trigger path end to end.

### 16.2 Where it's deployed
- **Today / dev** — runs locally: `uvicorn services.api.main:app`, Chroma on disk, offline mode, no key needed.
- **Documented runtime shape** `[DESIGNED]` — Docker Compose: `api` (FastAPI) + `chromadb` + a SQL database, reverse proxy for TLS.
- **Target cloud** `[DESIGNED]` — the README lists this as an **open decision** (on-prem vs AWS vs hybrid). Agent Foundry (Azure) is the designed hosted agent runtime; AWS Athena is the designed analytics layer.

### 16.3 Config / how to run
```bash
pip install -r requirements.txt
cp .env.example .env            # OFFLINE_MODE=true works with no key
python -m scripts.run_demo      # ingest seed + sample Q&A
uvicorn services.api.main:app --reload   # then open http://localhost:8000/docs
```

---

## 17. End-to-end deployment checklist (what a real rollout needs)

Beyond the code, shipping this for real requires:

```mermaid
flowchart TD
    subgraph BUILD[Build & Config]
      A1[Pin deps / lockfile]
      A2[Dockerfile + docker-compose]
      A3[Env config per environment]
    end
    subgraph SEC[Security & Compliance]
      B1[Secrets in vault, not code]
      B2[TLS, encryption at rest]
      B3[RBAC + authn/authz]
      B4[Audit log ALCOA+]
    end
    subgraph DATA[Data]
      C1[Ingestion pipelines PySpark/SSIS]
      C2[Chunking + metadata schema]
      C3[Backfill + re-index strategy]
    end
    subgraph QUALITY[Quality gates]
      D1[RAGAS eval in CI]
      D2[Regression test set]
      D3[Grounding/abstention tests]
    end
    subgraph OPS[Run & Observe]
      E1[CI/CD GitHub Actions / GitLab]
      E2[Monitoring + LangSmith/LangFuse traces]
      E3[Scaling: uvicorn workers, ANN scaling]
      E4[Rollback plan + model-version pinning]
    end
    subgraph GOV[Governance]
      F1[Human-in-the-loop sign-off]
      F2[Disclaimer + professional review]
      F3[Access reviews]
    end
    BUILD --> SEC --> DATA --> QUALITY --> OPS --> GOV
```

**Priorities for this project specifically:** (1) secrets + RBAC before any real data; (2) a RAGAS regression gate in CI so prompt/model changes can't silently degrade faithfulness; (3) audit logging for GxP; (4) human review on every regulated output; (5) observability (LangSmith) to trace retrieval vs. generation failures.

---

## 18. Appendix

### 18.1 Config defaults (`services/config.py`)
| Setting | Default | Meaning |
|---|---|---|
| `openai_chat_model` | `gpt-4` | synthesis LLM |
| `openai_embed_model` | `text-embedding-3-small` (1536) | online embeddings |
| (offline actual) | `all-MiniLM-L6-v2` (384) | local embeddings that built the store |
| `chroma_persist_dir` | `./vector-store/chromadb` | vector store path |
| `rag_top_k` | 5 | chunks into the prompt |
| `rag_fetch_k` | 20 | candidates before re-rank |
| `rag_use_mmr` | true | enable MMR |
| `rag_mmr_lambda` | 0.5 | relevance↔diversity |
| temperature | **0.1** (hardcoded `rag_agent.py:81`) | low = deterministic |
| grounding threshold | distance < 1.5 (`rag_agent.py:43`) | else abstain |
| `offline_mode` | true | no OpenAI calls |

### 18.2 File map
| File | Role |
|---|---|
| `services/api/main.py` | FastAPI: `/health /ingest /search /ask /drugs/{name}/interactions` |
| `services/agents/rag_agent.py` | LangGraph agent + GPT-4 call |
| `services/rag/vector_store.py` | ChromaDB + MMR |
| `services/embeddings/embedder.py` | Local / Fake / OpenAI embedders |
| `services/config.py` | pydantic-settings config |
| `db/seeds/pharma_seed.py` | 21-doc seed dataset |
| `scripts/run_demo.py` | ingest + demo runner |

### 18.3 Glossary
- **ANN** — approximate nearest neighbor.
- **HNSW** — hierarchical navigable small world (the ANN graph index).
- **RAG** — retrieval-augmented generation.
- **MMR** — maximal marginal relevance (diversity re-rank).
- **BM25** — Okapi best-matching keyword ranking.
- **RRF** — reciprocal rank fusion (combines ranked lists).
- **RAGAS** — RAG Assessment (faithfulness/relevance/precision/recall).
- **MCP** — Model Context Protocol (standard LLM tool interface).
- **RBAC** — role-based access control.
- **GxP / GMP / ALCOA+** — pharma quality/data-integrity standards.

---

### Answers to your 13 questions — quick index
1. **Multi-agent workflows** → §9 · 2. **Secure storage** → §14 · 3. **Where deployed** → §16.2 · 4. **How model is triggered** → §16.1 · 5. **Knowledge base & why** → §8.1 · 6. **Temperature** → §10 · 7. **Control LLM responses** → §10.3 · 8. **Authorization restriction** → §13 · 9. **MCP servers & API vs MCP** → §12 · 10. **LLM/GitHub ↔ MCP** → §12.4 · 11. **Add new data** → §15 · 12. **Trust / where enforced** → §11 · 13. **End-to-end deploy needs** → §17.

> **Disclaimer.** Decision-support only. All AI outputs on drug safety, dosage, or regulatory matters must be reviewed by a qualified professional before use.
