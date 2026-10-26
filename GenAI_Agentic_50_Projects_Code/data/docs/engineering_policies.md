# Engineering Policies & On-Call Guide

## Deployment policy
- All deploys go through the CI/CD pipeline; no manual production changes.
- Production deploys require a green build and one approving reviewer.
- Deploy windows: business hours only (09:00–17:00 UTC), Monday–Thursday.
- No Friday production deploys except declared emergencies approved by a team lead.
- Every deploy must be revertible; keep the previous image tagged.

## On-call policy
- On-call rotates weekly, handed off Mondays at 10:00 UTC.
- Acknowledge pages within 5 minutes; if unacknowledged, the page escalates to the secondary after 10 minutes, then to the team lead.
- Sev-1 (customer-facing outage) requires an incident channel and a status-page update within 15 minutes.
- Post-incident reviews are blameless and due within 3 business days.

## Severity levels
- **Sev-1:** Full or partial customer-facing outage, or data loss. All hands.
- **Sev-2:** Degraded service, elevated error rate, or a single service down with a working fallback.
- **Sev-3:** Minor issue, no customer impact, can wait for business hours.

## Access & secrets policy
- Secrets live in the vault; never in code, logs, or tickets.
- Production database access requires an approved, time-boxed access grant.
- Rotate service credentials every 90 days.

## Backup & recovery
- postgres-primary: continuous WAL archiving + nightly full backups; 30-day retention.
- Recovery Point Objective (RPO): 5 minutes. Recovery Time Objective (RTO): 1 hour.
- Backups are restore-tested monthly.
