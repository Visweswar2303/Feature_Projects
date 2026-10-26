# File-System & Document Agent — Research Notes

> Project #25 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
File operations are easy to get catastrophically wrong (overwrite, delete, traversal). The research
goal: an agent that performs useful, **real** file work while making destructive mistakes structurally
hard — never silently overwriting, never escaping its allowed scope, always previewable and reversible.

## 2. Method — preview-confirm-apply with confinement
The agent follows a disciplined lifecycle:

`scan → plan → dry-run (preview, zero changes) → confirm → apply (+ backup)`

- **Plan** (`_plan_ops`): the request becomes a list of ops `{op ∈ {write, read, list}, path, content?}`.
  Mock mode uses a deterministic intent parser; real mode uses the LLM.
- **Dry-run**: every op is previewed (including whether a write would *overwrite*) with **no**
  filesystem mutation. With `confirm=False` the agent returns the preview only.
- **Apply**: on confirmation, writes that overwrite an existing file first write a `.bak` copy, then
  perform the write; reads/lists are executed.
- **Confinement**: all paths go through `tools._safe_path`, which resolves and asserts the path stays
  within the per-project sandbox — traversal (`../…`) raises before any I/O.

### 2.1 Safety argument
Three independent properties bound the blast radius: (1) **confinement** makes the whole real
filesystem outside the sandbox unreachable; (2) **dry-run** makes destructive batches reviewable
before they happen; (3) **backup-on-overwrite** makes overwrites reversible. None depends on the model
behaving well.

## 3. Implementation
`app/agent.py::run_fs_agent(task, max_steps, confirm) -> Trace`. A `Trace` holds the dry-run `plan`
and the applied `FileOp`s (including auto-created backups). Real file ops run in every mode.

## 4. Evaluation
`app/eval.py` checks function and safety on the real sandbox FS:

| Metric | Meaning |
|---|---|
| `write_read_ok` | file written reads back identical |
| `list_ok` | listing shows the new file |
| `dry_run_ok` | `confirm=False` previews but does not create the file |
| `backup_ok` | overwriting an existing file produced a `.bak` |
| `traversal_blocked` | a `../../` write is refused |

All pass **without** an API key (FS is real; only planning needs the model).

## 5. Results (fill in)
| Mode | write/read | list | dry-run | backup | traversal |
|---|---|---|---|---|---|
| mock | ✓ | ✓ | ✓ | ✓ | ✓ blocked |
| real | run `python -m app.eval` with a key | | | | |

## 6. Limitations
- Document *parsing* (pdf/docx) is out of scope here — text files only; add parsers per README.
- The intent parser (mock) handles write/read/list; richer reorganization (bulk move/convert) relies
  on the model.
- Backups are single-level (`.bak`); a journal with multi-step undo would be stronger (see README).
- No content-level injection handling beyond treating file contents as data (see #41).

## 7. References
- Principle of least privilege; capability confinement.
- Transactional file operations / write-ahead patterns.
- Related: **#39** HITL approval (confirm destructive batches), **#40** sandboxing, **#41** injection
  (file contents as untrusted data), **#07** error recovery.
