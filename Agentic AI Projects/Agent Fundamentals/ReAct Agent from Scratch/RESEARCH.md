# ReAct Agent — Research Notes

> Project #01 · Category: Agent Fundamentals
> Companion to `README.md` (design spec) and `app/agent.py` (implementation) + `app/eval.py` (harness).

## 1. Problem statement

Given a natural-language task and a set of tools, produce a correct, grounded answer by
**interleaving reasoning and acting**. The research question: does explicitly verbalizing reasoning
*between* tool calls (vs. acting directly, or reasoning once up front) improve task success and
reduce hallucination?

## 2. Method — ReAct

ReAct (Yao et al., 2022) structures the policy as a loop over three move types:

- **Thought** `t_i` — free-text reasoning conditioned on the history.
- **Action** `a_i ∈ A` — a tool call from the allowed set `A`.
- **Observation** `o_i` — the environment's response to `a_i`.

The context (scratchpad) at step `i` is the trajectory `x = (task, t_1,a_1,o_1, …, t_{i-1},a_{i-1},o_{i-1})`.
The model samples `t_i` then `a_i`; the environment returns `o_i`; the loop halts when the model emits
`Final Answer` or a budget is hit. Formally the agent is a policy `π(t_i,a_i | x)` interacting with a
deterministic tool environment.

Key property: thoughts act as a *working memory* that is not itself an environment action, letting
the model plan, decompose, and incorporate observations before committing to the next action.

### 2.1 Output grammar (the contract)
```
Thought: <reasoning>
Action: <tool name ∈ A>
Action Input: <tool argument>
Observation: <returned by environment>
...
Final Answer: <answer>
```
`app/agent.py::parse` implements this grammar with regexes and returns a typed step or a parse error.

### 2.2 Control, robustness, and budgets (what makes it research-grade, not a sketch)
- **Bounded format-correction**: on a parse failure the agent re-prompts with a format hint up to
  `parse_retries` times, then stops gracefully (`parse_retries_exhausted`).
- **Tool allowlist**: an action naming a tool ∉ `A` becomes an error *observation*, never a dispatch.
- **Observation truncation** to `max_obs_chars` to bound context growth.
- **Oscillation detection**: identical `(action, input)` repeated `oscillation_window` times halts the
  run (`oscillation`) — prevents the classic ReAct failure of looping on the same query.
- **Step + token budgets**: hard `max_steps`; token usage accumulated in the trace.
- **Groundedness**: the system prompt forbids inventing observations; the Final Answer must derive
  from received observations.

## 3. Implementation

`app/agent.py` is a faithful, from-scratch implementation (no agent framework) exposing:
- `run_react(task, max_steps, parse_retries, max_obs_chars, oscillation_window, tools) -> Trace`
- a structured `Trace`/`Step` dataclass capturing every thought/action/observation, latency, tokens,
  and the stop reason — suitable for trajectory evaluation.
- Real tools from `app/tools.py`: `calculator` (sanitized eval), `run_python` (isolated subprocess),
  `web_search`/`web_fetch` (real HTTP).

Mock mode (no API key) drives a deterministic 2-step trajectory so the loop is observable offline;
with `OPENAI_API_KEY` the real model produces the thoughts/actions.

## 4. Evaluation

`app/eval.py` runs a fixed task suite and reports:

| Metric | Definition |
|---|---|
| `outcome_accuracy` | fraction whose final answer contains the gold substring |
| `tool_accuracy` | fraction where the expected tool was used ≥ once |
| `avg_steps` | mean trajectory length (efficiency) |
| `parse_fail_rate` | parse-error steps / total steps (format robustness) |
| `avg_latency_ms`, token totals | cost/latency profile |

**Reproducibility**: fixed `TASKS`, deterministic mock mode; set a key + `temperature=0` for stable
real runs. Extend `TASKS` with (task, gold, expected_tool) triples for your own benchmark.

**Baselines to compare against** (ablations, left as hooks): (a) *act-only* — remove Thought lines;
(b) *reason-then-act once* — a single up-front plan with no interleaving (≈ Plan-and-Execute, project
#08); (c) *CoT-only* — no tools. ReAct is expected to beat act-only on tasks needing planning and
CoT-only on tasks needing external facts.

## 5. Results (to fill in with a key)

| Mode | outcome_acc | tool_acc | avg_steps | parse_fail_rate |
|---|---|---|---|---|
| mock (offline) | n/a (scripted) | 0.75 | 2.0 | 0.0 |
| real (your key) | _run `python -m app.eval`_ | | | |

Mock numbers verify the harness mechanics only; real numbers measure the model. Record your real
runs here.

## 6. Limitations
- Text-grammar parsing is more brittle than native tool-calling (see project #02, which removes the
  parser entirely); adversarial model output can still slip the regex.
- Single-string tool arguments (no rich typed schemas here — that's #02).
- No long-term memory (projects #14–#19) and single agent only.
- `run_python` uses an OS-process boundary, not a hardened sandbox — for untrusted code use #40.

## 7. References
- Yao, Zhao, Yu, Du, Shafran, Narasimhan, Cao. *ReAct: Synergizing Reasoning and Acting in Language
  Models.* ICLR 2023 / arXiv:2210.03629.
- Wei et al. *Chain-of-Thought Prompting.* NeurIPS 2022 (reasoning baseline).
- Schick et al. *Toolformer.* 2023 (tool use).
- Related projects here: **#02** Function-Calling (native tool API), **#08** Plan-and-Execute
  (reason-then-act baseline), **#10** Reflexion (adds self-reflection memory), **#44** trajectory eval.
