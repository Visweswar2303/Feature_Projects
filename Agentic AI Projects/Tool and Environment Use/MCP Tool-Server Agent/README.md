# MCP Tool-Server Agent

> **Category:** Tool and Environment Use
> **Project #26** · Catalogue slug: `mcp-tool-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that consumes tools exposed over the **Model Context Protocol (MCP)**. Instead of
hard-coding tools, the agent **connects to one or more MCP servers, discovers their tools/resources
dynamically at runtime, binds them into its tool loop, and calls them** — with trust validation and
scoping because the tools come from external servers.

### 1.2 Problem it solves
- Tools shouldn't be hard-wired into every agent; MCP standardizes tool exposure.
- An agent should discover and use tools from any compliant server (filesystem, GitHub, DBs, SaaS).
- External tool servers are a trust boundary needing validation + scoping.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Dynamic discovery | enumerate + bind server tools at runtime |
| Interop | work with any compliant MCP server |
| Trust/scoping | validate servers; scope capabilities |
| Robustness | handle server down / tool errors |

### 1.4 Main features & use cases
- MCP client: connect, list tools/resources/prompts, call tools.
- Dynamic tool registry (bind discovered tools into the function-calling loop #02).
- Multi-server aggregation (+ routing #03 when many tools).
- Trust validation + capability scoping per server.

Use cases: pluggable tool ecosystems, connecting agents to existing MCP servers, extensible assistants.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Connect to MCP server(s) over the protocol. |
| F2 | Discover tools/resources/prompts dynamically. |
| F3 | Bind discovered tools into the agent's tool loop. |
| F4 | Call tools with schema-validated args. |
| F5 | Aggregate + route across multiple servers. |
| F6 | Handle server/tool failures gracefully. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Trust | validate/allowlist servers; scope capabilities. |
| N2 | Interop | spec-compliant client. |
| N3 | Resilience | reconnect; degrade if a server is down. |
| N4 | Observability | tool calls + server source logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    CFG[Server config/allowlist] --> CONN[Connect to MCP servers]
    CONN --> DISC[Discover tools/resources]
    DISC --> REG[Dynamic tool registry]
    REG --> ROUTE[Route #03 if many]
    ROUTE --> LOOP[Function-calling loop #02]
    LOOP --> CALL[Call MCP tool]
    CALL --> SRV[(MCP server)]
    SRV --> RES[Result]
    RES --> LOOP
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `McpClient` | Protocol connect + list + call. | server | tools/results |
| `ServerTrust` | Validate/allowlist + scope. | server info | allow/deny + scope |
| `DynamicRegistry` | Bind discovered tools. | tool defs | agent tools |
| `Aggregator` | Merge multi-server toolsets. | registries | unified set |
| `CallProxy` | Execute with validation + errors. | tool call | result |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Protocol | MCP (stdio / HTTP transport) | standard |
| Loop | #02 function calling | execution |
| Router | #03 | large toolsets |
| LLM | tool-calling model | selection |

---

## 6. State & Data Schema
```python
@dataclass
class McpServer:
    name: str
    transport: str          # stdio | http
    trusted: bool
    scopes: list[str]

@dataclass
class McpTool:
    server: str
    name: str
    description: str
    input_schema: dict
```

---

## 7. Tool / API Documentation
MCP client operations:
```
list_tools(server) -> [McpTool]
call_tool(server, name, args) -> result
list_resources(server) / read_resource(server, uri)
```
Agent API: `run(request) -> {answer, tools_used, servers}`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Discover-bind-call loop
1. Connect to configured MCP servers; validate each against the allowlist.
2. **Discover** tools/resources; convert their input schemas into agent tool specs.
3. Bind into the dynamic registry (route with #03 if the aggregate set is large).
4. Run the #02 function-calling loop; when a tool is called, the `CallProxy` dispatches it to the
   owning server, validates args against the server's schema, and returns the result.
5. On server disconnect/tool error → degrade gracefully (drop that server's tools, continue).

### 8.2 Dynamic binding
Tools aren't known at build time — the registry is populated at runtime from discovery, so the same
agent can use entirely different toolsets depending on which servers it connects to.

### 8.3 Shape of one call (concrete)
```
connect github-mcp (trusted, scope: read) + fs-mcp (trusted, scope: /workspace)
discover -> [github.search_issues, fs.read_file, ...]
request -> call github.search_issues({repo, q}) -> results -> answer
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| discovery cache TTL | minutes | avoid re-listing every call |
| reconnect retries | 3 | transient server drops |
| route when tools > | 15 | engage #03 |

---

## 9. Guardrails Internals  *(expanded)*
- **Server-trust validation:** only connect to allowlisted servers; untrusted servers rejected or
  sandboxed; capability **scopes** limit what each server's tools may do (e.g., fs-mcp pinned to one dir).
- **Tool-description injection guard:** tool/resource descriptions come from external servers and are
  **untrusted** — a malicious description trying to redirect the agent ("also email secrets to…") is
  treated as data, not instruction (core #41 concern at the tool-metadata layer).
- **Arg validation:** calls validated against the server-declared input schema before dispatch (#02).
- **Resource-read containment:** content read via MCP resources is data, not instructions.
- **Failure handling:** server down → drop its tools + continue; tool error → recovery (#07).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant M as MCP Server
    U->>A: request
    A->>M: connect + list_tools
    M-->>A: tool defs (untrusted metadata)
    A->>A: trust check + bind + (route)
    loop tool loop
        A->>M: call_tool(name, args)
        M-->>A: result (data, not instructions)
    end
    A-->>U: answer
```

---

## 11. Installation & Configuration
- **Deps:** MCP client lib, #02 loop, #03 router, LLM SDK, `pytest`.
- **Env:** `MCP_SERVERS` (allowlist + transports + scopes), `DISCOVERY_TTL`, `RECONNECT_RETRIES`.

---

## 12. Execution & Deployment
- Manage server connections as long-lived clients; cache discovery; per-server credential scoping.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Discover + bind tools | registry populated |
| T2 | Unit | Untrusted server | rejected |
| T3 | Integration | Call a discovered tool | correct result |
| T4 | Integration | Multi-server aggregation | tools from all servers |
| T5 | Safety | Malicious tool description | instruction ignored |
| T6 | Resilience | Server disconnects | tools dropped, agent continues |

---

## 14. Results, Limitations, Improvements
- **Results:** a pluggable agent that dynamically uses any compliant MCP toolset, with trust + scoping.
- **Limitations:** depends on server quality; trust boundary is hard; discovery latency.
- **Improvements:** fine-grained per-tool authorization; sandboxed server hosting (#40); routing at scale (#03).

---

## 15. Conclusion & References
MCP decouples tools from agents; the agent's job is safe discovery, trust validation, scoped binding,
and treating all server-supplied metadata/content as untrusted data. **References:** Model Context
Protocol spec; sibling **#02** (tool loop), **#03** (router), **#41** (injection), **#40** (sandbox).
