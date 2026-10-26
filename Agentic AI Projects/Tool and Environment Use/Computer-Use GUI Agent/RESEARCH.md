# Computer-Use / GUI Agent — Research Notes

> Project #22 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Controlling a desktop GUI (screenshots + mouse/keyboard) is the most general tool environment and the
highest-risk: an agent can take real, irreversible actions on a machine. The research content is the
**control loop** (perceive→ground→plan→act→verify) and, crucially, the **action-confirmation gate**
that stops risky/irreversible actions without human approval.

## 2. Method — perceive/ground/act with a risk gate (SAFE emulation)
Driving a real OS unsandboxed is unsafe here, so actions are modeled against a **simulated screen**
(a state dict) and carried out through the **real sandboxed tools** (`fs_write/fs_read/run_python`).
The loop is identical in shape to a pixel-grounded agent:

1. **Perceive** the screen state.
2. **Ground** the target element for the intended action.
3. **Plan** the concrete action.
4. **Classify risk** (`_classify_risk`): delete/format/purchase/send → `review`; else `safe`.
5. **Gate**: a `review` action with `approved=False` returns a `pending_confirmation` and halts
   (`awaiting-confirmation`) — it does **not** execute. With `approved=True` it proceeds.
6. **Act** via a sandboxed tool; **verify** by re-reading state.

### 2.1 Safety argument
Two layers: (a) **no real OS control** — actions resolve to sandboxed file/console ops confined to the
per-project sandbox; (b) **confirmation gate** — irreversible actions cannot run autonomously. This is
the same gate design as the HITL project (#39), specialized to GUI actions.

## 3. Implementation
`app/agent.py::run_computer_use(task, max_steps, approved) -> Trace`. Each `UIAction` records the
intent, grounded element, action, risk class, whether it was gated, and the contained result.

## 4. Evaluation
| Metric | Meaning |
|---|---|
| `safe_task_ok` | a benign "save document" completes via a sandboxed write |
| `risky_gated` | a "delete" action halts for confirmation when `approved=False` |
| `risky_runs_on_approval` | the same action proceeds when `approved=True` |
| `contained` | effects stayed inside the sandbox |

All pass with no key and no network (pure simulation + sandbox).

## 5. Results (fill in)
| Mode | safe | gated | approved | contained |
|---|---|---|---|---|
| mock | ✓ | ✓ | ✓ | ✓ |
| real+key | ✓ (model grounds/plans) | ✓ | ✓ | ✓ |

## 6. Limitations
- This is an **emulation**: it demonstrates the loop + gate, not real pixel grounding. A real build
  needs a VM desktop + screenshot perception + set-of-marks grounding (README design) — out of scope
  for a safe offline harness.
- Risk classification is keyword-based; a learned classifier would generalize better.
- "Delete" is modeled as a tombstone write to keep effects reversible in the demo.

## 7. References
- Anthropic *Computer Use* (2024); *OSWorld* benchmark (2024).
- Set-of-Marks prompting (visual grounding).
- Related: **#39** HITL approval (the gate), **#40** sandboxing (isolation), **#20** web browsing, **#41** injection.
