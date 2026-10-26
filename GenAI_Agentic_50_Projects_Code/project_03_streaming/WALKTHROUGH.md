# Project 3 — Streaming Responses + a Typing UI · Deep Walkthrough

> Instead of waiting for the whole reply, stream it token-by-token so the UI
> feels alive. The event model you learn here is the same one you'll use later
> to watch an agent's tool calls unfold in real time.

---

## 1. The mental model

A non-streamed call blocks until the model has finished generating, then hands
you one finished object. A **streamed** call opens a connection and pushes the
reply out in small **deltas** as they're produced. You print each delta
immediately (so the user sees typing), and you **accumulate** them so you still
have the full text to save into history.

```
   client.messages.stream(...)  ──▶  "The"  "quick"  " brown"  " fox"  ...   (text deltas)
                                        │       │        │        │
                       print(flush) ◀───┴───────┴────────┴────────┘   feels "typed"
                       accumulate  ───────────────────────────────▶  full string
                                                                        │
                       stream.get_final_message() ──▶ usage, stop_reason ▼  (after loop)
```

The trap: it's easy to stream prettily and then have **nothing to store**,
because you printed the deltas but never kept them.

---

## 2. Code walkthrough (block by block)

### Config
```python
MODEL = "claude-opus-5-5"
SYSTEM_PROMPT = "You are a helpful assistant. Give rich, multi-sentence answers."
```
- The system prompt nudges longer replies on purpose — streaming is only visibly
  satisfying when there's enough text to watch it type.

### The streaming function — opening the stream
```python
def stream_once(client: anthropic.Anthropic, messages: list[dict]) -> str:
    print("claude > ", end="", flush=True)
    accumulated: list[str] = []

    with client.messages.stream(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
    ) as stream:
```
- `client.messages.stream(...)` is a **context manager** (`with`) — it opens the
  streaming connection and guarantees it is closed even if an exception (like
  Ctrl-C) fires mid-stream.
- `print("claude > ", end="", flush=True)` prints the prompt label *without* a
  newline and flushes it so it appears before the first delta.
- `accumulated` is the list we build the full reply from.

### The delta loop — print and accumulate
```python
        for text_delta in stream.text_stream:
            accumulated.append(text_delta)
            print(text_delta, end="", flush=True)
```
- `stream.text_stream` is the convenient iterator: it yields **just the text
  deltas** (the SDK filters the raw typed events down to text for you).
- Two things happen per delta, and **both matter**: `append` keeps it for
  history; `print(..., flush=True)` shows it now. `end=""` avoids newlines
  between deltas; `flush=True` is what forces the terminal to render each piece
  immediately instead of buffering until the end — **without it, nothing looks
  streamed.**

### After the loop — the final message
```python
        final = stream.get_final_message()

    print()  # newline after the streamed text
    u = final.usage
    print(f"   [tokens in={u.input_tokens} out={u.output_tokens} "
          f"stop={final.stop_reason}]\n")
    return "".join(accumulated)
```
- `stream.get_final_message()` returns the same fully-assembled message object a
  non-streamed `create` would have given you — so `usage` and `stop_reason` are
  available after the stream, just as in Project 1.
- `return "".join(accumulated)` hands the full text back so the caller can store
  it in history. (Join the accumulated deltas — don't re-read the stream.)

| Stream member | What it gives you |
|---------------|-------------------|
| `stream.text_stream` | iterator of text **deltas** (strings) to print as they arrive |
| `get_final_message()` | the complete assembled message (call after the loop) |
| `final.usage` | `input_tokens` / `output_tokens` for cost |
| `final.stop_reason` | `end_turn`, `max_tokens`, etc. — same meanings as Project 1 |

### The REPL & clean mid-stream cancel
```python
        messages.append({"role": "user", "content": text})
        try:
            answer = stream_once(client, messages)
        except KeyboardInterrupt:
            print("\n   [stream cancelled]\n")
            messages.pop()  # remove the user msg we never got a reply to
            continue

        messages.append({"role": "assistant", "content": answer})
```
- Ctrl-C **during a stream** raises `KeyboardInterrupt`. Instead of a traceback,
  the loop catches it, prints `[stream cancelled]`, and **pops the user turn** it
  never got a reply to — so history stays valid (alternating, no dangling user
  turn) and chat continues.
- On success the assistant reply (the accumulated text) is appended, exactly like
  Project 2's memory discipline.

---

## 3. Running it

```bash
cd project_03_streaming
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

Type a message and watch it type back. **Ctrl-C mid-reply** cancels that stream
cleanly and returns you to the prompt; `quit` / `exit` / `q` leaves.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. In a real terminal the `claude >` line
> appears gradually, word by word, rather than all at once.

```
Streaming chat. Type a message, or 'quit'. Ctrl-C cancels a stream.

you > explain why the sky is blue

claude > Sunlight is a mix of all colours, and as it passes through the
atmosphere it collides with tiny gas molecules. Shorter blue wavelengths
scatter far more than longer red ones, so blue light is thrown across the
whole sky — which is why it looks blue overhead during the day.
   [tokens in=19 out=58 stop=end_turn]

you > write a long paragraph about the ocean
claude > The ocean covers most of the planet and... ^C
   [stream cancelled]

you > quit
```

### What to notice
- The second reply was interrupted with Ctrl-C: you get `[stream cancelled]`, no
  traceback, and the prompt returns — the half-finished turn was dropped.
- `stop=end_turn` on the completed reply means it finished naturally; a long
  request that hits the cap would show `stop=max_tokens` (raise `max_tokens`).
- The `[tokens ...]` line only prints **after** the stream completes — that data
  comes from `get_final_message()`, not from the deltas.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| Reply appears all at once, not "typed" | missing `flush=True` (output buffered) | keep `print(..., end="", flush=True)` on each delta |
| History has empty/garbled assistant turns | printed deltas but never accumulated them | append each delta to `accumulated` and return the join |
| Ctrl-C dumps a traceback | `KeyboardInterrupt` not caught around the stream | wrap `stream_once` in `try/except KeyboardInterrupt` |
| `roles must alternate` after a cancel | cancelled turn's user message left in history | `messages.pop()` the user turn on cancel (as the code does) |
| `AttributeError` on `stream` outside `with` | used the stream after the block closed | call `get_final_message()` inside the `with`, before it exits |

---

## 6. Experiments (make it yours)

1. Delete `flush=True` from the delta `print` and rerun — the reply now appears
   in one lump. Put it back to restore the typing effect. That one keyword *is*
   the illusion.
2. Add a tiny `time.sleep(0.01)` inside the delta loop to slow the "typing" down
   for a demo, then remove it — observe it changes feel, not correctness.
3. Iterate the **raw** events with `for event in stream:` and `print(event.type)`
   instead of `text_stream` — see `message_start`, `content_block_delta`,
   `message_stop`, the lower-level model `text_stream` hides.

## 7. Mastered when…
You can name the main stream events and reconstruct the full message from its
deltas — and explain why `flush=True` and accumulation are both non-negotiable.
This event-handling is the foundation for watching agent tool calls unfold later
(Tier 4). Next: **Project 4** stops trusting free-form text and forces the model
to return **validated JSON** your code can rely on.
