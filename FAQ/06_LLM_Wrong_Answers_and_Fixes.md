# 06 — When the LLM Gives a Wrong Answer: Detect & Fix

The most important operational question in a regulated AI system: **a user asks something
and the LLM answers wrong. How do you detect it, and how do you fix it?** This file covers
the failure modes, how to catch each one, and the concrete fixes — tied to this platform.

---

### Q1. What are the *types* of "wrong answer"? (You fix each differently)

| Failure | What it looks like | Root cause |
|---|---|---|
| **Hallucination** | Confident answer with facts not in any source | Model filled a gap from memory |
| **Wrong retrieval** | Answer is faithful to context, but the *context was wrong* (wrong batch, wrong SOP) | Retrieval failed, not the LLM |
| **Incomplete** | Partially right, missed a required clause | `top_k` too low / context recall low |
| **Outdated** | Cites a superseded SOP/guideline | Stale document in the store |
| **Misread question** | Answers a different question | Ambiguous query / weak prompt |
| **Injection-driven** | Follows instructions hidden in a document or question | Prompt injection |

**Key diagnostic:** always ask *"is this a retrieval problem or a generation problem?"*
first — the fix is completely different.

---

### Q2. How do you *detect* a wrong answer automatically?

1. **RAGAS faithfulness score** — measures whether each claim in the answer is supported by
   the retrieved context. Low faithfulness = hallucination. This is the single most useful
   signal.
2. **Groundedness / citation check** — require the model to cite the source chunk for each
   claim; if a sentence has no supporting chunk, flag it.
3. **A validation node / second agent** — an independent LLM call (or a specialist agent)
   checks the draft answer against the source before release (see `04` Q5–Q6).
4. **Confidence & abstention** — if retrieval similarity is below a threshold, the agent
   should say *"I don't have a grounded answer"* rather than guess.
5. **User feedback** — thumbs-down / correction captured and routed to review.

> **Implemented in this project:** the LangGraph `validate` node (see `04` Q4) is where
> faithfulness/groundedness is enforced; a failed check loops back to retrieve or escalates
> instead of answering.

---

### Q3. A user got a wrong answer. Walk me through the fix, step by step.

**Step 1 — Reproduce & classify.** Pull the audit-log entry (`audit_log` table) for that
query: the exact question, the retrieved chunks, and the answer. Is the answer faithful to
the retrieved chunks?
- **Faithful but wrong → retrieval problem** (go to Q4).
- **Unfaithful to good chunks → generation problem** (go to Q5).

**Step 2 — Apply the matching fix** (below).

**Step 3 — Add a regression test.** Capture the question + expected grounded answer into the
eval set so it can never silently regress. Re-run RAGAS.

**Step 4 — Deploy via CI** and keep the eval set in the pipeline (see `11`).

---

### Q4. Fixing a **retrieval** problem (the right chunk wasn't found/used)

- **Add BM25 / hybrid search** — if the question hinged on an exact batch ID or code that
  vector search missed, hybrid retrieval is the fix (see `03`). This is the #1 fix for
  "it returned the wrong batch".
- **Raise `RAG_FETCH_K`** so the correct chunk is in the candidate net, and let re-ranking
  surface it.
- **Add a cross-encoder re-ranker** so the truly relevant chunk ranks above near-misses.
- **Fix chunking** — if the answer spans a chunk boundary, increase overlap or chunk size.
- **Fix metadata filters** — an over-aggressive RBAC/jurisdiction filter can hide the right
  chunk; verify the user *should* see it.
- **Re-ingest / update** the document if it was stale or never ingested.

> **Implemented in this project:** these are mostly **config, not code** —
> `RAG_FETCH_K`, `RAG_TOP_K`, `RAG_USE_MMR`, `RAG_MMR_LAMBDA` in `.env.example`, plus adding
> the BM25 retriever from `03`.

---

### Q5. Fixing a **generation** problem (good context, bad answer)

- **Strengthen the prompt** — instruct: *"Answer ONLY from the provided context. If the
  context does not contain the answer, say so. Cite the source for each claim."*
- **Lower temperature** — for regulatory/medical Q&A use a low/zero temperature for
  deterministic, conservative output (see `09`).
- **Add the validation/reviewer agent** — a second pass that rejects unsupported claims (`04`).
- **Few-shot examples** in the prompt showing the exact grounded, cited answer format.
- **Fine-tune** only if prompt + retrieval fixes are exhausted and the error is systematic
  across many queries (see `09`).

---

### Q6. How do you fix answers that follow **injected instructions** (prompt injection)?

- Treat the question **and** retrieved documents as **untrusted**. The system prompt
  explicitly says to ignore any instructions found inside them.
- Separate *data* from *instructions* in the prompt structure.
- Validate output: an answer that suddenly ignores the source or tries to reveal other data
  is flagged by the validation node.
