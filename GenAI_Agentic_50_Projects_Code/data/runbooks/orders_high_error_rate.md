# Runbook: orders-service high error rate

**Alert:** `orders-service` 5xx error rate > 2% for 5 minutes.
**Severity:** Sev-2 (Sev-1 if checkout is fully failing).

## Triage (first 5 minutes)
1. Check the deploy log: did `orders-service` deploy in the last 30 minutes?
   - If yes and the spike correlates, **roll back**: `helios rollback orders-service`.
2. Check dependencies on the service dashboard:
   - `postgres-primary` — connection saturation or slow queries?
   - `kafka-bus` — consumer lag climbing?
   - `payments-service` — is it also erroring (upstream cause)?

## Common causes & fixes
- **DB connection pool exhausted:** scale replicas down briefly to shed load, or raise the pool limit and redeploy.
- **Payments provider timeout:** payments-service will show errors too; failover is automatic but slow — expect elevated latency, not data loss.
- **Bad deploy:** roll back first, investigate after. Rollback is always safe.

## Escalation
- If error rate stays > 5% after rollback, declare **Sev-1**, open an incident channel, update the status page within 15 minutes, and page the Commerce Team lead.

## After
- File a blameless post-incident review within 3 business days.
