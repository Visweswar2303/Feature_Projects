# Research Proposal — Audio Meeting Assistant

> **Category:** Multimodal · **Project #50** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Meetings and calls hold valuable but unsearchable information. Robust large-scale speech recognition (Whisper generalizes across accents/noise/languages without fine-tuning; Radford et al., 2022) enables accurate transcription; combining it with retrieval and summarization yields searchable, grounded meeting intelligence with timestamp citations.

## 2. Problem & Gap
**Problem:** raw transcripts are long and hard to query; summaries/answers risk ungrounded or mis-heard content, and audio carries speaker PII/consent concerns. **Gap:** controlled study of segment-level retrieval + timestamp grounding + ASR-confidence handling for meeting QA.

## 3. Title, Questions, Objectives
**Title:** *Grounded Meeting Intelligence: Segment-Level Retrieval and Timestamp-Cited QA over Transcribed Audio.*
**RQs:** (1) Does segment-level retrieval enable accurate, timestamp-grounded QA? (2) Does ASR-confidence handling reduce errors from mis-heard content? (3) Does speaker-filtered retrieval improve speaker-specific queries?
**Objectives:** build ASR→segment→retrieve→QA pipeline; meeting-QA benchmark; ablate retrieval/confidence.

## 4. Literature Review
**Known:** Whisper achieves robust zero-shot ASR at scale (Radford et al., 2022); RAG grounds generation in retrieved segments (Lewis et al., 2020). **Unexplored:** segment-retrieval + timestamp-grounding + ASR-confidence evaluation for meeting QA. **Contribution:** a grounded meeting-assistant reference with audio-specific guardrails.

## 5. Methodology
**Data:** meeting recordings with reference transcripts + QA pairs + timestamps; noisy segments. **Analysis:** transcription accuracy, QA accuracy, grounding/citation correctness, ASR-confidence correlation. **Evaluation:** segment vs window retrieval; speaker-filter on/off.

## 6. Expected Outcomes
Segment retrieval enables grounded QA with timestamp citations; ASR-confidence handling reduces mis-heard errors; speaker filtering improves targeted queries.

## 7. Step-by-Step Implementation
1. ASR (Whisper) + diarization → timestamped segments. 2. Segment embedding index. 3. Summarizer + QA retriever. 4. ASR-confidence + consent/PII + grounding guards. 5. Benchmark + ablations.

## 8. Threats to Validity
ASR errors on accents/noise; diarization accuracy; consent/PII policy variance; benchmark coverage.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Radford, A., Kim, J. W., Xu, T., Brockman, G., McLeavey, C., & Sutskever, I. (2022). *Robust Speech Recognition via Large-Scale Weak Supervision (Whisper).* https://arxiv.org/abs/2212.04356

> Links fetched and confirmed during authoring; re-verify at submission.
