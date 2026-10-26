# Shared Dataset — DevOps Assistant Scenario

All 50 projects run on **one realistic, non-confidential DevOps dataset** about a
fictional internal platform called **Helios**. This replaces the toy demo data
(fake weather, "WidgetPro", hardcoded notes) so the projects behave like a real
developer/DevOps assistant: docs RAG, incident triage, metrics Q&A, on-call help.

## What's in `data/`

```
data/
├── devops_data.py      ← shared helper every project imports
├── seed_db.py          ← (re)builds devops.db
├── devops.db           ← seeded SQLite DB (services/incidents/metrics/tickets)
├── docs/
│   ├── service_catalog.md       ← services, owners, runtimes, SLOs, deps
│   ├── engineering_policies.md  ← deploy/on-call/severity/access/backup policy
│   └── faq.md                   ← common how-to Q&A
└── runbooks/
    ├── orders_high_error_rate.md
    └── postgres_high_latency.md
```

### Database schema (`devops.db`)
| table | columns |
|-------|---------|
| `services`  | name, team, language, replicas, slo |
| `incidents` | id, service, severity, opened, closed, summary |
| `metrics`   | service, day, error_rate, p95_latency_ms, requests |
| `tickets`   | id, service, priority, status, title |

The data is internally consistent — e.g. `orders-service` shows an error-rate
spike on **2026-10-01** in `metrics`, matching **incident #4** in `incidents`.
That lets the agentic-RAG and multi-source projects produce correct, cross-source
answers (metrics from SQL + cause from the runbook/docs).

## How projects use it

Each project adds the repo root to `sys.path` and imports the helper:

```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks, load_documents, db_connect, db_schema
```

Helper functions:
- `load_documents()` → `{filename: text}` for all docs + runbooks
- `load_corpus()` → list of document texts
- `load_chunks(size, overlap)` → `[{"text":..., "source":...}]` for RAG
- `db_connect(read_only=True)` → a SQLite connection (read-only by default — safe
  for text-to-SQL where the model writes the query)
- `db_schema()` → schema string to drop into text-to-SQL prompts

## Example questions the scenario supports
- "Who owns orders-service and what's its SLO?" (docs RAG)
- "What should I do if orders-service error rate spikes?" (runbook RAG)
- "Which service had the highest error rate last week?" (SQL)
- "orders-service is erroring — what happened and why?" (SQL metrics + runbook cause)
- "Can I deploy to prod on Friday?" (policy RAG)

## Swapping in YOUR real data (drop-in, no code changes)
1. Put your real `.md`/`.txt` docs in `data/docs/` and runbooks in `data/runbooks/`
   (or add more subfolders and extend `load_documents()` if you want).
2. Edit `data/seed_db.py` to load your real tables, then run `python data/seed_db.py`.
3. That's it — every project picks up the new data automatically, because they all
   read through `data/devops_data.py`.

> ⚠️ Keep it non-confidential: no secrets, credentials, customer data, or internal
> hostnames. Anything placed here is read by the projects (and, if you share it,
> by anyone you send it to).
