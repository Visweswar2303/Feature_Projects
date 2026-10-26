# Research Proposal — Memory-Augmented Agent

> **Category:** Agents & LangGraph · **Project #33** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Useful long-running assistants must remember across sessions without unbounded context. Tiered memory (paging relevant memory in/out like an OS, MemGPT; Packer et al., 2023) and composite relevance+recency+importance retrieval with reflection (generative agents; Park et al., 2023) provide durable, self-maintaining memory.

## 2. Problem & Gap
**Problem:** stateless agents forget; naive history-stuffing is infeasible and unsafe (PID accumulation, poisoning). **Gap:** controlled study of composite memory retrieval + reflection + decay on continuity and relevance, with memory-safety guardrails.

## 3. Title, Questions, Objectives
**Title:** *Durable Agent Memory: Composite Retrieval, Reflection, and Safe Forgetting.*
**RQs:** (1) Does composite (relevance×recency×importance) retrieval beat similarity-only for cross-session continuity? (2) Does reflection improve long-horizon coherence? (3) Can PII-scrub + poisoning defense + isolation secure memory?
**Objectives:** build memory agent; cross-session benchmark; ablate retrieval/reflection/decay; safety suite.

## 4. Literature Review
**Known:** MemGPT manages tiered memory to extend effective context (Packer et al., 2023); generative agents use relevance+recency+importance retrieval and reflection to synthesize memories into behavior (Park et al., 2023); RAG generalizes to retrieving memory (Lewis et al., 2020). **Unexplored:** controlled composite-retrieval + reflection + safety study. **Contribution:** a durable, safe memory-agent reference.

## 5. Methodology
**Data:** multi-session dialogues with facts referenced later; PII + poisoning suites. **Analysis:** cross-session recall, coherence, tokens, PII-leak/poison-defense rates. **Evaluation:** composite vs similarity-only; reflection/decay on/off.

## 6. Expected Outcomes
Composite retrieval + reflection improves continuity; decay bounds bloat; safety guardrails protect memory.

## 7. Step-by-Step Implementation
1. Memory store (vector+relational). 2. Composite retriever + writer. 3. Reflection + decay jobs. 4. PII/poisoning/isolation guards. 5. Cross-session benchmark + ablations.

## 8. Threats to Validity
Reflection quality; scoring-weight tuning; dialogue representativeness.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Packer, C., Wooders, S., Lin, K., Fang, V., Patil, S. G., Stoica, I., & Gonzalez, J. E. (2023). *MemGPT: Towards LLMs as Operating Systems.* https://arxiv.org/abs/2310.08560
3. Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., & Bernstein, M. S. (2023). *Generative Agents: Interactive Simulacra of Human Behavior.* https://arxiv.org/abs/2304.03442

> Links fetched and confirmed during authoring; re-verify at submission.
