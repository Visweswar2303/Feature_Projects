# Research Proposal — Domain-Adaptation SFT

> **Category:** Fine-Tuning · **Project #21** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Vertical domains (legal/medical/finance) have specialized vocabulary, formats, and safety needs. Supervised fine-tuning adapts a base model to the domain; instruction tuning with supervision underpins modern alignment (Ouyang et al., 2022), and LoRA/QLoRA make it affordable (Hu et al., 2021). A key applied question is **when to fine-tune vs retrieve** domain knowledge.

## 2. Problem & Gap
**Problem:** general models misuse domain language and lack domain safety behavior; it's unclear whether SFT, RAG, or both is best for domain knowledge. **Gap:** controlled SFT-vs-RAG-vs-SFT+RAG comparison with domain-safety guardrails.

## 3. Title, Questions, Objectives
**Title:** *Fine-Tune, Retrieve, or Both? Domain Adaptation via SFT with a Principled RAG Comparison.*
**RQs:** (1) Does domain SFT improve fluency/accuracy over base? (2) How do SFT, RAG, and SFT+RAG compare on accuracy, freshness, and hallucination? (3) Can trained safety behavior (disclaimers, scope refusal) be reliably instilled?
**Objectives:** build SFT pipeline; domain eval; compare methods; test safety behavior.

## 4. Literature Review
**Known:** supervised + feedback tuning improves instruction-following (Ouyang et al., 2022); LoRA enables cheap adaptation (Hu et al., 2021); RAG supplies external, fresh knowledge (Lewis et al., 2020). **Unexplored:** combined SFT/RAG comparison with domain-safety behavior. **Contribution:** a domain-adaptation decision reference.

## 5. Methodology
**Data:** expert-validated domain QA; freshness-sensitive subset; safety probes. **Analysis:** domain accuracy, freshness-correctness, hallucination rate, safety-behavior rate. **Evaluation:** base/sft/rag/sft+rag.

## 6. Expected Outcomes
SFT improves fluency/format; RAG wins freshness/verifiability; SFT+RAG best; safety behavior instillable via data.

## 7. Step-by-Step Implementation
1. Curate + expert-validate domain data. 2. SFT (LoRA/QLoRA) + safety behavior. 3. RAG baseline (reuse #01/#02). 4. Comparison eval. 5. Ablate methods.

## 8. Threats to Validity
High-stakes-domain risk; data-curation cost/bias; benchmark coverage; parametric staleness.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Ouyang, L., et al. (2022). *Training Language Models to Follow Instructions with Human Feedback.* https://arxiv.org/abs/2203.02155
3. Hu, E. J., et al. (2021). *LoRA: Low-Rank Adaptation of Large Language Models.* https://arxiv.org/abs/2106.09685

> Links fetched and confirmed during authoring; re-verify at submission.
