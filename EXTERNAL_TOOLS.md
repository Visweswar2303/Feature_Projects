# External Tools & Dependencies

These components are part of the Pharma AI Intelligence Platform's technology stack but **cannot be installed via `pip install`**. They are standalone applications, system-level software, or hosted cloud services that must be installed or configured separately, outside the Python `requirements.txt`.

This document explains, for each tool: the **theory** (what it is and how it works internally), its **role** in this platform, **what the code/configuration does** (with concrete examples), and **how it is set up**.

---

## 1. SSIS (SQL Server Integration Services)

### Theory
SSIS is Microsoft's enterprise **ETL (Extract, Transform, Load)** engine, bundled with SQL Server. The core unit of work is a **package** (`.dtsx` file) — an XML document describing a data workflow. A package is built from two kinds of flow:

- **Control Flow** — the orchestration layer: tasks (execute SQL, run a script, call a process) and the order/conditions between them (precedence constraints).
- **Data Flow** — the actual pipeline: a **source** (reads rows) → **transformations** (lookups, derived columns, aggregations, data-type conversions, deduplication) → a **destination** (writes rows). Data moves through in-memory **buffers**, so large volumes stream rather than loading entirely into memory.

Packages are authored visually in Visual Studio (SSDT), deployed to the **SSIS Catalog (SSISDB)** on a SQL Server, and executed on a schedule by **SQL Server Agent**.

### Role in the platform
Handles enterprise data integration from ERP systems, LIMS, manufacturing plants, quality control, and supply chain sources into the structured databases (SQL Server / Oracle). PySpark handles big/unstructured transforms; SSIS handles the structured, Windows/SQL-centric integration.

### What the code/configuration does
A package is XML, but conceptually it expresses a flow. For example, a data flow that loads lab results:

```
Data Flow: Load_Lab_Results
  Source:          OLE DB Source  → SELECT * FROM LIMS.dbo.RawResults WHERE loaded = 0
  Transform 1:     Data Conversion → cast result_value (string) → decimal
  Transform 2:     Lookup          → match product_code against Products table
  Transform 3:     Derived Column  → add load_timestamp = GETDATE()
  Destination:     OLE DB Dest     → INSERT into Warehouse.dbo.LabResults
```

The control flow then wires tasks in order:

```
Control Flow:
  [Execute SQL: truncate staging] → [Data Flow: Load_Lab_Results] → [Execute SQL: mark loaded=1]
       on success ──────────────────────┘            on failure → [Send Email: alert QA team]
```

### How it is set up
- Not pip-installable — it is a feature of SQL Server.
- Install via the SQL Server installer (select Integration Services).
- Author `.dtsx` packages in Visual Studio with the SSIS/SSDT extension.
- Deploy to SSISDB and schedule via SQL Server Agent.

**Category:** Standalone application (Windows / SQL Server component)

---

## 2. Power BI

### Theory
Power BI is Microsoft's **business intelligence** platform. Its engine (VertiPaq) is a **columnar, in-memory, compressed** analytics store — it stores each column separately and compresses it, which makes aggregations over millions of rows fast. You model data in three layers:

- **Data connection** — Import mode (data cached inside the `.pbix`) or DirectQuery (queries sent live to the source on each interaction).
- **Data model** — tables plus **relationships** (typically a star schema: fact tables + dimension tables) and **measures** written in **DAX** (Data Analysis Expressions, a formula language for aggregations).
- **Report** — visuals (charts, KPIs, tables) bound to the model, with slicers and filters for interactivity.

### Role in the platform
Delivers dashboards for manufacturing KPIs, quality metrics, sales analytics, inventory performance, and AI adoption. Connects to SQL Server, Oracle, and AWS Athena.

### What the code/configuration does
The "code" in Power BI is mostly **DAX measures** and **Power Query (M)** transformations. Examples:

```DAX
-- A measure: average batch deviation rate this quarter
Deviation Rate =
DIVIDE(
    COUNTROWS(FILTER(Batches, Batches[status] = "Deviation")),
    COUNTROWS(Batches)
)

-- A measure: AI assistant adoption vs. prior month
AI Adoption MoM % =
VAR Current = [Total AI Queries]
VAR Prior   = CALCULATE([Total AI Queries], PREVIOUSMONTH('Date'[Date]))
RETURN DIVIDE(Current - Prior, Prior)
```

```M
// Power Query: clean + shape manufacturing data on load
let
    Source = Sql.Database("sqlsrv", "PharmaWarehouse"),
    Batches = Source{[Schema="dbo", Item="Batches"]}[Data],
    Filtered = Table.SelectRows(Batches, each [created_at] >= #date(2026,1,1)),
    Typed = Table.TransformColumnTypes(Filtered, {{"yield_pct", type number}})
in
    Typed
```

### How it is set up
- Not pip-installable. Download Power BI Desktop (free) for authoring.
- Build `.pbix` files; connect to the platform databases.
- Publish to the Power BI Service (requires a license); configure scheduled refresh or DirectQuery.

