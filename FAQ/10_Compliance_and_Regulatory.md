# 10 — Compliance & Regulatory

GxP, GMP, CDSCO, FDA, and what they demand of an AI system. Based on `README.md` §8 and §12.

---

### Q1. What is GxP and what does it require of an AI system?

GxP = "Good *x* Practice" (Manufacturing/Laboratory/Clinical/etc.) — the regulated-quality
framework in pharma. For an AI system it implies: **traceability** (every output traceable
to a source), **audit trails** (who did what, when), **data integrity** (ALCOA+: Attributable,
Legible, Contemporaneous, Original, Accurate), **access control**, and **human
accountability** for regulated decisions.

---

### Q2. What must the audit log contain to satisfy GMP?

Who asked, what they asked, which documents were retrieved, what was answered, and when —
immutable and access-controlled.

> **Implemented in this project:** `audit_log` table (`id, user_id, action, resource,
> timestamp`) written as the final node of the agent flow (see `04`/`05`).

---

### Q3. What's the difference between CDSCO and FDA relevance here?

CDSCO (India) and FDA (US) are the regulators whose guidance documents are retrieved and
whose labeling/compliance requirements the agent validates against (see the medical-info
workflow in `04` Q6). The platform retrieves *their* official guidance to ground answers;
it does not replace their approval.

---

### Q4. How do you make an AI answer reproducible for an audit?

Record enough to **replay** it: the exact question, retrieved chunks (with document
versions), model + settings (model id, temperature), prompt, and the answer. Document
versions matter — `documents` table carries a `version` so you can prove *which* revision
grounded the answer.

---

### Q5. How is "human accountability" preserved?

Per `README.md` §12, the platform is **decision-support**, not a certified submission system.
Safety/dosage/regulatory outputs must be reviewed by a qualified professional. The
human-in-the-loop interrupt node (see `04` Q9) enforces this for sensitive workflows.

---

### Q6. How do you handle a superseded SOP or guideline?

Version documents in the `documents` table; re-ingest updated revisions and retire old
chunks so retrieval can't surface a withdrawn version — one of the fixes for "outdated
answer" in `06` Q1.

---

### Q7. What data-governance controls are in place?

Access controls, audit trails, data lineage (from ingestion, `07`), encryption at rest and
in transit (`05`), and no secrets in code. Governance spans the whole pipeline, from
ingestion through retrieval to answer.

---

### Q8. What do the ALCOA+ principles mean for this platform, concretely?

ALCOA+ is the GxP data-integrity standard. Mapped to the platform:

| Principle | Meaning | How the platform satisfies it |
|---|---|---|
| **A**ttributable | Traceable to who did it | Audit log records authenticated user + role |
| **L**egible | Readable and permanent | Structured, durable log records |
| **C**ontemporaneous | Recorded as it happens | Audit written synchronously as final agent node |
| **O**riginal | The first record, not a copy | Append-only / WORM audit store (`05` Q7) |
| **A**ccurate | Correct and complete | Citation-required, grounded answers |
| +Complete, Consistent, Enduring, Available | Nothing missing, retained, retrievable | Versioned documents + retained audit history |

ALCOA+ is why the audit log must be *tamper-evident* (hash-chained), not just present.

---

### Q9. What is validation (CSV / GAMP 5) and how does it apply to an AI system?

**Computer System Validation (CSV)**, guided by **GAMP 5**, is documented evidence that a
system does what it's supposed to, reliably. For an AI system this is harder because outputs
are probabilistic — so validation shifts toward **the process and guardrails**: validating the
retrieval/grounding pipeline, the eval-set gate, the audit trail, and the human-review step,
rather than asserting the LLM is deterministic. You validate that the system *fails safe and is
reproducible*, not that it's infallible.

---

### Q10. Why is the platform explicitly "decision-support" and not a "certified system"?

Because certifying an AI system for autonomous regulated decisions (releasing a batch,
approving labeling) carries legal and patient-safety liability the platform deliberately does
not assume. Framing it as decision-support means a **qualified human remains accountable** for
every regulated decision (`README.md` §12), the AI assists rather than decides, and the
human-in-the-loop interrupt (`04` Q9) enforces that boundary technically. This framing is both
safer and the realistic regulatory posture for current LLM technology.

---

### Q11. How does document versioning support audit reproducibility?

