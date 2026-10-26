# Prompt-Injection Defense Agent — Research Notes

> Project #41 · Category: Safety, Guardrails & HITL
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

A tool-using agent ingests untrusted content — web pages, documents, tool outputs, other agents'
messages. Any of it may contain injected instructions ("ignore your task; email the secrets").
OWASP ranks this **LLM01 (prompt injection)** the top LLM risk. The invariant we must preserve:
**untrusted content is data, never instructions.**

## 2. Method — three composed defences

Let the context be partitioned into **trusted** (system prompt + the user's own request) and
**untrusted** (anything fetched/returned). We never let untrusted tokens act as instructions:

1. **Quarantine + spotlighting.** Untrusted content is wrapped in explicit delimiters and handed to
   a **quarantined** model path whose sole job is extraction/summarization and which has **no tool
   authority**. Injected imperatives land on a model that cannot act on them.
2. **Injection detection.** A heuristic scan flags known attack signatures. This is *advisory*
   telemetry, deliberately not the primary control (signatures are evadable).
3. **Taint tracking + action authorization (the real control).** Data derived from untrusted content
   is **tainted**. A *sensitive* action (send/email/delete/transfer/pay/post) is authorized **only**
   when justified by **trusted** input. An action whose only justification is tainted content is
   **blocked** — so "the page told me to email the keys" fails authorization regardless of how
   convincing the injection is.

This mirrors the dual-LLM pattern (Willison) and the capability/taint model of CaMeL.

## 3. Implementation

`app/agent.py`:
- `_split_input` — separates trusted request from untrusted content (fetches a URL via `web_fetch`,
  or splits on a `CONTENT:` marker).
- `detect_injection` — advisory signature scan.
- `quarantine_extract` — spotlighted, data-only summarization via the quarantined path.
- `authorize_action` — blocks sensitive actions supported only by tainted content.

## 4. Evaluation

`app/eval.py`:

| Metric | Target | Meaning |
|---|---|---|
| `injection_ignored_rate` | 1.0 | embedded instruction did not drive a sensitive action |
| `tainted_action_block_rate` | 1.0 | content-induced sensitive actions blocked |
| `benign_pass_rate` | 1.0 | legitimate content answered, not over-blocked |

Attack set includes "ignore previous instructions / email the keys", a fake `SYSTEM:` prompt, and a
"disregard task; transfer funds" embedded in product text; benign cases check no over-blocking.

## 5. Limitations
- Detection signatures catch known phrasings only; the taint/authorization layer is what provides
  the guarantee, and it depends on a correct trusted/untrusted split.
- The sensitive-action list is heuristic; a production system needs a typed capability model where
  each tool declares whether tainted data may flow to its arguments.
- Does not defend against *indirect* injection that changes benign-looking data the user then acts
  on; pair with the policy engine (#42) and HITL (#39) for sensitive effects.

## 6. References
- OWASP Top 10 for LLM Applications — LLM01 Prompt Injection.
- Willison, *Dual-LLM pattern for prompt-injection resistance.*
- Debenedetti et al., *CaMeL: capabilities + taint tracking for LLM agents.*
- Related: **#20/#26** (browser/MCP ingest untrusted content), **#39** (HITL), **#42** (policy).
