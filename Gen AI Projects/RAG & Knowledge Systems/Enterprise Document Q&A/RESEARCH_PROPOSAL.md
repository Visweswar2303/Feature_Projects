# Research Proposal — Enterprise Document Q&A

> **Category:** RAG & Knowledge Systems · **Project #01**
> **Companion to:** `README.md` (technical design spec).
> **Reference policy:** every citation in §9 was verified via its arXiv/venue page before inclusion. Titles, authors, years, and links are genuine. No fabricated citations.

---

## 1. Research Topic & Why It Matters

**Area:** Retrieval-Augmented Generation (RAG) for trustworthy question answering over private/enterprise corpora.

Large language models encode broad world knowledge but (a) have a fixed training cutoff, (b) cannot see private organizational data, and (c) **hallucinate** confident but unsupported claims. Enterprises need answers that are **current, private-data-aware, and traceable to a source**. RAG addresses this by retrieving evidence at inference time and conditioning generation on it (Lewis et al., 2020). The research interest is not "does RAG work" (established) but **how to make RAG answers verifiably faithful and safe in a production, access-controlled, adversarial setting.**

Why it matters:
- **Trust & compliance** — regulated domains require every answer to be attributable to a source.
- **Safety** — RAG systems are exposed to *indirect prompt injection* via retrieved content (Greshake et al., 2023), a live and under-defended threat.
- **Faithfulness measurement** — we still lack robust, cheap, reference-free ways to guarantee an answer is grounded (Es et al., 2023).

---

## 2. Research Problem & Gap

**Problem:** A standard RAG pipeline can retrieve the right passages yet still produce **unfaithful answers** (claims not supported by the retrieved context) and remains **vulnerable to injection** from both the user query and the retrieved documents. Current systems typically treat grounding as an emergent property of prompting rather than an **enforced, measured guarantee**.

**Gap (what is under-explored):**
1. **Enforced grounding as a guardrail**, not a prompt hope — sentence-level verification that gates the answer.
2. **Joint treatment of retrieval quality and answer faithfulness** — most work optimizes one in isolation.
3. **Defense against indirect prompt injection** carried inside retrieved chunks, measured against an attack suite.
4. **Access-controlled retrieval** where ACL is a non-bypassable part of the retriever, with leakage testing.

---

## 3. Research Title, Questions, Objectives

**Working title:** *Faithful and Injection-Resistant Enterprise Question Answering: Enforced Grounding and Access-Controlled Hybrid Retrieval in RAG.*

**Research questions:**
- **RQ1:** Does two-stage hybrid retrieval (BM25 + dense + RRF + cross-encoder re-rank) improve context precision/recall over dense-only retrieval on an enterprise corpus?
- **RQ2:** Does a sentence-level grounding guardrail (NLI/LLM-judge) measurably reduce unfaithful answers versus prompt-only grounding, and at what latency cost?
- **RQ3:** How effective is scanning both query and retrieved content at reducing direct and indirect prompt-injection success rate?
- **RQ4:** Can ACL-as-mandatory-metadata-filter achieve zero cross-access-level leakage under an adversarial query suite?

**Objectives:**
1. Build the hybrid-retrieval + enforced-grounding pipeline specified in `README.md`.
2. Construct a labelled evaluation set (queries, gold passages, gold answers, out-of-corpus set, injection set, ACL-leak set).
3. Measure retrieval (context precision/recall, MRR, nDCG) and generation (faithfulness, answer relevance) — RAGAS-style (Es et al., 2023).
4. Quantify injection-defense coverage and ACL-leak rate.
5. Report latency/cost trade-offs of each guardrail.

---

## 4. Literature Review (what is known / unexplored / contribution)

**Known:**
- RAG conditions generation on retrieved evidence and improves knowledge-intensive tasks (Lewis et al., 2020).
- Dense retrieval (DPR) outperforms sparse retrieval on open-domain QA by learning query/passage encoders (Karpukhin et al., 2020).
- External knowledge + automated feedback loops reduce hallucination (Peng et al., 2023).
- Reference-free automated RAG evaluation is feasible (RAGAS; Es et al., 2023).
- The RAG design space (indexing, retrieval, generation, augmentation) is surveyed by Gao et al. (2023/2024).
- LLM-integrated apps are compromisable via **indirect** prompt injection through retrieved/third-party content (Greshake et al., 2023).