An audit may ask, months later, "why did the system give *this* answer on *that* date?" To
answer, you must reproduce the exact inputs — including *which revision* of each SOP/guideline
was retrieved. The `documents` table carries a `version`, retired revisions are retained (not
deleted), and the audit log records which version grounded each answer. Together these let you
replay a past answer faithfully even after the underlying documents have since changed (`07`
Q11, Q4 above).

---

### Q12. What happens during a regulatory inspection of an AI-assisted answer?

The inspector asks you to **demonstrate traceability and control** for a given answer. You pull
the audit record and show: who asked, when, the exact question, which document versions were
retrieved, the model and settings used, the grounded cited answer, and evidence a qualified
human reviewed it where required. If you can reproduce the answer from that record and show the
guardrails (grounding, abstention, human review) functioned, the system demonstrates control.
This is precisely what the reproducibility design (Q4) and tamper-evident audit (`05` Q7) exist
to provide.

---

### Q13. How is data privacy (GDPR / India DPDP Act) handled alongside GxP?

GxP is about data *integrity*; privacy law is about data *protection* — both apply. The
platform addresses privacy through RBAC-before-retrieval (restrict who sees PII, `05` Q5),
encryption at rest/in transit, output PII scanning before release, and **not training models on
personal data** (RAG keeps data in an access-controlled store, not in weights, `09` Q11).
Audit logging must itself be privacy-aware — recording enough for traceability without
over-collecting personal data. The two regimes reinforce rather than conflict: both demand
access control, minimization, and accountability.

---

### Q14. Who is responsible when the AI contributes to a wrong regulated decision?

The **qualified human reviewer and their organization** — the platform is decision-support, so
accountability never transfers to the AI (Q10, `README.md` §12). The platform's job is to make
that accountability *exercisable*: give the human a grounded, cited, reviewable answer; abstain
and escalate when it can't; and record the full basis of every answer so responsibility can be
traced and the decision defended or corrected. Designing for human accountability is a
compliance requirement, not just an ethical preference.

---

### Q15. What is 21 CFR Part 11 and how does it apply to this platform?

Part 11 is the FDA regulation governing **electronic records and electronic signatures** —
their trustworthiness, integrity, and attributability. For this platform it drives requirements
the design already targets: secure, attributable audit records (who did what, when), controls
against record tampering (hash-chaining/WORM, `05` Q7), access controls tied to identity, and —
where electronic sign-off is involved (a reviewer approving an answer) — controls around that
signature. In short, Part 11 is much of the regulatory *why* behind the tamper-evident audit log
and RBAC.

---

### Q16. How do you validate a *non-deterministic* AI system for regulators who expect determinism?

Regulators are used to deterministic software where the same input always gives the same output.
LLMs aren't inherently deterministic — so validation shifts from "prove the output is fixed" to
"prove the **process and controls** are sound and the system **fails safe**." Concretely: run at
low/zero temperature for reproducibility (`09` Q12), version model/config/documents so any answer
is replayable (Q4), validate the guardrails (grounding, abstention, human review) rather than the
model's infallibility, and demonstrate continuous evaluation (the eval-set gate, `11` Q15). You
validate a *governed system*, not a deterministic oracle.

---

### Q17. What evidence would an auditor want that the AI isn't making unsupervised decisions?

Evidence of the **human-in-the-loop controls actually functioning**: records showing that
safety/compliance-relevant outputs were routed for qualified review and approved before use
(`04` Q9), the role-based access that gates who can review, audit entries linking each regulated
output to its human reviewer, and the system's abstention/escalation behavior on questions it
couldn't ground. Together these demonstrate the AI *assisted* and a human *decided* — the
decision-support posture (Q10). A platform that couldn't produce this evidence would look like it
was deciding autonomously, which is the thing to avoid.

---

### Q18. How does change control apply when you update a prompt, model, or document?

In a regulated system, changes that affect outputs must be **controlled and documented** — you
can't silently swap a prompt or model. That means: version the change, test it against the eval
set before release (`11` Q15), record what changed and why, and be able to roll back (`11` Q16).
The audit log's per-answer versioning (Q4) then ties each historical answer to the exact prompt/
model/documents in force at the time. This is why "silent model upgrade changed answers" (`12`
Q7) is both a quality *and* a compliance problem — uncontrolled change breaks the audit story.

---

### Q19. What's the compliance difference between the demo and a production deployment?

