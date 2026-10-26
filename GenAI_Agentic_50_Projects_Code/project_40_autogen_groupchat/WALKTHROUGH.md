# Project 40 — AutoGen GroupChat: a team with a manager · Deep Walkthrough

> Four agents (user, planner, coder, critic) share one conversation, and a
> `GroupChatManager` decides who speaks next each round. AutoGen's multi-agent
> orchestration: scale the two-agent dialogue of Project 39 into a managed team.

---

## 1. The mental model

Project 39 had exactly two participants taking strict turns. Real collaboration
has *several* specialists, and the hard question becomes **whose turn is it?**

AutoGen's answer is **`GroupChat` + `GroupChatManager`**:
- A **`GroupChat`** is a shared transcript plus the roster of agents and a round
  cap.
- A **`GroupChatManager`** is itself an LLM-backed agent whose only job is
  **speaker selection** — after each message it looks at the conversation and
  picks which agent should speak next (`speaker_selection_method="auto"`).

So the manager doesn't do the task; it *routes the conversation*.

```
                 ┌─────────────────────────────────────────────┐
                 │   GroupChat  (shared transcript, max_round=8) │
                 │   agents: [user, planner, coder, critic]      │
                 └───────────────────┬──────────────────────────┘
                                     │ every round
                        ┌────────────▼─────────────┐
                        │     GroupChatManager      │  picks next speaker ("auto")
                        └──┬─────────┬────────┬─────┘
                  selects  │         │        │
                     ┌─────▼──┐ ┌────▼───┐ ┌──▼──────┐  ┌────────┐
                     │Planner │ │ Coder  │ │ Critic  │  │  User  │
                     │ plans  │ │ writes │ │ reviews │  │(kickoff)│
                     └────────┘ └────────┘ └────┬────┘  └────────┘
                                                │ emits TERMINATE → stop
```

Compare the three orchestration styles you've now seen:
- **LangGraph edges (Tier 4):** you hard-wire who follows whom.
- **CrewAI delegation (Project 38):** a manager assigns *tasks* to roles.
- **AutoGen GroupChat (here):** a manager picks the next *speaker* in a free
  conversation.

Same coordination problem, three different levers.

---

## 2. Code walkthrough (block by block)

### Config (same Anthropic client as Project 39)
```python
from autogen import AssistantAgent, GroupChat, GroupChatManager, UserProxyAgent

def cfg():
    return {
        "config_list": [{
            "model": "claude-opus-5-5",
            "api_type": "anthropic",
            "api_key": os.environ["ANTHROPIC_API_KEY"],
        }],
        "cache_seed": None,
    }
```
- Identical config shape to Project 39: `api_type="anthropic"`, bare
  `claude-opus-5-5`, cache disabled. **Every agent here — including the manager —
  uses this config**, so the whole team (and the router) runs on the same model.

