# FAQ — Helios Platform

**Q: How do I deploy a service to production?**
Push to main, wait for the green CI build, get one reviewer approval, then click "Promote to prod" in the pipeline. Deploys are allowed 09:00–17:00 UTC, Mon–Thu.

**Q: How do I roll back a bad deploy?**
Use `helios rollback <service>` to re-point to the previous tagged image. Every deploy keeps the prior image, so rollback is immediate.

**Q: Who owns the orders-service?**
The Commerce Team (commerce@example.internal).

**Q: What's the SLO for the api-gateway?**
99.95% availability with p95 latency under 150 ms.

**Q: How do I get production database access?**
Request a time-boxed access grant through the access portal; it needs manager approval and auto-expires.

**Q: What do I do if I get paged for high error rate on orders-service?**
Follow the runbook: check recent deploys, check postgres-primary and kafka-bus health, and consider a rollback if a deploy correlates with the spike.

**Q: Can I deploy on Friday?**
No, except declared emergencies approved by a team lead.

**Q: Where are secrets stored?**
In the vault. Never put secrets in code, logs, or tickets.

**Q: What's the on-call escalation path?**
Primary → secondary (after 10 min unacked) → team lead.
