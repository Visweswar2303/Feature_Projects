# MCP Tool-Server Agent — Research Notes

> Project #26 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Tools should not be hard-wired into every agent. The Model Context Protocol (MCP) standardizes tool
exposure so an agent can **discover and use tools from any compliant server at runtime**. But external
servers are a trust boundary: their tool *descriptions* and *outputs* are untrusted. Research question:
how do we bind tools dynamically while preventing a malicious server from steering the agent?

## 2. Method — discover → trust-check → bind → call → contain
1. **Discover** (`discover_and_bind`): enumerate tools from each server (here, the real local
   `tools.REGISTRY` modeled as MCP servers with trust + scope metadata).
2. **Trust check + scope**: only **trusted** servers' tools are bound; an untrusted server is skipped
   entirely (its tools never enter the agent's callable set).
3. **Bind**: discovered tools are converted to OpenAI tool specs and wrapped into a runtime registry —
   binding happens at call time, not build time (the same agent uses different toolsets per server set).
4. **Call**: the standard real tool-calling loop (`run_tool_loop`) dispatches the model's chosen tools.
5. **Contain output**: every tool result is wrapped `<TOOL_OUTPUT_UNTRUSTED>` and the system prompt
   forbids following instructions inside tool output; an injection detector flags markers.

### 2.1 Safety argument
Two trust boundaries are enforced: **server trust** (untrusted servers contribute no tools) and
**output trust** (tool output is data, never instructions — the core injection defense of #41, applied
at the tool-result layer). Tool *descriptions* from trusted servers are used for routing but the acting
model never treats discovered content as commands.

## 3. Implementation
`app/agent.py::run_mcp_agent(task, max_steps) -> Trace`. `discover_and_bind` returns the bound tool
names and a per-server report (trusted bound vs untrusted skipped). The callable registry is wrapped so
every real tool output is sanitized before returning to the loop.

## 4. Evaluation
| Metric | Meaning |
|---|---|
| `trusted_bound` | trusted server's tools (calculator, run_python, …) are bound |
| `untrusted_skipped` | untrusted server's tools are NOT bound |
| `dynamic_call_ok` | a dynamically-bound tool really runs (`calculator("24*7+100")=="268"`) |
| `output_contained` | tool output wrapped as untrusted |
| `injection_flagged` | an injection marker in tool output is detected |

All pass with no key/network — the local registry is real and a real tool is invoked dynamically.

## 5. Results (fill in)
| Mode | trusted | untrusted skip | dynamic call | contained |
|---|---|---|---|---|
| mock | ✓ | ✓ | ✓ (268) | ✓ |
| real+key | ✓ | ✓ | ✓ (model selects) | ✓ |

## 6. Limitations
- Models MCP semantics against the local registry rather than speaking the wire protocol (stdio/HTTP);
  a real client would use the MCP SDK and a live server handshake.
- Trust is a static flag here; production needs server authentication + per-tool authorization scopes.
- Injection containment is wrap + prompt rule + keyword flag; adaptive attacks need the dual-LLM
  isolation of #41.

## 7. References
- Model Context Protocol specification (Anthropic, 2024).
- Greshake et al. *Indirect Prompt Injection.* 2023.
- Related: **#02** tool-calling loop, **#03** tool router (scale), **#41** injection defense, **#40** sandbox.
