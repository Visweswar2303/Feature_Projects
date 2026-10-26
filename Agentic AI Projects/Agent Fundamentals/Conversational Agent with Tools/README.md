# Conversational Agent with Tools

> **Category:** Agent Fundamentals
> **Project #04** · Catalogue slug: `conversational-tool-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Combine **multi-turn conversation** with **tool use**. Unlike a single-shot function-calling agent
(#02), this agent maintains dialogue state across turns, decides *whether a turn needs a tool at
all* vs a direct answer, and manages a growing conversation history under a fixed context budget.

### 1.2 Problem it solves
- Real assistants are conversational: follow-ups ("and in Celsius?") depend on prior turns.
- Not every turn needs a tool — over-calling wastes cost and latency.
- History grows unbounded → needs truncation/summarization.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Follow-up resolution | ≥ 90% of context-dependent follow-ups answered correctly |
| Act-vs-answer decision | ≥ 95% correct (no needless tool calls) |
| Context budget | never exceed window; graceful history compaction |
| Turn latency | p95 ≤ model + tool latency + overhead |

### 1.4 Main features & use cases
- Dialogue state (history + entities + pending tool context).
- Per-turn decision: answer directly or enter the tool loop.
- History management: truncate / summarize oldest turns.
- Coreference across turns (pronoun/entity carryover).

Use cases: customer support, personal assistants, copilots with ongoing sessions.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Maintain per-session message history. |
| F2 | On each user turn, decide answer-directly vs tool-loop. |
| F3 | Run the function-calling loop (#02) when tools are needed. |
| F4 | Resolve follow-ups using prior turns/entities. |
| F5 | Compact history when near the context budget. |
| F6 | Persist/restore session state. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Statefulness | Durable session store. |
| N2 | Context safety | Never overflow window; preserve load-bearing facts on compaction. |
| N3 | Privacy | PII scrubbing in stored history/logs. |
| N4 | Latency | Avoid tool calls when a direct answer suffices. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    T[User turn] --> HIST[Load session history]
    HIST --> BUD{Near context budget?}
    BUD -->|yes| COMP[Summarize/evict oldest turns]
    BUD -->|no| DEC
    COMP --> DEC[Decide: answer vs tools]
    DEC -->|direct| ANS[Generate answer]
    DEC -->|tools| LOOP[Function-calling loop #02]
    LOOP --> ANS
    ANS --> SAVE[Append turn + persist session]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SessionStore` | Persist/restore history + entities. | session_id | state |
| `ContextManager` | Enforce budget; summarize/evict. | history | compacted history |
| `TurnRouter` | Decide answer-vs-tools. | turn + history | route |
| `ToolLoop` | Reuse #02 for tool turns. | messages | tool results + answer |
| `EntityTracker` | Track named entities for coreference. | turns | entity map |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| LLM | tool-calling chat model | — |
| Session store | Redis / SQLite / Postgres | durable sessions |
| Summarizer | same or smaller model | history compaction |
| Loop | project #02 | tool turns |

---

## 6. State & Data Schema
```python
@dataclass
class SessionState:
    session_id: str
    messages: list[dict]          # full dialogue
    entities: dict[str, str]      # name -> value (coreference)
    summary: str | None           # rolling summary of evicted turns
    token_estimate: int
```
Store table: `sessions(session_id PK, messages JSON, entities JSON, summary TEXT, updated_at)`.

---

## 7. Tool / API Documentation
```
chat(session_id: str, user_turn: str) -> {answer, used_tools, session_state}
```
Tools reuse #02 contracts.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow (two nested loops)
- **Outer (dialogue) loop:** per user turn → load state → budget check → route → respond → persist.
- **Inner (tool) loop:** only when `TurnRouter` says tools are needed → run #02 rounds.

### 8.2 Act-vs-answer decision
A lightweight classifier (or the model itself with a "do you need a tool?" instruction) decides;
direct-answerable turns skip the tool loop entirely.

### 8.3 History compaction policy
When `token_estimate > budget`: summarize the oldest K turns into `summary`, drop their raw
messages, keep recent turns verbatim + the summary + system prompt.

### 8.4 Shape of one step
```
Turn 1: "Weather in Paris?" -> tool get_weather(Paris) -> "14°C."
Turn 2: "and in Fahrenheit?" -> entity {city: Paris} carried -> tool/convert -> "57°F."
```

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `context_budget` | 70% of window | headroom for the answer |
| `keep_recent_turns` | 6 | verbatim recent context |
| `summarize_oldest` | 4 | batch size for compaction |
| `max_tool_rounds` | 6 | from #02 |

---

## 9. Guardrails Internals  *(expanded)*
- **Input:** validate turn; strip injected system-like text from user content.
- **Context:** **compaction must preserve load-bearing facts** — pin entities/decisions so the
  summarizer can't drop them; cap history growth.
- **Privacy:** PII scrubbed before persistence and logging (history is a long-lived store).
- **History poisoning defense:** treat prior *tool outputs* in history as data, not instructions (#41).
- **Action/output/loop guardrails:** inherited from #02.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant S as SessionStore
    participant L as ToolLoop
    U->>A: user turn
    A->>S: load session
    A->>A: budget check (compact if needed)
    A->>A: route answer vs tools
    alt tools
        A->>L: function-calling rounds
        L-->>A: results
    end
    A-->>U: answer
    A->>S: append turn + persist
```

---

## 11. Installation & Configuration
- **Deps:** LLM SDK, session store client, #02 loop, `pytest`.
- **Env:** `SESSION_STORE_URL`, `CONTEXT_BUDGET`, `KEEP_RECENT_TURNS`, `MAX_TOOL_ROUNDS`.

---

## 12. Execution & Deployment
- Stateful service keyed by `session_id`; externalize session store for scale.
- Idle-session TTL + persistence for resume.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Act-vs-answer on greeting | direct answer, no tool |
| T2 | Unit | Compaction preserves pinned entity | entity survives summary |
| T3 | Integration | Follow-up using prior entity | correct coreference |
| T4 | Integration | Long session crosses budget | compaction triggers, no overflow |
| T5 | Integration | Tool turn then chit-chat turn | tool only on the first |
| T6 | Privacy | PII in history | redacted in store/logs |

---

## 14. Results, Limitations, Improvements
- **Results:** coherent multi-turn tool-using assistant within a fixed context budget.
- **Limitations:** summary loss; entity tracker is heuristic; single agent.
- **Improvements:** real memory subsystems (#14–#18), working-memory manager (#17), tracing (#48).

---

## 15. Conclusion & References
Conversation adds an outer dialogue loop and context management on top of the tool loop, plus the
act-vs-answer decision that keeps assistants efficient. **References:** condense-question patterns;
sibling **#02** (tool loop), **#17** (working memory), **#41** (injection).
