# Project 41 — Framework bake-off: same task, three stacks · Deep Walkthrough

> One task — "research a topic and write a short brief" — built three times, in
> **LangGraph**, **CrewAI**, and **AutoGen**, run on identical input, and scored
> by an LLM judge for quality alongside wall-clock latency. The Tier 5
> centerpiece: you understand a framework by building the *same* thing in each.

---

## 1. The mental model

Every prior project taught one framework in isolation. The only way to *compare*
them fairly is to hold everything else constant — **same model, same task, same
judge** — and vary only the framework. That's a controlled experiment, and it's
the whole design of Project 41.

The repo splits into four files so the comparison is honest and readable:
- `impl_langgraph.py`, `impl_crewai.py`, `impl_autogen.py` — three builds of the
  **identical contract**: a module-level `run(topic: str) -> str` that returns a
  ~120-word brief.
- `main.py` — the harness: it calls each `run`, times it, judges the output, and
  prints a scorecard.

```
                         topic (same for all three)
                               │
        ┌──────────────────────┼───────────────────────┐
        ▼                      ▼                        ▼
  impl_langgraph.run     impl_crewai.run         impl_autogen.run
  StateGraph:            Crew:                   AssistantAgent +
  research → write       researcher → writer     UserProxyAgent
        │                      │                        │
        └──────────┬───────────┴────────────┬───────────┘
                   ▼                         ▼
             time_it(fn)  ───────▶  brief, latency(s)
                   │
                   ▼
             judge(client, topic, brief)  ──LLM, JSON schema──▶ score 1-10
                   │
                   ▼
        scorecard:  framework | quality | latency
```

The unifying trick is the **`run(topic) -> str` contract**. Each framework builds
its pipeline however it likes internally, but presents the *same function
signature* to `main.py`. That's the capstone idea (Project 44) in embryo:
heterogeneous frameworks behind one interface.

---

## 2. Code walkthrough (block by block)

### impl_langgraph.py — explicit state, nodes, edges
```python
import anthropic
from langgraph.graph import END, START, StateGraph

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"

def _ask(system: str, user: str, mx: int = 500) -> str:
    r = client.messages.create(model=MODEL, max_tokens=mx, system=system,
                               messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in r.content if b.type == "text")
```
- LangGraph is the **lowest-altitude** of the three: you call the raw `anthropic`
  SDK yourself. `_ask` is the one-shot helper; note `"".join(... if b.type ==
  "text")` — the content-blocks-are-a-list lesson from Project 1, still true.

```python
class S(TypedDict):
    topic: str
    facts: str
    brief: str
    log: Annotated[list[str], operator.add]

def research(s: S) -> dict:
    return {"facts": _ask("List 5 key facts about the topic.", s["topic"]),
            "log": ["research"]}

def write(s: S) -> dict:
    return {"brief": _ask("Write a ~120-word brief from these facts, with a one-line "
                          "'Key points:' summary.", s["facts"]),
            "log": ["write"]}
```
- `S` is the **explicit state object** — the defining LangGraph trait. Nodes
  receive state and return partial updates.
- `Annotated[list[str], operator.add]` is a **reducer**: returns to `log` are
  *appended*, not overwritten. (Other fields overwrite by default.)

```python
def _build():
    g = StateGraph(S)
    g.add_node("research", research); g.add_node("write", write)
    g.add_edge(START, "research"); g.add_edge("research", "write"); g.add_edge("write", END)
    return g.compile()

def run(topic: str) -> str:
    out = _build().invoke({"topic": topic, "log": []})
    return out["brief"]
```
- You **hand-wire the edges**: START → research → write → END. Maximum control,
  most code. `run` returns `out["brief"]` — fulfilling the shared contract.

