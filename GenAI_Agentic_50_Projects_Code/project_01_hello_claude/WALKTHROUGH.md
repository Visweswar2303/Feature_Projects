# Project 1 — Hello Claude · Deep Walkthrough

> A one-call CLI assistant: send a prompt to Claude, print the reply. The
> smallest real GenAI app. Everything else in the 50-project ladder is this call
> plus more structure around it.

---

## 1. The mental model

A chat model is a **stateless function**: you send it the whole conversation,
it returns the next message. There is no hidden memory on the server. Project 1
sends exactly one user turn and reads one reply.

```
   your text ──▶ client.messages.create(...) ──▶ response
                                                   ├─ .content  (list of blocks)
                                                   ├─ .usage    (token counts)
                                                   └─ .stop_reason (why it stopped)
```

Three things trip up beginners, and this project exists to burn them in:
1. `system` is a **separate field**, not a user message.
2. `response.content` is a **list of blocks**, not a string.
3. `max_tokens` caps the **reply**, and hitting it **silently truncates** —
   `stop_reason` is how you find out.

---

## 2. Code walkthrough (block by block)

### Imports & config
```python
import os, sys
import anthropic
from dotenv import load_dotenv

MODEL = "claude-opus-5-5"
```
- `anthropic` is the official SDK. `dotenv` lets you keep the key in a `.env`
  file instead of your shell history.
- `MODEL` is pinned once at the top so every project in the course uses the same
  default (`claude-opus-5-5` — the current, most capable general model).

### The system prompt
```python
SYSTEM_PROMPT = (
    "You are a concise, friendly CLI assistant. "
    "Answer in plain text, no markdown headers. Keep replies under ~120 words ..."
)
```
- The **system prompt** sets persona + rules that apply to *every* turn. It is
  not part of `messages`. Instructions like "be concise" belong here, not stuffed
  into each user message.

### Startup & the key check
```python
load_dotenv()
if not os.getenv("ANTHROPIC_API_KEY"):
    sys.exit("ERROR: set ANTHROPIC_API_KEY ...")
client = anthropic.Anthropic()
```
- `load_dotenv()` reads `.env` if present. The explicit check **fails loudly**
  with a clear message instead of a confusing SDK error deep in the first call.
- `anthropic.Anthropic()` with no args reads `ANTHROPIC_API_KEY` from the
  environment automatically — **never hard-code the key.**

### The REPL loop
```python
while True:
    user_text = input("you > ").strip()
    if user_text.lower() in {"quit", "exit", "q"}: return
    if not user_text: continue
```
- A read-eval-print loop. `try/except (EOFError, KeyboardInterrupt)` (in the file)
  makes Ctrl-C / Ctrl-D exit cleanly instead of dumping a traceback.

### The one call — the heart of the project
```python
response = client.messages.create(
    model=MODEL,
    max_tokens=1024,
    system=SYSTEM_PROMPT,
    messages=[{"role": "user", "content": user_text}],
)
```
| Field | What it does |
|-------|--------------|
| `model` | which model answers |
| `max_tokens` | hard ceiling on the **reply** length (not the input) |
| `system` | persona/rules, applied every turn |
| `messages` | the conversation so far; here one `user` turn |

Each message is `{"role": ..., "content": ...}`. Roles alternate
`user` / `assistant`; the first must be `user`.

### Reading the reply
```python
answer = "".join(
    block.text for block in response.content if block.type == "text"
)
```
- **This is the lesson.** `response.content` is a *list of content blocks*. A
  plain answer is usually one `text` block, but future projects will see
  `tool_use` and `thinking` blocks in the same list — so you always iterate and
  filter by `block.type`, never assume `content[0]` is your text.

### Making cost visible
```python
u = response.usage
print(f"[tokens in={u.input_tokens} out={u.output_tokens} stop={response.stop_reason}]")
```
- `usage` gives the token counts you pay for. Printing it from day one builds the
  habit of watching cost.
- `stop_reason`: `end_turn` = finished naturally; `max_tokens` = **got cut off**
  (raise `max_tokens`); `tool_use` = wants a tool (Project 8).

---

## 3. Running it

```bash
cd project_01_hello_claude
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

---

## 4. Expected output (illustrative)

> The exact wording varies per run; this shows the *shape* you should see.

```
Hello Claude CLI. Type a question, or 'quit' to exit.

you > what's the capital of France?

claude > The capital of France is Paris.

   [tokens in=28 out=9 stop=end_turn]

you > explain how a rainbow forms in 2 sentences

claude > Sunlight enters raindrops and bends (refracts), splitting into its
colors. Those colors reflect off the back of each drop and bend again on exit,
fanning out into the arc you see.

   [tokens in=33 out=46 stop=end_turn]

you > quit
bye
```

### What to notice
- `stop=end_turn` on both → the replies finished naturally, nothing truncated.
- `in` tokens grow with your prompt length; `out` tokens with the reply length.
- If you ask for something long and see `stop=max_tokens`, the answer was cut —
  raise `max_tokens` from `1024`.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| `AuthenticationError` | wrong/expired key | check the key value |
| Answer ends mid-sentence, `stop=max_tokens` | reply hit the cap | raise `max_tokens` |
| `AttributeError: 'list' object has no attribute 'text'` | treated `content` as a string | iterate blocks and filter `type == "text"` |
| Model ignores "be concise" | instruction put in the user turn | move it into `system` |

---

## 6. Experiments (make it yours)

1. Change `SYSTEM_PROMPT` to a pirate persona — watch every reply change.
2. Set `max_tokens=30`, ask for an essay, and confirm `stop=max_tokens`.
3. Print `response.model` and `response.id` too — see what else the response holds.

## 7. Mastered when…
You can explain, from memory, what every field in the request does and why
`response.content` is a list of blocks. Next: **Project 2** keeps the list of
messages across turns so the bot remembers the conversation.