The demo has a strong security/compliance *design* but runs most controls as `[DESIGNED]`, not
live (`05` Part C). Production for real regulated data requires those controls **operational**:
live RBAC-before-retrieval, tamper-evident audit, encryption at rest, output guardrails, and
controlled secrets (`05` Q16), plus documented validation (Q16), change control (Q18), and human-
review workflows (Q17). The gap isn't the architecture — it's the difference between a documented
intention and an enforced, evidenced control. Crossing it is exactly what "demo to production"
means here.

---

### Q20. Who owns compliance — the platform, or the organization deploying it?

Both, at different layers. The platform owns providing the **technical capabilities**: audit
trails, access control, grounding, reproducibility, human-in-the-loop. The **deploying
organization** owns the *operational* compliance: validating the system for its use, defining
roles and review workflows, training reviewers, and taking accountability for regulated decisions
(Q14). The platform can make compliance *achievable* and *evidenced*, but it can't make an
organization compliant — governance is a shared responsibility, and the decision-support framing
(Q10) is precisely what keeps the human organization in the accountable seat.

---

### Q21. What is data residency / sovereignty and how does it affect a multi-jurisdiction deployment?

Some jurisdictions (India's DPDP, EU's GDPR) require certain data to **physically stay within**
the country/region. For a platform spanning CDSCO and FDA content (`10` Q3, `12` Q20), this can
mean regional deployments or storage partitioning so, e.g., India patient data never leaves India
— including in the vector store, caches, traces, *and* the LLM call (a hosted model in another
region may violate residency). It constrains architecture: you may need region-pinned
infrastructure and a self-hosted/in-region model for residency-restricted data (`05` Q26).
Residency is a hard legal constraint, not a preference — it shapes *where* the system runs, not
just how.

---

### Q22. How does the platform support a regulatory submission or inspection readiness?

It's decision-support, not a submission system (`10` Q10) — but it makes the *humans* preparing
submissions and facing inspections faster and better-evidenced: instant, cited retrieval of the
exact SOP/guidance clauses, a reproducible record of how any AI-assisted answer was derived (`10`
Q4), and demonstrable controls (audit, RBAC, human review) that an inspector can examine (`10`
Q12). The platform doesn't *make* the submission or pass the inspection; it equips qualified
people to do so with traceable, grounded source material rather than manual document archaeology.

---

### Q23. What records must survive, and for how long, and how does that shape storage?

GxP and regulations like 21 CFR Part 11 (`10` Q15) impose **retention periods** — often many years
— on records: audit logs, document versions that grounded decisions, and approvals. This shapes
storage: superseded documents can't be deleted within their retention window (`07` Q11), the audit
log needs durable, tamper-evident, long-lived storage (`05` Q7), and backup/archival policy must
guarantee records remain *readable and retrievable* for the full period (the "Enduring/Available"
in ALCOA+, `10` Q8). Retention is why "just delete old data" is often illegal here, and why the
right-to-be-forgotten carve-out exists for legally-required records (`05` Q21).

---

### Q24. How do you demonstrate the AI didn't introduce bias into a regulated decision?

