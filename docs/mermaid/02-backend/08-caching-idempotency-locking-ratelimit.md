# 08 · Caching, idempotency, optimistic locking and rate limiting

**What this shows:** four everyday production patterns, each as its own small flow.

## 8.1 Cache-aside with Redis

Used for reference data (payers, providers, code sets) and dashboard aggregates.

```mermaid
flowchart TD
    req(["GET /api/v1/reference/payers"]) --> hit{"Key in Redis?<br/>refdata::payers"}
    hit -->|"yes, hit"| ret1(["Return cached value<br/>~1 ms"])
    hit -->|"no, miss"| db["Query claims_db"]
    db --> put["Store in Redis<br/>TTL 12 h (dashboard: 60 s)"]
    put --> ret2(["Return value"])

    edit(["Admin edits a payer"]) --> save["Save to claims_db"]
    save --> evict["@CacheEvict refdata::payers"]
    evict --> next["Next read is a miss<br/>and reloads fresh data"]

    redisDown(["Redis unavailable"]) --> fallback["CacheErrorHandler logs a warning<br/>and reads straight from the DB<br/>the app keeps working, just slower"]
```

| Cache name | Contents | TTL | Evicted by |
| --- | --- | --- | --- |
| `refdata::payers`, `::providers`, `::cpt`, `::icd10` | Reference lists | 12 h | Admin edits |
| `dashboard::summary` | KPI aggregates | 60 s | Time only |
| `public::stats` | Landing page numbers | 5 min | Time only |

**Never cached:** individual claims (they change too often and need optimistic locking) and anything user-specific without the user ID in the key.

## 8.2 Idempotency keys for safe retries

Applies to `POST /claims` (submit) and the bulk endpoints.

```mermaid
sequenceDiagram
    autonumber
    participant W as Angular
    participant F as IdempotencyFilter
    participant S as ClaimController
    participant DB as idempotency_key table

    W->>F: POST /api/v1/claims<br/>Idempotency-Key: 5c1e...  (UUID made once per submit)
    F->>DB: Look up key for this user
    alt Not seen before
        F->>DB: INSERT key, request_hash, status IN_PROGRESS
        F->>S: Continue
        S-->>F: 201 Created, body
        F->>DB: Save status 201 + response body, expires in 24 h
        F-->>W: 201 Created
    else Seen, same request hash, finished
        F-->>W: Replay the stored 201 and body (no second claim)
    else Seen, still IN_PROGRESS
        F-->>W: 409 "request already in progress"
    else Seen, different request hash
        F-->>W: 422 "key reused with a different body"
    end
    Note over W,F: Network drop after the server committed? The UI retries<br/>with the SAME key and gets the original answer.
```

## 8.3 Optimistic locking: two analysts, one claim

```mermaid
sequenceDiagram
    autonumber
    actor A as Analyst A
    actor B as Analyst B
    participant C as claims-service
    participant DB as claims_db

    A->>C: GET claim 123
    C-->>A: version 7
    B->>C: GET claim 123
    C-->>B: version 7
    A->>C: PATCH status APPROVED (version 7)
    C->>DB: UPDATE ... SET version 8 WHERE id 123 AND version 7
    DB-->>C: 1 row updated
    C-->>A: 200, version 8
    B->>C: PATCH status PENDING_INFO (version 7)
    C->>DB: UPDATE ... WHERE id 123 AND version 7
    DB-->>C: 0 rows updated
    C-->>B: 409 ProblemDetail "claim was changed by someone else"
    B->>B: UI shows the conflict banner with a Reload button<br/>(ClaimDetailState.ReloadAfterConflict)
```

No row locks are held while people think, so the system scales; conflicts are rare and handled in the UI.

## 8.4 Rate limiting at the gateway (Redis token bucket)

```mermaid
flowchart LR
    r(["Request"]) --> key["Key resolver<br/>logged in: userId<br/>anonymous: client IP"]
    key --> bucket{"Tokens left in<br/>Redis bucket?"}
    bucket -->|"yes"| take["Take 1 token"] --> route(["Route to the service"])
    bucket -->|"no"| deny(["429 Too Many Requests<br/>Retry-After header"])
    refill["Bucket refills continuously<br/>default: 20 per s, burst 40<br/>/auth/login: 1 per s, burst 5"] -.-> bucket
```
