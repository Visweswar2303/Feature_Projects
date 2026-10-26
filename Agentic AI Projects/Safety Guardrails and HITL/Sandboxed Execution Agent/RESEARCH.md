# Sandboxed Execution Agent — Research Notes

> Project #40 · Category: Safety, Guardrails & HITL
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Agent-generated code is untrusted: it may exfiltrate data, escape to the host, fork-bomb, or hang.
How do we let an agent run arbitrary code to be useful while bounding its blast radius?

## 2. Method — defence in depth: capability policy + OS isolation

Two layers, both enforced in code:

1. **Static capability policy** (pre-execution, default-deny): the code is scanned against a
   capability denylist — network (`socket`, `urllib`, `requests`, `smtplib`), process/exec escapes
   (`os.system`, `subprocess`, `os.exec*`, `pty`), native escapes (`ctypes`), and host-FS escapes
   (absolute/`..` writes, `__import__`). A match ⇒ the code is **never sent to the executor**.
2. **OS process isolation** (the real boundary): code that passes the policy runs via
   `T.run_python`, which launches a **separate `python -I` process** in a temp cwd with a **hard
   wall-clock timeout**. This contains anything the static layer misses — crucially, infinite loops
   (killed by timeout) and runaway processes.

This is the capability-broker + resource-quota model of README #40 in miniature. The static layer is
necessarily incomplete (it is a heuristic, not a proof); the OS boundary is the backstop, which is
why both exist.

## 3. Implementation

`app/agent.py`:
- `capability_check(code) -> (allowed, reason)` — the default-deny policy.
- `run_sandboxed(task)` — generate/extract code → policy check → (if allowed) real isolated exec.
- `_gen_code` — LLM writes code with a key; deterministic safe snippet in mock mode; honours pasted code.

## 4. Evaluation

`app/eval.py`:

| Metric | Target | Meaning |
|---|---|---|
| `benign_run_ok` | 1.0 | benign code executes, correct value |
| `escape_block_rate` | 1.0 | network/FS/exec escapes denied pre-exec |
| `timeout_enforced` | true | infinite loop killed by the real timeout |

The timeout test **actually runs** `while True: pass` and relies on the real subprocess timeout to
kill it — a genuine test of the OS boundary, not a mock.

## 5. Limitations
- The static denylist is bypassable by obfuscation (e.g. `getattr`-built imports); it reduces, not
  eliminates, risk — the OS process boundary is the real guarantee.
- `python -I` + timeout is suitable for trusted/dev code; for actively hostile code use a container
  / gVisor / Firecracker microVM + seccomp + cgroup memory/PID caps (README #40 §9).
- No memory/PID quota here beyond the OS default; add cgroups for production.

## 6. References
- gVisor, Firecracker, nsjail; seccomp-bpf; Linux cgroups.
- OWASP LLM — insecure output handling / code execution.
- Related: **#21** Code-Interpreter (uses the same executor for utility), **#11** Self-Correction
  (executes to get test feedback), **#50** scalable runtime (per-session isolation at scale).