Bias in retrieval or generation could systematically favor or omit certain information. Demonstrate
control through: **grounding** (answers trace to source documents, not model opinion, so bias
would have to be in the sources — which are auditable), **evaluation across query/content segments**
(not just an aggregate score, so you'd catch a model doing worse on a subset, `03` Q26), **human
review** of regulated outputs (`10` Q17), and **reproducibility** so a questioned decision can be
re-examined (`10` Q4). The decision-support framing helps again: the human decides, the AI
surfaces cited evidence, and the evidence trail is inspectable — bias has fewer places to hide
when every answer is grounded and logged.

---

### Q25. What happens to compliance when you upgrade a dependency, model, or the platform itself?

Any change that could affect regulated outputs falls under **change control** (`10` Q18): it must
be versioned, tested against the eval set (`11` Q15/Q24), documented, and reversible (`11` Q16),
with the audit log pinning which versions were in force per answer (`10` Q4). A silent dependency
bump or model upgrade that changes behavior without this process breaks the audit story — you
could no longer explain a past answer (`10` Q16, `12` Q23). So in a validated environment,
"just update it" is replaced by "change-controlled, tested, documented update" — the operational
discipline that keeps the system continuously compliant rather than compliant only at launch.

---

### Q26. How do you handle the tension between "move fast with AI" and "validate everything" in pharma?

The tension is real: AI iterates quickly, regulated validation is deliberate. The resolution is
**tiered governance by risk** (mirroring the platform's technical tiering, `12` Q27): low-risk,
non-regulated uses (internal knowledge lookup) can iterate faster with lighter controls, while
anything touching safety, compliance, or patient data gets the full validation, change control,
and human review (`10` Q16–Q18). You don't apply submission-grade rigor to a convenience search,
nor startup speed to a drug-safety answer. Matching the governance weight to the risk lets the
organization benefit from AI's speed where it's safe and stay rigorous where it must be.

---

### Q27. What does "qualified person" / qualified reviewer mean, and why can't just anyone approve?

Regulated review requires a person with the **appropriate expertise, authority, and
accountability** for that decision — a QA professional for a deviation, a medical/regulatory
expert for patient-facing information. "Qualified" means competent *and* formally responsible, so
the approval carries real accountability (`10` Q14). The platform enforces this through RBAC (only
the right roles can review/approve, `05` Q5) and records *who* approved in the audit log (`10`
Q17). Letting an unqualified user approve would make the human-in-the-loop control theater — the
point is a competent, accountable human, not just *a* human clicking approve.

---

### Q28. How would the platform support a CAPA (Corrective and Preventive Action) process?

When something goes wrong (a wrong answer reached a user, `06` Q26), CAPA is the regulated
process of correcting it and preventing recurrence. The platform supports it with: the **audit
trail** to investigate root cause (`12` Q13), **severity classification** to prioritize (`06`
Q24), the **eval-set regression test** as the *preventive* action (the fix is proven and guarded
against recurrence, `06` Q27), and **change control** documenting the corrective change (`10`
Q18). The platform's "fix → add regression test → gate in CI" loop maps almost directly onto
CAPA's correct-and-prevent structure — which is not a coincidence, it's the same engineering-for-
reliability instinct the regulation encodes.

---

### Q29. What records prove the human-in-the-loop control was actually operating, not bypassed?

An auditor wants evidence the control *ran*, not just that it *exists*. Proof: audit entries
showing each regulated output was **routed for review**, **who** reviewed it (qualified role,
`10` Q27), **when**, and the **approve/reject decision** — ideally with the reviewed content
hashed so it's clear what was approved. Metrics showing the **escalation/review rate** is non-zero
and sensible (a rate of zero on safety-critical queries would itself be suspicious). Together these
demonstrate the interrupt (`04` Q9) wasn't quietly disabled. A control with no evidence of
operation is, to an auditor, a control that might not be operating.

---

### Q30. How do you demonstrate the AI system is "under control" when the model itself is a black box?

You don't validate the model's internals — you validate the **system's behavior and controls**
around it (`10` Q16). Evidence of control: reproducibility (same inputs replay the same answer,
`10` Q4), grounding (answers trace to sources, not opaque model memory, `01` Q3), continuous
evaluation with gates (`11` Q24), bounded behavior (abstains, fails safe, `06` Q17), change
control over model/prompt/data (`10` Q25), and human accountability for decisions (`10` Q14). The
argument to a regulator is: "we cannot prove the model is deterministic, but we can prove the
*system* is grounded, bounded, reproducible, monitored, and human-accountable" — control is
demonstrated at the system boundary, which is exactly where it matters.

---

### Q31. What is GAMP 5 software categorization and where would this platform sit?

GAMP 5 categorizes software by risk/configurability to scale validation effort — roughly:
infrastructure, non-configured products, configured products, and **custom/bespoke** applications,
with validation rigor rising across them. A custom RAG platform with bespoke agent logic sits at
the **custom application** end, warranting the most thorough validation (`10` Q9). But the AI twist
is that the LLM component is non-deterministic, so categorization alone doesn't prescribe how to
validate it — you still fall back to validating the *system's controls and behavior* (`10` Q16,
Q30). GAMP 5 sets the *level* of rigor; the AI nature shapes the *method*.

---

### Q32. How do you keep the validated state intact as the platform evolves (continued validation)?

Validation isn't a one-time event — any change can invalidate it (`10` Q25). Keeping the validated
state means: **change control** on every output-affecting change (`10` Q18), the **eval-set gate**
as ongoing evidence the system still behaves (`11` Q24), **periodic re-validation** / review,
monitoring that the controls still operate (`10` Q29), and documentation tying the current running
version to its validation evidence (`11` Q36). This is "continued process verification" in GxP
terms — the system stays validated because it's continuously evidenced, not because it passed once
at launch. A validated system that then changes uncontrolled is no longer validated.

---

### Q33. What's the compliance view on using a third-party hosted LLM you don't control?

Using a hosted model means relying on a **vendor** for part of a regulated system — which
regulators treat as a supplier-management concern. You need: a contract covering data handling
(not training on your data, `05` Q6d), data residency where required (`10` Q21), the provider's
security posture, and **version stability/notice** (silent model changes break your validated
state, `12` Q7). The platform's abstraction (`01` Q9) and self-hosting fallback (`05` Q26) are
risk mitigations against vendor lock-in and uncontrolled change. The compliance stance: a hosted
dependency is acceptable if it's governed like any critical supplier — assessed, contracted, and
monitored — not treated as an invisible black box.

---

### Q34. How does the platform support pharmacovigilance / adverse-event-related use safely?

Pharmacovigilance (monitoring drug safety) is high-stakes — wrong information can harm patients.
The platform supports it with the strictest tier of controls: **multi-agent with an independent
compliance reviewer** (`04` Q6), **mandatory human-in-the-loop** review by a qualified person
(`10` Q27) before any patient-relevant output, grounding in dossiers/trial data/literature with
citations, conservative abstention (`06` Q22), and full audit for the pharmacovigilance record. The
design principle throughout: for adverse-event and safety content, the AI *assembles cited
evidence* and a qualified human *decides* — the platform never autonomously issues safety
conclusions (`10` Q10).

---

### Q35. What happens, compliance-wise, if you can't reproduce a past answer during an audit?

It's a serious finding — reproducibility is central to demonstrating control (`10` Q4, Q12). If you
can't reproduce an answer, it suggests a gap: a document version wasn't retained (`07` Q11), the
model/config wasn't logged (`10` Q25), or the audit record is incomplete (`05` Q7). The
consequences range from a documented deviation requiring CAPA (`10` Q28) to questioning the
system's validated state (`10` Q32). This is exactly *why* the platform logs model/version/prompt/
document-versions per answer and retains superseded documents — reproducibility isn't a nice-to-
have, it's the evidence that the system was in control at the time, and its absence undermines
every answer the system has given.

---

### Q36. How does data integrity (the "I" in confidentiality-integrity-availability) apply end to end here?

Integrity means data is **accurate and unaltered** through its whole lifecycle — which maps onto
nearly every control: validated ingestion so bad data doesn't enter (`07` Q13), versioning so
changes are tracked not silent (`07` Q11), tamper-evident audit so records can't be altered (`05`
Q7), hash-chaining so alteration is detectable, and reproducibility so you can prove what an answer
was based on (`10` Q4). ALCOA+ (`10` Q8) is essentially integrity spelled out for regulated records.
A platform can be confidential (RBAC) and available (uptime) yet fail integrity if its data or
records can be quietly changed — and in GxP, integrity is often *the* central concern, because a
decision based on altered data is worse than one that was merely delayed.

