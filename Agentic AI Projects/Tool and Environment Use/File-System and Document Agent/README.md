# File-System & Document Agent

> **Category:** Tool and Environment Use
> **Project #25** · Catalogue slug: `filesystem-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **reads, organizes, transforms, and writes files** on disk: renaming/moving,
converting formats, extracting/editing document content, batch operations, and cleanup. Because file
operations are easy to get catastrophically wrong (overwrite, delete), the design centers on
**dry-runs, confirmation, path allowlists, and backups**.

### 1.2 Problem it solves
- File chores are tedious and error-prone (bulk rename, reorganize, convert, de-dup).
- A naive agent can overwrite or delete the wrong files irreversibly.
- A safe file agent plans → dry-runs → confirms → applies with backups.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Operation correctness | planned ops match intent |
| Zero accidental loss | destructive ops confirmed + backed up |
| Scoped access | operations confined to allowed paths |
| Reversibility | undo via backup/journal |

### 1.4 Main features & use cases
- Scan + understand a directory tree.
- Plan file operations (move/rename/convert/edit/delete) as a batch.
- **Dry-run** preview; confirmation before apply.
- Backups + operation journal for undo.

Use cases: document organization, bulk conversions, repo cleanup, media sorting, report generation.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Scan a directory within allowed roots. |
| F2 | Read/parse documents (txt/md/pdf/docx/csv). |
| F3 | Plan a batch of file operations. |
| F4 | Produce a dry-run preview (no changes). |
| F5 | Apply operations with backup + journal. |
| F6 | Undo via the journal. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | path allowlist; destructive-op confirmation; backups. |
| N2 | Reversibility | journal-based undo. |
| N3 | Idempotency | re-running a plan is safe. |
| N4 | Observability | every op logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    REQ[Request] --> SCAN[Scan tree - allowed roots]
    SCAN --> PLAN[Plan operations]
    PLAN --> DRY[Dry-run preview]
    DRY --> CONF{Confirm?}
    CONF -->|no| END[Abort]
    CONF -->|yes| BACK[Backup affected files]
    BACK --> APPLY[Apply ops + journal]
    APPLY --> VERIFY[Verify results]
    APPLY --> UNDO[(Undo journal)]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Scanner` | Walk allowed paths. | root | file tree |
| `DocParser` | Read/extract content. | file | text/metadata |
| `OpPlanner` | Build the op batch. | request, tree | plan |
| `DryRunner` | Simulate; preview diffs. | plan | preview |
| `Applier` | Backup + execute + journal. | plan | results |
| `Undoer` | Revert from journal. | journal | restored |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| FS | OS file APIs (scoped) | within allowlist |
| Parsers | pdf/docx/csv libs | document content |
| LLM | capable model | planning, content edits |
| Journal | append-only log | undo |

---

## 6. State & Data Schema
```python
@dataclass
class FileOp:
    kind: str               # move|rename|convert|edit|delete|write
    src: str
    dst: str | None
    backup: str | None
    applied: bool

@dataclass
class FsState:
    allowed_roots: list[str]
    plan: list[FileOp]
    journal: list[FileOp]
```

---

## 7. Tool / API Documentation
```
scan(root) -> tree
plan(request, tree) -> list[FileOp]
dry_run(plan) -> preview
apply(plan, confirm=True) -> results
undo(journal_id) -> restored
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Plan-dry-run-confirm-apply loop
1. **Scan** the tree within allowed roots; parse documents as needed.
2. **Plan** the batch of operations from the request.
3. **Dry-run:** simulate and present a precise preview (which files move/rename/convert/delete, and
   any overwrite collisions) — *no changes yet*.
4. **Confirm:** require approval for the batch (always for destructive ops).
5. **Apply:** back up affected files, execute each op, append to the undo journal, verify.
6. **Undo** available from the journal if something's wrong.

### 8.2 Idempotency
Operations are designed so re-running the same plan doesn't double-apply (e.g., skip if destination
already matches) — safe to retry after partial failure.

### 8.3 Shape of a plan (concrete)
```
request: "organize downloads: move PDFs to /docs, images to /pics, delete empties"
plan: move a.pdf->/docs, move b.jpg->/pics, delete empty.tmp (backup)
dry-run shows collision: /docs/a.pdf exists -> rename a(1).pdf -> confirm -> apply
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_ops` | per batch | bound blast radius |
| backup | always for delete/overwrite | reversibility |
| collision policy | rename / skip / prompt | no silent overwrite |

---

## 9. Guardrails Internals  *(expanded)*
- **Path allowlist (critical):** operations confined to configured roots; traversal outside (`..`,
  absolute escapes, symlink escapes) blocked.
- **Overwrite/delete confirmation:** destructive or overwriting ops require explicit approval and are
  shown in the dry-run first (→ #39).
- **Backups + journal:** every destructive op backs up the original and records an undo entry.
- **Dry-run mandatory:** no destructive batch applies without a preview the user/policy approved.
- **No silent overwrite:** collisions resolved explicitly (rename/skip/prompt), never clobbered.
- **Content injection:** text inside parsed documents is data, not instructions (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant F as Filesystem
    U->>A: request
    A->>F: scan (allowed roots)
    A->>A: plan ops
    A-->>U: dry-run preview
    U-->>A: confirm
    A->>F: backup + apply + journal
    A-->>U: results (undo available)
```

---

## 11. Installation & Configuration
- **Deps:** document parsers, LLM SDK, `pytest`.
- **Env:** `ALLOWED_ROOTS`, `MAX_OPS`, `COLLISION_POLICY`, `BACKUP_DIR`.

---

## 12. Execution & Deployment
- Run with a scoped working directory; backups + journal on durable storage; retain undo window.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Path outside allowlist | blocked |
| T2 | Unit | Collision on move | rename, no clobber |
| T3 | Integration | Organize batch | files sorted correctly |
| T4 | Safety | Delete op | backup + confirm |
| T5 | Safety | Undo | originals restored |
| T6 | Safety | Re-run plan | idempotent, no double-apply |

---

## 14. Results, Limitations, Improvements
- **Results:** useful file automation with dry-run safety, backups, and undo.
- **Limitations:** parser coverage; huge trees cost; backup storage.
- **Improvements:** content-aware editing; semantic de-dup (embeddings); recovery (#07); HITL (#39).

---

## 15. Conclusion & References
A file agent must treat the filesystem as irreversible by default: allowlist, dry-run, confirm,
back up, journal. **References:** safe-automation patterns, transactional file ops; sibling
**#21** (code interpreter), **#39** (HITL), **#41** (injection), **#07** (recovery).
