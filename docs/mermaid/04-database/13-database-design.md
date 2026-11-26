# 13 · Database design (one database per service)

**What this shows:** the tables each service owns, how data flows between databases (only through events), and how schema changes are applied in every environment.

## 13.1 Ownership and data flow

```mermaid
flowchart LR
    subgraph us["user-service"]
        udb[("users_db")]
    end
    subgraph cs["claims-service"]
        cdb[("claims_db")]
        uref["user_ref<br/>(read model)"]
    end
    subgraph es["eligibility-service"]
        edb[("eligibility_db")]
    end
    subgraph as["audit-service"]
        adb[("audit_db")]
    end
    k{{"Kafka"}}

    udb -->|"outbox to users.changed"| k
    cdb -->|"outbox to claims.status-changed"| k
    k -->|"users.changed"| uref
    k -->|"all events"| adb
    cs -.->|"REST only, never SQL"| es
```

**Rule:** a service may only open a connection to its own database, with its own DB user. Phase 1 runs all four databases on one Postgres container; prod runs them on one Amazon RDS instance. They are still separate databases with separate users.

## 13.2 users_db

```mermaid
erDiagram
    APP_USER ||--o{ USER_ROLE : has
    ROLE ||--o{ USER_ROLE : "granted to"
    APP_USER ||--o{ REFRESH_TOKEN : owns

    APP_USER {
        bigint id PK
        uuid public_id UK "only ID exposed in APIs and JWT sub"
        citext email UK
        varchar password_hash "BCrypt"
        varchar full_name
        varchar status "ACTIVE, LOCKED, DISABLED"
        int failed_attempts
        timestamptz locked_until
        timestamptz last_login_at
        int version "optimistic lock"
        timestamptz created_at
        timestamptz updated_at
    }
    ROLE {
        smallint id PK
        varchar name UK "ANALYST, SUPERVISOR, ADMIN"
    }
    USER_ROLE {
        bigint user_id PK, FK
        smallint role_id PK, FK
    }
    REFRESH_TOKEN {
        bigint id PK
        bigint user_id FK
        char token_hash UK "SHA-256, never the raw token"
        uuid family_id "for reuse detection"
        timestamptz expires_at
        timestamptz revoked_at
        bigint replaced_by
        varchar user_agent
        timestamptz created_at
    }
    OUTBOX_EVENT {
        uuid id PK
        varchar aggregate_type
        varchar aggregate_id
        varchar event_type
        jsonb payload
        timestamptz created_at
        timestamptz published_at "null until sent"
    }
```

## 13.3 claims_db

```mermaid
erDiagram
    PAYER ||--o{ MEMBER : covers
    PAYER ||--o{ CLAIM : "billed to"
    MEMBER ||--o{ CLAIM : "patient on"
    PROVIDER ||--o{ CLAIM : submits
    CLAIM ||--|{ CLAIM_LINE : contains
    CLAIM ||--o{ CLAIM_DIAGNOSIS : has
    CLAIM ||--o{ CLAIM_STATUS_HISTORY : "records"
    CLAIM ||--o{ CLAIM_NOTE : has
    CPT_CODE ||--o{ CLAIM_LINE : "billed as"
    ICD10_CODE ||--o{ CLAIM_DIAGNOSIS : "coded as"
    USER_REF ||--o{ CLAIM : "assigned to"
    USER_REF ||--o{ SAVED_VIEW : owns

    PAYER {
        bigint id PK
        varchar code UK
        varchar name
        varchar plan_type
        boolean active
    }
    PROVIDER {
        bigint id PK
        char npi UK "10 digits"
        varchar name
        varchar specialty
        varchar city
        char state
    }
    MEMBER {
        bigint id PK
        varchar member_no UK "masked in the UI"
        varchar first_name
        varchar last_name
        date dob
        bigint payer_id FK
        varchar plan_code
        date coverage_start
        date coverage_end
    }
    CLAIM {
        bigint id PK
        uuid public_id UK
        varchar claim_no UK "pg_trgm index for quick search"
        bigint member_id FK
        bigint provider_id FK
        bigint payer_id FK
        varchar status "CHECK constraint"
        varchar priority
        numeric billed_amount "12,2"
        numeric allowed_amount
        numeric paid_amount
        date service_from
        date service_to
        timestamptz submitted_at
        uuid assigned_to FK "user_ref"
        int version "optimistic lock"
        uuid created_by
        timestamptz created_at
        uuid updated_by
        timestamptz updated_at
    }
    CLAIM_LINE {
        bigint id PK
        bigint claim_id FK
        int line_no "unique per claim"
        varchar cpt_code FK
        int units
        numeric charge
        numeric allowed
    }
    CLAIM_DIAGNOSIS {
        bigint claim_id PK, FK
        smallint seq PK
        varchar icd10_code FK
    }
    CLAIM_STATUS_HISTORY {
        bigint id PK
        bigint claim_id FK
        varchar from_status
        varchar to_status
        varchar reason
        uuid changed_by
        timestamptz changed_at
    }
    CLAIM_NOTE {
        bigint id PK
        bigint claim_id FK
        uuid author
        text body
        timestamptz created_at
    }
    CPT_CODE {
        varchar code PK
        varchar description
        numeric base_rate
    }
    ICD10_CODE {
        varchar code PK
        varchar description
    }
    USER_REF {
        uuid user_public_id PK
        varchar full_name
        varchar roles
        boolean active
        timestamptz updated_at "from users.changed"
    }
    SAVED_VIEW {
        bigint id PK
        uuid user_id FK
        varchar name "unique per user"
        jsonb grid_state
        boolean is_default
    }
```