**Category:** Standalone application + hosted cloud service

---

## 3. Docker

### Theory
Docker is a **containerization platform**. A container is an isolated process that bundles an app with its dependencies, sharing the host OS kernel (unlike a VM, which virtualizes a whole OS — so containers are far lighter). Key concepts:

- **Image** — a read-only, layered template built from a `Dockerfile`. Each instruction adds a cached layer, so rebuilds only redo what changed.
- **Container** — a running instance of an image.
- **Volume** — persistent storage that outlives a container (used for database data).
- **Network** — a virtual network letting containers reach each other by service name.
- **Docker Compose** — a `docker-compose.yml` that declares multiple services and runs them together.

### Role in the platform
Runs the full stack reproducibly — FastAPI backend, ChromaDB, databases, MCP server — as isolated containers, identical across dev/test/prod.

### What the code/configuration does
A `Dockerfile` describes how to build one service's image:

```dockerfile
# Build the FastAPI backend image
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt   # cached unless requirements change
COPY ./services/api ./services/api
EXPOSE 8000
CMD ["uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

A `docker-compose.yml` wires the whole stack together:

```yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
    env_file: .env
    depends_on: [chromadb, db]
  chromadb:
    image: chromadb/chroma:latest
    volumes: ["chroma-data:/chroma/chroma"]   # persists vectors across restarts
  db:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment: { ACCEPT_EULA: "Y", SA_PASSWORD: "${DB_PASSWORD}" }
volumes:
  chroma-data:
```

`docker compose up` then builds and starts all three, networked together, with ChromaDB data persisted.

### How it is set up
- Not pip-installable. Install Docker Engine (Linux) or Docker Desktop (Windows / Mac).
- Define `Dockerfile`s and `docker-compose.yml`; drive with the `docker` CLI.

**Category:** System-level software

---

## 4. GitHub Actions

### Theory
GitHub Actions is GitHub's built-in **CI/CD** service. The model is event-driven:

- A **workflow** (YAML in `.github/workflows/`) is **triggered** by an event (`push`, `pull_request`, `schedule`, manual).
- A workflow contains **jobs**; each job runs on a fresh **runner** (a clean VM). Jobs run in parallel unless you declare dependencies with `needs`.
- A job contains **steps** — either shell commands (`run`) or reusable **actions** (`uses`, e.g. `actions/checkout`).
- **Secrets** (API keys, credentials) are stored encrypted in repo settings and injected as environment variables.

### Role in the platform
Automates building, testing, and deploying the AI and data-engineering code on every commit/PR — linting, tests, Docker image builds, and deployments.

### What the code/configuration does
A workflow that tests and builds on every push to `main`:

```yaml
name: CI
on:
  push: { branches: [main] }
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements.txt
      - run: pytest -q                       # fails the job (and blocks merge) if tests fail

  build-image:
    needs: test                              # only runs if 'test' passed
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t pharma-ai:${{ github.sha }} .
    env:
      OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

### How it is set up
- Not pip-installable; nothing to install locally — runs on GitHub's servers.
- Add workflow YAML under `.github/workflows/`; store secrets in repo Settings → Secrets.

**Category:** Hosted cloud service (CI/CD)

---

## 5. GitLab CI/CD

### Theory
GitLab CI/CD is GitLab's **pipeline automation** — the GitLab equivalent of GitHub Actions. A single `.gitlab-ci.yml` at the repo root defines the pipeline:

- **Stages** run in sequence (e.g. `build` → `test` → `deploy`).
- **Jobs** are assigned to a stage; jobs in the same stage run in parallel.
- Jobs execute on **GitLab Runners** (shared SaaS runners, or self-hosted agents you install).
- **CI/CD variables** hold secrets, injected into jobs as environment variables.

### Role in the platform
An alternative/complementary pipeline for repos hosted on GitLab, performing the same build/test/deploy/monitor automation.

### What the code/configuration does
```yaml
stages: [test, build, deploy]

run-tests:
  stage: test
  image: python:3.12
  script:
    - pip install -r requirements.txt
    - pytest -q

build-image:
  stage: build
  script:
    - docker build -t registry.gitlab.com/pharma-ai:$CI_COMMIT_SHA .
    - docker push registry.gitlab.com/pharma-ai:$CI_COMMIT_SHA
  only: [main]            # only build on the main branch

deploy-prod:
  stage: deploy
  script: ["./scripts/deploy.sh"]
  when: manual            # requires a human to click "deploy"
```

### How it is set up
- Not pip-installable. On GitLab.com (SaaS) nothing to install; for self-hosting, install the GitLab Runner agent on a build machine.
- Define `.gitlab-ci.yml`; store secrets in Settings → CI/CD → Variables.

**Category:** Hosted cloud service / self-managed CI/CD

---

## 6. GitHub Copilot

