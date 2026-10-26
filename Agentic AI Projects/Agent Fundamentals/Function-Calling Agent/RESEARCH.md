# Function-Calling Agent — Research Notes

> Project #02 · Category: Agent Fundamentals
> Companion to `README.md` (design spec), `app/agent.py` (implementation), `app/eval.py` (harness).

## 1. Problem statement

Given tools described by typed schemas, let a model decide *which* tools to call, with *what
validated arguments*, possibly *in parallel*, and loop until it produces a final answer — without
the brittle free-text parsing of ReAct (#01). Research question: does a structured tool-call
protocol improve reliability (fewer malformed calls, no parse failures) over text-grammar ReAct?

## 2. Method — native function calling

The policy emits, at each round, either a final message or a set of `tool_calls`, each a pair
`(name, arguments)` where `arguments` is JSON conforming to the tool's JSON Schema. The runtime:

1. validates each call's arguments against its schema (`validate_args`);
2. executes valid calls (independent calls are order-free and parallelizable);
3. appends each result as a `tool` message keyed by `tool_call_id`;
4. re-invokes the model; halts when it returns content with no calls.

Formally this is the OpenAI function-calling loop: `messages → (assistant tool_calls) → (tool
results) → … → assistant content`. Validation-before-execution is the key safety invariant;
invalid calls become error results the model can self-correct from rather than crashes.

## 3. Implementation (`app/agent.py`)
- `run_function_calling(task, max_steps, tools) -> Trace` with a structured `Trace`/`ToolCallRecord`.
- `validate_args` — a dependency-free JSON-Schema subset validator (required keys + type checks).
- Parallel-call handling: all `tool_calls` in a round are executed and threaded back by id.
- Guardrails: unknown-tool and invalid-args become error results; **round budget**; **oscillation
  detection** (same multiset of calls repeated → stop); token accounting.
- Real tools from `app/tools.py`. Mock mode calls the first tool once then stops (deterministic).

## 4. Evaluation (`app/eval.py`)

| Metric | Definition |
|---|---|
| `outcome_accuracy` | final answer contains gold substring |
| `call_validity_rate` | schema-valid calls / total calls |
| `call_error_rate` | error results / total calls |
| `avg_rounds` | mean tool-calling rounds (efficiency) |

Run `python -m app.eval`. Reproducible via fixed `TASKS` + deterministic mock; set a key +
`temperature=0` for real runs. **Baseline/ablation**: compare `call_validity_rate` and parse
failures against ReAct (#01) on the same tasks — native calling should show ~1.0 validity and zero
parse failures where ReAct's text grammar can slip.

## 5. Results (fill in with a key)

| Mode | outcome_acc | call_validity | call_error | avg_rounds |
|---|---|---|---|---|
| mock | scripted | — | — | — |
| real | _run eval_ | | | |

## 6. Limitations
- Large tool sets dilute selection and inflate prompt tokens → see the router (#03).
- No long-term memory (#14–#19); single agent.
- The JSON-Schema validator is a pragmatic subset (not full Draft 2020-12).

## 7. References
- OpenAI. *Function calling* (platform docs, 2023–).
- Schick et al. *Toolformer: Language Models Can Teach Themselves to Use Tools.* 2023.
- Yao et al. *ReAct.* 2022 (the text-parsing predecessor, project #01).
- Related: **#03** Tool-Use Router, **#39** HITL approval for risky calls.
