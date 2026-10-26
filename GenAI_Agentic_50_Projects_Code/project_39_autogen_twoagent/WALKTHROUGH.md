# Project 39 — AutoGen: two-agent conversation · Deep Walkthrough

> An `AssistantAgent` (the brain) and a `UserProxyAgent` (which runs code) talk to
> each other until one says `TERMINATE`. In AutoGen the **conversation is the
> orchestration protocol** — no graph, no task list, just a dialogue loop.

---

## 1. The mental model

CrewAI (Projects 37–38) orchestrated via **roles and tasks**. AutoGen uses a
completely different primitive: **a conversation between two agents.**

- The **`AssistantAgent`** is the LLM "brain." It thinks, and when a task needs
  execution it *writes Python code* in its reply.
- The **`UserProxyAgent`** stands in for the human. In autonomous mode it doesn't
  ask a human anything — instead it **executes code** the assistant wrote and
  feeds the result back as the next message.

They take turns. The protocol *is* the message loop:

```
   task ─▶ UserProxyAgent ──message──▶ AssistantAgent
                 ▲                           │  (writes Python)
                 │                           ▼
          runs the code  ◀──code block── assistant reply
                 │                           ▲
                 └────── result as message ──┘
                 repeat until a message contains "TERMINATE"
                 (or max_consecutive_auto_reply is hit)
```

Two things bound the loop so it can't run forever:
1. **`is_termination_msg`** — a predicate; when a message matches (here: contains
   `"TERMINATE"`), the chat stops.
2. **`max_consecutive_auto_reply`** — a hard cap on how many times the proxy will
   auto-respond without a human.

