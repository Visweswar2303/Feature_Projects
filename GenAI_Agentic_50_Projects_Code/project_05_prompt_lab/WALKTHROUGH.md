# Project 5 — Prompt-Engineering Lab · Deep Walkthrough

> Prompting becomes measurable instead of vibes. Run the *same* task under three
> prompt strategies and score accuracy + token cost for each. This is the eval
> mindset that returns as a full system in Tier 6.

---

## 1. The mental model

"Which prompt is better?" has no answer until you **measure it on a fixed task
with checkable answers**. This project holds the task constant (grade-school math
word problems with known numeric answers) and varies exactly **one thing**: the
instruction style. Then it scores each style the same way.

```
   DATASET (q, known a)
        │
        ├── zero_shot ───┐
        ├── few_shot ────┤──▶ ask() each problem ──▶ parse "ANSWER: n" with regex
        └── chain_of_thought ┘        │
                                       ▼
                        compare parsed answer to known 'a'
                                       │
                                       ▼
                 table:  strategy | accuracy | correct | out_tokens
```

The takeaway is a **trade-off**, not a winner: chain-of-thought usually lifts
accuracy but burns the most output tokens; few-shot can match it more cheaply on
easy tasks.

---

## 2. Code walkthrough (block by block)

### The dataset — the ground truth
```python
DATASET = [
    {"q": "A shop sells pens at 3 for $2. How much do 12 pens cost?", "a": 8},
    {"q": "Sam has 5 boxes with 7 apples each. He eats 4. How many left?", "a": 31},
    {"q": "A train goes 60 km/h for 2.5 hours. How far does it travel?", "a": 150},
    {"q": "If 20% of a number is 15, what is the number?", "a": 75},
    {"q": "Tickets cost $9 each. A group pays $108. How many tickets?", "a": 12},
]
```
- Each row pairs a question with its **known answer** `a`. That `a` is what makes
  scoring *automatic* — no human grader needed. This is the heart of any eval:
  inputs with a trusted expected output.

### The three strategies — vary one thing
```python
STRATEGIES = {
    "zero_shot": ("Solve the problem. Reply with ONLY the final number on the "
                  "last line, prefixed with 'ANSWER: '."),
    "few_shot": ("Solve math word problems. Examples:\n"
                 "Q: 2 bags of 4 marbles. Total? A: ANSWER: 8\n"
                 "Q: 10 minus 3, times 2? A: ANSWER: 14\n"
                 "Now reply with ONLY 'ANSWER: <number>' on the last line."),
    "chain_of_thought": ("Solve step by step. Think through it, THEN on the last "
                         "line write 'ANSWER: <number>' with just the final number."),
}
```

| Strategy | What it changes | Expected effect |
|----------|-----------------|-----------------|
| `zero_shot` | just asks for the answer | cheapest; weakest on multi-step problems |
| `few_shot` | shows 2 worked examples first | teaches the format/pattern; cheap-ish |
| `chain_of_thought` | tells it to reason step-by-step before answering | usually most accurate; most output tokens |

- Every strategy ends with the **same output contract**: a final line
  `ANSWER: <number>`. Holding the output format constant is what lets one parser
  score all three.

### Parsing the tagged answer
```python
ANSWER_RE = re.compile(r"ANSWER:\s*(-?\d+(?:\.\d+)?)")
```
- A regex that pulls the number out of `ANSWER: 150`. It allows a leading `-` and
  an optional decimal part, so integer and float answers both parse. Because each
  strategy is instructed to emit this tag, scoring doesn't care how much
  reasoning came before it.

### Asking one question
```python
def ask(client, system, question) -> tuple[float | None, int]:
    resp = client.messages.create(
        model=MODEL, max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": question}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    match = ANSWER_RE.search(text)
    value = float(match.group(1)) if match else None
    return value, resp.usage.output_tokens
```
- The **strategy string is the `system` prompt**; the problem is the lone user
  turn. Same block-join as Project 1 to get the text.