- Apply output guardrails (PII/again content scan) before release (see `05` Q6).

---

### Q7. How do you make the system *self-correct* instead of just failing?

This is where **the agent loop and multi-agent come in**:
- The LangGraph `validate` node detects a low-faithfulness draft and **loops back** to
  retrieve with a wider net or a reformulated query, then re-answers.
- If it still can't ground an answer after N tries, it **escalates**: either to a
  multi-agent crew (a specialist retriever + compliance reviewer, see `04` Q5) or to a
  **human-in-the-loop** interrupt for a qualified reviewer.
- Failing safe ("I cannot provide a grounded answer; routed to a specialist") is the correct
  outcome in pharma — **never** a confident guess.

---

### Q8. How do you prevent the same wrong answer from recurring?

1. Add the case to the **RAGAS eval set** as a regression test.
2. Run the eval set in **CI** on every change (GitHub Actions / GitLab CI, see `11`) — a
   regression fails the build before it ships.
3. Track faithfulness/relevance metrics over time; a drop flags a regression (e.g. after a
   model upgrade or a re-ingest).
4. Keep a feedback loop: user corrections → review → eval set → fix. Continuous improvement,
   with every change auditable.

---

### Q9. Summary — the fix decision tree

```
Wrong answer reported
      │
      ▼
Pull audit log (question + retrieved chunks + answer)
      │
      ▼
Is the answer faithful to the retrieved chunks?
   ├── NO  → GENERATION problem → prompt / temperature / validation agent / fine-tune   (Q5)
   └── YES → RETRIEVAL problem  → hybrid+BM25 / fetch_k / re-rank / chunking / re-ingest (Q4)
      │
      ▼
Add to RAGAS eval set  →  run in CI  →  monitor faithfulness over time  (Q8)
      │
      ▼
If still ungroundable at runtime → self-correct loop → escalate to multi-agent / human (Q7)
```

---

### Q10. How do you tell a hallucination from a wrong-retrieval failure *quickly*?

Compare the answer against the chunks the system actually retrieved (both are in the audit
log):

- If every claim in the answer **appears in the retrieved chunks** but the answer is still
  wrong → the *chunks* were wrong. **Retrieval problem** (fix per Q4).
- If the answer contains claims that are **not in any retrieved chunk** → the model invented
  them. **Generation problem / hallucination** (fix per Q5).

This single comparison — "is the answer traceable to the context?" — is the fastest triage,
and it's exactly what the RAGAS faithfulness metric automates.

---

### Q11. What is "faithful but useless" and why is it dangerous?

An answer can be perfectly faithful to the retrieved context yet still fail the user — because
the *context itself* was irrelevant or wrong. Faithfulness only measures "did the model stick
to the chunks," not "were the chunks right." That's why you need **both** faithfulness
(generation health) *and* context precision/recall (retrieval health). A system optimized only
for faithfulness can confidently answer from the wrong document and score well — the most
insidious failure in a regulated setting.

---

### Q12. Should the system ever answer with low confidence, with a caveat?

In pharma, generally **no** for safety- or compliance-relevant questions. A hedged answer
("this might be...") is still an answer a user may act on. The correct behavior is to
**abstain and escalate** rather than caveat. Caveated answers are acceptable only for clearly
non-critical, informational queries, and even then the abstention threshold should be
conservative. The principle from `04`/`09` holds: *fail safe, not fluent.*

---

### Q13. How do you detect that answers are silently degrading over time (drift)?

Three monitors:

1. **Metric trend** — track RAGAS faithfulness/relevance on a fixed eval set run on a schedule;
   a downward trend flags regression.
2. **Abstention rate** — a sudden rise or fall in "not found" responses signals retrieval or
   data changes.
3. **Feedback rate** — a climbing thumbs-down rate is an early warning even before metrics move.

Common drift triggers: a model version change, a re-ingest that altered chunking, or new
documents that shifted the corpus distribution. The eval-set-in-CI pattern (Q8) catches most
of these *before* release.

---

### Q14. A number in the answer is wrong (e.g. a deviation limit). How is that handled?

Numeric errors are high-severity in pharma and get extra guards:

- **Exact-span citation** — the number must trace to a specific chunk; if the model produced a
  figure not present verbatim in the context, flag it (a common hallucination is a
  *plausible-but-invented* number).
- **Validation node check** — confirm the cited value matches the source chunk's text.
- **Prefer extraction over generation** — for critical figures, pull the value directly from
  the retrieved text rather than letting the model restate it, reducing paraphrase errors.

A wrong number that *looks* right is exactly the kind of error the citation-required design is
built to catch.

---

### Q15. How do you handle an ambiguous question that could be read two ways?

