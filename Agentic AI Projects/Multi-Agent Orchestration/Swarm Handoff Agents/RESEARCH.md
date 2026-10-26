# Swarm / Handoff Agents — Research Notes

> Project #30 · Category: Multi-Agent Orchestration

## 1. Problem statement
A central supervisor (#27) is a bottleneck and single point of failure. Can peer agents route work
among themselves via explicit **handoffs** — emergent, decentralized routing — while staying bounded
and leak-free?

## 2. Method — decentralized handoff
A set of peers `{p_1,…,p_k}`, each with a persona and capability profile. Exactly one peer **owns**
the turn at a time (single-owner invariant). The owner decides `HANDLE` (produce the answer) or
`HANDOFF(p_j)` (transfer ownership + shared context). Routing is emergent: there is no global router;
each peer decides locally from its own capability. This is the OpenAI-Swarm / handoff model.

### 2.1 Guardrails
- **Handoff cap** `max_handoffs`.
- **Ping-pong guard**: a repeated `A→B` / `B→A` transfer forces the current owner to resolve.
- **Single-owner invariant**: ownership moves atomically; stale owners cannot act.
- **Scoped context**: only the task + chain travel on handoff (no broadcast of per-peer data).

## 3. Implementation
`app/agent.py`: `run_swarm(task, max_handoffs) -> Trace` with a handoff chain and per-turn steps.
Peers: `triage` → `billing` / `tech`. Mock mode routes by keyword deterministically; a key lets each
peer decide `HANDLE`/`HANDOFF` in natural language.

## 4. Evaluation
`app/eval.py`: `routing_accuracy` (reached the expected specialist), `resolve_rate`,
`chain_bounded_rate`, over a fixed request set.

| Mode | routing_acc | resolve | chain_bounded |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (key) | | |

**Baseline**: central supervisor (#27) on the same requests — compare routing quality and the
bottleneck/liveness trade-off.

## 5. Limitations
- Emergent routing can misroute or loop (bounded by the guards here).
- Harder to reason about globally than a supervisor.
- Keyword mock routing is a stand-in for real capability-based decisions.

## 6. References
- OpenAI *Swarm*; LangGraph *swarm* / handoff tools.
- Related: **#27** supervisor, **#29** hierarchical teams, **#19** shared memory.