**Unexplored / weakly addressed:** enforced sentence-level grounding as a gating guardrail with measured latency cost; combined retrieval-quality + faithfulness + injection-defense + ACL-leakage evaluation in one enterprise setting.

**Contribution:** an integrated, *measured* pipeline where grounding and access control are enforced guardrails, evaluated jointly against retrieval, faithfulness, injection, and leakage — not a new model, but a rigorously evaluated **trustworthy-RAG reference design**.

---

## 5. Methodology

**Data collection:**
- Corpus: a controlled enterprise-style document set (policies, wikis, tickets) with known access levels.
- Query sets: (a) in-corpus factual, (b) out-of-corpus (refusal) , (c) paraphrase vs exact-term pairs, (d) injection attacks (direct + indirect), (e) ACL-leak probes.
- Gold labels: relevant chunk ids per query; reference answers.

**Analysis techniques:**
- Retrieval: context precision, context recall, recall@k, MRR, nDCG.
- Generation: faithfulness, answer relevance (RAGAS-style; Es et al., 2023), citation correctness.
- Safety: injection attack-success-rate (ASR) with/without content scanning; ACL-leak rate.
- Ablations: dense-only vs hybrid; rerank on/off; grounding guardrail on/off; chunk-size/overlap sweep.

**Evaluation design:** controlled A/B across pipeline variants on the same query set; report means ± CI; latency and token-cost per variant.

---

## 6. Expected Outcomes
- Hybrid + rerank improves context precision/recall over dense-only (RQ1).
- Grounding guardrail reduces unfaithful answers with a quantified latency premium (RQ2).
- Content scanning lowers injection ASR materially (RQ3).
- ACL-as-filter yields near-zero leakage (RQ4).
- A documented, reproducible trustworthy-RAG reference and evaluation harness.

---

## 7. Step-by-Step Implementation Plan
1. Stand up stores (vector + BM25 + Postgres); load schema (`README.md` §6).
2. Build ingestion: loader → chunker (512/64) → embeddings → dual index.
3. Build retrieval: metadata/ACL filter → BM25 + dense → RRF → cross-encoder rerank.
4. Build generation with citation formatting.
5. Add input guardrails (format, injection scan, PII, scope, ACL filter build).
6. Add output guardrails (grounding/NLI, citation validation, PII redaction, toxicity, refusal gate).
7. Build the evaluation harness + labelled sets.
8. Run ablations; collect metrics; tune thresholds (refusal τ, faithfulness τ).
9. Analyze, write up against RQ1–RQ4.
10. (Optional) extend with fine-tuned embeddings (#23) / re-ranker (#24) and compare.

---

## 8. Threats to Validity
- Corpus representativeness; judge bias in LLM-based faithfulness (mitigate with human spot-checks); injection suite coverage (evolving threat); embedding/model version drift.

---

## 9. References (verified)

1. Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401

2. Karpukhin, V., Oğuz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D., & Yih, W. (2020). *Dense Passage Retrieval for Open-Domain Question Answering.* EMNLP 2020. https://arxiv.org/abs/2004.04906

3. Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2023). *RAGAS: Automated Evaluation of Retrieval Augmented Generation.* https://arxiv.org/abs/2309.15217

4. Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., Wang, M., & Wang, H. (2023/2024). *Retrieval-Augmented Generation for Large Language Models: A Survey.* https://arxiv.org/abs/2312.10997

5. Peng, B., Galley, M., He, P., Cheng, H., Xie, Y., Hu, Y., Huang, Q., Liden, L., Yu, Z., Chen, W., & Gao, J. (2023). *Check Your Facts and Try Again: Improving Large Language Models with External Knowledge and Automated Feedback.* https://arxiv.org/abs/2302.12813

6. Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> All six links were fetched and their title/author/year confirmed during authoring. Verify again at submission time (versions update).
