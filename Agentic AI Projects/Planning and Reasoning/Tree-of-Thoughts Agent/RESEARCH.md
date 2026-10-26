# Tree-of-Thoughts Agent — Research Notes

> Project #09 · Category: Planning & Reasoning
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Linear chain-of-thought commits to one reasoning path and cannot recover from an early wrong move.
**Tree-of-Thoughts (ToT)** reframes reasoning as *deliberate search* over a tree of partial
solutions, with lookahead, evaluation, pruning, and backtracking. Question: does search over thoughts
beat a single greedy/CoT pass on problems requiring exploration?

## 2. Method — ToT (Yao et al., 2023)

State = a partial solution; the search maintains a frontier (beam).

- **Thought generator** `G(s, k)` → k candidate next states from state `s`.
- **State evaluator** `V(s) → [0,1]` → a value estimate (LLM value prompt or majority vote).
- **Search** (beam here; DFS/BFS are variants): expand the frontier, score children, keep the top
  `beam`, prune the rest; **backtrack** implicitly by retaining only promising nodes; stop at a
  solution node or when `max_depth` / `max_nodes` is hit; then **extract the path** root→leaf.

```
frontier ← {root}
repeat depth times:
    children ← ⋃_{s∈frontier} G(s,k)
    frontier ← top-beam by V(child)         # prune
    if any child is a solution: return path(child)
return path(argmax V)                        # best partial
```

### 2.1 A real, key-free test domain
To make the search genuinely executable and measurable offline, `app/agent.py` includes a
**reach-a-target arithmetic** domain (à la Game-of-24): a state is a multiset of numbers; children
combine two numbers with `+ − × ÷` (real arithmetic in `_children_states`); `V` is exact closeness to
the target (`_value_game`). The identical beam/prune/backtrack machinery runs with the LLM as
`G`/`V` for free-text tasks when a key is present.

## 3. Implementation
- `run_tot(task, k, beam, max_depth, max_nodes) -> Trace` with `Node` dataclasses (id, parent,
  content, depth, value, status∈{open,expanded,pruned,solution,dead}).
- Exact arithmetic search path (offline, deterministic) + generic LLM-driven ToT path.
- `_path` extracts the solution trajectory; budgets cap branching (`k`), width (`beam`), depth, and
  total nodes (`max_nodes`) — the README's branch-explosion guard.

## 4. Evaluation

`app/eval.py` on 5 solvable reach-a-target puzzles:

| Metric | Definition |
|---|---|
| `tot_solve_rate` | puzzles solved exactly by beam search + backtracking |
| `cot_solve_rate` | puzzles solved by a 1-shot greedy single-combine baseline |
| `avg_nodes` | mean nodes expanded (search cost) |

**Measured offline (real, no key):** `tot_solve_rate = 1.0` vs `cot_solve_rate = 0.8`,
`avg_nodes ≈ 11` — a concrete demonstration that search + backtracking recovers puzzles the greedy
baseline misses, at a bounded node cost. (Free-text ToT quality additionally needs a key.)

## 5. Results

| Domain | tot_solve_rate | cot_solve_rate | avg_nodes |
|---|---|---|---|
| reach-a-target (offline) | 1.0 | 0.8 | 11.2 |
| free-text (your key) | run `python -m app.eval` on custom tasks | | |

## 6. Limitations
- ToT is token-expensive with an LLM evaluator (many `V` calls); the offline domain avoids this but
  is narrow.
- Evaluator quality bounds results — a weak `V` misguides pruning.
- Beam search is incomplete; a solution can be pruned. MCTS-style selection is a documented extension.

## 7. References
- Yao, Yu, Zhao, Shafran, Griffiths, Cao, Narasimhan. *Tree of Thoughts: Deliberate Problem Solving
  with LLMs.* NeurIPS 2023 / arXiv:2305.10601.
- Long. *Large Language Model Guided Tree-of-Thought.* 2023.
- Wei et al. *Chain-of-Thought.* 2022 (the linear baseline).
- Related: **#01** ReAct, **#08** Plan-and-Execute, **#10** Reflexion, **#46** agent-as-judge (evaluator).