- **Clarify** — the agent can ask a follow-up ("Do you mean batch XYZ-2026-0147 or the product
  line?") rather than guessing.
- **Disambiguate via metadata** — if context makes one reading far more likely, proceed but
  state the assumption explicitly.
- **Abstain** — if the ambiguity is safety-relevant and unresolved, don't answer.

The failure to avoid is silently picking one interpretation and answering confidently — the
user never learns their question was ambiguous.

---

### Q16. What role does logging play in fixing wrong answers?

It's the foundation — you cannot fix what you cannot reproduce. The audit log captures the
exact question, retrieved chunk IDs and versions, model/temperature/prompt version, and the
answer. That lets you **replay the failure deterministically**, classify it (retrieval vs.
generation), fix the right layer, and prove the fix. Without this record every "wrong answer"
report is unfalsifiable guesswork. (See `05` Q7 and `10` for the audit design.)

---

### Q17. Can you fully eliminate wrong answers?

No — and claiming otherwise is itself a risk. LLMs are probabilistic; retrieval is imperfect;
documents go stale. The goal is not zero errors but a **system that fails safe**: detects
likely-wrong answers, abstains when it can't ground them, escalates to humans for anything
critical, and makes every answer reproducible and auditable. The honest posture — "we minimize
and contain errors, with a human accountable for critical output" — is also the compliant one
(see `10` and the `README.md` §12 disclaimer).

---

### Q18. How do you catch a wrong answer that is *confident, fluent, and cited* — but still wrong?

This is the hardest case, because surface signals all look good. It usually means the **citation
is real but misapplied** — the model cited a chunk that's on-topic but doesn't actually support
the specific claim. Defenses: a validation step that checks the *claim-to-citation* link (does
the cited chunk truly entail this sentence?), not just that a citation exists; **numeric/entity
verification** against the source (Q14); and the independent reviewer agent reading the source
afresh (`04` Q16). RAGAS faithfulness targets exactly this — it scores whether claims are
*entailed by* context, not whether a citation is merely present.

---

### Q19. The same question gives different answers on different runs. Is that a bug?

It's usually **temperature above zero** introducing sampling randomness (`09` Q12). For a
regulated Q&A system this non-determinism is itself a problem — reproducibility is a compliance
requirement (`10` Q4) — so the fix is a low/zero temperature plus logging the model version and
settings so any variation is attributable. Note that even at temperature zero, answers can shift
across *model versions* or after a *re-ingest* changed the retrieved context, so "different
answers" always warrants checking whether the model, the config, or the corpus moved.

---

### Q20. How do you debug "it used to work, now it doesn't" after no code change?

If code didn't change, something *underneath* did. Check, in order: (1) **model version** — a
hosted model updated silently (`12` Q7); (2) **the corpus** — a re-ingest altered chunking or a
document was updated/removed; (3) **config drift** — an env value changed (`RAG_TOP_K`, a
threshold); (4) **a dependency** bump changed behavior. The audit log pins model/version/config
per answer, so comparing a known-good past record against a failing current one localizes the
change fast. This is why versioning everything that touches an answer is a debugging feature, not
just compliance.

---

### Q21. When is the right fix to *change the data* rather than the model or retrieval?

When the root cause is the **source itself**: the document is outdated (superseded SOP, `10`
Q6), was never ingested, was extracted badly (garbled text from a PDF, `07` Q9), or is
duplicated/conflicting (`02` Q20). No amount of prompt tuning or re-ranking fixes a corpus that
doesn't contain the right, clean, current answer. The triage question extends: after confirming
it's a retrieval problem, ask *"is the right content even in the store, correctly?"* — if not,
the fix is ingestion, not retrieval parameters.

---

### Q22. How do you balance "abstain more" (safe) against "abstain too much" (useless)?

Push the abstention threshold up and you cut hallucinations but also refuse answerable
questions, frustrating users and eroding trust; push it down and you answer more but risk
confident errors. The resolution is **calibration against a labeled set**: measure, at each
threshold, how many true-answerable questions you refuse (false abstentions) versus how many
wrong answers you let through. Tune to the point where the residual wrong-answer rate is
acceptable for the risk — stricter for safety-critical queries, looser for informational ones.
Monitoring abstention rate over time (Q13) catches drift in either direction.

---

### Q23. How do you handle an answer that is correct but incomplete in a dangerous way?

Incompleteness can be worse than a wrong answer — "Drug A is safe in renal impairment" is
dangerous if it omits "but contraindicated in hepatic impairment." The answer is *faithful* to
what was retrieved, so faithfulness scoring passes; the failure is **context recall** — retrieval
didn't surface *all* the relevant chunks (`02` Q9). Fixes: raise `fetch_k`, use MMR for coverage
of multiple facets (`02` Q6), and prompt the model to note when it may be giving a partial answer.
For safety-critical queries, completeness checks (did we retrieve all contraindication chunks?)
matter as much as faithfulness.

---

### Q24. How do you classify *severity* of a wrong answer, and why does it change the response?

Not all wrong answers are equal. A severity scale: **catastrophic** (wrong dosage, missed
contraindication — patient-safety impact), **serious** (wrong compliance conclusion), **moderate**
(wrong but non-critical fact), **cosmetic** (formatting, minor imprecision). Severity drives the
response: catastrophic failures demand immediate rollback, a regression test, *and* a review of
why guardrails didn't catch it; cosmetic ones go in the backlog. It also drives the abstention
threshold (`06` Q22) — the platform should be far more willing to abstain on catastrophic-risk
queries. Triage by severity, not just by count.

---

### Q25. What is an adversarial / red-team test for this system, and what would it probe?

Deliberately trying to *break* the platform to find failures before users do: injection attempts
(hidden instructions in documents and questions, `05` Q6), queries crafted to elicit ungrounded
answers, negation/polarity traps (`02` Q32), near-duplicate-entity confusion (wrong batch, `03`
Q22), unanswerable questions probing whether it abstains, and jailbreak attempts on the system
prompt. Each caught failure becomes a regression test (`06` Q8). Red-teaming complements the
eval set: the eval set proves it does the right thing on known cases; red-teaming hunts the
unknown ways it does the wrong thing.

---

### Q26. If a wrong answer already reached a user, what's the incident response?

Treat it like any defect with safety implications: **contain** (if systemic, can you disable the
affected path or roll back? `11` Q16), **assess impact** (pull the audit log — who else got
similar answers? `12` Q13), **notify** the accountable humans per severity (Q24), **fix** at the
right layer (retrieval/generation/data, `06` Q3/Q21), **add a regression test**, and **document**
the incident for the compliance record. The audit trail is what makes impact assessment
possible — without it you can't know who else was affected. Fast, honest, traceable response is
itself part of the compliant posture.

---

### Q27. How do you avoid "fixing" one wrong answer and silently breaking ten others?

The classic regression trap — a prompt tweak or threshold change that helps the reported case but
hurts others. The guard is the **eval set run in CI** (`06` Q8, `11` Q15): any fix is validated
against the *whole* labeled set, not just the one failing case, so a net-negative change fails the
build before shipping. Add the new case to the eval set first (so it's protected), then make the
fix, then confirm aggregate metrics didn't regress. Never tune against a single example in
isolation — local fixes with no global check are how quality death-spirals start.

---

### Q28. How do you distinguish a model problem from a prompt problem when generation is bad?

Both produce unfaithful or badly-formatted answers over good context (`06` Q5), so isolate by
**changing one thing**: tighten or restructure the prompt and re-run on the same cases. If the
prompt fix resolves it, it was a prompt problem (the model *could* do it, you weren't asking
well). If a well-engineered prompt still fails systematically across many cases, it's a model
capability/behavior problem — then consider temperature, a different model, or fine-tuning (`09`
Q27, Q10). Order matters: exhaust the cheap, reversible prompt fixes before the expensive,
committing model changes. Most "the model is bad" complaints are actually prompt problems.

---

### Q29. What is calibration, and why does an overconfident model matter here?

Calibration is whether a model's *confidence* matches its *accuracy* — a well-calibrated model is
right about as often as it "sounds" right. LLMs are typically **overconfident**: they phrase
guesses as fluently as facts (`09` Q27), so confidence in the wording is not a reliable signal of
correctness. This is why the platform doesn't trust the model's apparent certainty — it relies on
**external** signals instead: grounding against sources, faithfulness scoring, relevance
thresholds. Treating fluent confidence as evidence of correctness is precisely the trap that lets
a confident-but-wrong answer through (`06` Q18).

---

### Q30. How do you handle a question where the documents are simply wrong or outdated?

RAG faithfully reflects its sources — so if the *source* is wrong (an error in an SOP) or outdated
(a superseded guidance that wasn't retired, `10` Q6), the answer will be faithfully wrong. No
retrieval or prompt tuning fixes this; the fix is **in the data**: correct or retire the document
(`06` Q21), and strengthen the ingestion/versioning discipline that let a stale document stay
active (`07` Q11). It also argues for surfacing document version/effective-date in answers so a
reviewer can notice "this cites a 2019 revision" and catch a data-currency problem the model can't
see.

---

### Q31. What's the right way to collect and use user feedback without it biasing the system?

User feedback (thumbs-down, corrections) is a valuable signal (`06` Q8) but a noisy, biased one —
users may dislike *correct* abstentions, or confidently "correct" an answer that was actually
right. So feedback should **route to expert review**, not auto-update the system: a flagged answer
is investigated, classified (`06` Q3), and only becomes an eval-set case once an expert confirms
the correct grounded answer. Letting raw user feedback directly tune behavior would teach the
system to be *popular* rather than *correct* — in pharma those diverge, and correct must win.
Feedback opens an investigation; it doesn't close one.

---

### Q32. How do you know your eval set itself is good enough to trust?

The eval set is the foundation of every quality claim (`12` Q31), so its quality bounds
everything. Signs of a trustworthy set: it's **expert-authored** with known-correct answers tied
to specific source chunks, **covers the real query distribution** (not just easy cases),
**includes unanswerable and adversarial cases** (`06` Q25), and **grows** as new failures are
found (`06` Q27). Risks: a set that's too small, too easy, or skewed toward answerable questions
will show green metrics while real-world performance is worse. Periodically audit the eval set
against actual production queries — if they've drifted apart, the metrics are measuring the wrong
thing.

---

### Q33. How do you tell whether a wrong answer is a one-off or a systematic pattern?

A single wrong answer could be noise (temperature, an unlucky retrieval) or the tip of a pattern.
Distinguish by **aggregating**: pull similar queries from the audit log (`12` Q13) and check
whether they fail too, run the failing case's *category* against the eval set, and look at metric
trends for that query type (`06` Q13). A one-off gets a regression test and a fix at the specific
layer; a systematic pattern justifies a bigger intervention (re-chunking, a prompt redesign, a
model change). Treating a systematic failure as a one-off (patching the single case) leaves the
pattern live; treating a one-off as systematic over-engineers a fix. Aggregation tells you which.

---

### Q34. What's the danger of "prompt patching" — fixing each wrong answer by adding to the prompt?

Each wrong answer tempts a new prompt instruction ("also, never do X"). Done repeatedly, the system
prompt bloats into a brittle, contradictory list that costs context tokens (`09` Q29), slows the
model, and whose rules start conflicting — and a later addition can silently break an earlier one
(the regression trap, `06` Q27). Prompt patching also masks root causes that belong elsewhere (a
retrieval or data problem dressed up as a prompt rule). The discipline: fix at the *right layer*
(`06` Q3), keep the prompt principled and tested against the whole eval set, and resist the
reflex to bolt on a rule per incident. A prompt is a designed artifact, not an incident log.

---

### Q35. How do you handle answers that are wrong because the question contained a false premise?

"What's the antidote for Drug A overdose?" when Drug A has none — the question *assumes* something
false. A naive system answers the assumed question and invents an antidote. The right behavior is to
**challenge the premise**: retrieve, find no supporting evidence for the assumption, and respond
"there is no documented antidote for Drug A" rather than fabricating one. This needs the abstention/
grounding discipline (`06` Q22) plus a prompt that permits contradicting the question's premise, not
just answering it. False-premise questions are a sneaky hallucination trigger — the model's
helpfulness bias pushes it to satisfy the assumption; grounding must override that.

---

### Q36. When should a wrong answer trigger disabling a feature vs. a targeted fix?

Severity and scope decide (`06` Q24, Q33). A **targeted fix** suits a contained, low-severity,
one-off issue. **Disabling the feature/path** (`11` Q16) is warranted when the failure is
**high-severity and systematic** — e.g. a whole query category returns dangerous answers, or a
model/data change broke grounding broadly. Disabling trades availability for safety, which in
pharma is the right trade when the alternative is serving harmful answers while you investigate
(fail-safe at the feature level, `06` Q17). The decision is the same risk calculus as abstention,
scaled up: when in doubt on a safety-critical, widespread failure, stop serving it rather than
hope the targeted fix holds.

---

### Q37. How do you avoid over-trusting RAGAS or any automated metric?

Automated metrics (RAGAS faithfulness, etc.) are LLM-judged and imperfect — they can miss subtle
errors or penalize correct-but-unusual answers (`06` Q32). Over-trusting them means shipping on a
green number that doesn't reflect reality. Guards: **validate the metric against human expert
judgment** on a sample (does high faithfulness actually mean correct *here*?), **triangulate** with
a second evaluator (`02` Q25 mentions alternatives), watch **trends** more than absolute values
(`06` Q13), and keep humans in the loop for high-stakes outputs (`10` Q17). The metric is a
powerful *screening* tool and regression gate — not a substitute for expert judgment on what
"correct" means in a regulated domain. Use it to catch what it catches, and don't assume green
equals safe.

---

### Q38. How do you catch wrong answers in production, not just in the eval set?

The eval set catches *known* failure types before release (`06` Q27); production catches the
*unknown* ones. Production detection relies on: **online faithfulness/relevance sampling** (score a
fraction of live answers, `11` Q31), **user feedback** routed to review (`06` Q31), **abstention-
rate monitoring** (`06` Q13), **anomaly flags** (an answer with no valid citation, an unusual
pattern), and spot **human review** of sampled answers. Production is where real query diversity
surfaces failures no eval set anticipated — which then *become* eval cases (`06` Q32). The eval set
and production monitoring are a loop: the eval set guards the known, production discovers the new,
and discoveries feed back into the eval set.

---

### Q39. What's the difference between a wrong answer and an unhelpful-but-correct answer?

Both leave the user unsatisfied, but they're different problems. A **wrong answer** is a correctness
failure (hallucination, wrong retrieval, `06` Q1) — dangerous, the priority. An **unhelpful-but-
correct** answer is right yet useless: too vague, over-hedged, abstained when it could have answered
(`06` Q22), or technically-correct-but-missed-the-intent (`04` Q34). The fixes differ: wrong answers
need grounding/retrieval fixes; unhelpful ones need better prompting, coverage, or threshold tuning.
Don't conflate them — chasing "unhelpful" with correctness guards (more abstention) makes it *more*
unhelpful, and chasing "wrong" with helpfulness pressure (answer more!) makes it *more* wrong. Name
which one you have first.

---

### Q40. How do you handle a model that's *right* but in a non-compliant *format* (missing citations, wrong structure)?

This is a generation/format problem, not a correctness one — the facts are fine, the *presentation*
violates requirements (no citation, wrong structure, `02` Q42). Fixes, cheapest first: **strengthen
the prompt** to demand the format, **few-shot examples** showing the exact cited structure (`09`
Q34), **structured output** constraints so the shape is enforced not hoped (`09` Q19), and a
**validation check** that rejects answers missing required elements (an answer with no citation is
blocked, `06` Q18). In a regulated platform, format *is* substance — an uncited correct answer fails
the traceability requirement (`10` Q4), so "right but non-compliant format" is treated as a failure
to fix, not a cosmetic nicety.

---

### Q41. What role does temperature play in the *consistency* of wrong answers, and why does that matter for debugging?

At non-zero temperature, the same query can be right once and wrong the next run (`06` Q19) — which
makes wrong answers **intermittent and hard to reproduce**, the worst kind to debug. Low/zero
temperature makes behavior **consistent**: a wrong answer stays wrong on replay, so you can
reproduce, classify (`06` Q3), fix, and verify the fix deterministically. Consistency is a debugging
*and* compliance asset (`10` Q16) — you can't fix a bug you can't reproduce, and you can't audit a
system that answers differently each time. So beyond reducing hallucination, low temperature buys
*reproducible failure*, which is what makes systematic improvement possible.

---

### Q42. How do you prevent a model from being "helpful" in a dangerous way?

LLMs are trained to be helpful (`09` Q17), which in pharma can be dangerous: answering a false-
premise question (`06` Q35), filling a gap with a plausible guess rather than abstaining (`06` Q17),
or giving safety advice it shouldn't. The platform counteracts the helpfulness bias with explicit
*permission to refuse*: a system prompt that says "it is correct to say you don't know," a relevance
threshold that forces abstention (`06` Q22), and validation that blocks ungrounded helpfulness. The
reframing matters — the model's instinct is "be helpful by answering"; the platform retrains that to
"be helpful by being *right or honest about not knowing*." Dangerous helpfulness is a real failure
mode, and the fix is designing abstention to override the model's eagerness to please.

---

### Q43. How do you handle a wrong answer caused by the *question* being wrong (typo, wrong ID)?

Sometimes the answer is "wrong" because the *input* was — a mistyped batch ID, a wrong SOP number. A
naive system retrieves for the typo'd ID, finds nothing good, and either abstains (fine) or answers
about the *wrong* entity (dangerous, `03` Q22). Handling: **validate the identifier** where possible
(does batch "XYZ-2026-0417" exist? did they mean "0147"?), surface a **"did you mean"** clarification
(`04` Q32), and have the agent confirm the entity in its answer so a reviewer catches a mismatch
(`04` Q12). The fix isn't in retrieval or generation — it's catching that the *premise* (the ID) is
bad, which is the identifier analogue of the false-premise problem (`06` Q35).

---

### Q44. What's the difference between fixing a wrong answer and fixing the *cause* of a class of wrong answers?

Fixing *an* answer (add a regression case, patch the specific issue) addresses one symptom; fixing
the *cause* addresses the whole class (`06` Q33). Example: one wrong batch answer → add it to the
eval set and verify hybrid search catches it; but if "wrong entity" is a *pattern*, the real fix is
systemic — strengthen entity validation across all queries (`04` Q12), not patch cases one by one.
The discipline is to always ask "is this a one-off or an instance of a class?" (`06` Q33) and, for a
class, fix the mechanism. Fixing symptoms one at a time while the cause persists is how a backlog of
wrong answers never shrinks — you're mopping the floor with the tap still running.

---

### Q45. How do you keep a human reviewer from rubber-stamping answers (automation bias)?

Automation bias — humans over-trusting a confident system and approving without real scrutiny — can
hollow out the human-in-the-loop control (`04` Q9). Counters: make verification **easy** (inline
citations the reviewer can check at a glance, `12` Q35), surface **confidence/abstention** signals so
low-confidence answers draw attention (`02` Q47), **randomly sample** approvals for quality audit
(`06` Q38), rotate/monitor reviewer agreement, and design the UI to require *active* verification
(not a one-click approve-all). The control is only real if the human actually engages — a reviewer
who rubber-stamps is, in effect, an unreviewed system wearing a review badge, which is a compliance
risk (`10` Q29) as much as a quality one.

---

### Q46. What do you do when two equally-authoritative sources give conflicting answers?

Not a hallucination — a genuine **source conflict** (two guidances, two SOP interpretations, `02`
Q20). The wrong move is silently picking one. Right moves: **surface both** with their citations so
the human sees the conflict; **disambiguate by metadata** if one is more recent/jurisdiction-
appropriate (`07` Q34, `02` Q52); or **escalate** for human resolution (`04` Q56). The platform's
job here is to *expose* the conflict faithfully, not resolve it by fiat — because resolving a
regulatory conflict is a judgment call for a qualified person (`10` Q14). An answer that hid the
conflict and confidently picked a side would be the real failure, even if the side it picked happened
to be right (`01` Q30).

---

### Q47. How do you triage wrong answers when you have many reports and limited time?

Prioritize by **severity × frequency** (`06` Q24, Q33). A catastrophic-severity issue (safety
impact) jumps the queue even if rare; a high-frequency moderate issue matters because of volume; a
rare cosmetic one waits. Use the audit log and metrics to estimate frequency (how many answers show
this pattern, `12` Q13) and classify severity by potential harm. Fix the **systematic, high-severity**
causes first (biggest risk reduction per effort), capture everything in the eval set so nothing
regresses (`06` Q27), and be transparent about what's deferred. Triage is risk management: you can't
fix everything at once, so fix what's most *dangerous* and most *common* first — the same calculus
the whole platform applies to safety.

---

### Q48. How do you catch wrong answers that only appear for a specific subset of queries?

Aggregate metrics can look healthy while a *subset* fails badly — a particular document type, a
jurisdiction, a query phrasing (`06` Q33). A high overall faithfulness hides a 40%-wrong pocket if
that pocket is small. Catch it by **segmenting** metrics (by query type, collection, jurisdiction)
rather than reporting one global number (`03` Q26), and by ensuring the eval set **covers each
segment** (`06` Q32). Subset failures are insidious because they're invisible in the average and may
hit exactly the high-stakes queries. Monitoring and evaluation by segment — not just in aggregate —
is what surfaces a failure concentrated in one corner of the query space before it causes harm.

---

### Q49. What's the danger of a model that's *usually* right, and how does that shape trust?

A model that's right 95% of the time is arguably *more* dangerous to trust than one that's right 70%
— because high reliability breeds complacency (automation bias, `06` Q45), so the rare 5% wrong
answer slips through unchecked, delivered with the same confidence as the right ones (`06` Q29). The
shaping lesson: trust must be *calibrated to the stakes, not the average accuracy*. For safety-
critical queries, even 95% isn't enough to skip verification. This is why the platform insists on
*verifiability* (`01` Q44) regardless of how good the model usually is — the answer to "it's usually
right" is "then make the rare wrong one catchable," via citations, validation, and human review, not
"then trust it." Usual rightness is not a substitute for checkability.

---

### Q50. How do you handle wrong answers that stem from ambiguity you can't resolve automatically?

Some ambiguity can't be resolved by the system — the question genuinely has two valid readings and no
metadata disambiguates (`06` Q15). The right behavior is to **not guess**: either **ask the user** to
clarify (`04` Q32), or **answer both interpretations** explicitly ("if you mean X, then...; if you
mean Y, then..."), each grounded and cited. What produces a wrong answer is silently committing to
one reading and presenting it as *the* answer (`04` Q34). Unresolvable ambiguity is a case where the
honest, safe move is to surface the ambiguity rather than hide it — making the user aware their
question was ambiguous is more useful than a confident answer to a question they may not have asked.

---

### Q51. What's the right response when the model is right but the retrieved source was later found wrong?

The answer faithfully reflected a source that turns out to be erroneous (`06` Q30) — the failure is
in the *data*, and it may have produced answers that were "faithful but factually wrong" over time.
Response: **correct or retire the source** (`07` Q11, Q41), then **use the audit log to find every
answer that relied on it** (`06` Q26) and assess impact — who received a now-known-wrong answer? This
is why chunk-level provenance and the audit trail matter (`07` Q44): a bad source isn't just fixed
going forward, its *past* impact is traceable and can be remediated. The platform's faithfulness
means it will have been consistently wrong in the same way, which — paradoxically — makes the blast
radius *findable* and fixable, unlike random errors.

---

### Q52. How do you distinguish "the model can't do this" from "we haven't set it up to do this"?

A failure might be a genuine model limitation or just missing configuration/data (`09` Q40). Before
concluding "the model can't," check: is the content **in the corpus** (coverage, `01` Q29)? Is
retrieval **finding** it (a retrieval problem, `06` Q3)? Is the **prompt** asking well (`06` Q28)?
Are the right **tools** available (`04` Q61)? Most apparent "model can't" failures are actually
setup gaps — stale data, a retrieval miss, a weak prompt, a missing tool — not capability limits.
Diagnosing in that order (`12` Q29) prevents the expensive mistake of changing or blaming the model
when the real fix was ingesting a document or widening `fetch_k`. True model-capability limits are
real but rarer than they first appear.

---

### Q53. What's the single most important habit for preventing wrong answers?

**Diagnose before fixing** — always determine *where* a wrong answer came from (retrieval,
generation, or data, `06` Q3) before changing anything. The most common failure in *fixing* wrong
answers is misdiagnosis: tuning the prompt when retrieval was the problem, upgrading the model when a
document was stale (`06` Q52), patching one case when it's a class (`06` Q44). Pull the audit record,
classify the failure, fix the actual weak stage, add a regression test, verify against the whole eval
set (`06` Q27). This disciplined loop — reproduce, classify, fix-the-right-layer, regression-test —
is what turns wrong-answer handling from whack-a-mole into systematic improvement. Acting before
diagnosing is how you "fix" one answer and break others (`06` Q27).

---

### Q54. How do you build a culture that treats wrong answers as signals, not failures to hide?

A wrong answer surfaced and fixed is *valuable* — it becomes a regression test that protects every
future answer (`06` Q27). A wrong answer hidden is a latent risk. So the healthy posture treats
reports as signals: make feedback **easy and blameless** (`06` Q31), route it to review not
defensiveness, close the loop so reporters see impact (`12` Q38), and track wrong answers openly as
improvement fuel rather than embarrassments. In a safety-critical domain, surfacing problems *is* the
safety behavior — the dangerous culture is one where wrong answers get quietly dismissed. The
platform's incident and feedback machinery (`06` Q26, Q47) only works if the surrounding culture
*wants* to find problems, which is as much an organizational design choice as a technical one.

---

### Q55. What's the difference between making the platform *more correct* and making it *fail more safely*?

Two distinct improvement axes. **More correct** = raising the rate of right answers (better
retrieval, better grounding, cleaner data). **Fail more safely** = ensuring that when it's *not*
right, the failure is caught and contained (better abstention, validation, escalation, `06` Q17).
Both matter, but in pharma the second is often the higher priority — you can't eliminate wrong
answers entirely (`06` Q17), so the system's *failure behavior* determines whether a wrong answer
becomes a harm. A platform that's slightly less correct but fails safely beats one that's more
correct but occasionally fails dangerously (`01` Q49). The discipline is to improve *both*, but never
sacrifice fail-safety for a correctness gain — the floor (safe failure) is non-negotiable even as you
raise the ceiling (correctness).

---

### Q56. How do you know your wrong-answer handling is actually working over time?

Track the trend, not just incidents. Signs it's working: the **confirmed-wrong-answer rate trends
down** as fixes accumulate (`06` Q27); **repeat failures of the same type don't recur** (regression
tests hold, `06` Q44); **time-to-diagnose** shrinks as the audit/triage process matures (`06` Q53);
and the **eval set grows** to cover more real failure modes (`11` Q51). Signs it's *not*: the same
classes of wrong answer keep reappearing (regression gate isn't catching them), or incidents are
handled ad-hoc without becoming eval cases (`06` Q27). The meta-point: wrong-answer handling is
itself a process to be measured and improved — a maturing platform catches more, faster, and lets
fewer recur, which shows up as a downward confirmed-error trend against rising coverage (`12` Q52).

---

### Q57. If you could give one piece of advice to someone operating this platform, what would it be?

**Trust the fail-safe default, and resist the pressure to make it answer more.** The strongest
operational temptation is to reduce abstentions and "be more helpful" (`12` Q34) — but every step in
that direction trades safety for apparent usefulness, and in pharma that's the wrong trade (`06`
Q42). The right way to answer *more* is to improve *coverage and retrieval* (ingest more, retrieve
better, `01` Q29, `06` Q52) so the system can *legitimately* ground more questions — never to lower
the bar for answering. Everything else — monitoring, diagnosis, the eval loop — supports this one
discipline: let the platform be humble, and raise its ability to answer by making it *know more*,
not by making it *guess more* (`06` Q22).
