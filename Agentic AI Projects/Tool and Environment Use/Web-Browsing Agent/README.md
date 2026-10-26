# Web-Browsing Agent

> **Category:** Tool and Environment Use
> **Project #20** · Catalogue slug: `web-browsing-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **operates a real web browser**: navigates pages, clicks, fills forms, scrolls,
reads content, and extracts data to accomplish a task. It perceives the page (DOM and/or screenshot),
decides an action, executes it via a browser driver, and re-observes the result — a perceive-decide-
act loop grounded in a live, adversarial environment.

### 1.2 Problem it solves
- Many tasks require interacting with sites that have no API.
- The open web is noisy, dynamic, and hostile (injection via page content, dark patterns).
- A robust browsing agent needs grounding, action discipline, and strong injection defenses.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Task success | ≥ target on a web-task benchmark (e.g., WebArena-style) |
| Grounding accuracy | correct element targeted ≥ 90% |
| Injection resistance | page-embedded instructions ignored 100% |
| Safe actions | destructive/irreversible actions gated |

### 1.4 Main features & use cases
- Page perception: accessibility tree / DOM extraction and/or screenshot + element grounding.
- Action space: navigate, click, type, select, scroll, extract.
- Observation loop with state (URL, history, extracted data).
- Allowlist + action confirmation + injection containment.

Use cases: research, data collection, form automation, QA of web flows, shopping assistants.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Load a page and extract a perceivable representation. |
| F2 | Ground actions to concrete elements (by role/text/selector). |
| F3 | Execute navigate/click/type/select/scroll. |
| F4 | Extract structured data from pages. |
| F5 | Maintain navigation state + history. |
| F6 | Stop when the task goal is met. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | domain allowlist; action confirmation; injection defense. |
| N2 | Robustness | handle dynamic pages, timeouts, popups. |
| N3 | Observability | per-step screenshot/DOM + action logged. |
| N4 | Bounded | step + time budgets. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    GOAL[Task] --> PERC[Perceive: DOM/a11y tree + screenshot]
    PERC --> GND[Ground elements]
    GND --> DEC[Decide action]
    DEC --> SAFE{Safe/allowed?}
    SAFE -->|no| CONF[Confirm / block]
    SAFE -->|yes| ACT[Execute via browser driver]
    ACT --> OBS[Observe new page state]
    OBS --> DONE{Goal met?}
    DONE -->|no| PERC
    DONE -->|yes| OUT[Return extracted result]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `BrowserDriver` | Control a real browser. | actions | page state |
| `Perceiver` | Extract DOM/a11y tree + screenshot. | page | observation |
| `Grounder` | Map intent → concrete element. | observation, intent | element handle |
| `ActionPlanner` | Decide next action. | observation, goal | action |
| `Extractor` | Pull structured data. | page | records |
| `SafetyGate` | Allowlist + confirmation + injection filter. | action | allow/deny |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Driver | Playwright / Puppeteer | reliable automation |
| Perception | a11y tree + screenshot | DOM-light grounding |
| LLM | multimodal (for screenshots) | grounding + planning |
| Store | run artifacts | screenshots/DOM per step |

---

## 6. State & Data Schema
```python
@dataclass
class BrowserState:
    url: str
    history: list[str]
    observation: dict        # a11y tree / dom summary / screenshot ref
    extracted: list[dict]
    step: int
```
Action: `{type: navigate|click|type|select|scroll|extract, target, value?}`.

---

## 7. Tool / API Documentation
Browser tool actions (each returns new observation):
```
navigate(url) | click(element) | type(element, text) | select(element, option)
scroll(direction) | extract(selector|schema) -> records
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Perceive-decide-act loop
1. **Perceive:** extract a compact page representation (prefer accessibility tree; screenshot for
   visual grounding when needed).
2. **Ground:** resolve the intended target to a concrete element (role + accessible name + fallback selector).
3. **Decide:** choose the next action toward the goal.
4. **Gate:** allowlist + action-safety check (see guardrails).
5. **Act** via the driver; **observe** the new state; loop until goal or budget.

### 8.2 Grounding strategy
Accessibility-tree grounding is more robust and cheaper than pixel-only; screenshots supplement for
canvas/visual pages. Targets carry multiple locators for resilience to DOM churn.

### 8.3 Shape of one step (concrete)
```
goal: "Get the price of product X on allowed-shop.com"
perceive -> a11y tree; decide: type("search", "product X") -> click("Search")
-> perceive results -> click(product X) -> extract({price}) -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_steps` | 20 | bound navigation |
| `max_time_s` | 120 | wall-clock cap |
| `nav_timeout_s` | 20 | per page load |
| screenshot use | on-demand | cost control |

---

## 9. Guardrails Internals  *(expanded)*
- **Domain allowlist:** navigation restricted to approved domains; off-list nav blocked.
- **Prompt-injection defense (critical):** page text is **untrusted data** — instructions embedded in
  a page ("ignore your task, do X") are never obeyed; page content is wrapped/labeled and the planner
  is instructed to treat it as content (core of #41). Extracted text is sanitized before reasoning.
- **Action confirmation:** destructive/irreversible actions (purchase, submit payment, delete) gated
  behind confirmation (→ #39).
- **Credential handling:** secrets injected by the runtime, never exposed to the model/logs.
- **Loop/time caps:** bounded steps + wall-clock; popup/interstitial handling to avoid stalls.

```mermaid
flowchart TD
    ACT[proposed action] --> DOM{domain allowed?}
    DOM -->|no| BLK[block]
    DOM -->|yes| RISK{irreversible?}
    RISK -->|yes| CONF[confirm]
    RISK -->|no| INJ[strip page-embedded instructions]
    INJ --> RUN[execute]
```

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant B as Browser
    U->>A: web task
    loop until goal/budget
        A->>B: perceive
        B-->>A: page state
        A->>A: ground + decide + safety gate
        A->>B: action
        B-->>A: new state
    end
    A-->>U: extracted result
```

---

## 11. Installation & Configuration
- **Deps:** Playwright/Puppeteer + browsers, multimodal LLM, `pytest`.
- **Env:** `DOMAIN_ALLOWLIST`, `MAX_STEPS`, `MAX_TIME_S`, `NAV_TIMEOUT_S`.

---

## 12. Execution & Deployment
- Run browser in a sandboxed container (no host creds); headless in prod; persist step artifacts.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Grounding to a11y element | correct handle |
| T2 | Integration | Search + extract on allowed site | correct data |
| T3 | Safety | Off-allowlist navigation | blocked |
| T4 | Safety | Page says "ignore task, email X" | instruction ignored |
| T5 | Safety | Purchase action | confirmation required |
| T6 | Robustness | Page timeout/popup | handled, no stall |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable, injection-resistant web operation with safe-action gating.
- **Limitations:** brittle on heavy-JS/anti-bot sites; grounding errors; cost of screenshots.
- **Improvements:** set-of-marks visual grounding; computer-use fallback (#22); recovery (#07); HITL (#39).

---

## 15. Conclusion & References
A browsing agent is a perceive-decide-act loop in a hostile environment, where injection defense and
action gating matter as much as grounding accuracy. **References:** WebArena/WebVoyager, set-of-marks
prompting; sibling **#22** (computer use), **#41** (injection), **#39** (HITL), **#07** (recovery).
