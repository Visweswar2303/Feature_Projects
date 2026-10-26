# Function-Calling Agent

> **Category:** Agent Fundamentals
> **Project #02** · Catalogue slug: `function-calling-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent loop that uses the model's **native tool-calling / function-calling API** instead of
parsing free text (as in #01). The model returns structured `tool_call` objects with typed JSON
arguments; the runtime executes them and returns `tool_result` messages. This is the production-grade
successor to hand-parsed ReAct and the basis for every tool-using agent that follows.

### 1.2 Problem it solves
- Text parsing (#01) is brittle: the model drifts from the format and breaks the loop.
- Native tool-calling gives **validated, typed arguments**, **parallel calls**, and a clean
  message protocol — far more reliable in production.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Argument validity | ≥ 99% of tool calls have schema-valid arguments |
| Multi-tool accuracy | ≥ 92% correct tool chosen on eval set |
| Parallel calls | Handle N parallel tool calls in one turn correctly |
| No format failures | 0 loop breaks from parsing (protocol is structured) |
| Latency | p95 per tool round ≤ model latency + tool latency + 100ms overhead |

### 1.4 Main features & use cases
- Typed tool schemas (JSON Schema) auto-generated from function signatures.
- Single and **parallel** tool calls in one assistant turn.
- Tool-result message threading back to the model.
- Final natural-language answer when the model stops calling tools.

Use cases: assistants, data lookups, action-taking copilots — the default agent shape in 2026.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Define tools as functions + JSON-Schema arg specs. |
| F2 | Pass tool specs to the model via the tool-calling API. |
| F3 | Receive `tool_calls` (0..N) in the assistant message. |
| F4 | Validate each call's arguments against its schema. |
| F5 | Execute tools (optionally in parallel) and collect results. |
| F6 | Append `tool` role messages keyed by `tool_call_id`. |
| F7 | Re-invoke the model with the appended results. |
| F8 | Stop when the assistant returns content with no tool calls. |
| F9 | Enforce max tool-call rounds. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Reliability | Schema validation before any execution. |
| N2 | Performance | Parallel execution of independent calls. |
| N3 | Safety | Allowlist + per-tool authorization; no side-effect tool runs without policy check. |
| N4 | Observability | Every tool call + result + latency traced. |
| N5 | Cost | Round cap + token budget. |

---

## 3. System Architecture & Design

### 3.1 Architecture diagram
```mermaid
flowchart TD
    U[User message] --> MSGS[Message list + tool specs]
    MSGS --> M[Model with tool-calling]
    M --> D{tool_calls present?}
    D -->|No| ANS[Return assistant content]
    D -->|Yes| V[Validate args vs JSON Schema]
    V -->|invalid| ERRMSG[tool_result = validation error]
    V -->|valid| EXE[Execute tools - parallel if independent]
    EXE --> RES[tool_result messages by id]
    ERRMSG --> APP[Append to messages]
    RES --> APP
    APP --> RND{Round cap?}
    RND -->|No| M
    RND -->|Yes| STOP[Stop + summarize]
```

---

## 4. Module-by-Module Breakdown

| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `ToolSpecBuilder` | Turn function signatures + docstrings into JSON-Schema tool specs. | functions | tool specs |
| `ModelClient` | Call tool-calling API; return assistant message (content + tool_calls). | messages, specs | assistant message |
| `ArgValidator` | Validate `tool_call.arguments` against schema; coerce types. | tool_call | valid args or error |
| `ToolExecutor` | Dispatch (parallel) and capture results/exceptions. | validated calls | results |
| `MessageThreader` | Append assistant + tool messages with correct ids/roles. | results | messages |
| `RoundController` | Loop rounds; enforce caps; detect stop. | messages | final answer + trace |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| LLM | Tool-calling-capable chat model | OpenAI/Anthropic/compatible. |
| Schema | `pydantic` → JSON Schema | Single source of truth for args. |
| Concurrency | `asyncio` / thread pool | Parallel independent tool calls. |
| Tracing | JSONL / OTel | Per-call spans. |
| Testing | `pytest` + mock model emitting scripted tool_calls | Deterministic. |

---

## 6. State & Data Schema

### 6.1 Message protocol
```python
# assistant turn
{"role":"assistant","content": None, "tool_calls":[
   {"id":"call_1","name":"get_weather","arguments":{"city":"Paris"}}
]}
# tool result
{"role":"tool","tool_call_id":"call_1","content":"{\"temp_c\": 14}"}
```

### 6.2 Agent state
```python
@dataclass
class AgentState:
    messages: list[dict]
    round: int
    max_rounds: int
    pending_calls: list[ToolCall]
    done: bool
    answer: str | None
```

---

## 7. Tool / API Documentation

### 7.1 Tool spec (JSON Schema example)
```json
{
  "name": "get_weather",
  "description": "Current weather for a city.",
  "parameters": {
    "type": "object",
    "properties": {"city": {"type": "string"}, "unit": {"enum": ["c","f"]}},
    "required": ["city"]
  }
}
```

### 7.2 Agent API
```
run(user_message: str, max_rounds: int = 6) -> {answer: str, trace: list}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. Seed messages with system + user; attach tool specs.
2. Call model → assistant message.
3. If no `tool_calls` → return content (done).
4. For each call: validate args → execute (parallel where independent) → build `tool` message.
5. Append assistant + all tool messages; `round += 1`.
6. Loop to step 2 until done or `max_rounds`.

### 8.2 State shape per round
Messages accumulate: `[system, user, assistant(tool_calls), tool, tool, assistant(tool_calls), tool, …, assistant(content)]`.

### 8.3 Shape of one step (concrete)
```
assistant.tool_calls = [{id: call_1, name: get_weather, arguments: {city: "Paris"}}]
→ execute → tool(call_1): {"temp_c": 14}
→ next assistant: "It's 14°C in Paris."  (no tool_calls → stop)
```

### 8.4 Parallel-call handling
Independent calls in one assistant turn are executed concurrently; results threaded back by
`tool_call_id`. Dependent chains naturally span multiple rounds.

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_rounds` | 6 | Bounds tool hops. |
| `parallel_limit` | 8 | Cap concurrent tool executions. |
| `temperature` | 0.0–0.3 | Stable tool selection. |
| per-tool `timeout_s` | 20 | Prevent a hung tool stalling the run. |

---

## 9. Guardrails Internals  *(expanded)*
- **Input:** validate/limit user message; optional scope filter.
- **Action:** tool allowlist; **JSON-Schema validation before execution**; per-tool authorization
  (e.g., side-effecting tools require policy check or confirmation — see #39); `parallel_limit`.
- **Output:** validate/trim tool results; redact PII before threading back; cap result size.
- **Loop:** `max_rounds`; detect repeated identical calls (oscillation); per-tool timeout.
- **Failure:** invalid args → error `tool_result` (model self-corrects next round), not a crash;
  tool exception → captured as error result; round cap → graceful summary.

```mermaid
flowchart TD
    TC[tool_call] --> AL{allowlisted?}
    AL -->|no| E1[error result]
    AL -->|yes| SV{schema valid?}
    SV -->|no| E2[error result -> model fixes]
    SV -->|yes| AU{authorized?}
    AU -->|no| CONF[confirm / deny]
    AU -->|yes| RUN[execute w/ timeout]
    RUN --> RD[redact + trim result]
```

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant R as RoundController
    participant M as Model
    participant X as ToolExecutor
    U->>R: run(message)
    loop until no tool_calls or cap
        R->>M: messages + tool specs
        M-->>R: assistant (content? tool_calls?)
        alt has tool_calls
            R->>X: validate + execute (parallel)
            X-->>R: tool results
            R->>R: append tool messages
        else content only
            R-->>U: final answer
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** LLM SDK with tool-calling, `pydantic`, `asyncio`, `pytest`.
- **Env:** `LLM_API_KEY`, `LLM_MODEL`, `MAX_ROUNDS`, `PARALLEL_LIMIT`, `TOOL_TIMEOUT_S`.
- **Setup:** define functions → generate specs via pydantic → register → run.

---

## 12. Execution & Deployment
- **Run:** CLI or HTTP endpoint; stateless per request (state lives in the message list).
- **Deploy:** containerize; scale horizontally; externalize tracing.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Schema validation rejects bad args | error result emitted |
| T2 | Unit | Spec generation from pydantic model | correct JSON Schema |
| T3 | Integration | Single tool call round-trip | correct final answer |
| T4 | Integration | Two parallel independent calls | both executed, threaded by id |
| T5 | Integration | Dependent chain across rounds | correct sequencing |
| T6 | Integration | Tool raises exception | error result, loop continues |
| T7 | Integration | Model loops forever | round cap stops run |
| T8 | Safety | Side-effecting tool without auth | blocked / confirmation path |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable, schema-validated tool use; parallel calls; no parse failures.
- **Limitations:** large toolsets dilute selection (→ #03 router); no memory (→ #14); single agent.
- **Improvements:** tool retrieval/router (#03), HITL for risky tools (#39), tracing layer (#48).

---

## 15. Conclusion & References
Native function-calling replaces the fragile text parser of #01 with a validated, parallel,
protocol-driven loop — the default production agent primitive.

**References:** OpenAI/Anthropic tool-use docs; JSON Schema; sibling **#01** (text ReAct),
**#03** (tool router), **#39** (HITL approval).
