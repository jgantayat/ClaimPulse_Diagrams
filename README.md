# 🩺 ClaimPulse · Architecture, Flows and Plan

The design reference for **ClaimPulse**, a production-style healthcare claims platform:

- **5 Spring Boot 4 microservices** (gateway, user, claims, eligibility, audit) on Java 25
- **Angular 22 + NgXs** frontend with Angular Material, AG Grid and a public landing page
- **PostgreSQL** (one database per service), **Redis**, **Kafka** with a transactional outbox
- Delivered through **GitHub Actions** and **JFrog** to **Kubernetes**: test and pre-prod on k3s, prod on Amazon EKS
- Developed entirely inside a **dev container**

This repo holds only design material. The application code lives in its own repository.

## 📁 What's here

| Path | What it is |
| --- | --- |
| [`docs/plan/claimpulse-roadmap.md`](docs/plan/claimpulse-roadmap.md) | The full 13-week plan: architecture decisions, schema, delivery design, day-by-day tasks |
| [`docs/architecture-flow.html`](docs/architecture-flow.html) | Tabbed viewer for all interactive Archify diagrams (GitHub Pages) |
| [`docs/architecture/`](docs/architecture) | One interactive Archify HTML diagram per flow, plus `previews/` images and the [manifest](docs/architecture/MANIFEST.md) |
| [`docs/mermaid/`](docs/mermaid) | The same 58 diagrams as Mermaid, readable directly on GitHub ([index](docs/mermaid/README.md)) |
| [`docs/handoff/`](docs/handoff) | Context and decisions so far, for picking the work up in any Claude session |
| [`CLAUDE.md`](CLAUDE.md) | Instructions Claude Code follows in this repo (generating the Archify diagrams) |
| [`tools/build_docs.py`](tools/build_docs.py) | Rebuilds the viewer, the manifest and the diagram section below |

## 🗺️ Architecture & flow diagrams

<!-- DIAGRAMS:START -->
> 🔗 **Live, interactive version:** **[jgantayat.github.io/ClaimPulse_Diagrams/architecture-flow.html](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture-flow.html)**
> Every preview below links to its own interactive diagram. GitHub strips `<iframe>`/`<script>` from
> Markdown, so the interactive diagrams only work on GitHub Pages; the previews here are static images.

### 1️⃣ Overview

#### 01 · System context
Every building block of ClaimPulse and who talks to whom: browser, gateway, five services, databases, Redis, Kafka, observability.

