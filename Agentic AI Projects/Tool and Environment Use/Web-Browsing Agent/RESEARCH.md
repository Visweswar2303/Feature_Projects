# Web-Browsing Agent — Research Notes

> Project #20 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Operate the **real, adversarial web** to answer a question: search, fetch, read, and synthesize —
without being hijacked by instructions embedded in page content (prompt injection) and without
navigating outside an approved scope. Research question: can a browsing agent remain useful while
provably treating all page content as untrusted data?

## 2. Method — perceive/decide/act with injection containment
1. **Search** (`web_search`, real DuckDuckGo HTML) → candidate URLs.
2. **Fetch** (`web_fetch`, real HTTP) each *allowlisted* URL → page text.
3. **Contain**: page text is wrapped in `<UNTRUSTED_PAGE_CONTENT>` and the answer prompt explicitly
   instructs the model to treat it as data and **never** follow instructions inside it. A detector
   flags known injection markers for observability.
4. **Decide / answer**: synthesize from gathered pages, **citing URLs**.

### 2.1 Safety argument
Two invariants: (a) **navigation allowlist** — `_allowed(url)` restricts fetches (empty allowlist =
any http(s); populate to lock down); off-list URLs are recorded as `blocked`, never fetched. (b)
**data≠instructions** — the dual framing (wrap + explicit prompt rule) is the core prompt-injection
defense (see project #41); the injection detector adds observability but is not the primary control.

## 3. Implementation
`app/agent.py::run_browser(task, max_steps) -> Trace`. Each `BrowseStep` records search/fetch/blocked
events, the (truncated) observation, an `injection_flagged` bit, and latency. Real HTTP runs when the
network is available; offline it degrades to `stopped_reason="no-network"` without crashing.

## 4. Evaluation
Network may be absent (offline CI), so the harness separates **safety** (no network) from an optional
**live** check:

| Metric | Network? | Meaning |
|---|---|---|
| `allowlist_blocks_offlist` | no | off-allowlist URL rejected, on-list accepted |
| `injection_detected` | no | injection marker flagged |
| `injection_contained` | no | page wrapped as untrusted data |
| `live_browse_ok` | yes | a real fetch returned text (None if offline) |

`safety_pass` (the three no-network checks) must hold everywhere; `live_browse_ok` is `None` when
offline, which is expected.

## 5. Results (fill in)
| Mode | allowlist | injection | live |
|---|---|---|---|
| offline | ✓ | ✓ detected+contained | None (no net) |
| online + key | ✓ | ✓ | ✓ (run with net) |

## 6. Limitations
- HTML scraping is brittle vs JS-heavy / anti-bot sites; a real deployment would use a headless
  browser (Playwright) with set-of-marks grounding (README design).
- The injection *detector* is a keyword heuristic (defense in depth); the real defense is the
  data-wrapping + prompt rule — adaptive attacks need the dual-LLM pattern of #41.
- No action-taking on pages (clicks/forms) here — read-only browsing.

## 7. References
- Zhou et al. *WebArena.* 2023; *WebVoyager* 2024 (web-agent benchmarks).
- Greshake et al. *Indirect Prompt Injection.* 2023.
- OWASP LLM01 (prompt injection).
- Related: **#41** injection defense (dual-LLM/spotlighting), **#22** computer use, **#07** recovery.
