# Helios Platform — Service Catalog

Helios is our internal deployment and service-hosting platform. This catalog lists
the core services, their owners, runtime, and dependencies.

## api-gateway
- **Purpose:** Public entry point; routes external traffic to internal services, handles auth and rate limiting.
- **Owner:** Platform Team (platform@example.internal)
- **Runtime:** Go 1.22, 6 replicas behind the load balancer.
- **Dependencies:** auth-service, redis-cache.
- **SLO:** 99.95% availability, p95 latency < 150 ms.
- **Repo:** helios/api-gateway

## auth-service
- **Purpose:** Issues and validates JWT access tokens; manages sessions.
- **Owner:** Identity Team (identity@example.internal)
- **Runtime:** Java 21 (Spring Boot), 4 replicas.
- **Dependencies:** postgres-primary, redis-cache.
- **SLO:** 99.99% availability, p95 latency < 80 ms.
- **Repo:** helios/auth-service

## orders-service
- **Purpose:** Creates and manages customer orders; emits order events.
- **Owner:** Commerce Team (commerce@example.internal)
- **Runtime:** Python 3.11 (FastAPI), 8 replicas.
- **Dependencies:** postgres-primary, kafka-bus, payments-service.
- **SLO:** 99.9% availability, p95 latency < 300 ms.
- **Repo:** helios/orders-service

## payments-service
- **Purpose:** Processes payments via the external payment provider; handles refunds.
- **Owner:** Commerce Team (commerce@example.internal)
- **Runtime:** Go 1.22, 5 replicas.
- **Dependencies:** postgres-primary, external payment gateway.
- **SLO:** 99.95% availability, p95 latency < 500 ms.
- **Repo:** helios/payments-service

## notifications-service
- **Purpose:** Sends email and push notifications in response to events.
- **Owner:** Growth Team (growth@example.internal)
- **Runtime:** Node.js 20, 3 replicas.
- **Dependencies:** kafka-bus, external email provider.
- **SLO:** 99.5% availability (async, best-effort).
- **Repo:** helios/notifications-service

## postgres-primary
- **Purpose:** Primary relational datastore (orders, auth, payments schemas).
- **Owner:** Data Platform Team (data@example.internal)
- **Runtime:** PostgreSQL 16, 1 primary + 2 read replicas.
- **Dependencies:** none.
- **SLO:** 99.99% availability.

## redis-cache
- **Purpose:** Shared cache and rate-limit counters.
- **Owner:** Platform Team (platform@example.internal)
- **Runtime:** Redis 7, 3-node cluster.
- **SLO:** 99.95% availability.

## kafka-bus
- **Purpose:** Event streaming backbone between services.
- **Owner:** Data Platform Team (data@example.internal)
- **Runtime:** Kafka 3.7, 5 brokers.
- **SLO:** 99.95% availability.