[![System context](docs/mermaid/svg/01-system-context-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/system-context.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/system-context.html) · [Mermaid source](docs/mermaid/01-overview/01-system-context.md#01--system-context) · _Mermaid preview until the Archify version is generated_

#### 02 · Microservice communication
Every REST route and Kafka topic between the five services; JWKS keys are cached, not called per request.

[![Microservice communication](docs/mermaid/svg/02-microservices-communication-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/service-communication.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/service-communication.html) · [Mermaid source](docs/mermaid/01-overview/02-microservices-communication.md#21-communication-map) · _Mermaid preview until the Archify version is generated_

#### 03 · One action end to end: approve a claim
An approval travels gateway, claims-service, one DB transaction with the outbox, Kafka, audit-service and SSE to other browsers.

[![One action end to end: approve a claim](docs/mermaid/svg/02-microservices-communication-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/approve-claim-sequence.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/approve-claim-sequence.html) · [Mermaid source](docs/mermaid/01-overview/02-microservices-communication.md#22-one-action-end-to-end-an-analyst-approves-a-claim) · _Mermaid preview until the Archify version is generated_

### 2️⃣ Authentication

#### 04 · Register
Validation, BCrypt hashing, default ANALYST role and a UserRegistered event in one transaction.

[![Register](docs/mermaid/svg/03-authentication-flow-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-register.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-register.html) · [Mermaid source](docs/mermaid/02-backend/03-authentication-flow.md#31-register) · _Mermaid preview until the Archify version is generated_

#### 05 · Login with lockout
RS256 access token for 15 minutes, refresh token in an HttpOnly cookie, lock after 5 failed attempts.

[![Login with lockout](docs/mermaid/svg/03-authentication-flow-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-login-lockout.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-login-lockout.html) · [Mermaid source](docs/mermaid/02-backend/03-authentication-flow.md#32-login-with-lockout-protection) · _Mermaid preview until the Archify version is generated_

#### 06 · Refresh token rotation and theft detection
Every refresh issues a new token; reusing an old one revokes the whole token family.

[![Refresh token rotation and theft detection](docs/mermaid/svg/03-authentication-flow-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-refresh-rotation.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-refresh-rotation.html) · [Mermaid source](docs/mermaid/02-backend/03-authentication-flow.md#33-refresh-token-rotation-and-theft-detection) · _Mermaid preview until the Archify version is generated_

#### 07 · Token verification with JWKS
Gateway and services verify JWTs with cached public keys, never calling user-service per request.

[![Token verification with JWKS](docs/mermaid/svg/03-authentication-flow-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-jwks-verification.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-jwks-verification.html) · [Mermaid source](docs/mermaid/02-backend/03-authentication-flow.md#34-how-other-services-verify-a-token-no-call-to-user-service-per-request) · _Mermaid preview until the Archify version is generated_

#### 08 · Logout
The refresh token is revoked and the cookie cleared; the access token expires on its own within 15 minutes.

[![Logout](docs/mermaid/svg/03-authentication-flow-5.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-logout.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/auth-logout.html) · [Mermaid source](docs/mermaid/02-backend/03-authentication-flow.md#35-logout) · _Mermaid preview until the Archify version is generated_

### 3️⃣ Service internals

#### 09 · Layers inside a service
api, application, domain and infrastructure; dependencies point inward.

[![Layers inside a service](docs/mermaid/svg/04-claims-service-request-lifecycle-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/service-layers.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/service-layers.html) · [Mermaid source](docs/mermaid/02-backend/04-claims-service-request-lifecycle.md#41-layers-light-hexagonal-architecture) · _Mermaid preview until the Archify version is generated_

#### 10 · Request lifecycle and error paths
Gateway filters, security, idempotency, validation, state machine, optimistic lock, outbox, and the 400/401/403/409/422/429 exits.

[![Request lifecycle and error paths](docs/mermaid/svg/04-claims-service-request-lifecycle-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/request-lifecycle.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/request-lifecycle.html) · [Mermaid source](docs/mermaid/02-backend/04-claims-service-request-lifecycle.md#42-what-happens-to-one-request) · _Mermaid preview until the Archify version is generated_

#### 11 · Claim status lifecycle
Every claim status and the only moves allowed between them, enforced in the domain layer.

[![Claim status lifecycle](docs/mermaid/svg/05-claim-lifecycle-state-machine-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/claim-lifecycle.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/claim-lifecycle.html) · [Mermaid source](docs/mermaid/02-backend/05-claim-lifecycle-state-machine.md#05--claim-lifecycle-state-machine) · _Mermaid preview until the Archify version is generated_

#### 12 · What every status change does
State machine check, role check, then claim update, history row and outbox event in one transaction.

[![What every status change does](docs/mermaid/svg/05-claim-lifecycle-state-machine-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/claim-transition-rules.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/claim-transition-rules.html) · [Mermaid source](docs/mermaid/02-backend/05-claim-lifecycle-state-machine.md#what-every-transition-does) · _Mermaid preview until the Archify version is generated_

### 4️⃣ Fault tolerance

#### 13 · Resilience4j protection layers
Bulkhead, time limiter, circuit breaker and retry around the payer call, all falling back to ELIGIBILITY_PENDING.

[![Resilience4j protection layers](docs/mermaid/svg/06-resilience-eligibility-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/resilience-layers.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/resilience-layers.html) · [Mermaid source](docs/mermaid/02-backend/06-resilience-eligibility.md#61-the-protection-layers-outside-to-inside) · _Mermaid preview until the Archify version is generated_

#### 14 · Circuit breaker states
CLOSED, OPEN after 50% failures, HALF_OPEN after 30 s, then back to CLOSED or OPEN.

[![Circuit breaker states](docs/mermaid/svg/06-resilience-eligibility-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/circuit-breaker-states.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/circuit-breaker-states.html) · [Mermaid source](docs/mermaid/02-backend/06-resilience-eligibility.md#62-circuit-breaker-states) · _Mermaid preview until the Archify version is generated_

#### 15 · Healthy, blip and outage scenarios
A healthy call, a blip saved by retry, and an outage where the circuit opens and the re-check job recovers later.

[![Healthy, blip and outage scenarios](docs/mermaid/svg/06-resilience-eligibility-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/eligibility-scenarios.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/eligibility-scenarios.html) · [Mermaid source](docs/mermaid/02-backend/06-resilience-eligibility.md#63-three-scenarios-in-one-picture) · _Mermaid preview until the Archify version is generated_

### 5️⃣ Events and messaging

#### 16 · Why a transactional outbox
Two separate writes can lose an event; one transaction with an outbox row cannot.

[![Why a transactional outbox](docs/mermaid/svg/07-events-outbox-audit-notifications-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/outbox-dual-write.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/outbox-dual-write.html) · [Mermaid source](docs/mermaid/02-backend/07-events-outbox-audit-notifications.md#71-why-an-outbox-the-dual-write-problem) · _Mermaid preview until the Archify version is generated_

#### 17 · Outbox publisher loop
Poll with FOR UPDATE SKIP LOCKED, publish keyed by aggregate, mark published, retry the rest next tick.

[![Outbox publisher loop](docs/mermaid/svg/07-events-outbox-audit-notifications-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/outbox-publisher.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/outbox-publisher.html) · [Mermaid source](docs/mermaid/02-backend/07-events-outbox-audit-notifications.md#72-outbox-publisher-loop) · _Mermaid preview until the Archify version is generated_

#### 18 · Idempotent consumer and dead-letter topic
Duplicates are skipped by eventId; poison events go to the DLT after three retries.

[![Idempotent consumer and dead-letter topic](docs/mermaid/svg/07-events-outbox-audit-notifications-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/idempotent-consumer-dlt.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/idempotent-consumer-dlt.html) · [Mermaid source](docs/mermaid/02-backend/07-events-outbox-audit-notifications.md#74-idempotent-consumer-with-retries-and-a-dead-letter-topic) · _Mermaid preview until the Archify version is generated_

#### 19 · user_ref read model
claims-service keeps user names from users.changed events instead of calling user-service.

[![user_ref read model](docs/mermaid/svg/07-events-outbox-audit-notifications-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/user-ref-read-model.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/user-ref-read-model.html) · [Mermaid source](docs/mermaid/02-backend/07-events-outbox-audit-notifications.md#75-event-carried-state-transfer-the-user_ref-read-model) · _Mermaid preview until the Archify version is generated_

#### 20 · Live notifications over SSE
A long-lived event stream through the gateway, keep-alives, and reconnect with Last-Event-ID.

[![Live notifications over SSE](docs/mermaid/svg/07-events-outbox-audit-notifications-5.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/sse-notifications.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/sse-notifications.html) · [Mermaid source](docs/mermaid/02-backend/07-events-outbox-audit-notifications.md#76-live-notifications-over-server-sent-events) · _Mermaid preview until the Archify version is generated_

### 6️⃣ Production patterns

#### 21 · Cache-aside with Redis
Hit, miss and load, eviction on admin edits, and falling back to the database when Redis is down.

[![Cache-aside with Redis](docs/mermaid/svg/08-caching-idempotency-locking-ratelimit-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cache-aside.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cache-aside.html) · [Mermaid source](docs/mermaid/02-backend/08-caching-idempotency-locking-ratelimit.md#81-cache-aside-with-redis) · _Mermaid preview until the Archify version is generated_

#### 22 · Idempotency keys
First call stores the response; a retry with the same key replays it instead of creating a second claim.

[![Idempotency keys](docs/mermaid/svg/08-caching-idempotency-locking-ratelimit-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/idempotency-key.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/idempotency-key.html) · [Mermaid source](docs/mermaid/02-backend/08-caching-idempotency-locking-ratelimit.md#82-idempotency-keys-for-safe-retries) · _Mermaid preview until the Archify version is generated_

#### 23 · Optimistic locking
Two analysts edit one claim; the second gets 409 and a reload banner.

[![Optimistic locking](docs/mermaid/svg/08-caching-idempotency-locking-ratelimit-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/optimistic-locking.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/optimistic-locking.html) · [Mermaid source](docs/mermaid/02-backend/08-caching-idempotency-locking-ratelimit.md#83-optimistic-locking-two-analysts-one-claim) · _Mermaid preview until the Archify version is generated_

#### 24 · Rate limiting at the gateway
Redis token bucket per user or IP, with a much stricter limit on login.

[![Rate limiting at the gateway](docs/mermaid/svg/08-caching-idempotency-locking-ratelimit-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rate-limiting.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rate-limiting.html) · [Mermaid source](docs/mermaid/02-backend/08-caching-idempotency-locking-ratelimit.md#84-rate-limiting-at-the-gateway-redis-token-bucket) · _Mermaid preview until the Archify version is generated_

### 7️⃣ Observability

#### 25 · Logs, metrics and traces pipeline
Where each signal goes in the dev container (otel-lgtm) and in Kubernetes (Prometheus, Loki, Tempo).

[![Logs, metrics and traces pipeline](docs/mermaid/svg/09-observability-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/observability-pipeline.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/observability-pipeline.html) · [Mermaid source](docs/mermaid/02-backend/09-observability.md#91-signal-pipeline) · _Mermaid preview until the Archify version is generated_

#### 26 · One trace across every service
traceparent carried over HTTP and Kafka so one trace ID shows all spans.

[![One trace across every service](docs/mermaid/svg/09-observability-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/distributed-trace.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/distributed-trace.html) · [Mermaid source](docs/mermaid/02-backend/09-observability.md#92-one-trace-across-the-whole-system) · _Mermaid preview until the Archify version is generated_

### 8️⃣ Frontend

#### 27 · Layouts, routes and guards
Public layout with the landing page and the guarded app shell with lazy-loaded features.

[![Layouts, routes and guards](docs/mermaid/svg/10-frontend-architecture-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/frontend-routes.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/frontend-routes.html) · [Mermaid source](docs/mermaid/03-frontend/10-frontend-architecture.md#101-structure-and-routes) · _Mermaid preview until the Archify version is generated_

#### 28 · NgXs store map
Seven states, their plugins, and which screens read and dispatch to each.

[![NgXs store map](docs/mermaid/svg/10-frontend-architecture-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ngxs-store-map.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ngxs-store-map.html) · [Mermaid source](docs/mermaid/03-frontend/10-frontend-architecture.md#103-ngxs-store-map) · _Mermaid preview until the Archify version is generated_

#### 29 · One NgXs round trip
Component dispatches, state calls the API, patches state, and the signal re-renders the view.

[![One NgXs round trip](docs/mermaid/svg/10-frontend-architecture-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ngxs-round-trip.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ngxs-round-trip.html) · [Mermaid source](docs/mermaid/03-frontend/10-frontend-architecture.md#104-one-ngxs-round-trip-loading-a-claim) · _Mermaid preview until the Archify version is generated_

#### 30 · User journeys by role
From the landing page to each role's daily screens.

[![User journeys by role](docs/mermaid/svg/11-frontend-user-flows-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/user-journeys.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/user-journeys.html) · [Mermaid source](docs/mermaid/03-frontend/11-frontend-user-flows.md#111-journey-map) · _Mermaid preview until the Archify version is generated_

#### 31 · Landing page sections
The ten sections of the public landing page, top to bottom.

[![Landing page sections](docs/mermaid/svg/11-frontend-user-flows-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/landing-page-sections.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/landing-page-sections.html) · [Mermaid source](docs/mermaid/03-frontend/11-frontend-user-flows.md#112-landing-page-sections-top-to-bottom) · _Mermaid preview until the Archify version is generated_

#### 32 · New claim wizard
Four steps, auto-saved drafts, and an idempotent submit that survives network errors.

[![New claim wizard](docs/mermaid/svg/11-frontend-user-flows-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/new-claim-wizard.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/new-claim-wizard.html) · [Mermaid source](docs/mermaid/03-frontend/11-frontend-user-flows.md#113-new-claim-wizard) · _Mermaid preview until the Archify version is generated_

#### 33 · Status change from claim detail
Confirm dialog, API call, and the UI outcome for 200, 409, 422 and 403.

[![Status change from claim detail](docs/mermaid/svg/11-frontend-user-flows-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/status-change-ui.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/status-change-ui.html) · [Mermaid source](docs/mermaid/03-frontend/11-frontend-user-flows.md#114-status-change-from-claim-detail) · _Mermaid preview until the Archify version is generated_

#### 34 · Frontend network path
One origin: Nginx serves the app, /api routes to the gateway, so no CORS and a strict cookie.

[![Frontend network path](docs/mermaid/svg/12-frontend-backend-communication-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/frontend-network-path.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/frontend-network-path.html) · [Mermaid source](docs/mermaid/03-frontend/12-frontend-backend-communication.md#121-network-path) · _Mermaid preview until the Archify version is generated_

#### 35 · HTTP interceptor chain
Correlation ID, auth token, idempotency key, loading, and error handling in order.

[![HTTP interceptor chain](docs/mermaid/svg/12-frontend-backend-communication-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/http-interceptors.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/http-interceptors.html) · [Mermaid source](docs/mermaid/03-frontend/12-frontend-backend-communication.md#122-interceptor-chain-outgoing-request-top-to-bottom) · _Mermaid preview until the Archify version is generated_

#### 36 · Silent refresh and 401 retry
Refresh before expiry, one shared refresh for parallel 401s, logout if refresh fails.

[![Silent refresh and 401 retry](docs/mermaid/svg/12-frontend-backend-communication-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/silent-refresh.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/silent-refresh.html) · [Mermaid source](docs/mermaid/03-frontend/12-frontend-backend-communication.md#123-silent-refresh-and-the-401-retry) · _Mermaid preview until the Archify version is generated_

#### 37 · AG Grid paging over the search API
The Infinite Row Model asks for blocks of 100 rows; filters and sorts run on the server.

[![AG Grid paging over the search API](docs/mermaid/svg/12-frontend-backend-communication-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ag-grid-paging.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ag-grid-paging.html) · [Mermaid source](docs/mermaid/03-frontend/12-frontend-backend-communication.md#124-ag-grid-infinite-row-model--search-api) · _Mermaid preview until the Archify version is generated_

### 9️⃣ Data

#### 38 · Database per service
Each service owns one database; data crosses only through Kafka events.

[![Database per service](docs/mermaid/svg/13-database-design-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/database-ownership.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/database-ownership.html) · [Mermaid source](docs/mermaid/04-database/13-database-design.md#131-ownership-and-data-flow) · _Mermaid preview until the Archify version is generated_

#### 39 · users_db schema
Users, roles, refresh tokens and the outbox.

[![users_db schema](docs/mermaid/svg/13-database-design-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-users-db.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-users-db.html) · [Mermaid source](docs/mermaid/04-database/13-database-design.md#132-users_db) · _Mermaid preview until the Archify version is generated_

#### 40 · claims_db schema
Claims, lines, diagnoses, history, notes, reference data, user_ref and saved views.

[![claims_db schema](docs/mermaid/svg/13-database-design-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-claims-db.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-claims-db.html) · [Mermaid source](docs/mermaid/04-database/13-database-design.md#133-claims_db) · _Mermaid preview until the Archify version is generated_

#### 41 · eligibility_db and audit_db schemas
Coverage and checks; audit entries and processed events.

[![eligibility_db and audit_db schemas](docs/mermaid/svg/13-database-design-4.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-eligibility-audit.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/erd-eligibility-audit.html) · [Mermaid source](docs/mermaid/04-database/13-database-design.md#134-eligibility_db-and-audit_db) · _Mermaid preview until the Archify version is generated_

#### 42 · Schema changes with Flyway
One migration file travels from the dev container through CI to test, pre-prod and prod.

[![Schema changes with Flyway](docs/mermaid/svg/13-database-design-5.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/flyway-migrations.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/flyway-migrations.html) · [Mermaid source](docs/mermaid/04-database/13-database-design.md#135-schema-changes-flyway-in-every-environment) · _Mermaid preview until the Archify version is generated_

### 10 Dev environment

#### 43 · Dev container layout
Laptop, workspace container, Compose services and Docker-in-Docker for Testcontainers and kind.

[![Dev container layout](docs/mermaid/svg/14-dev-container-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/dev-container.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/dev-container.html) · [Mermaid source](docs/mermaid/05-dev-environment/14-dev-container.md#141-layout) · _Mermaid preview until the Archify version is generated_

#### 44 · Dev container first start
What happens when you click Reopen in Container for the first time.

[![Dev container first start](docs/mermaid/svg/14-dev-container-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/dev-container-startup.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/dev-container-startup.html) · [Mermaid source](docs/mermaid/05-dev-environment/14-dev-container.md#142-first-time-start) · _Mermaid preview until the Archify version is generated_

### 11 Pipelines and environments

#### 45 · Commit to production
CI on PRs, automatic test, approved pre-prod, approved prod, and rollback.

[![Commit to production](docs/mermaid/svg/15-pipeline-overview-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/pipeline-overview.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/pipeline-overview.html) · [Mermaid source](docs/mermaid/06-pipelines/15-pipeline-overview.md#151-commit-to-production) · _Mermaid preview until the Archify version is generated_

#### 46 · Pipeline identity and secrets
OIDC to JFrog and AWS, a self-hosted runner for k3s, and no long-lived keys.

[![Pipeline identity and secrets](docs/mermaid/svg/15-pipeline-overview-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/pipeline-identity.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/pipeline-identity.html) · [Mermaid source](docs/mermaid/06-pipelines/15-pipeline-overview.md#153-secrets-and-identity-in-the-pipeline) · _Mermaid preview until the Archify version is generated_

#### 47 · CI on every pull request
Path filters, backend matrix, frontend, image scan and chart lint gate every merge.

[![CI on every pull request](docs/mermaid/svg/16-ci-pull-request-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ci-pull-request.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ci-pull-request.html) · [Mermaid source](docs/mermaid/06-pipelines/16-ci-pull-request.md#161-job-graph) · _Mermaid preview until the Archify version is generated_

#### 48 · Throwaway environment inside CI
Stretch: kind inside the runner, Helm install, Playwright e2e, then gone.

[![Throwaway environment inside CI](docs/mermaid/svg/16-ci-pull-request-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ci-ephemeral-env.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/ci-ephemeral-env.html) · [Mermaid source](docs/mermaid/06-pipelines/16-ci-pull-request.md#163-stretch-throwaway-environment-inside-ci) · _Mermaid preview until the Archify version is generated_

#### 49 · CD to TEST
A new numbered snapshot image per changed service, pushed to JFrog and deployed to test automatically.

[![CD to TEST](docs/mermaid/svg/17-cd-test-environment-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cd-test.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cd-test.html) · [Mermaid source](docs/mermaid/06-pipelines/17-cd-test-environment.md#171-flow) · _Mermaid preview until the Archify version is generated_

#### 50 · One TEST deployment
GitHub Actions, JFrog, the self-hosted runner and k3s during one deploy.

[![One TEST deployment](docs/mermaid/svg/17-cd-test-environment-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cd-test-timeline.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/cd-test-timeline.html) · [Mermaid source](docs/mermaid/06-pipelines/17-cd-test-environment.md#172-timeline-of-one-run) · _Mermaid preview until the Archify version is generated_

#### 51 · Release candidate to PRE-PROD
Promote without rebuilding, approve, deploy by digest, then e2e and load gates.

[![Release candidate to PRE-PROD](docs/mermaid/svg/18-release-preprod-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/release-preprod.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/release-preprod.html) · [Mermaid source](docs/mermaid/06-pipelines/18-release-preprod.md#18--release-candidate-to-pre-prod-releaseyml-rc-tags) · _Mermaid preview until the Archify version is generated_

#### 52 · Release to PROD
Same digests as pre-prod, approval, OIDC to AWS, Helm on EKS, smoke tests.

[![Release to PROD](docs/mermaid/svg/19-release-prod-and-rollback-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/release-prod.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/release-prod.html) · [Mermaid source](docs/mermaid/06-pipelines/19-release-prod-and-rollback.md#191-prod-release) · _Mermaid preview until the Archify version is generated_

#### 53 · Zero-downtime rolling update
Surge, readiness, preStop and graceful shutdown keep traffic flowing.

[![Zero-downtime rolling update](docs/mermaid/svg/19-release-prod-and-rollback-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rolling-update.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rolling-update.html) · [Mermaid source](docs/mermaid/06-pipelines/19-release-prod-and-rollback.md#192-zero-downtime-rolling-update-inside-eks) · _Mermaid preview until the Archify version is generated_

#### 54 · Rollback
Automatic with --atomic, or manual with rollback.yml; additive migrations keep old code working.

[![Rollback](docs/mermaid/svg/19-release-prod-and-rollback-3.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rollback.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/rollback.html) · [Mermaid source](docs/mermaid/06-pipelines/19-release-prod-and-rollback.md#193-rollback) · _Mermaid preview until the Archify version is generated_

#### 55 · From Git history to versions
Every merge makes a snapshot; rc and final tags point at commits whose images already exist.

[![From Git history to versions](docs/mermaid/svg/20-versioning-and-promotion-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/version-history.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/version-history.html) · [Mermaid source](docs/mermaid/06-pipelines/20-versioning-and-promotion.md#201-git-history-and-the-versions-it-produces) · _Mermaid preview until the Archify version is generated_

#### 56 · Life of one image
Built once, re-tagged rc and final with the same digest, deployed to test, pre-prod and prod.

[![Life of one image](docs/mermaid/svg/20-versioning-and-promotion-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/image-promotion.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/image-promotion.html) · [Mermaid source](docs/mermaid/06-pipelines/20-versioning-and-promotion.md#202-life-of-one-image) · _Mermaid preview until the Archify version is generated_

#### 57 · TEST and PRE-PROD on k3s
Two namespaces on one EC2 instance, Traefik routes, shared operators and a self-hosted runner.

[![TEST and PRE-PROD on k3s](docs/mermaid/svg/21-kubernetes-topology-1.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/k8s-test-preprod.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/k8s-test-preprod.html) · [Mermaid source](docs/mermaid/06-pipelines/21-kubernetes-topology.md#211-test-and-pre-prod-k3s-on-one-ec2-instance) · _Mermaid preview until the Archify version is generated_

#### 58 · PROD on Amazon EKS
ALB, two replicas per service with HPA on claims, RDS for data, OIDC deploys.

[![PROD on Amazon EKS](docs/mermaid/svg/21-kubernetes-topology-2.svg)](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/k8s-prod-eks.html)

[Open interactive diagram](https://jgantayat.github.io/ClaimPulse_Diagrams/architecture/k8s-prod-eks.html) · [Mermaid source](docs/mermaid/06-pipelines/21-kubernetes-topology.md#212-prod-amazon-eks) · _Mermaid preview until the Archify version is generated_

<!-- DIAGRAMS:END -->

## 🌐 Publishing on GitHub Pages

1. Make the repository public (Pages on a free account needs a public repo).
2. Settings → Pages → Build and deployment → Deploy from a branch → `main` / `/docs`.
3. The viewer is then at `https://jgantayat.github.io/ClaimPulse_Diagrams/architecture-flow.html`.

If you rename the repo, change `pagesBase` in [`docs/architecture/manifest.json`](docs/architecture/manifest.json) and run `python3 tools/build_docs.py`.

---

All data in ClaimPulse is synthetic. No real patient information is used anywhere.