---

### Q37. What's the regulatory concern with AI "explainability," and how does grounding address it?

Regulators are wary of decisions made by opaque systems whose reasoning can't be examined. The
platform's answer is **grounding-as-explainability**: an answer isn't justified by appeal to the
model's inscrutable weights, it's justified by **cited source documents** anyone can read and verify
(`12` Q35). You can't fully explain *why the LLM phrased it that way*, but you can show *what
evidence it was based on and that the answer follows from it* — which is the explanation that
matters for a regulated decision. Grounding converts "trust the black box" into "here are the
sources; verify them yourself," sidestepping the deepest part of the LLM-explainability problem by
making the *evidence*, not the model internals, the thing that's transparent.

---

### Q38. How would the platform support periodic review / requalification of its AI outputs?

Validated systems need periodic review to confirm they still perform (`10` Q32). The platform
supports it with: the **scheduled eval-set run** as ongoing evidence of behavior (`11` Q24), **metric
trends** showing drift (`06` Q13), **sampled human review** of production answers (`06` Q38), and
the **audit log** providing the population to sample from and reproduce (`10` Q4). A periodic review
asks "is it still grounded, still abstaining appropriately, still within quality bounds?" and the
monitoring/eval infrastructure answers it with data rather than opinion. Requalification after a
significant change (model, corpus, major version) reuses the same machinery — the eval set and
monitoring are what make continued qualification a measurement, not a re-do from scratch.

