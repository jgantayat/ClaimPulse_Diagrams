# 02 · Microservice communication

**What this shows:** every connection between the five services, split into synchronous (REST) and asynchronous (Kafka) traffic, plus one end-to-end example of a single user action travelling through the system.

## 2.1 Communication map

```mermaid
flowchart LR
    browser["Browser"]

    subgraph sync["Synchronous · REST over HTTP"]
        direction LR
        gw["gateway :8080"]
        us["user-service :8081"]
        cs["claims-service :8082"]
        es["eligibility-service :8083"]
        as["audit-service :8084"]
    end

    subgraph async["Asynchronous · Kafka topics"]
        t1{{"users.changed"}}
        t2{{"claims.status-changed"}}
        dlt{{"*.DLT<br/>dead-letter topics"}}
    end

    browser -->|"/api/v1/auth/**<br/>/api/v1/users/**"| gw
    browser -->|"/api/v1/claims/**<br/>/api/v1/dashboard/**"| gw
    browser -->|"/api/v1/audit/**<br/>/api/v1/notifications/stream (SSE)"| gw
    gw -->|"route"| us
    gw -->|"route"| cs
    gw -->|"route"| as
    gw -.->|"GET /.well-known/jwks.json<br/>cached public keys"| us
    cs -->|"POST /api/v1/eligibility/checks<br/>forwards the user's JWT"| es
    cs -.->|"JWKS, cached"| us
    es -.->|"JWKS, cached"| us
    as -.->|"JWKS, cached"| us

    us -->|"UserRegistered<br/>UserRoleChanged<br/>UserLocked"| t1
    cs -->|"ClaimStatusChanged<br/>ClaimAssigned"| t2
    t1 -->|"build user_ref read model"| cs
    t1 -->|"audit logins and role changes"| as
    t2 -->|"audit + notify"| as
    as -.->|"after retries fail"| dlt
    cs -.->|"after retries fail"| dlt
```

Dotted arrows to `user-service` are **not** per-request calls: services download the public signing keys (JWKS) once and cache them, so token checks never wait on user-service.

## 2.2 One action end to end: an analyst approves a claim

```mermaid
sequenceDiagram
    autonumber
    actor A as Analyst
    participant W as Angular app
    participant G as gateway
    participant C as claims-service
    participant DB as claims_db
    participant P as Outbox poller
    participant K as Kafka
    participant AU as audit-service
    participant W2 as Other open browsers

    A->>W: Click "Approve" on claim CLM-104233
    W->>G: PATCH /api/v1/claims/{id}/status<br/>Authorization: Bearer JWT, If-Match: version 7
    G->>G: Verify JWT signature and expiry, rate limit, add X-Correlation-Id
    G->>C: Forward request
    C->>C: @PreAuthorize role check, validate body
    C->>C: State machine: IN_REVIEW to APPROVED allowed?
    rect rgb(235, 245, 255)
    Note over C,DB: One database transaction
    C->>DB: UPDATE claim SET status, version = 8 WHERE version = 7
    C->>DB: INSERT claim_status_history
    C->>DB: INSERT outbox_event ClaimStatusChanged
    end
    C-->>G: 200 OK with the new claim state
    G-->>W: 200 OK
    W-->>A: Badge turns green, toast "Claim approved"
    P->>DB: Poll unpublished outbox rows
    P->>K: Publish to claims.status-changed
    P->>DB: Mark outbox row published
    K->>AU: Deliver event
    AU->>AU: Already processed this event id? No
    AU->>AU: Write audit_entry, push SSE notification
    AU-->>W2: SSE "CLM-104233 approved by Jay"
```

## Rules this design follows

1. **No shared database.** Cross-service data is copied through events (for example `user_ref` in claims_db).
2. **No distributed transactions.** A change and its event are committed together through the outbox, then delivered at least once.
3. **Consumers are idempotent.** Every event carries an `eventId`; duplicates are ignored.
4. **Only one synchronous dependency** (claims → eligibility), and it is wrapped in timeout, retry, circuit breaker, bulkhead and fallback.
5. **Every request keeps its identity**: the JWT (who) and the correlation/trace ID (which request) travel through every hop.
