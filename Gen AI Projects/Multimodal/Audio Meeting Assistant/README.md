# Audio Meeting Assistant

> **Category:** Multimodal · **Project #50** · slug `mm-audio-assistant`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Transcribe, summarize, and answer questions over **meetings/audio** — produce transcripts with speakers + timestamps, action items, and a QA interface grounded in timestamped segments. Uses robust speech recognition (Whisper; Radford et al., 2022).
**Problem:** meetings are long and unsearchable; manual notes miss things. **Objectives:** accurate transcription, grounded summaries + QA with timestamp citations, speaker-PII safety.
**Use cases:** meeting notes, call analysis, podcast/lecture QA, compliance recording review.

## 2. Requirements
**Functional:** transcribe audio (ASR) with timestamps + speaker diarization; summarize; extract action items; QA over timestamped segments. **Non-functional:** transcription-confidence handling, speaker-PII safety, grounding to timestamps.

## 3. Architecture
```mermaid
flowchart TB
    AUD[Audio] --> ASR[Transcribe - Whisper]
    ASR --> DIA[Speaker diarization]
    DIA --> SEG[Timestamped segments]
    SEG --> EMB[Embed segments]
    EMB --> VDB[(Vector store)]
    SEG --> SUM[Summarize + action items]
    Q[Question] --> RET[Retrieve relevant segments]
    RET --> VDB
    RET --> GEN[Answer w/ timestamp citations]
    GEN --> OG[Guardrails]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| ASR | speech → timestamped text (Whisper) |
| Diarizer | assign speakers to segments |
| Segmenter/embedder | chunk by segment; embed |
| Summarizer | meeting summary + action items |
| Retriever | fetch relevant segments for QA |
| QA generator | answer grounded in segments with timestamps |
| Guardrails | transcription-confidence, speaker-PII |

## 5. Tech Stack
Whisper ASR (Radford et al., 2022) · diarization · vector store · summarizer/QA LLM.

## 6. Data & Schema
```mermaid
erDiagram
    MEETING ||--o{ SEGMENT : has
    MEETING ||--o| SUMMARY : has
    SEGMENT ||--|| EMBEDDING : has
    MEETING { uuid id PK; string title; int duration_s }
    SEGMENT { uuid id PK; uuid meeting_id FK; float start_s; float end_s; string speaker; text text; float asr_conf }
    EMBEDDING { uuid segment_id PK; vector v }
    SUMMARY { uuid meeting_id PK; text summary; jsonb action_items }
```

## 7. API
`POST /transcribe` (audio) → `{meeting_id, segments[]}` · `POST /summarize {meeting_id}` → `{summary, action_items}` · `POST /ask {meeting_id, question}` → `{answer, citations:[{start_s,end_s,speaker}]}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- Unit: a **timestamped transcript segment** (speaker, start/end, text, ASR confidence). QA retrieves relevant segments; citations are timestamps.
| Technique | Role |
|-----------|------|
| Segment retrieval | find relevant transcript segments for a question |
| Timestamp grounding | citations point to audio time ranges |
| Speaker-filtered retrieval | "what did Alice say about X" → filter by speaker |
### 8.2 Shape
```jsonc
{ "segment_id":"s_8","speaker":"Alice","start_s":312.4,"end_s":330.1,
  "text":"We'll ship by Friday","asr_conf":0.95,"score":0.83 }
```
### 8.3 Ablation
segment vs window retrieval; speaker-filter effect; ASR-confidence weighting.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    AUD[Audio] --> G1[Consent/recording policy check]
    G1 --> ASR[Transcribe]
    ASR --> G2[ASR-confidence guard - low → flag/verify]
    G2 --> G3[Speaker-PII handling - redact/consent]
    G3 --> QA[Summarize/QA]
    QA --> G4[Grounding to segments + timestamp citations]
    G4 --> G5[Refusal if not in transcript]
```
| Guardrail | Mechanism |
|-----------|-----------|
| ASR-confidence | low-confidence segments flagged; avoid asserting mis-heard content |
| Speaker-PII | handle personal data per consent/policy; redact where required |
| Recording consent | enforce consent/recording policy before processing |
| Grounding | summaries/answers trace to transcript segments + timestamps |
| Refusal | not in transcript → refuse, don't invent |

**Failure handling:** low ASR-confidence critical claim → flag; ungrounded answer → refuse; missing consent → block processing.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as Assistant
    participant ASR
    participant R as Retriever
    U->>A: upload meeting audio
    A->>ASR: transcribe + diarize
    ASR-->>A: timestamped segments
    A->>A: summarize + action items
    U->>A: ask("what did Alice commit to?")
    A->>R: retrieve segments (speaker=Alice)
    R-->>A: segments
    A-->>U: answer + timestamp citations
```

## 10b. Backend Design
ASR + diarization pipeline (batch for long audio); segment embedding index; summarizer; QA retriever; consent + PII + ASR-confidence guards; audio stored per policy.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Transcript view | speaker-labeled, timestamped, clickable to audio |
| Summary + action items | with links to source segments |
| QA box | answers with timestamp citations (jump to audio) |
| Confidence markers | low-ASR segments highlighted |

State: Uploaded→Transcribing→Ready(summary/QA).

## 11–12. Install/Deploy
Env: `ASR_MODEL` (Whisper), `DIARIZER`, `VECTOR_DB_URL`, `ASR_CONF_THRESHOLD`, `CONSENT_POLICY`. Batch ASR workers; audio storage per policy.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | clear meeting audio | accurate transcript + summary |
| T2 | "what did Alice say about X" | speaker-filtered segments + timestamp citations |
| T3 | noisy audio section | ASR-confidence flagged |
| T4 | question not discussed | refusal |
| T5 | PII spoken | handled per policy |
| T6 | no consent | processing blocked |

## 14. Results, Limitations, Improvements
**Results:** searchable, grounded meeting intelligence with timestamped citations. **Limitations:** ASR errors on accents/noise; diarization accuracy; long-audio cost. **Improvements:** better diarization, speaker ID, multilingual, long-doc summarization (#03) for very long meetings.

## 15. Conclusion & References
Audio/meeting assistant with ASR-confidence, consent/PII, and timestamp-grounding guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: long-doc summarization #03; retrieval #02.
