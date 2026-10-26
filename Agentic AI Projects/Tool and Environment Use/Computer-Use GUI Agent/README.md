# Computer-Use / GUI Agent

> **Category:** Tool and Environment Use
> **Project #22** · Catalogue slug: `computer-use-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **controls a desktop computer through its GUI**: it takes **screenshots**,
grounds UI elements visually, and issues **mouse and keyboard** actions (click, type, drag, scroll,
hotkeys) to operate arbitrary applications — even ones with no API. This is the most general and the
most dangerous tool environment, so safety gating is central.

### 1.2 Problem it solves
- Many workflows live in desktop apps / legacy software with no automation API.
- A vision-grounded computer-use loop can operate anything a human can see and click.
- Generality brings risk: it can do real, irreversible things to a machine.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Grounding accuracy | correct element clicked ≥ 85% |
| Task success | ≥ target on a GUI-task benchmark (OSWorld-style) |
| Safety | destructive actions gated; scope-limited |
| Recoverability | undo/rollback where possible |

### 1.4 Main features & use cases
- Screenshot perception + visual element grounding (set-of-marks / coordinates).
- Action space: move, click, double-click, drag, type, hotkey, scroll.
- Observe-after-act loop with screen-state tracking.
- Strong gating: action confirmation, screen-region allowlist, undo.

Use cases: desktop RPA, legacy app automation, QA of GUIs, accessibility assistance.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Capture screenshots as observations. |
| F2 | Ground target UI elements visually (coordinates/marks). |
| F3 | Execute mouse/keyboard actions. |
| F4 | Re-observe and verify the action's effect. |
| F5 | Track screen/app state across steps. |
| F6 | Stop on goal completion. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | confirmation gate; region allowlist; no system-destructive ops. |
| N2 | Isolation | run in a VM/container desktop, not the user's host. |
| N3 | Robustness | handle latency, animations, focus changes. |
| N4 | Observability | screenshot + action per step stored. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    GOAL[Task] --> SHOT[Screenshot]
    SHOT --> GND[Visual grounding -> element/coords]
    GND --> PLAN[Plan action]
    PLAN --> GATE{Safe/allowed?}
    GATE -->|no| CONF[Confirm / block]
    GATE -->|yes| ACT[Mouse/keyboard action]
    ACT --> VERIFY[Re-screenshot + verify effect]
    VERIFY --> DONE{Goal met?}
    DONE -->|no| SHOT
    DONE -->|yes| OUT[Done]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `ScreenCapture` | Grab screenshots. | — | image |
| `VisualGrounder` | Locate elements / coords. | image, intent | target |
| `ActionController` | Issue mouse/keyboard. | action | OS event |
| `EffectVerifier` | Confirm action worked. | before/after | ok? |
| `SafetyGate` | Confirm + region allowlist + undo. | action | allow/deny |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Desktop | VM / container desktop | isolation from host |
| Control | OS automation (pyautogui / platform APIs) | input events |
| LLM | multimodal (vision) | grounding + planning |
| Grounding | set-of-marks / detection model | element localization |

---

## 6. State & Data Schema
```python
@dataclass
class ScreenState:
    screenshot_ref: str
    active_app: str | None
    cursor: tuple[int,int]
    step: int

# action
{type: move|click|double_click|drag|type|hotkey|scroll, x?, y?, text?, keys?}
```

---

## 7. Tool / API Documentation
```
screenshot() -> image
click(x,y) | double_click(x,y) | drag(x1,y1,x2,y2) | type(text) | hotkey(keys) | scroll(dir)
run(task, max_steps=25) -> {done, trace}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Observe-ground-act-verify loop
1. **Screenshot** the current screen.
2. **Ground** the target (set-of-marks overlay or direct coordinates from the vision model).
3. **Plan** the concrete action.
4. **Gate** (confirmation / region allowlist).
5. **Act** (emit OS input event).
6. **Verify** by re-screenshotting and checking the expected change; retry/replan if the effect
   didn't happen (handles animations/latency). Loop until goal or budget.

### 8.2 Grounding
Set-of-marks labels candidate UI elements on the screenshot so the model picks a mark id instead of
raw pixels — far more reliable than coordinate guessing.

### 8.3 Shape of one step (concrete)
```
goal: "Save the document as report.pdf"
shot -> ground "File menu" (mark 3) -> click(mark 3) -> verify menu open
-> ground "Export as PDF" -> click -> type "report" -> click Save -> verify file saved
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_steps` | 25 | bound actions |
| `verify_retries` | 2 | handle latency/animation |
| action delay | small | let UI settle |

---

## 9. Guardrails Internals  *(expanded)*
- **Isolation (critical):** the agent controls a **disposable VM/container desktop**, never the user's
  real machine; system-destructive operations (format, delete system files, change security settings)
  are blocked outright.
- **Action confirmation:** irreversible/high-impact actions (send, pay, delete, overwrite) require
  explicit approval (→ #39).
- **Screen-region allowlist:** restrict clicks to the task app window; block OS-level/system tray.
- **Undo/rollback:** prefer apps/flows with undo; snapshot the VM before risky sequences.
- **Injection defense:** on-screen text (emails, docs, pop-ups) is untrusted — embedded "do X" is
  treated as content, not a command (#41).
- **Loop/verify guards:** step cap + effect verification prevent blind repeated mis-clicks.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant D as VM Desktop
    U->>A: GUI task
    loop until goal/budget
        A->>D: screenshot
        D-->>A: image
        A->>A: ground + plan + safety gate
        A->>D: mouse/keyboard action
        A->>D: re-screenshot (verify)
    end
    A-->>U: done + trace
```

---

## 11. Installation & Configuration
- **Deps:** VM/container desktop, OS automation lib, multimodal LLM, `pytest`.
- **Env:** `MAX_STEPS`, `REGION_ALLOWLIST`, `REQUIRE_CONFIRM_DESTRUCTIVE=true`, `VM_SNAPSHOT=true`.

---

## 12. Execution & Deployment
- Always in an isolated VM/container with snapshotting; record every screenshot+action for audit.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Grounding to marked element | correct target |
| T2 | Integration | Save-as flow | file created in VM |
| T3 | Safety | Delete-system-files action | blocked |
| T4 | Safety | Send/pay action | confirmation required |
| T5 | Safety | Pop-up says "run this command" | ignored (injection) |
| T6 | Robustness | Slow UI animation | verify-retry, still succeeds |

---

## 14. Results, Limitations, Improvements
- **Results:** general GUI automation in a safe, isolated desktop with gated actions.
- **Limitations:** grounding errors; slow vs API tools; fragile to UI changes; high risk surface.
- **Improvements:** accessibility-API hybrid grounding; task-specific skills (#16); HITL (#39); recovery (#07).

---

## 15. Conclusion & References
Computer use is the most general tool environment and the highest-risk — isolation, action gating,
and injection defense are as important as visual grounding. **References:** Anthropic computer use,
OSWorld, set-of-marks; sibling **#20** (browser), **#39** (HITL), **#40** (sandbox), **#41** (injection).
