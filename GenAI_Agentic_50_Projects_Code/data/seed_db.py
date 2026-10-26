"""
Seed the shared DevOps SQLite database used by the SQL-backed projects
(e.g. multi-source RAG) and the multi-agent capstone.

Creates data/devops.db with four tables:
  services   - the service catalog (name, team, language, replicas, slo)
  incidents  - past incidents (service, severity, opened/closed, summary)
  metrics    - per-service daily metrics (error_rate, p95_latency_ms, requests)
  tickets    - support/eng tickets (service, priority, status, title)

Re-run any time to rebuild from scratch (it drops and recreates).

Run:
    python seed_db.py
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "devops.db"


def seed() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cur.executescript(
        """
        CREATE TABLE services (
            name TEXT PRIMARY KEY,
            team TEXT, language TEXT, replicas INTEGER, slo REAL
        );
        CREATE TABLE incidents (
            id INTEGER PRIMARY KEY,
            service TEXT, severity INTEGER,
            opened TEXT, closed TEXT, summary TEXT
        );
        CREATE TABLE metrics (
            service TEXT, day TEXT,
            error_rate REAL, p95_latency_ms INTEGER, requests INTEGER
        );
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY,
            service TEXT, priority TEXT, status TEXT, title TEXT
        );
        """
    )

    services = [
        ("api-gateway", "Platform", "Go", 6, 99.95),
        ("auth-service", "Identity", "Java", 4, 99.99),
        ("orders-service", "Commerce", "Python", 8, 99.9),
        ("payments-service", "Commerce", "Go", 5, 99.95),
        ("notifications-service", "Growth", "Node", 3, 99.5),
    ]
    cur.executemany("INSERT INTO services VALUES (?,?,?,?,?)", services)

    incidents = [
        (1, "orders-service", 1, "2026-09-02", "2026-09-02", "Checkout outage after bad deploy; rolled back."),
        (2, "postgres-primary", 2, "2026-09-10", "2026-09-10", "Slow queries from missing index; added index."),
        (3, "payments-service", 2, "2026-09-18", "2026-09-19", "Payment provider timeouts; failover engaged."),
        (4, "orders-service", 2, "2026-10-01", "2026-10-01", "DB connection pool exhausted; raised pool limit."),
        (5, "auth-service", 3, "2026-10-05", "2026-10-05", "Elevated latency during token rotation; self-healed."),
        (6, "notifications-service", 3, "2026-10-12", "2026-10-12", "Email provider backlog; cleared after retry."),
    ]
    cur.executemany("INSERT INTO incidents VALUES (?,?,?,?,?,?)", incidents)

    # A week of daily metrics per service (illustrative but internally consistent).
    metrics = []
    base = {
        "api-gateway": (0.3, 120, 2_000_000),
        "auth-service": (0.1, 60, 1_500_000),
        "orders-service": (0.8, 250, 900_000),
        "payments-service": (0.5, 400, 300_000),
        "notifications-service": (1.2, 900, 200_000),
    }
    for day in range(1, 8):
        d = f"2026-10-{day:02d}"
        for svc, (er, p95, req) in base.items():
            # orders-service spikes on 2026-10-01 (incident #4).
            if svc == "orders-service" and day == 1:
                metrics.append((svc, d, 4.5, 820, req))
            else:
                metrics.append((svc, d, er, p95, req))
    cur.executemany("INSERT INTO metrics VALUES (?,?,?,?,?)", metrics)

    tickets = [
        (101, "orders-service", "high", "open", "Intermittent 500s on POST /orders"),
        (102, "auth-service", "medium", "open", "Token refresh occasionally slow"),
        (103, "payments-service", "high", "closed", "Refund webhook not firing"),
        (104, "notifications-service", "low", "open", "Duplicate emails on retry"),
        (105, "api-gateway", "medium", "closed", "Rate limiter too aggressive for internal callers"),
    ]
    cur.executemany("INSERT INTO tickets VALUES (?,?,?,?,?)", tickets)

    con.commit()
    con.close()
    print(f"seeded {DB_PATH}")
    print("  tables: services(5), incidents(6), metrics(35), tickets(5)")


if __name__ == "__main__":
    seed()