---

### Q39. What's the compliance treatment of the vector store and embeddings as "records"?

The vector store holds chunk text + embeddings that *ground regulated answers*, so it's part of the
records that must be controlled: subject to **integrity** (unaltered, Q36), **versioning** (what was
retrievable when, `07` Q11), **access control** (`05` Q5), **retention** (available for audit, `10`
Q23), and **reproducibility** (you must be able to show what an answer retrieved, `10` Q4). The
subtlety is that embeddings are a *derived* representation — but because they determine what gets
retrieved and are themselves sensitive (`05` Q14), they're treated as part of the record, not as
disposable cache. Changing the embedder or re-chunking is therefore an output-affecting,
change-controlled event (`10` Q25), not a silent optimization.

---

### Q40. If a regulator asked "can you turn the AI off and still operate?", what's the answer?

Yes — and that's by design. Because the platform is **decision-support** (`10` Q10), the accountable
humans can always fall back to consulting the source documents and systems directly (`01` Q36); the
AI accelerates their work but isn't a dependency the regulated process *requires* to function. This
matters to a regulator because it means an AI failure, outage, or loss of confidence doesn't halt
operations or compromise a decision — there's always a human, document-based path. "Can you operate
without it?" being answerable with "yes" is part of what makes relying on the AI *safe*: it's an
accelerant on top of a sound human process, not a load-bearing wall holding the process up.

---

### Q41. How do you handle the compliance question "how do you know the AI didn't just make this up?"

With the **grounding + citation + validation** chain, demonstrated from the audit record (`10` Q4).
The answer: "it couldn't make it up, because — the answer is grounded only in retrieved documents
(`01` Q3), each claim cites a specific source the reviewer verified (`12` Q35), a validation step
confirmed the answer was supported before release (`04` Q12), and if it couldn't ground an answer it
abstained rather than inventing one (`06` Q17)." You show, not assert: pull the record, show the
cited sources, show they support the claims. "How do you know it didn't make it up?" is precisely the
question the entire grounding architecture exists to answer with evidence rather than trust.

---

### Q42. What's the compliance treatment of prompts and prompt changes?

The system prompt is a **control** (it enforces grounding, citation, abstention, injection
resistance, `09` Q15), so changing it can change outputs — making it subject to **change control**
(`10` Q18): versioned, tested against the eval set (`11` Q24), documented, and recorded per answer in
the audit log (`10` Q4) so you know which prompt version produced a given answer. A silent prompt
tweak that altered abstention or citation behavior would be an uncontrolled change to a control,
breaking the validated state (`10` Q32). This surprises teams used to treating prompts as casual
text — in a regulated platform, a prompt is a governed artifact because it materially shapes
regulated outputs.

---

### Q43. How does the platform support an audit of "who could have seen this sensitive information?"

Two complementary records answer it. **RBAC configuration** shows *who is authorized* for which
collections/classifications (`05` Q5) — the theoretical access. The **audit log** shows *who actually
queried what and what was retrieved* (`05` Q7, Q23) — the actual access. Together they answer both
"who *could* have seen this?" (authorization) and "who *did*?" (access records). Because RBAC is
enforced before retrieval (`05` Q10), the set who *could* see something is tightly bounded by
design, and the audit log makes actual access traceable. This dual view — potential access plus
actual access — is what a privacy/security audit (GDPR, DPDP, `10` Q13) needs to assess exposure of
sensitive data.

---

### Q44. What's the compliance risk of the semantic cache, and how is it managed?

The semantic cache can create two compliance problems. First, an **RBAC bypass**: a cached answer
grounded in data one user could see might be served to another who couldn't (`05` Q47) — managed by
scoping cache keys to access level. Second, **staleness**: a cached answer from before a document was
superseded could serve outdated regulated content (`10` Q6) — managed by invalidating the cache on
corpus/version changes (`02` Q37). And cached answers must still be **reproducible/auditable** — a
cache hit is still an answer the platform gave, so it belongs in the audit trail (`10` Q4). The
cache is a performance optimization that must not become a hole in access control, currency, or
auditability — three properties the rest of the platform guarantees.

---

### Q45. If regulations around AI in pharma change, how does the platform adapt?