### Theory
GitHub Copilot is an **AI pair-programming assistant**. It runs as an **IDE extension** that sends the surrounding code context (the current file, nearby files, and your comments) to a cloud-hosted code model, which returns completions — from single lines to whole functions. It also offers a chat interface for explaining, refactoring, or writing tests. It is a **development-time** tool: it helps you write code but is never imported or shipped in the application.

### Role in the platform
A team productivity tool to accelerate development and improve code quality — e.g. drafting FastAPI endpoints, RAG chains, or test cases from a comment.

### What the code/configuration does
There is no code *you write* for Copilot — it writes code *for you*. For example, typing a comment and letting it complete:

```python
# create a FastAPI endpoint that searches ChromaDB for a drug and returns top 5 matches
# ↓ Copilot suggests the implementation below:
@app.get("/drugs/search")
def search_drugs(q: str, k: int = 5):
    results = collection.query(query_texts=[q], n_results=k)
    return {"matches": results["documents"][0]}
```

You accept, edit, or reject each suggestion — it is advisory, not authoritative.

### How it is set up
- Not pip-installable. Install the Copilot extension in your IDE (VS Code, JetBrains, etc.).
- Authenticate with a GitHub account that holds a Copilot subscription.
- Operates entirely at development time; not a project dependency.

**Category:** IDE extension + subscription service

---

## 7. Azure AI Foundry ("Agent Foundry")

### Theory
Azure AI Foundry (rebranded **Microsoft Foundry**, formerly Azure AI Studio) is Microsoft's **enterprise platform for building, deploying, and governing AI agents and models**. It provides, as a hosted service: model deployments (including GPT-4), an **agent runtime** that persists agent definitions/threads/runs server-side, built-in tool integration, evaluation, content safety, and governance/audit — the kind of controls a regulated (GxP/GMP) pharma environment needs. "Agent Foundry" in the stack refers to this platform.

> **Important distinction — this one is a hybrid:**
> The **platform** is a hosted cloud service (not pip-installable), but it exposes **Python SDKs that ARE pip-installable** and therefore DO belong in `requirements.txt`:
> ```
> azure-ai-projects>=2.3.0    # Foundry project client (new 2.x SDK)
> azure-ai-agents             # Foundry Agents SDK (multi-agent workflows)
> azure-identity              # Azure authentication (DefaultAzureCredential)
> ```

### Role in the platform
Scalable agent deployment and management. Hosts and runs multi-agent AI workflows alongside LangGraph, CrewAI, and MCP, with enterprise governance.

### What the code/configuration does
The platform (project, model deployments, endpoints) is provisioned in the Azure portal. Your Python code *connects* to it via the SDK — authenticate, get a client, create/run an agent server-side:

```python
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

# connect to the Foundry project (endpoint provisioned in Azure portal)
project = AIProjectClient(
    endpoint="https://<your-foundry>.services.ai.azure.com/api/projects/pharma",
    credential=DefaultAzureCredential(),      # no keys in code — uses Azure identity
)

# define an agent that runs on Foundry's hosted runtime
agent = project.agents.create_agent(
    model="gpt-4",
    name="regulatory-reviewer",
    instructions="Review documents for GMP/CDSCO compliance and cite sources.",
)

# create a conversation thread, post a message, and run the agent
thread = project.agents.threads.create()
project.agents.messages.create(thread.id, role="user",
    content="Does batch XYZ meet GMP deviation requirements?")
run = project.agents.runs.create_and_process(thread_id=thread.id, agent_id=agent.id)
```

The agent, thread, and run all live **server-side** in Foundry — the SDK is just the client that drives them.

### How it is set up
- The platform (project, endpoints, deployed models) is provisioned in the Azure portal — not installable locally.
- Application code connects using the pip-installable SDKs above.
- Authentication via `azure-identity` (e.g. `DefaultAzureCredential`) — no API keys in code.

**Category:** Hosted cloud service (platform) + pip-installable SDK (client)

---

## Summary Table

| Tool | Category | Pip-installable? | What the "code" is | Where it lives |
|---|---|---|---|---|
| SSIS | ETL application | No | `.dtsx` packages (visual flows) | SQL Server / Visual Studio |
| Power BI | BI application + cloud | No | DAX measures + Power Query (M) | Desktop app + Power BI Service |
| Docker | System software | No | `Dockerfile` + `docker-compose.yml` | Local engine / server host |
| GitHub Actions | Hosted CI/CD | No | Workflow YAML | `.github/workflows/` on GitHub |
| GitLab CI/CD | Hosted / self-managed CI/CD | No | `.gitlab-ci.yml` | GitLab |
| GitHub Copilot | IDE extension + subscription | No | None — it writes code for you | Developer's editor |
| Azure AI Foundry | Hosted platform | **Platform: No / SDK: Yes** | Azure config + `azure-ai-*` SDK | Azure portal + Python client |

---

*The common theme: these are standalone applications, system-level software, or hosted cloud services installed or configured outside Python. Only libraries you `pip install` and `import` belong in `requirements.txt`. The one hybrid is Azure AI Foundry — the platform is external, but its client SDK is a pip dependency.*
