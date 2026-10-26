# Project 2 — Multi-turn Chat with Your Own Memory · Deep Walkthrough

> The API remembers nothing. "Memory" is a list of messages you own and resend
> every turn. This project makes you manage that list — including trimming it
> when the context window fills.

---

## 1. The mental model

Project 1 sent one `user` turn. A conversation is just the **same stateless
call**, but you resend the *whole history* each time and append the model's
reply so next turn sees it. There is no server-side session — the list in your
Python process **is** the memory.

```
   turn 1:  [user]                              ──▶ reply A  ──┐
                                                               │ append A
   turn 2:  [user, A, user]                     ──▶ reply B  ──┤ append B
                                                               │
   turn 3:  [user, A, user, B, user]            ──▶ reply C    ▼
                                                   (history grows each turn)

   when the list gets too big:   _trim_to_budget drops the oldest PAIR
   [u, A, u, B, u, C]  ──▶  [u, B, u, C]   (first msg still a 'user' turn)
```

Two things this project burns in:
1. You **must append the assistant reply**, or the model forgets what it just
   said and alternation breaks.
2. The context window is finite, so old turns must be **trimmed** — in whole
   `user`/`assistant` pairs, never leaving the list starting on an assistant.

---

## 2. Code walkthrough (block by block)

### Imports & config
```python
MODEL = "claude-opus-5-5"
SYSTEM_PROMPT = "You are a helpful assistant with a good memory of this chat."

# When the running history is estimated above this many tokens, we trim the
# oldest turns.
TOKEN_BUDGET = 1500
```
- `TOKEN_BUDGET` is deliberately tiny. Real apps size this to the model's actual
  window (tens of thousands of tokens); 1500 is small so you can **watch trimming
  happen** in a short chat.

### The `Conversation` class — it owns the list
```python
class Conversation:
    def __init__(self, client: anthropic.Anthropic):
        self.client = client
        self.messages: list[dict] = []
```
- The whole lesson in one attribute: `self.messages` is the memory. Everything
  else is maintenance on this list.

### Counting tokens the right way
```python
def _estimate_tokens(self) -> int:
    if not self.messages:
        return 0
    resp = self.client.messages.count_tokens(
        model=MODEL,
        system=SYSTEM_PROMPT,
        messages=self.messages,
    )
    return resp.input_tokens
```
- `count_tokens` is a **dedicated, cheap endpoint** that returns the *exact*
  input-token count for a given request — far better than guessing with
  `len(text) // 4`. It counts the `system` prompt too, which is why it is passed
  in. This is what `/tokens` prints and what the trimmer checks against.

### Trimming — drop oldest PAIRS, keep valid alternation
```python
def _trim_to_budget(self) -> None:
    while self._estimate_tokens() > TOKEN_BUDGET and len(self.messages) > 2:
        dropped = self.messages[:2]
        self.messages = self.messages[2:]
        print(f"   [trimmed {len(dropped)} old message(s) to fit the window]")
```
- Removes the **two oldest messages at once** — one `user` turn and its
  `assistant` reply. Dropping them as a pair guarantees the surviving list still
  starts with a `user` message (the API rejects a history that starts on
  `assistant`).
- `len(self.messages) > 2` stops it from deleting the turn you're about to send.
  It loops because one pair may not be enough to get back under budget.

### Sending a turn — the core sequence
```python
def send(self, user_text: str) -> str:
    self.messages.append({"role": "user", "content": user_text})
    self._trim_to_budget()

    response = self.client.messages.create(
        model=MODEL, max_tokens=1024,
        system=SYSTEM_PROMPT, messages=self.messages,
    )
    answer = "".join(b.text for b in response.content if b.type == "text")

    # IMPORTANT: append the assistant reply too.
    self.messages.append({"role": "assistant", "content": answer})
    return answer
```

| Step | Why it matters |
|------|----------------|
| append the `user` turn | it's now part of the history for this and future calls |
| `_trim_to_budget()` | fit the window *before* the call, not after it errors |
| `create(..., messages=self.messages)` | resend the **entire** history — the only way the model "remembers" |
| iterate `content` for `text` | same block-list lesson as Project 1 |
| append the `assistant` reply | **the line beginners forget** — without it, next turn the model can't see its own previous answer and alternation breaks |

### Reset
```python
def reset(self) -> None:
    self.messages.clear()
```
- Backs the `/reset` command — wipe the memory and start a fresh conversation
  without restarting the process.

### The REPL & commands
```python
if text == "/reset":
    convo.reset(); print("   [history cleared]\n"); continue
if text == "/tokens":
    print(f"   [history ≈ {convo._estimate_tokens()} input tokens]\n"); continue
```
- `/reset` clears memory; `/tokens` shows the live input-token size of the
  history so you can watch it climb toward `TOKEN_BUDGET`. `quit`/`exit`/`q` and
  Ctrl-C/Ctrl-D exit cleanly.

---

## 3. Running it

```bash
cd project_02_chat_memory
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

In-chat commands: `/reset` (clear memory), `/tokens` (show history size),
`quit` / `exit` / `q` to leave.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The exact wording and token counts vary.

```
Chat with memory. Commands: /reset, /tokens, quit

you > my name is Dana and I like hiking

claude > Nice to meet you, Dana! Hiking is a great way to unwind. Got a
favourite trail or a next trip in mind?

you > what's my name and hobby?

claude > You're Dana, and you mentioned you enjoy hiking.

you > /tokens
   [history ≈ 86 input tokens]

you > tell me a 3-paragraph story about a mountain
   [trimmed 2 old message(s) to fit the window]

claude > High above the valley, the old trail wound... (long reply)

you > /reset
   [history cleared]

you > what's my name?

claude > I don't have your name yet — what should I call you?

you > quit
```

### What to notice
- Turn 2 proves memory works: the model answers "what's my name?" only because
  turn 1 is still in `self.messages`.
- `/tokens` climbs as the history grows; once it crosses `TOKEN_BUDGET` you see
  `[trimmed 2 old message(s)...]` — the oldest pair was dropped.
- After `/reset`, the model has lost your name entirely — proof the "memory" was
  only ever the local list.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| Model "forgets" its own last reply | assistant turn never appended | keep the `self.messages.append({"role":"assistant",...})` line in `send` |
| `BadRequestError: first message must use role 'user'` | trimmed an odd number / left list starting on assistant | drop messages in **pairs of 2** as `_trim_to_budget` does |
| Trimming never triggers | `TOKEN_BUDGET` too high for a short chat | lower `TOKEN_BUDGET`, or chat longer |
| History grows unbounded, later calls slow/expensive | `_trim_to_budget` not called before `create` | trim every turn, as `send` does |
| `roles must alternate` error | appended two user turns in a row | always append `user` then the matching `assistant` reply |

---

## 6. Experiments (make it yours)

1. Lower `TOKEN_BUDGET` to `200` and chat for a few turns — trimming fires almost
   immediately. Then ask about the earliest thing you said and watch memory
   degrade gracefully instead of crashing.
2. Change `_trim_to_budget` to a **sliding window of N turns** (keep the last 6
   messages) instead of a token budget, and compare the two strategies.
3. After a `[trimmed ...]` message, run `/tokens` before and after a turn to see
   the count drop back under budget — prove the loop does its job.

## 7. Mastered when…
Your bot holds context across many turns and **trims instead of erroring** when
the window fills — and you can explain why you must append the assistant reply
and drop messages in pairs. Next: **Project 3** streams these replies
token-by-token so the UI feels alive while the model is still generating.
