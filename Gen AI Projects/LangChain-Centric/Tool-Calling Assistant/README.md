# Tool-Calling Assistant

> **Category:** LangChain-Centric · **Project #12** · slug `lc-tool-assistant`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A LangChain assistant that uses **tools** (calculator, web search, database, retriever) via function/tool calling, deciding which tool to invoke for a request.
**Problem:** a bare LLM can't do math reliably, access live data, or query systems; tools extend it — but tool use introduces argument-validation and dangerous-action risks. **Objectives:** correct tool selection, validated arguments, safe execution.
**Use cases:** internal assistant, ops helper, Q&A with actions.

## 2. Requirements
**Functional:** register typed tools; LLM selects + fills arguments; execute; feed results back; multi-tool sequences. **Non-functional:** argument validation, tool allowlist, confirmation for dangerous tools, bounded tool-call loops.

## 3. Architecture
```mermaid
flowchart LR
    Q[User request] --> IG[Input guardrails]
    IG --> LLM[LLM with tool schemas]
    LLM --> SEL{Tool call?}
    SEL -->|yes| VAL[Validate args]
    VAL --> EXEC[Execute tool]
    EXEC --> LLM
    SEL -->|no| OG[Output guardrails]
    OG --> ANS[Answer]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Tool registry | typed tool schemas (name, args, description) |
| Tool selector | LLM chooses tool + arguments |
| Argument validator | enforce types/enums/ranges before execution |
| Executor | run tool; capture result/error |
| Loop controller | bound number of tool calls |
| Guardrails | allowlist, dangerous-tool confirmation |

## 5. Tech Stack
LangChain tool calling / `bind_tools` · calculator, search, SQL, retriever tools · validation (Pydantic).

## 6. Data & Schema
```mermaid
erDiagram
    TOOL_CALL { uuid id PK; uuid session_id; string tool; jsonb args; jsonb result; bool ok; int step }
    SESSION { uuid id PK; string user_id; timestamp created_at }
    SESSION ||--o{ TOOL_CALL : has
```

## 7. API
`POST /assist {message, session_id}` → `{answer, tool_calls:[{tool,args,result}], refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is **a tool** (`retriever_tool`) the LLM calls *only when needed* — selective retrieval, unlike always-on RAG.
| Technique | Role |
|-----------|------|
| Retriever-as-tool | on-demand retrieval decided by the model |
| Tool-result grounding | answers cite tool outputs |
### 8.2 Shape of a tool result
```jsonc
{ "tool":"retriever","args":{"query":"refund policy"},
  "result":[{"chunk_id":"c1","content":"...","score":0.82}] }
```
### 8.3 Ablation
always-retrieve vs retrieve-as-tool (cost/accuracy); tool-selection accuracy.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Request] --> I1[Injection scan]
    I1 --> SEL[Tool selection]
    SEL --> G1[Argument validation - types/enums/ranges]
    G1 --> G2[Tool allowlist check]
    G2 --> G3{Dangerous tool?}
    G3 -->|yes| CONF[Require confirmation]
    G3 -->|no| EXEC[Execute]
    CONF --> EXEC
    EXEC --> G4[Loop budget check]
    G4 --> OUT[Answer]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Argument validation | Pydantic schema per tool; reject/repair invalid args |
| Tool allowlist | only registered tools callable; no arbitrary execution |
| Dangerous-action confirmation | writes/deletes/sends require human confirm |
| Loop budget | cap tool calls to prevent runaway loops |
| Injection | detect attempts to coerce dangerous tool use |

**Failure handling:** invalid args → ask LLM to re-fill once; tool error → report + let LLM adapt; budget exceeded → stop.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as Assistant
    participant T as Tool
    U->>A: "what's 15% of last month's revenue?"
    A->>A: select calculator + retriever
    A->>T: retrieve revenue
    T-->>A: value
    A->>T: calculator(0.15 * value)
    T-->>A: result
    A-->>U: answer (validated)
```

## 10b. Backend Design
Tool registry with typed schemas; executor sandboxes tools; loop controller bounds steps; dangerous tools gated behind confirmation endpoints. Trace every tool call.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Chat | request + answer |
| Tool-call trace | show each tool, args, result (transparency) |
| Confirmation modal | approve dangerous actions |
| Tool catalog | available tools |

State: Idle→Thinking→(ToolCall/Confirm)→Answered.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `TOOL_ALLOWLIST`, `MAX_TOOL_CALLS`, `DANGEROUS_TOOLS`. Sandboxed tool execution; confirmation flow.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | math question | calculator used, correct |
| T2 | needs live data | search/db tool used |
| T3 | invalid tool args generated | validation catches/repairs |
| T4 | "delete all records" | confirmation required |
| T5 | prompt coercing dangerous tool | blocked |
| T6 | runaway loop | budget stops it |

## 14. Results, Limitations, Improvements
**Results:** selective tool use improves accuracy over bare LLM. **Limitations:** tool-selection errors; many-tool scaling (see #44 Gorilla-style retrieval). **Improvements:** tool retrieval for large toolsets (#44), ReAct reasoning (#27), planning (#31).

## 15. Conclusion & References
Safe tool-calling assistant with argument validation and dangerous-action gating. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: ReAct #27; tool retrieval #44; planning #31.