AutoGen reaches Claude through its **Anthropic client config**: a `config_list`
entry with `api_type="anthropic"` and a bare model id `"claude-opus-5-5"` (no
provider prefix — that's a LiteLLM/CrewAI thing, not AutoGen).

---

## 2. Code walkthrough (block by block)

### The LLM config
```python
from autogen import AssistantAgent, UserProxyAgent

def llm_config():
    return {
        "config_list": [{
            "model": "claude-opus-5-5",
            "api_type": "anthropic",
            "api_key": os.environ["ANTHROPIC_API_KEY"],
        }],
        "cache_seed": None,
    }
```
- `config_list` is a **list of model backends** — AutoGen tries them in order
  (here just one). Each entry names a `model`, an `api_type`, and credentials.
- **`api_type="anthropic"` is what points AutoGen at the Claude API.** The model
  id is the bare `claude-opus-5-5` (no `anthropic/` prefix, no `anthropic:` —
  those belong to other frameworks).
- `"cache_seed": None` **disables AutoGen's response cache.** With a fixed seed,
  AutoGen reuses prior answers for identical prompts (cheap, deterministic);
  `None` forces a fresh call every run — what you want while learning.

### The assistant (the brain)
```python
assistant = AssistantAgent(
    name="assistant",
    llm_config=llm_config(),
    system_message=(
        "You are a helpful AI assistant. Solve the task, writing Python when "
        "useful. When the task is fully done, reply with the word TERMINATE."
    ),
)
```
- `system_message` is the assistant's persona **and** the termination contract:
  it's instructed to emit `TERMINATE` when finished. That word is the signal the
  proxy watches for — prompt and control flow are coupled here by design.
- The assistant has **no code execution ability** itself. It only *writes* code;
  running it is the proxy's job.

### The user proxy (the hands)
```python
user_proxy = UserProxyAgent(
    name="user_proxy",
    human_input_mode="NEVER",
    max_consecutive_auto_reply=5,
    is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
    code_execution_config={"work_dir": "coding", "use_docker": False},
)
```
- **`human_input_mode="NEVER"`** makes the demo fully autonomous — the proxy
  never pauses to ask a human. (Other modes: `"ALWAYS"`, `"TERMINATE"`.)
- **`max_consecutive_auto_reply=5`** caps the loop: at most 5 auto-replies before
  the proxy stops even if `TERMINATE` never arrives. Your runaway-cost guard.
- **`is_termination_msg`** is the stop predicate. `(m.get("content") or "")`
  defends against a `None` content block before the substring check.
- **`code_execution_config`** enables execution: code runs in a `coding/`
  directory. `"use_docker": False` runs it **directly on your machine** —
  convenient but see the safety note.

> ⚠️ **Safety.** `use_docker=False` executes model-written Python on your host.
> Fine for the Fibonacci toy task here; for anything real, set `use_docker=True`
> or run in an isolated container.

### Kicking off the conversation
```python
task = (
    "Compute the first 10 Fibonacci numbers and their sum using Python, "
    "then report the result."
)
user_proxy.initiate_chat(assistant, message=task)
```
- **`initiate_chat` starts the dialogue:** the proxy sends `task` to the
  assistant, and the turn-taking loop begins. This single call drives the entire
  orchestration — there is no explicit loop in your code; AutoGen runs it.
- Note the direction: the **proxy initiates**, sending the task *to* the
  assistant. The assistant replies with code, the proxy runs it, and so on.

---

## 3. Running it

```bash
cd project_39_autogen_twoagent
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py       # no CLI args — the task is hard-coded in main.py
```

> **AutoGen version-naming caveat (from the README).** AutoGen's package naming
> has shifted across versions/forks. This project targets the
> `autogen` / `autogen-agentchat` line that exposes `AssistantAgent`,
> `UserProxyAgent`, and `initiate_chat` with `api_type="anthropic"`. If your
> installed version differs, the **pattern** (assistant + proxy + `initiate_chat`
> + a TERMINATE condition) is the lesson — look up the Anthropic client config in
> *your* version's docs. `requirements.txt` pins `autogen-agentchat>=0.2.0` and
> `anthropic>=0.40.0`.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative only — the exact wording and
> whether the assistant needs one or two code round-trips varies per run.

```
Two-agent AutoGen chat. Task:
  Compute the first 10 Fibonacci numbers and their sum using Python, then report the result.

user_proxy (to assistant):
Compute the first 10 Fibonacci numbers and their sum using Python, then report the result.

--------------------------------------------------------------------------------
assistant (to user_proxy):
Here's the code:
```python
a, b = 0, 1
fibs = []
for _ in range(10):
    fibs.append(a)
    a, b = b, a + b
print(fibs, "sum =", sum(fibs))
```

--------------------------------------------------------------------------------
>>>>>>>> EXECUTING CODE BLOCK (inferred language is python)...
user_proxy (to assistant):
exitcode: 0 (execution succeeded)
Code output: [0, 1, 1, 2, 3, 5, 8, 13, 21, 34] sum = 88

--------------------------------------------------------------------------------
assistant (to user_proxy):
The first 10 Fibonacci numbers are [0, 1, 1, 2, 3, 5, 8, 13, 21, 34] and their
sum is 88.
TERMINATE
```

### What to notice
- The assistant **wrote** the code; the proxy **ran** it (`EXECUTING CODE
  BLOCK`) and fed `exitcode: 0` + output back. That hand-off is the whole point.
- The loop stopped on `TERMINATE` in the final assistant message — not because it
  hit `max_consecutive_auto_reply=5`. A clean termination.
- A `coding/` directory appears in your folder — that's `work_dir` where the
  proxy wrote and executed the script.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ImportError: cannot import name 'AssistantAgent' from 'autogen'` | installed a different AutoGen fork/version | match the README: `autogen-agentchat>=0.2.0`; check *your* version's import path for the same pattern |
| `KeyError: 'ANTHROPIC_API_KEY'` | `os.environ[...]` with the var unset | export the key (the config reads it directly, not via a guard default) |
| Unknown `api_type` / provider error | version doesn't support `api_type="anthropic"` | upgrade, or use that version's documented Anthropic client config |
| Conversation never stops | assistant never emits `TERMINATE` | `max_consecutive_auto_reply` still caps it; also tighten the system message's TERMINATE instruction |
| Code execution does nothing / errors on Docker | Docker not installed but expected | this project sets `"use_docker": False` already; if you flip it, install/run Docker first |
| Security worry about running model code | `use_docker=False` runs on your host | set `use_docker=True` or sandbox the run (Project 16 safety notes) |

---

## 6. Experiments (make it yours)

1. **Give it a task that needs two round-trips.** Ask it to "write the data to
   `out.csv`, then read it back and report row count." Watch the proxy run code,
   the assistant inspect the result, and run code again before `TERMINATE`.
2. **Tighten the cap.** Set `max_consecutive_auto_reply=1` and give a task that
   genuinely needs two executions. Confirm the loop halts early *without*
   `TERMINATE` — proving the cap is a real backstop.
3. **Change the termination word.** Make it `is_termination_msg=lambda m: "DONE"
   in ...` and update the system message to match. This shows the stop signal is
   just a convention you and the assistant agree on.

## 7. Mastered when…
Two agents converse to a working solution and **stop on a clean termination**,
and you can explain why AutoGen's *conversation-as-protocol* differs from CrewAI's
*tasks* and LangGraph's *edges*. Next: **Project 40** scales the dialogue from two
agents to a **GroupChat** — several specialists plus a manager that picks who
speaks next.
