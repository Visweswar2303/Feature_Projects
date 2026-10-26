# Research Proposal — Multi-Tenant RAG

> **Category:** RAG & Knowledge Systems · **Project #06** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
B2B SaaS needs one RAG system serving many customers without cross-tenant data leakage. Isolation must be an **enforced, testable property**, not an emergent one, because RAG surfaces retrieved content directly and is exposed to adversarial queries and prompt injection (Greshake et al., 2023). Cost pressures push toward shared infrastructure, raising the isolation stakes.

## 2. Problem & Gap
**Problem:** shared-index RAG can leak across tenants; per-tenant deployment is costly. **Gap:** little controlled comparison of isolation strategies (namespace vs mandatory-filter vs DB row-level security) measured jointly on *leakage guarantee*, latency, cost, and operational complexity, with an adversarial leakage suite.

## 3. Title, Questions, Objectives
**Title:** *Provably Isolated Multi-Tenant RAG: Comparing Namespace, Mandatory-Filter, and Row-Level-Security Strategies.*
**RQs:** (1) Which isolation strategy guarantees zero leakage under adversarial queries? (2) What are their latency/cost/ops trade-offs? (3) Do injection attempts to override tenant scope succeed against each strategy?
**Objectives:** implement all three strategies; adversarial cross-tenant + injection suite; measure leakage, latency, cost.

## 4. Literature Review
**Known:** RAG conditions generation on retrieved content (Lewis et al., 2020); indirect prompt injection can compromise LLM-integrated apps via retrieved/third-party content, a direct isolation threat (Greshake et al., 2023). **Unexplored:** comparative, adversarially-tested evaluation of multi-tenant isolation strategies for RAG. **Contribution:** an isolation-strategy benchmark + a fail-closed reference design with CI leakage gating.

## 5. Methodology
**Data:** synthetic multi-tenant corpora with known tenant boundaries; adversarial cross-tenant query suite; injection suite targeting tenant override. **Analysis:** leakage rate (must be 0), p95 latency, cost/query, ops complexity score. **Evaluation:** A/B across namespace/filter/RLS; CI gate on leakage.

## 6. Expected Outcomes
Namespace and RLS give hard isolation; mandatory-filter works if filter is strictly server-side; injection override fails against all when tenant derives from auth only; cost/latency trade-offs documented.

## 7. Step-by-Step Implementation
1. Tenant model + auth-derived tenant_id. 2. Implement three isolation strategies. 3. Server-side mandatory filter (reject body tenant). 4. Leakage assertion + per-tenant rate limits. 5. Adversarial suite in CI. 6. Measure vs RQ1–RQ3.

## 8. Threats to Validity
Suite coverage vs real attackers; shared embedding-model side channels; synthetic-corpus realism; evolving injection techniques.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> Links fetched and confirmed during authoring; re-verify at submission.