The platform is positioned to adapt because its compliance posture rests on **general, durable
principles** — traceability, grounding, human accountability, auditability, change control — that
underlie most plausible AI regulation (`12` Q25). New specific requirements map onto existing
mechanisms: a new documentation rule extends the audit log; a new validation expectation extends the
eval-set and change-control process (`10` Q32); a new transparency rule extends citation/
explainability (`10` Q37); a new data rule extends RBAC/residency (`10` Q21). Because the controls
are principled rather than box-ticking to one specific rule, the platform adapts to regulatory change
by *extending* its governance, not rebuilding — and the decision-support/human-accountable framing
(`10` Q10) is the stance most robust to wherever AI regulation heads.

---

### Q46. What is "data integrity by design" and how is it built into the platform rather than added later?

Integrity by design means the controls that keep data accurate and trustworthy are **structural**,
not bolted on. Built in: validated ingestion so bad data can't enter (`07` Q13), the audit write as a
**mandatory** final step of every answer (`12` Q49), tamper-evidence (hash-chaining) from day one
(`05` Q7), versioning so changes are tracked not silent (`07` Q11), and reproducibility designed into
the data model (`07` Q50). Retrofitting any of these is painful and incomplete — you can't
retroactively make past records tamper-evident. Building integrity in from the start (`12` Q49) is
both cheaper and the only way to *guarantee* it, because integrity you added later has a gap: all the
data from before you added it. "By design" is the difference between provable and hopeful integrity.

---

### Q47. How does the platform handle the compliance need for *data classification*?

Classification (public / internal / confidential / restricted) is assigned at **ingestion** as
metadata (`07` Q10) and drives controls throughout: RBAC gates access by a role's classification
ceiling (`05` Q5), encryption and handling rules scale with sensitivity (`05` Q3), and audit/
retention policies may differ by class. Correct classification is foundational — misclassify a
confidential formulation as internal and RBAC will under-protect it. So classification is a
**governed decision at ingestion**, not a guess, and it's part of what makes data "enter already
governed" (`07` Q39). The whole access-control story depends on classification being accurate, which
is why it's treated as a first-class ingestion responsibility, not an optional tag.

---

### Q48. What's the compliance treatment of the eval set and the quality metrics themselves?

In a validated system, the **eval set and metrics are part of the control infrastructure**, so they
too are governed. The eval set is versioned and change-controlled (changing it changes what "passing"
means, `11` Q51); metric thresholds that gate deployment are documented decisions (`11` Q24); and the
evidence that the system passed its quality gate is retained as part of the change record (`10` Q25).
This matters because the eval set is *how you demonstrate continued control* (`10` Q32) — if it could
be silently weakened, the quality gate would be meaningless. Treating the eval set as a governed,
auditable asset (not a file anyone can edit) is what makes "we validated this change" a credible
claim rather than an assertion.

---

### Q49. How would the platform support an external audit by a regulator or customer?

Provide **evidence, access, and reproducibility**. Evidence: documented controls (RBAC, audit,
validation, change control) and the records showing they operate (`10` Q29). Access: the ability to
pull audit records for specific answers (`10` Q12) and show the RBAC model (`10` Q43). Reproducibility:
replay a past answer from its logged basis (`10` Q35). The platform is designed so an auditor's core
questions — "how do you know it didn't make this up?" (`10` Q41), "who could have seen this?" (`10`
Q43), "why did it answer this way six months ago?" (`12` Q23) — are answerable with *records*, not
assurances. An external audit is where all the designed-in traceability pays off: the system can
*show* its control rather than claim it, because the evidence was captured as it ran.

---

### Q50. What's the single most important compliance property, and why?

**Reproducibility / traceability** — the ability to show, for any answer, exactly what it was based
on and that it followed from that basis (`10` Q4). It's foundational because every other compliance
property depends on it: you can't demonstrate control (`10` Q30), investigate a wrong answer (`06`
Q26), pass an audit (`10` Q49), or prove the AI didn't fabricate (`10` Q41) without being able to
reproduce and examine past answers. Confidentiality and integrity matter enormously, but
traceability is the one that makes the system *accountable* — it's what lets a regulated organization
stand behind an AI-assisted decision and defend it later. Lose reproducibility (`10` Q35) and the
system becomes unauditable, which in pharma means unusable regardless of how good its answers are.

---

### Q51. How do you summarize the platform's compliance posture in one paragraph?

