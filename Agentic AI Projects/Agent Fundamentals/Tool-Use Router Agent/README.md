# Tool-Use Router Agent

> **Category:** Agent Fundamentals
> **Project #03** · Catalogue slug: `tool-router-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
When an agent has **dozens or hundreds of tools**, putting every tool spec in the prompt is costly
and degrades selection accuracy. This project builds a **tool router**: it first narrows the full
toolbox down to a small candidate set (via semantic retrieval over tool descriptions and/or a
classifier), then runs a function-calling loop (#02) over only those candidates.

### 1.2 Problem it solves
- Prompt bloat: 200 tool specs = thousands of tokens every call.
- Selection degradation: the model picks worse tools as the list grows.
- Cost/latency: large tool lists inflate every round.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Routing recall | correct tool in candidate set ≥ 97% |
| Routing precision | candidate set ≤ 8 tools typical |
| Token savings | ≥ 70% fewer tool-spec tokens vs full list |
| End-task accuracy | ≥ parity with full-list baseline |

### 1.4 Main features & use cases
- Tool index (embeddings of name+description+examples).
- Router: retrieve top-k candidate tools per user request.
- Optional intent classifier for coarse routing (categories → tool groups).
- Fallback: if the chosen candidate set fails, widen the search.

Use cases: enterprise copilots with huge tool catalogs, MCP aggregators (#26), plugin ecosystems.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Index all tools (embedding of description + usage examples). |
| F2 | On each request, retrieve top-k candidate tools. |
| F3 | Optionally classify intent → restrict to a tool group first. |
| F4 | Run function-calling loop with only candidate specs. |
| F5 | Detect "no suitable tool" and widen/fallback. |
| F6 | Re-route if the model requests a tool outside the candidate set. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Scalability | 1000+ tools indexed; routing ≤ 50ms. |
| N2 | Accuracy | High recall so routing doesn't hide the needed tool. |
| N3 | Cost | Minimize spec tokens per round. |
| N4 | Safety | Disabled/unauthorized tools filtered pre-routing. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    REQ[User request] --> INT[Intent classify - optional]
    INT --> RET[Retrieve top-k tools from tool index]
    TIDX[(Tool index: embeddings)] -. query .-> RET
    RET --> FILT[Filter disabled/unauthorized]
    FILT --> LOOP[Function-calling loop #02 with candidate specs]
    LOOP --> MISS{model wants unlisted tool / no tool fits?}
    MISS -->|yes| WIDEN[Widen k / re-route]
    WIDEN --> RET
    MISS -->|no| DONE[Answer]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `ToolIndexer` | Embed + index tool metadata. | tool registry | vector index |
| `IntentClassifier` | Coarse category routing (optional). | request | tool group(s) |
| `ToolRouter` | Retrieve + filter candidate tools. | request | candidate specs |
| `CandidateLoop` | Reuse #02 loop over candidates. | request, candidates | answer |
| `RerouteController` | Detect miss → widen/re-route. | loop signals | new candidates |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Embeddings | bi-encoder (e.g., sentence-transformers) | tool-description embeddings |
| Vector store | FAISS / HNSW / pgvector | tool index |
| Classifier | small model / zero-shot | optional coarse routing |
| Loop | project #02 | candidate function-calling |

---

## 6. State & Data Schema
```python
@dataclass
class ToolCard:
    name: str
    description: str
    examples: list[str]
    group: str
    enabled: bool
    embedding: list[float]

@dataclass
class RouterState:
    request: str
    k: int
    candidates: list[ToolCard]
    reroutes: int
```

---

## 7. Tool / API Documentation
```
route(request: str, k: int = 6) -> list[ToolSpec]
run(request: str) -> {answer, chosen_tools, trace}
```
Tool index record: `{name, description, examples[], group, enabled, vector}`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. (Optional) classify intent → restrict candidate pool to matching groups.
2. Embed request → retrieve top-k tool cards from the index.
3. Filter out disabled/unauthorized tools.
4. Run the #02 function-calling loop with *only* candidate specs.
5. If the model emits a tool name not in candidates, or signals no tool fits →
   increase `k` / drop intent restriction and re-route (bounded `reroutes`).

### 8.2 Shape of one step
```
request: "convert 100 USD to EUR and email the result to sam"
route → candidates: [currency_convert, send_email, exchange_rate_lookup]
loop: currency_convert(...) → send_email(...) → done
```

### 8.3 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `k` | 6 | small candidate set; raise on reroute |
| `max_reroutes` | 2 | bounded widening |
| retrieval `score_floor` | 0.3 | below → "no tool fits" |

---

## 9. Guardrails Internals  *(expanded)*
- **Pre-routing filter:** disabled, deprecated, or unauthorized tools never enter candidates
  (authorization enforced *before* the model sees them).
- **Routing confidence gate:** if top score < floor → return "no suitable tool" instead of forcing a bad pick.
- **Re-route cap:** prevents infinite widening.
- **Injection:** tool descriptions are trusted content; untrusted tool *output* still handled per #41.
- **Action/output/loop guardrails:** inherited from #02.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant R as Router
    participant I as ToolIndex
    participant L as CandidateLoop
    U->>R: request
    R->>I: embed + top-k
    I-->>R: candidate tools
    R->>R: filter unauthorized
    R->>L: run with candidates
    alt miss
        L-->>R: unlisted tool / no fit
        R->>I: widen k
    else ok
        L-->>U: answer
    end
```

---

## 11. Installation & Configuration
- **Deps:** embeddings model, vector store, #02 loop, `pytest`.
- **Env:** `TOOL_INDEX_PATH`, `ROUTER_K`, `SCORE_FLOOR`, `MAX_REROUTES`.
- **Setup:** build tool index offline → load at startup.

---

## 12. Execution & Deployment
- Index tools at deploy time; hot-reload on tool catalog change.
- Serve routing + loop behind one endpoint.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Retrieval returns needed tool in top-k | recall pass |
| T2 | Unit | Disabled tool filtered | absent from candidates |
| T3 | Integration | Request needing 2 tools | both routed + executed |
| T4 | Integration | No tool fits | "no suitable tool" (not a bad pick) |
| T5 | Integration | Model requests unlisted tool | reroute widens k |
| T6 | Benchmark | Token usage vs full-list baseline | ≥70% spec-token reduction |

---

## 14. Results, Limitations, Improvements
- **Results:** scalable tool use with high recall and big token savings.
- **Limitations:** routing errors hide tools; embeddings may miss rare phrasings.
- **Improvements:** hybrid lexical+dense routing; learned router; MCP dynamic discovery (#26).

---

## 15. Conclusion & References
A router makes large toolboxes tractable by selecting candidates before the function-calling loop,
preserving accuracy while cutting cost. **References:** toolformer/Gorilla-style tool retrieval;
sibling **#02** (loop), **#26** (MCP tools), **#48** (tracing).