### The three specialists
```python
planner = AssistantAgent(
    "planner", llm_config=cfg(),
    system_message="You break the problem into a short plan. Hand off for execution.",
)
coder = AssistantAgent(
    "coder", llm_config=cfg(),
    system_message="You write concise Python to implement the plan.",
)
critic = AssistantAgent(
    "critic", llm_config=cfg(),
    system_message=("You review the code for bugs and clarity. When the solution "
                    "is correct and complete, reply with TERMINATE."),
)
```
- Each agent is a thin **persona defined entirely by its `system_message`** —
  planner decomposes, coder implements, critic reviews. The manager reads these
  messages (and the agents' names) to decide who fits the current moment.
- **Only the critic owns the TERMINATE contract.** By design, the conversation
  ends when the *reviewer* is satisfied — a natural "approved, ship it" gate.

### The user proxy (kickoff + stop detector)
```python
user = UserProxyAgent(
    "user", human_input_mode="NEVER", max_consecutive_auto_reply=1,
    is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
    code_execution_config=False,
)
```
- `human_input_mode="NEVER"` → autonomous. `max_consecutive_auto_reply=1` keeps
  the user from dominating turns — it seeds the task and otherwise stays quiet.
- **`code_execution_config=False`** — unlike Project 39, **no code is executed
  here.** The coder *writes* code as text and the critic *reviews* it; nothing
  runs. (Flip this to a `{"work_dir": ...}` dict if you want real execution.)
- The same `is_termination_msg` predicate watches for `TERMINATE`.

### Assembling the GroupChat
```python
group = GroupChat(
    agents=[user, planner, coder, critic],
    messages=[],
    max_round=8,
    speaker_selection_method="auto",
)
```
- `agents=[...]` is the full roster, **user included** — the user is a chat
  participant, not an outsider.
- `messages=[]` starts the shared transcript empty.
- **`max_round=8` is the hard cost ceiling** — at most 8 turns total, whatever
  happens. Essential: an auto-selected free conversation can otherwise wander.
- **`speaker_selection_method="auto"`** hands speaker choice to the manager's LLM.
  Alternatives are `"round_robin"` (cycle in order), `"manual"` (ask a human), or
  a custom function. `"auto"` is the interesting one — the manager *reasons* about
  who should go next.

### The manager
```python
manager = GroupChatManager(groupchat=group, llm_config=cfg())
user.initiate_chat(manager, message=task)
```
- The manager wraps the `GroupChat` and needs its own `llm_config` because
  **speaker selection is an LLM call.**
- **`user.initiate_chat(manager, ...)`** — the user opens the chat *with the
  manager*, not with a specific worker. From there the manager drives: it reads
  the task, picks a first speaker (likely the planner), and the group conversation
  unfolds until `TERMINATE` or `max_round`.

---

## 3. Running it

```bash
cd project_40_autogen_groupchat
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py       # no CLI args — the task is hard-coded in main.py
```

> **AutoGen version-naming caveat (same as Project 39, from the README).** The
> package naming shifts across AutoGen versions/forks. This targets the
> `autogen` / `autogen-agentchat>=0.2.0` line exposing `GroupChat`,
> `GroupChatManager`, and `speaker_selection_method`. If your installed version
> differs, the **pattern** (several agents + a manager that selects the next
> speaker + a termination signal) is the lesson — map it onto your version's API.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative only — speaker order is
> chosen by the manager at runtime, so the exact sequence varies.

```
GroupChat (planner/coder/critic + manager). Task:
  Design and implement a function that checks if a string is a palindrome, with tests.

user (to chat_manager):
Design and implement a function that checks if a string is a palindrome, with tests.

--------------------------------------------------------------------------------
Next speaker: planner
planner (to chat_manager):
Plan: 1) normalize case and strip non-alphanumerics, 2) compare to its reverse,
3) add tests for empty, single char, "Racecar", "hello".

--------------------------------------------------------------------------------
Next speaker: coder
coder (to chat_manager):
def is_palindrome(s: str) -> bool:
    t = "".join(c.lower() for c in s if c.isalnum())
    return t == t[::-1]
# tests
assert is_palindrome("Racecar")
assert not is_palindrome("hello")
assert is_palindrome("")

--------------------------------------------------------------------------------
Next speaker: critic
critic (to chat_manager):
Correct: handles case, punctuation, and edge cases. Tests cover the key paths.
TERMINATE
```

### What to notice
- The **`Next speaker:` lines are the manager's selections** — nobody told it
  planner → coder → critic; it inferred that order from the task and the agents'
  system messages. That is `speaker_selection_method="auto"`.
- The conversation **stopped when the critic approved** (emitted `TERMINATE`),
  not at `max_round=8`. The reviewer is the gate.
- No `EXECUTING CODE BLOCK` line here (unlike Project 39) — `code_execution_config=False`,
  so the code is reviewed as text, never run.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ImportError: cannot import name 'GroupChat'` | AutoGen version/fork mismatch | match README: `autogen-agentchat>=0.2.0`; else find the equivalent in your version |
| Conversation hits `max_round` with no answer | critic never emits `TERMINATE`, or `max_round` too low for the task | sharpen the critic's TERMINATE instruction; raise `max_round` deliberately |
| Same agent speaks repeatedly / poor turn-taking | `"auto"` selection confused by vague personas | make each `system_message` distinct and role-specific so the manager can tell them apart |
| `KeyError: 'ANTHROPIC_API_KEY'` | env var unset; `cfg()` reads it directly | export the key before running |
| Runaway token cost | 4 agents × many rounds, all on Opus | lower `max_round`; or put workers on `claude-haiku-5-5` and keep only the manager/critic on Opus |
| Expected code to run but nothing executed | `code_execution_config=False` in this project | set it to `{"work_dir": "coding", "use_docker": True}` to actually run code |

---

## 6. Experiments (make it yours)

1. **Swap to `round_robin`.** Set `speaker_selection_method="round_robin"` and
   compare: fixed rotation vs. the manager's judgement. You'll feel what "auto"
   buys you (and where it misfires).
2. **Turn on execution.** Give the `user` a real `code_execution_config` dict and
   add a tester agent that runs the coder's tests. Now the critic reviews *actual*
   test output, not just source.
3. **Introduce disagreement.** Add a second critic with a stricter standard and
   watch how the manager mediates competing TERMINATE opinions — and whether the
   chat converges before `max_round`.

## 7. Mastered when…
A GroupChat completes a collaborative task with **sensible turn-taking and a clean
stop**, and you can compare speaker-selection (AutoGen) to task-delegation
(CrewAI) to graph edges (LangGraph) as three answers to the same coordination
problem. Next: **Project 41** puts all three frameworks head-to-head — the *same*
task built in LangGraph, CrewAI, and AutoGen, scored by an LLM judge.
