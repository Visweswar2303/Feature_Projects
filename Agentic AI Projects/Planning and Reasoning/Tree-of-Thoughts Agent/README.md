# Tree-of-Thoughts Agent

> **Category:** Planning and Reasoning
> **Project #09** · Catalogue slug: `tree-of-thoughts`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Implement **Tree-of-Thoughts (ToT)** reasoning: instead of a single linear chain, the agent
**generates multiple candidate thoughts at each step, evaluates them, keeps the promising ones,
prunes the rest, and backtracks** when a branch dead-ends. It turns reasoning into a deliberate
search over a tree of partial solutions.

### 1.2 Problem it solves
- Single-chain reasoning commits early and can't recover from a wrong first step.
- Hard problems (planning puzzles, math, constrained generation) need exploration + backtracking.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Solve-rate lift | beat chain-of-thought baseline on the task suite |
| Bounded search | respect breadth/depth/node budgets |
| Effective pruning | discard low-value branches early |
| Backtracking | recover from dead-ends without restart |

### 1.4 Main features & use cases
- Thought generator (propose N next-steps per node).
- State evaluator (score/vote each candidate).
- Search strategy (BFS/DFS/beam) with pruning + backtracking.
- Solution extraction from the best leaf.

Use cases: puzzles (Game of 24, crosswords), constrained planning, multi-step math, careful decisions.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Generate k candidate thoughts from a node. |
| F2 | Evaluate candidates (value score or vote). |
| F3 | Expand via BFS/DFS/beam under a budget. |
| F4 | Prune low-scoring branches. |
| F5 | Backtrack from dead-ends to the best open node. |
| F6 | Detect a solution/goal state and extract the path. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | breadth/depth/node caps to prevent explosion. |
| N2 | Cost | search is token-expensive — track + cap. |
| N3 | Determinism | reproducible with fixed seed/temperature. |
| N4 | Observability | full tree + scores logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    ROOT[Root: problem] --> GEN[Generate k thoughts]
    GEN --> EVAL[Evaluate candidates]
    EVAL --> SEL[Select frontier - beam width]
    SEL --> GOAL{Solution?}
    GOAL -->|yes| EXT[Extract path -> answer]
    GOAL -->|no| DEPTH{Depth/node budget?}
    DEPTH -->|left| GEN
    DEPTH -->|exhausted| BEST[Return best partial]
    EVAL --> PRUNE[Prune low scores]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `ThoughtGenerator` | Propose k next thoughts. | node state | candidates |
| `StateEvaluator` | Score/vote candidates. | candidates | values |
| `SearchController` | BFS/DFS/beam + prune + backtrack. | tree | frontier |
| `GoalDetector` | Recognize a solution. | node | done? |
| `PathExtractor` | Reconstruct best path. | tree | solution |
| `TreeStore` | Hold nodes, scores, parents. | nodes | tree |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| LLM | strong reasoning model | generation + evaluation |
| Search | custom BFS/DFS/beam | over the thought tree |
| Store | in-memory graph (+ optional persist) | tree of nodes |

---

## 6. State & Data Schema
```python
@dataclass
class ThoughtNode:
    id: str
    parent: str | None
    content: str          # the partial reasoning/solution
    depth: int
    value: float          # evaluator score
    status: str           # open|expanded|pruned|solution|dead

@dataclass
class ToTState:
    nodes: dict[str, ThoughtNode]
    frontier: list[str]
    best: str | None
    expansions: int
```

---

## 7. Tool / API Documentation
```
solve(problem, k=4, beam=3, max_depth=6, max_nodes=100, strategy="beam")
    -> {answer, path, tree}
```
(No external tools required; generator/evaluator are LLM calls.)

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow (beam search example)
1. Root = problem statement.
2. For each frontier node: **generate** k candidate thoughts.
3. **Evaluate** every candidate (value score 0–1 or majority vote).
4. **Select** top-`beam` across all candidates as the new frontier; **prune** the rest.
5. If a node is a solution → extract path. If a frontier is empty (all dead) → **backtrack** to the
   best still-open node.
6. Stop on solution, or when `max_depth`/`max_nodes` reached → return best partial.

### 8.2 Evaluation methods
- **Value:** ask the model to rate how promising a partial solution is.
- **Vote:** sample multiple judgments and take the majority (reduces variance).

### 8.3 Shape of one expansion (concrete, Game of 24)
```
node "4 9 10 13" -> candidates: "10-4=6; left 6 9 13", "13-9=4; left 4 4 10", ...
evaluate -> keep top 3 -> expand each -> ... -> leaf "(13-9)*(10-4)=24" => solution
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `k` (branching) | 4 | candidates per node |
| `beam` | 3 | frontier width |
| `max_depth` | 6 | solution path length |
| `max_nodes` | 100 | hard explosion cap |
| eval `samples` | 3 | vote stability |

---

## 9. Guardrails Internals  *(expanded)*
- **Branch-explosion cap:** `max_nodes` + `beam` bound the tree size (ToT is expensive by nature).
- **Scorer-bias guard:** use voting + fixed rubric to reduce evaluator self-preference/variance.
- **Depth/budget limits:** prevent infinite deepening.
- **Cost accounting:** every generate/evaluate call counts; abort if budget exceeded → best partial.
- **Determinism:** fixed seeds for reproducible research runs.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant S as SearchController
    participant G as Generator
    participant E as Evaluator
    U->>S: problem
    loop until solution or budget
        S->>G: expand frontier (k each)
        G-->>S: candidates
        S->>E: evaluate
        E-->>S: scores
        S->>S: select beam + prune / backtrack
    end
    S-->>U: solution path / best partial
```

---

## 11. Installation & Configuration
- **Deps:** LLM SDK, `pytest`; optional graph viz.
- **Env:** `TOT_K`, `TOT_BEAM`, `TOT_MAX_DEPTH`, `TOT_MAX_NODES`, `EVAL_SAMPLES`.

---

## 12. Execution & Deployment
- Batch/offline for hard problems; cache node evaluations; optional tree persistence for analysis.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Generator returns k candidates | k thoughts |
| T2 | Unit | Pruning drops low scores | frontier ≤ beam |
| T3 | Integration | Solvable puzzle | finds solution path |
| T4 | Integration | Dead-end branch | backtracks, still solves |
| T5 | Integration | Node budget hit | returns best partial, bounded |
| T6 | Benchmark | vs CoT baseline | higher solve-rate |

---

## 14. Results, Limitations, Improvements
- **Results:** higher solve-rate on hard multi-step problems via explore+prune+backtrack.
- **Limitations:** expensive (many LLM calls); evaluator quality is the bottleneck.
- **Improvements:** learned value function; MCTS-style selection; hybrid with plan-execute (#08).

---

## 15. Conclusion & References
ToT reframes reasoning as bounded search over a tree of partial solutions, trading cost for the
ability to explore and backtrack. **References:** Yao et al., *Tree of Thoughts* (2023);
sibling **#08** (plan-execute), **#10** (reflexion), **#46** (agent-as-judge evaluator).