- Returns `(parsed_value_or_None, output_tokens)`. `None` means the regex found
  no `ANSWER:` tag — that counts as wrong. `out_tokens` is the cost signal.

### Scoring a strategy over the dataset
```python
def run_strategy(client, name, system) -> dict:
    correct = 0
    total_out_tokens = 0
    for row in DATASET:
        value, out_tokens = ask(client, system, row["q"])
        total_out_tokens += out_tokens
        if value is not None and abs(value - row["a"]) < 1e-6:
            correct += 1
    return {"strategy": name, "accuracy": correct / len(DATASET),
            "correct": correct, "n": len(DATASET), "out_tokens": total_out_tokens}
```
- Runs every problem, tallies `correct`, and sums output tokens. `abs(value -
  a) < 1e-6` is a **float-safe equality check** (never `==` on floats). A missing
  answer (`value is None`) fails the check and is scored wrong.

### The comparison table — the point of the project
```python
    print(f"{'strategy':<18}{'accuracy':<12}{'correct':<10}{'out_tokens':<12}")
    print("-" * 52)
    for r in results:
        print(f"{r['strategy']:<18}{r['accuracy']*100:>6.0f}%     "
              f"{r['correct']}/{r['n']:<7}{r['out_tokens']:<12}")
```
- Side-by-side accuracy and cost is the deliverable. The closing note frames it
  as a trade-off rather than declaring a single best strategy.

---

## 3. Running it

```bash
cd project_05_prompt_lab
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

A single-shot script: it runs all 3 strategies across all 5 problems (15 API
calls) and prints the table. No REPL.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Accuracy and token counts vary per run;
> the *shape* of the trade-off is the point, not these exact numbers.

```
Running 3 strategies on 5 problems...

strategy          accuracy    correct   out_tokens
----------------------------------------------------
zero_shot            80%     4/5       61
few_shot             80%     4/5       74
chain_of_thought    100%     5/5       342

Read it as a trade-off: CoT usually lifts accuracy but costs the most output
tokens. Few-shot can match it cheaper on easy tasks.
```

### What to notice
- `chain_of_thought` tends to top accuracy but has by far the largest
  `out_tokens` — the reasoning it writes out is tokens you pay for.
- `zero_shot` and `few_shot` are cheap; on this easy dataset few-shot may not beat
  zero-shot much, which is itself a finding ("few-shot didn't earn its cost here").
- Because this is a tiny 5-problem set, numbers wobble run to run — a real eval
  uses far more problems. That instability is a lesson, not a bug.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| A strategy scores 0% unexpectedly | model didn't emit the `ANSWER:` tag, so regex returns `None` | strengthen the "last line: ANSWER: <number>" instruction |
| CoT accuracy looks low / answers truncated | reasoning exceeded `max_tokens=512` before reaching the answer | raise `max_tokens` for the CoT strategy |
| Numbers differ every run | tiny dataset + model nondeterminism | add more `DATASET` rows for a stabler estimate |
| Float answer counted wrong | exact `==` would fail on `150.0` vs `150` | keep the `abs(value - a) < 1e-6` tolerance (already used) |
| Run feels slow | 15 sequential API calls | fewer problems/strategies, or parallelize the `ask` calls |

---

## 6. Experiments (make it yours)

1. Add harder, multi-step problems to `DATASET` (e.g. two-rate mixture problems)
   and watch the accuracy gap between zero-shot and chain-of-thought widen.
2. Add a 4th strategy — e.g. `"explain_then_answer"` — to `STRATEGIES` and compare
   its accuracy/cost against CoT. Does extra verbosity help or just cost more?
3. Add an **average-tokens-per-problem** column (`out_tokens / n`) to the table so
   cost is normalized and directly comparable across strategies.

## 7. Mastered when…
You can show, **with numbers**, where few-shot / CoT help and where they just
burn tokens — and you trust the measurement because the dataset has checkable
answers. This eval harness is a tiny preview of Project 26 (RAGAS) and Project 45
(agent evaluation). Next: **Project 6** leaves the API entirely and builds local
semantic search — the retrieval half of RAG.