Also in claims_db: `outbox_event` (same shape as users_db) and `idempotency_key` (key PK, user_id, request_hash, status_code, response_body jsonb, expires_at).

**Indexes that make the grid fast:** `(status, payer_id)`, `(submitted_at desc)`, partial `(assigned_to) WHERE status IN open statuses`, `gin (claim_no gin_trgm_ops)`, partial `outbox_event (created_at) WHERE published_at IS NULL`.

## 13.4 eligibility_db and audit_db

```mermaid
erDiagram
    COVERAGE ||--o{ ELIGIBILITY_CHECK : "answered by"
    COVERAGE {
        bigint id PK
        varchar member_no
        varchar payer_code
        varchar plan
        date active_from
        date active_to
    }
    ELIGIBILITY_CHECK {
        bigint id PK
        varchar member_no
        varchar payer_code
        date service_date
        varchar result "COVERED, NOT_COVERED"
        int latency_ms
        timestamptz checked_at
    }
    AUDIT_ENTRY {
        bigint id PK
        uuid event_id UK
        uuid actor_id
        varchar actor_name
        varchar action
        varchar entity_type
        varchar entity_id
        jsonb before_state
        jsonb after_state
        timestamptz occurred_at
    }
    PROCESSED_EVENT {
        uuid event_id PK
        timestamptz processed_at
    }
```

(eligibility_db: `COVERAGE`, `ELIGIBILITY_CHECK` · audit_db: `AUDIT_ENTRY`, `PROCESSED_EVENT`.)

## 13.5 Schema changes: Flyway in every environment

```mermaid
flowchart LR
    dev["You write<br/>V7__add_priority.sql"] --> local["Service starts in the dev container<br/>Flyway applies V7 to the local DB"]
    local --> it["CI: Testcontainers Postgres<br/>applies V1..V7 from scratch"]
    it --> img["Migration files are baked<br/>into the image"]
    img --> test["Test: pod starts,<br/>Flyway applies V7"]
    test --> pre["Pre-prod: same image,<br/>applies V7 to kept data"]
    pre --> prod["Prod (RDS): same image,<br/>applies V7"]
    rule["Rules: never edit an applied file ·<br/>additive changes first, removals in a later release ·<br/>large backfills as separate jobs"] -.-> dev
```

## 13.6 Conventions

| Topic | Convention |
| --- | --- |
| Keys | `bigint generated always as identity` internally; UUID `public_id` in URLs and events |
| Money | `numeric(12,2)`, never float |
| Time | `timestamptz`, stored in UTC |
| Names | `snake_case`, singular table names |
| Audit columns | `created_at/by`, `updated_at/by` filled by JPA auditing from the JWT `sub` |
| Concurrency | `version` column on tables users edit (`claim`, `app_user`) |
| Data | Synthetic only: a seeder generates 100k claims |