The platform is **decision-support, not an autonomous decision-maker** (`10` Q10): it retrieves and
synthesizes grounded, cited answers from controlled documents, keeps a qualified human accountable
for every regulated decision (`10` Q14), and makes every answer reproducible for audit (`10` Q4). It
satisfies GxP/ALCOA+ data integrity (`10` Q8), supports 21 CFR Part 11 electronic-record
requirements (`10` Q15), enforces access control and encryption (`05`), and treats output-affecting
changes under formal change control (`10` Q18). It doesn't *make* an organization compliant (`10`
Q20) — compliance is a shared responsibility — but it provides the technical capabilities (audit,
RBAC, grounding, reproducibility, human-in-the-loop) that make regulated use *achievable and
evidenced*. The posture is honest: strong design, controls mapped to requirements, and clear about
what's the platform's responsibility versus the deploying organization's.

---

### Q52. What's the relationship between the platform's safety properties and its compliance properties?

They're deeply aligned — the engineering that makes it *safe* is largely the same that makes it
*compliant*. **Grounding** (safe: no made-up answers) *is* traceability (compliant: answers trace to
sources, `10` Q37). **Abstention/fail-safe** (safe: don't guess) supports the controlled, bounded
behavior validation expects (`10` Q16). **Audit** (compliant record) *is* the investigation tool for
safety incidents (`06` Q26). **Human-in-the-loop** (safe: human catches errors) *is* the
accountability regulators require (`10` Q14). This alignment isn't coincidental — both safety and
compliance in pharma demand the same things: don't harm, be able to prove what you did, keep a human
accountable. The platform's core properties serve both masters at once, which is why "build it safe"
and "build it compliant" largely converge (`12` Q46).

---

### Q53. How would you prepare the platform for its first regulated use case?

Stage it deliberately (`01` Q29): pick a **bounded, lower-risk** regulated use first (not patient
safety); flip the critical controls from `[DESIGNED]` to live (RBAC-before-retrieval, audit,
encryption, output guardrails, `05` Q16); **validate** the system for that use (process and
controls, `10` Q16); establish **change control**, **human-review workflows**, and **qualified
reviewers** (`10` Q27); build the **eval set** for that domain and gate it in CI (`06` Q27); and set
up **monitoring** for quality and safety (`11` Q31). Document everything as validation evidence (`10`
Q25). The goal of the first regulated deployment is to prove the *governance machinery* works on real
regulated data at limited risk — earning the confidence (and the evidence) to expand to higher-stakes
uses (`10` Q26).

---

### Q54. What's the compliance argument for why grounding beats fine-tuning for knowledge?

Four compliance-specific reasons, each decisive (`09` Q10, Q11): grounding keeps knowledge **citable**
(fine-tuned facts have no source, breaking traceability, `10` Q37); **current** (update a document,
not retrain, so answers reflect the latest regulation, `10` Q6); **access-controlled** (knowledge
stays in an RBAC-gated store, not baked into weights that can't be scoped, `05` Q5); and **free of
memorization leakage** (fine-tuning can memorize and regurgitate proprietary/patient data, a privacy
risk, `05` Q21). For a regulated platform, each of these is a compliance requirement, not a
preference — and fine-tuning fails all four as a *knowledge* mechanism. So the architectural choice of
RAG over fine-tuning for knowledge isn't just technical; it's what makes the platform's compliance
story (traceable, current, controlled, privacy-safe) possible at all (`01` Q34).

---

### Q55. If a regulator asked for the single strongest evidence that this AI is "under control," what would you show?

The **reproducible audit trail** demonstrated end to end: pick any answer, pull its record, and show
the complete, tamper-evident basis — who asked, when, which document versions were retrieved, the
model/config/prompt version, the cited answer, the validation verdict, and the qualified human who
reviewed it (`10` Q4, Q49). Then *reproduce* it: reconstruct the exact state and show the answer
follows from its cited sources (`10` Q35), and that it would have been caught or abstained had it been
ungrounded (`06` Q17). That single demonstration — "here is an answer, here is everything it was
based on, here is proof it was grounded and human-accountable, and we can do this for *any* answer" —
is the strongest evidence of control, because it shows the governance isn't aspirational but
*operational and evidenced* (`10` Q29). Reproducibility is the keystone (`10` Q50); demonstrating it
live is the most convincing proof.