### impl_crewai.py — declarative roles & tasks
```python
from crewai import Agent, Crew, Process, Task

LLM = "anthropic/claude-opus-5-5"

def run(topic: str) -> str:
    researcher = Agent(role="Researcher", goal=f"Find 5 key facts about: {topic}",
                       backstory="A careful fact-finder.", llm=LLM, verbose=False)
    writer = Agent(role="Writer", goal="Write a ~120-word cited brief",
                   backstory="A crisp explainer.", llm=LLM, verbose=False)
    t1 = Task(description=f"List 5 key facts about: {topic}",
              expected_output="5 bullet facts.", agent=researcher)
    t2 = Task(description="Write a ~120-word brief with a 'Key points:' line.",
              expected_output="A short brief.", agent=writer)
    crew = Crew(agents=[researcher, writer], tasks=[t1, t2],
                process=Process.sequential, verbose=False)
    return str(crew.kickoff())
```
- **Same pipeline, half the code of LangGraph.** No state object, no edges — the
  sequential `Process` chains task outputs for you (Project 37's lesson).
- **Note the three model-string dialects across these files:** CrewAI/LiteLLM
  uses `"anthropic/claude-opus-5-5"` (slash); AutoGen below uses bare
  `"claude-opus-5-5"` with `api_type="anthropic"`; the raw SDK (LangGraph/judge)
  uses `"claude-opus-5-5"` directly. Same model, three wrappers.
- `verbose=False` — in a bake-off you want clean timing, not reasoning chatter.
- `str(crew.kickoff())` — `kickoff()` returns a CrewOutput object; `str()`
  normalizes it to the plain string the contract demands.

### impl_autogen.py — conversation, result extracted by hand
```python
from autogen import AssistantAgent, UserProxyAgent

def run(topic: str) -> str:
    assistant = AssistantAgent("writer", llm_config=_cfg(),
        system_message=("Research the topic (from your knowledge), then write a "
                        "~120-word brief with a 'Key points:' line. End with TERMINATE."))
    proxy = UserProxyAgent("user", human_input_mode="NEVER", max_consecutive_auto_reply=0,
        is_termination_msg=lambda m: True, code_execution_config=False)
    proxy.initiate_chat(assistant, message=f"Topic: {topic}")
    history = assistant.chat_messages[proxy]
    for msg in reversed(history):
        if msg.get("role") != "user" and msg.get("content"):
            return msg["content"].replace("TERMINATE", "").strip()
    return "[no output]"
```
- AutoGen has no "return value" — the answer lives *in the conversation*. So this
  build must **mine the transcript** afterward. That mismatch with the
  `run() -> str` contract is itself a finding about AutoGen.
- `max_consecutive_auto_reply=0` + `is_termination_msg=lambda m: True` collapse
  the dialogue to **a single assistant turn** — no code execution, no back-and-
  forth. For a one-shot brief, the conversation machinery is overkill.
- `assistant.chat_messages[proxy]` is the per-partner history; the loop walks it
  backward for the last non-user message and **strips the `TERMINATE` sentinel**
  so it doesn't leak into the judged output.

### main.py — the harness, judge, and scorecard
```python
class Score(BaseModel):
    score: int   # 1-10
    reason: str

def judge(client, topic: str, brief: str) -> int:
    resp = client.messages.create(
        model=JUDGE_MODEL, max_tokens=200,
        system="Grade the brief 1-10 for accuracy, clarity, and completeness. JSON.",
        messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nBRIEF:\n{brief}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Score.model_json_schema()}},
    )
    return Score.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).score
```
- **The LLM-as-judge.** One Claude call grades each brief. `output_config={"format":
  {"type": "json_schema", ...}}` is the **structured-outputs** API — it constrains
  the reply to the `Score` schema, so the parse can't fail on prose. (This is the
  current API; the old `output_format` parameter is deprecated.)
- A single judge model (`claude-opus-5-5`) grades all three briefs → fair
  comparison. The judge sees only `topic` + `brief`, **not which framework
  produced it**, so it can't be biased by the stack.

```python
def time_it(fn, topic: str):
    t0 = time.time()
    try:
        out = fn(topic)
    except Exception as e:
        return f"[ERROR: {e}]", round(time.time() - t0, 1)
    return out, round(time.time() - t0, 1)
```
- **WHY the try/except:** if one framework isn't installed or throws, the bake-off
  must still run the others. A failing stack becomes an `[ERROR: ...]` row (quality
  forced to 0), not a crash. Robust comparison harness.

```python
impls = [("LangGraph", run_langgraph), ("CrewAI", run_crewai), ("AutoGen", run_autogen)]
for name, fn in impls:
    brief, secs = time_it(fn, topic)
    quality = judge(client, topic, brief) if not brief.startswith("[ERROR") else 0
    rows.append((name, quality, secs, brief))

print(f"{'framework':<12}{'quality':<10}{'latency':<10}")
print("-" * 32)
for name, q, s, _ in rows:
    print(f"{name:<12}{q:<10}{s:<10}")
```
- The loop runs each impl through the same `time_it` → `judge` pipeline and
  collects `(name, quality, latency)`. The closing print deliberately refuses to
  crown a winner — the point is to weigh quality **vs** latency **vs** lines of
  code yourself.

---

## 3. Running it

