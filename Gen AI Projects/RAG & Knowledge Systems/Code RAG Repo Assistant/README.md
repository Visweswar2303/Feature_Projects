# Code RAG Repo Assistant

> **Category:** RAG & Knowledge Systems · **Project #07** · slug `code-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Answer questions and assist over a **codebase** — "where is X defined?", "how does auth work?", "what calls this function?" — using **symbol-aware, AST-based retrieval** plus code-capable generation.
**Problem:** generic text chunking breaks code semantics (splits functions mid-body, ignores imports/symbols); credentials may leak. **Objectives:** precise symbol retrieval, grounded answers citing files/lines, secret redaction, license awareness.
**Use cases:** onboarding, code comprehension, impact analysis, doc generation.

## 2. Requirements
**Functional:** parse repo into symbol-aware chunks (functions/classes/docstrings); index code + docs; retrieve by symbol/semantic/lexical; answer citing `path:line`; call-graph lookups. **Non-functional:** incremental re-index on commit; secret redaction; language-aware.

## 3. Architecture
```mermaid
flowchart TB
    subgraph Index
        REPO[Repo] --> AST[AST parser - symbol-aware chunking]
        AST --> E[Embed code + docstrings]
        E --> VDB[(Vector store)]
        AST --> BM[(BM25 over identifiers)]
        AST --> SYM[(Symbol/call-graph index)]
    end
    subgraph Query
        Q[Question] --> IG[Guardrails]
        IG --> RET[Hybrid + symbol retrieval]
        RET --> VDB
        RET --> BM
        RET --> SYM
        RET --> GEN[Code-aware generation]
        GEN --> OG[Guardrails: secrets, grounding]
    end
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| AST parser | split by function/class; keep signatures, docstrings, imports |
| Symbol indexer | definitions, references, call graph |
| Embedder | code-aware embeddings (code + docstring) |
| Lexical indexer | identifiers, exact tokens (BM25) |
| Retriever | fuse semantic + lexical + symbol lookups |
| Generator | code-capable LLM (e.g. Code Llama family, Rozière et al., 2023) |
| Guardrails | secret redaction, license, grounding |

## 5. Tech Stack
Tree-sitter/LSP for AST · code embeddings · BM25 · graph store for call graph · code LLM (Rozière et al., 2023) · optional late-interaction retrieval (ColBERT; Khattab & Zaharia, 2020).

## 6. Data & Schema
```mermaid
erDiagram
    FILE ||--o{ SYMBOL : defines
    SYMBOL ||--o{ REFERENCE : "referenced by"
    SYMBOL ||--|| CHUNK : "has code"
    CHUNK ||--|| EMBEDDING : has
    FILE { uuid id PK; string path; string language; string commit }
    SYMBOL { uuid id PK; uuid file_id FK; string name; string kind; int line_start; int line_end }
    REFERENCE { uuid id PK; uuid symbol_id FK; uuid file_id; int line }
    CHUNK { uuid id PK; uuid symbol_id FK; text code; text docstring }
    EMBEDDING { uuid chunk_id PK; vector v; string model }
```

## 7. API
`POST /ask {question, repo, filters:{path,language}}` → `{answer, citations:[{path,line_start,line_end,snippet}], refused}`
`GET /symbol/{name}` → definitions + references (call graph).

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Unit:** symbol-aware chunk (a full function/class with signature + docstring), never a mid-function split.
- Indexed three ways: **dense** (code+docstring embedding), **lexical** (identifiers/exact tokens), **symbol graph** (definitions/references/calls).
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| AST-aware chunking | preserve code units; better precision |
| Symbol/def-ref lookup | exact "where defined / who calls" |
| Lexical (BM25 over identifiers) | exact identifier matches |
| Dense code embeddings | semantic "how does auth work" |
| Late interaction (ColBERT, optional) | fine-grained token-level matching for code (Khattab & Zaharia, 2020) |
| Path/language filters | scope retrieval |
### 8.3 Retrieval routing
```mermaid
flowchart TD
    Q[Question] --> C{Intent}
    C -->|"where defined / callers"| SYM[Symbol graph lookup]
    C -->|"how/why/explain"| HYB[Hybrid dense+lexical]
    SYM --> A[Answer w/ path:line]
    HYB --> A
```
### 8.4 Shape of retrieved record
```jsonc
{ "symbol":"validate_token","kind":"function","path":"auth/token.py",
  "line_start":42,"line_end":67,"score_rerank":0.94,
  "code":"def validate_token(...):...","docstring":"Validate a JWT..." }
```
### 8.5 Ablation
AST chunking vs naive text chunking; symbol-lookup vs pure vector; ColBERT vs bi-encoder on code; effect on citation precision.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan]
    I1 --> PIPE[Retrieve + Generate]
    PIPE --> O1[Secret/credential redaction in retrieved + generated code]
    O1 --> O2[License awareness - flag restrictive-license code]
    O2 --> O3[Grounding: cite real path:line]
    O3 --> O4[Refusal if symbol/file not found]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Secret redaction** | scan retrieved/generated code for keys, tokens, passwords (regex + entropy); mask before display/log |
| License awareness | tag chunks with source license; warn when answer reproduces restrictive-license code |
| Grounding | citations must point to real `path:line` that exists at the indexed commit |
| Injection | scan query + code comments (indirect injection via repo content) |
| Refusal | symbol/file not found → say so, don't invent code |

**Failure handling:** fabricated symbol → reject; secret detected → redact + flag; stale citation (commit moved) → re-index note.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant R as Retriever
    participant S as SymbolGraph
    participant LLM
    U->>API: /ask("who calls validate_token?")
    API->>S: references(validate_token)
    S-->>API: call sites (path:line)
    API->>R: context chunks
    API->>LLM: answer grounded in code
    LLM-->>API: answer + path:line citations
    API-->>U: answer (secrets redacted)
```

## 10b. Backend Design
Indexer runs on commit (webhook) → incremental re-index changed files. Services: Index worker, Ask Service, Symbol Service. Secret scan in both index and answer path. Commit pinned per citation.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Code chat | questions + answers with clickable `path:line` citations |
| Code viewer | jump to cited lines, syntax-highlighted, secrets masked |
| Symbol panel | definitions + references + mini call graph |
| Repo/branch selector | scope to repo/commit |

Frontend↔backend: `/ask`, `/symbol/{name}`; citations deep-link into code viewer. State: Idle→Loading→Answered/Refused.

## 11–12. Install/Deploy
Env: `CODE_LLM`, `EMBEDDING_MODEL`, `GRAPH_DB_URL`, `SECRET_SCAN=on`. Index on commit webhook; Ask Service replicas.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | "where is validate_token defined?" | correct path:line |
| T2 | "who calls X?" | all call sites via symbol graph |
| T3 | file contains an API key | redacted in output + logs |
| T4 | "how does auth work?" | semantic retrieval + grounded explanation |
| T5 | ask about non-existent symbol | refusal, no invented code |
| T6 | AST vs naive chunking | AST improves citation precision |

## 14. Results, Limitations, Improvements
**Results:** symbol-aware + hybrid beats naive text chunking on code citation precision. **Limitations:** language coverage of parser; large-monorepo scale; stale index between commits. **Improvements:** fine-tuned code embeddings (#23), ColBERT late interaction, call-graph-aware reranking, incremental graph updates.

## 15. Conclusion & References
Symbol-aware Code RAG with secret-redaction and license guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retrieval #02; embeddings #23; late interaction (ColBERT).
