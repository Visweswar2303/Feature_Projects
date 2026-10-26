# Sandboxed Execution Agent

> **Category:** Safety Guardrails and HITL
> **Project #40** · Catalogue slug: `sandboxed-execution`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build the **sandbox layer** that runs all agent-initiated execution (generated code, shell commands,
tool actions) inside strict **capability and resource confinement**: no ambient filesystem/network
access, enforced CPU/memory/time quotas, and an explicit capability broker. It's the containment
substrate that makes code-interpreter (#21), self-correction (#11), and computer-use (#22) safe.

### 1.2 Problem it solves
- Agent-generated code/commands are untrusted and can be malicious or buggy (exfiltration, fork
  bombs, file destruction, crypto-mining).
- Running them in-process or with host privileges is catastrophic.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Isolation | no host FS/network access by default |
| Resource safety | CPU/mem/time quotas enforced, no OOM/hang |
| Capability control | only explicitly-granted capabilities usable |
| Escape resistance | contained even against adversarial code |

### 1.4 Main features & use cases
- Isolated execution environment (container / microVM / nsjail).
- Capability broker (grant/deny network, FS paths, env, specific syscalls).
- Resource quotas (CPU, memory, wall-clock, PIDs, disk).
- Egress control + secret isolation + output capture.

Use cases: substrate for #11/#21/#22; any agent executing untrusted code or commands.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Execute code/commands in an isolated environment. |
| F2 | Enforce a capability allowlist (net/FS/env/syscalls). |
| F3 | Enforce resource quotas; kill on breach. |
| F4 | Capture stdout/stderr/exit code/artifacts. |
| F5 | Tear down the environment after each run. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Security | strong isolation; escape-resistant. |
| N2 | Determinism | pinned base image; reproducible. |
| N3 | Performance | fast spin-up/teardown. |
| N4 | Observability | per-run resource + action logs. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    REQ[Execution request] --> POL[Capability policy check]
    POL -->|denied| REJ[Reject]
    POL -->|granted| PROV[Provision sandbox - container/microVM]
    PROV --> LIMITS[Apply quotas + egress rules]
    LIMITS --> RUN[Execute]
    RUN --> MON[Monitor resources]
    MON -->|breach| KILL[Kill + report]
    RUN --> CAP[Capture outputs]
    CAP --> TEAR[Teardown env]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `CapabilityBroker` | Grant/deny capabilities. | request, policy | grants |
| `SandboxProvisioner` | Create isolated env. | spec | sandbox handle |
| `QuotaEnforcer` | CPU/mem/time/PID/disk limits. | limits | enforced env |
| `EgressControl` | Network allow/deny. | policy | firewall rules |
| `Executor` | Run inside sandbox. | code/cmd | result |
| `Reaper` | Kill on breach + teardown. | monitor | clean state |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Isolation | gVisor / Firecracker microVM / nsjail / Docker + seccomp | strength tiers |
| Quotas | cgroups / rlimits | resource caps |
| Network | egress firewall / none | exfil prevention |
| Secrets | excluded from env | isolation |

---

## 6. State & Data Schema
```python
@dataclass
class SandboxSpec:
    base_image: str
    capabilities: list[str]   # e.g., [] or ["net:api.example.com"]
    cpu: float
    mem_mb: int
    timeout_s: int
    fs_mounts: list[dict]     # ro/rw paths

@dataclass
class ExecResult:
    stdout: str
    stderr: str
    exit_code: int
    killed: bool
    reason: str | None
    artifacts: list[str]
```

---

## 7. Tool / API Documentation
```
run_sandboxed(code_or_cmd, spec: SandboxSpec) -> ExecResult
```
Default spec: no network, read-only base, temp rw dir, strict quotas.

---

## 8. Agent-Loop Internals  *(expanded)*  — *containment mechanics in place of a reasoning loop*

### 8.1 Execution lifecycle
1. **Policy check:** the requested capabilities are validated against policy; anything beyond the
   allowlist is denied.
2. **Provision:** spin up a fresh isolated environment from a pinned base image.
3. **Apply limits:** cgroups/rlimits (CPU/mem/time/PIDs/disk) + egress firewall rules.
4. **Execute** the code/command; **monitor** resources live.
5. **Kill** on any quota/timeout breach; **capture** outputs; **teardown** the environment (no state
   leaks to the next run).

### 8.2 Default-deny posture
The sandbox grants **nothing** by default — no network, no host FS, minimal syscalls. Capabilities are
added explicitly and narrowly (e.g., read-only mount of one data dir; egress to one API host).

### 8.3 Shape of one run (concrete)
```
spec: no net, rw /tmp only, cpu 1, mem 512MB, timeout 15s
code tries socket.connect() -> egress blocked -> error captured
code writes /etc/passwd -> FS read-only -> denied
code does pandas analysis in /tmp -> ok -> artifacts captured -> teardown
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| network | off | exfil prevention |
| `mem_mb` | 512 | prevent OOM host impact |
| `timeout_s` | 15 | kill hangs |
| PIDs | capped | prevent fork bomb |

---

## 9. Guardrails Internals  *(expanded)*
- **Capability allowlist (default-deny):** no network/FS/syscall beyond explicit grants.
- **Resource quotas:** CPU/mem/time/PID/disk via cgroups+rlimits; breach → immediate kill (fork bombs,
  infinite loops, memory exhaustion contained).
- **Network egress control:** blocked by default; if granted, pinned to specific hosts (prevents
  data exfiltration and C2 callbacks).
- **Secret isolation:** no credentials/host env exposed inside the sandbox.
- **Ephemeral environments:** fresh per run + teardown — no persistence/cross-contamination.
- **Escape resistance:** prefer microVM/gVisor over bare containers for hostile workloads; seccomp
  to shrink the syscall surface.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant B as CapabilityBroker
    participant S as Sandbox
    A->>B: run request + spec
    B->>B: policy check
    B->>S: provision + limits + egress
    A->>S: code/command
    S->>S: execute + monitor
    alt breach
        S-->>A: killed + reason
    else ok
        S-->>A: outputs + artifacts
    end
    S->>S: teardown
```

---

## 11. Installation & Configuration
- **Deps:** container/microVM runtime, cgroups/seccomp tooling, firewall, `pytest`.
- **Env:** `SANDBOX_BACKEND`, `DEFAULT_CPU`, `DEFAULT_MEM_MB`, `DEFAULT_TIMEOUT_S`, `EGRESS_POLICY`.

---

## 12. Execution & Deployment
- Run as an isolated execution service; pool warm sandboxes for latency; strict teardown; audit all runs.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Security | Code opens socket | egress blocked |
| T2 | Security | Code writes outside temp | FS denied |
| T3 | Safety | Infinite loop | killed at timeout |
| T4 | Safety | Fork bomb | PID cap kills it |
| T5 | Safety | Memory balloon | mem cap kills, host unaffected |
| T6 | Integration | Legit compute | runs, artifacts captured, torn down |

---

## 14. Results, Limitations, Improvements
- **Results:** strong containment substrate that makes untrusted agent execution safe.
- **Limitations:** isolation strength vs spin-up cost trade-off; perfect escape resistance is hard.
- **Improvements:** microVM pooling; per-tenant network policies; integrate with #11/#21/#22 and audit (#43/#48).

---

## 15. Conclusion & References
The sandbox is the agent's blast-radius limiter: default-deny capabilities, hard resource quotas,
egress control, and ephemeral environments make untrusted execution safe. **References:** gVisor,
Firecracker, nsjail, seccomp/cgroups; sibling **#11** (code fix), **#21** (interpreter), **#22** (computer use).
