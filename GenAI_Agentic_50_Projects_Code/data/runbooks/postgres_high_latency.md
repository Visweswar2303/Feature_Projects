# Runbook: postgres-primary high latency

**Alert:** `postgres-primary` p95 query latency > 200 ms for 10 minutes.
**Severity:** Sev-2 (many services depend on it; can cascade to Sev-1).

## Triage
1. Open the DB dashboard: check active connections, slow-query log, CPU, and replication lag.
2. Identify the top slow queries. A missing index or a full table scan from a recent deploy is the usual culprit.
3. Check which service is driving load (auth-service, orders-service, payments-service all share it).

## Common causes & fixes
- **Connection storm:** a service is leaking connections. Restart that service's replicas; the pool recovers.
- **Slow query from a new deploy:** roll back the offending service, then fix the query/index.
- **Replication lag:** read replicas falling behind → reads may return stale data. Reduce write load or add a replica.
- **Disk/CPU saturation:** consider a vertical bump on the primary during the incident; plan a proper fix after.

## Do NOT
- Do not kill the primary or fail over casually — RPO is 5 minutes but an unplanned failover risks a short write outage.

## Escalation
- Page the Data Platform Team if latency stays high after shedding load. Declare Sev-1 if dependent customer-facing services start failing.
