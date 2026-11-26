# 01 · System context

**What this shows:** everything ClaimPulse is made of and who talks to whom, on one page. Start here; every other diagram zooms into one box of this one.

```mermaid
flowchart TB
    subgraph users["People"]
        visitor["Visitor<br/>(not logged in)"]
        analyst["Claims Analyst"]
        supervisor["Supervisor"]
        admin["Admin"]
    end

    subgraph web["Frontend · Angular 22 + NgXs"]
        landing["Public landing page<br/>prerendered, served by Nginx"]
        spa["ClaimPulse app<br/>Material + AG Grid + AG Charts"]
    end

    subgraph edge["Edge"]
        gateway["gateway<br/>Spring Cloud Gateway<br/>JWT check · rate limit · routing"]
    end

    subgraph services["Microservices · Spring Boot 4 · Java 25"]
        direction LR
        user["user-service<br/>register · login · JWT · roles"]
        claims["claims-service<br/>claims domain · search · workflow"]
        elig["eligibility-service<br/>simulated external payer"]
        audit["audit-service<br/>audit log · live notifications"]
    end

    subgraph data["Data · one PostgreSQL database per service"]
        direction LR
        udb[("users_db")]
        cdb[("claims_db")]
        edb[("eligibility_db")]
        adb[("audit_db")]
    end

    kafka{{"Kafka<br/>users.changed · claims.status-changed"}}
    redis[("Redis<br/>rate limits · cache")]

    subgraph obs["Observability"]
        direction LR
        otel["OpenTelemetry"] --> grafana["Grafana<br/>Prometheus · Loki · Tempo"]
    end

    visitor --> landing
    analyst & supervisor & admin --> spa
    landing -->|"public stats, sign in"| gateway
    spa -->|"HTTPS + JWT"| gateway
    gateway -.- redis
    gateway --> user & claims & audit
    claims -->|"REST, token relay,<br/>resilient call"| elig
    claims -.- redis
    user --> udb
    claims --> cdb
    elig --> edb
    audit --> adb
    user -->|"outbox"| kafka
    claims <-->|"outbox / users.changed"| kafka
    kafka -->|"consume"| audit
    data ~~~ obs
    services -.->|"logs, metrics, traces"| otel
```

## How to read it

- **One door in.** The browser only ever talks to the `gateway`. Services are never exposed directly.
- **One owner per database.** Each service has its own Postgres database; nobody reads another service's tables.
- **Two ways to talk.** Queries go over REST (solid arrows). Changes travel as Kafka events (published through the transactional outbox).
- **The only service-to-service REST call** is claims → eligibility, which is exactly where the resilience patterns live (see `02-backend/06-resilience-eligibility.md`).

## Services at a glance

| Service | Port (dev) | Owns | Publishes | Consumes |
| --- | --- | --- | --- | --- |
| gateway | 8080 | routes, rate-limit buckets (Redis) | – | – |
| user-service | 8081 | `users_db` | `users.changed` | – |
| claims-service | 8082 | `claims_db` | `claims.status-changed` | `users.changed` |
| eligibility-service | 8083 | `eligibility_db` | – | – |
| audit-service | 8084 | `audit_db` | SSE stream to browsers | `claims.status-changed`, `users.changed` |
| web (Nginx) | 4200 dev · 80 in containers | static Angular build | – | – |