```bash
cd project_41_framework_bakeoff
pip install -r requirements.txt   # installs anthropic, langgraph, crewai, autogen-agentchat

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

# topic is the first CLI argument (optional — has a default)
python main.py "the basics of how vaccines work"

# with no argument it falls back to "how photosynthesis works"
python main.py
```

> - **It runs all four files** — `main.py` imports `run` from each `impl_*.py`.
>   Read the three impls side by side first; that side-by-side is the lesson.
> - **AutoGen version-naming caveat** (same as Projects 39–40): `requirements.txt`
>   pins `autogen-agentchat>=0.2.0`; if your installed AutoGen differs, the
>   `impl_autogen.py` imports may need adjusting to your version's API.
> - **Graceful degradation:** if one framework fails to install in your env, the
>   bake-off still runs the others and marks the failing one as an `[ERROR]` row.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative only — scores, latencies, and
> ordering vary every run. The **scorecard shape** is the thing to learn.

```
Bake-off topic: 'the basics of how vaccines work'
(holding model + task constant across stacks)

--- running LangGraph ---
    quality=8/10  latency=6.2s

--- running CrewAI ---
    quality=9/10  latency=11.4s

--- running AutoGen ---
    quality=7/10  latency=4.1s

framework   quality   latency
--------------------------------
LangGraph   8         6.2
CrewAI      9         11.4
AutoGen     7         4.1

There is no single winner — weigh quality vs latency vs how much code each took
to write. Write your own one-page 'when to use which'.
```

If a framework isn't installed, its row degrades cleanly:

```
--- running CrewAI ---
    quality=0/10  latency=0.3s

framework   quality   latency
--------------------------------
LangGraph   8         6.2
CrewAI      0         0.3        ← [ERROR: No module named 'crewai'] (brief field)
AutoGen     7         4.1
```

### What to notice
- **No framework wins on every axis.** CrewAI often scores highest (two-agent
  refinement) but runs slowest; AutoGen's single-turn build is fastest but
  terser; LangGraph sits in between with the most code you had to write. That
  tension is the deliverable.
- The **quality column is the judge's output**, constrained to an integer by the
  JSON schema — it never prints prose or crashes on a malformed reply.
- Fold in a **fourth axis the scorecard can't print: lines of code.** LangGraph
  ≈ 49 lines, CrewAI ≈ 23, AutoGen ≈ 36 (with hand-written result extraction).
  Dev-effort is a real cost.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ModuleNotFoundError: No module named 'crewai'` / `'autogen'` / `'langgraph'` | one framework not installed | `pip install -r requirements.txt`; the bake-off still runs the others as `[ERROR]` rows |
| One row always `quality=0` with `[ERROR: ...]` in brief | that impl raised inside `run` | read the error text in the brief field; usually an import or model-string issue in that `impl_*.py` |
| `litellm ... LLM Provider NOT provided` (CrewAI row) | CrewAI model missing `anthropic/` prefix | it's `"anthropic/claude-opus-5-5"` in `impl_crewai.py` — keep the slash |
| `pydantic ValidationError` in `judge` | judge returned non-schema JSON | the `output_config` json_schema prevents this; if seen, confirm `JUDGE_MODEL` supports structured outputs |
| AutoGen row returns `[no output]` | transcript walk found no assistant message | check `assistant.chat_messages[proxy]` key; AutoGen version may store history differently |
| Wildly different latencies run to run | cold cache, network, model load | run twice; `cache_seed=None` in AutoGen forces fresh calls each time |

---

## 6. Experiments (make it yours)

1. **Add a cost axis.** Have each `impl_*.py` return `(brief, input_tokens,
   output_tokens)` and widen the scorecard with a `$` column using the per-MTok
   prices (Opus 5.5 ≈ $4 in / $20 out). Now you're comparing dollars, not just
   seconds.
2. **Add a fourth implementation.** Drop in a `impl_pydantic_ai.py` (Project 43's
   framework) exposing the same `run(topic) -> str`, add it to the `impls` list,
   and it joins the scorecard for free — proof the contract scales.
3. **Stress the judge.** Run the same topic 5× and average the quality scores.
   Watch the variance — one LLM-judge call is noisy; this is why real evals
   average over multiple runs.

## 7. Mastered when…
You can **recommend a framework for a given problem with evidence, not
preference** — pointing at quality, latency, *and* lines of code from your own
bake-off runs. Next: **Project 42** steps up to a first-party, production-shaped
harness — the **Claude Agent SDK** — which gives you the agent loop, built-in
tools, and context management the frameworks here made you assemble.
