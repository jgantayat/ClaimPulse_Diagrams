# ClaimPulse — DevOps Learning Roadmap (13 Weeks)

Nov 25, 2026 · @Jay

## Goal and strategy

In 13 weeks (Mon 30 Nov 2026 to Sun 28 Feb 2027) you will build ClaimPulse, a production-style healthcare claims platform made of five microservices, and ship it to AWS. Phase 1 (weeks 1–8) builds the application inside a dev container. Phase 2 (weeks 9–13) ships it through GitHub Actions and JFrog to Kubernetes in three environments: test, pre-prod (UAT) and prod.

| Phase | Weeks | Dates | Focus | You finish with |
| --- | --- | --- | --- | --- |
| 1 | 1–8 | 30 Nov – 24 Jan | Application: dev container, your own user-service with JWT auth, claims domain, polished Angular UI, fault tolerance, events, observability | v0.1.0 running end to end in the dev container, tested, with traces and dashboards |
| 2 | 9–13 | 25 Jan – 28 Feb | Delivery: Dockerfiles, JFrog, GitHub Actions, Kubernetes, Helm, test → pre-prod → prod on AWS | Merges reach test automatically; a release candidate reaches pre-prod and then prod, the same image, each after your approval |

**How you learn: you type every line.** Each day lists the files you create. In our daily session I give you reference code for those files. You type it yourself, change names, break it, and fix it.

**Decisions from your questions (26 Nov)**

- **Microservices: yes.** Five services (gateway, user, claims, eligibility, audit), each with its own database. That is enough to practise real service-to-service problems without sprawl. One honest caveat: many real teams start with a modular monolith and split later, because microservices add network failures, eventual consistency and more to deploy. Here those costs are the point, because they're what you want to learn.
- **A user-service that owns authentication: yes.** It registers users, hashes passwords, issues and refreshes JWTs, and owns roles. Every other service only verifies tokens with the user-service's public key. Keycloak is gone from the plan. Details are in "Backend design".
- **Dev containers from day 1: yes.** Your laptop needs only Docker, Git and an editor. Java, Node, Maven, kubectl and Helm live in the dev container, next to Postgres, Redis and Kafka. See "Development environment".
- **Three months instead of two.** The extra month goes to the user-service, the dev container, and breathing room around the Christmas and New Year weeks.

**Other recommendations that still stand**

- Build in vertical slices: each week ends with something that works end to end (API + UI + DB).
- Kubernetes replaces plain Docker hosts for deployment. Learn on a local kind cluster first, then AWS: test and pre-prod share one cheap k3s cluster in separate namespaces, and prod gets its own Amazon EKS cluster for the last week.
- Moving the pipelines onto AWS CodePipeline/CodeBuild is a good phase 3 after these 13 weeks. Your Helm charts and images carry over unchanged.

**Time budget:** about 1.5–2 hours on weekdays and 3–4 hours on weekends, around your full-time job, so roughly 15 hours a week. Every week marks its stretch items: skip those first if you fall behind, but never skip the tests or the pipeline gates.

## The application: ClaimPulse

ClaimPulse is a claims operations platform for a health insurer's back office. It fits your billing and claims experience, it is data-heavy (a natural fit for AG Grid), and it has real reasons for every backend pattern: slow external payers, concurrent edits, audit requirements and strict access rules.

**Roles** (issued by user-service, carried in the JWT)

- **Analyst:** works the claims queue, checks eligibility, adjudicates claims.
- **Supervisor:** everything an analyst does, plus bulk reassignment, approvals above a threshold, and the dashboard.
- **Admin:** reference data (payers, providers, CPT and ICD codes), users and roles, and the audit log.

**Screens**

| Screen | What it does | Showcases |
| --- | --- | --- |
| Work queue | 100k claims with server-side sort, filter, quick search, saved views, bulk assign/status change, CSV export | AG Grid Infinite Row Model, custom cell renderers, column state |
| Claim detail | Tabs: summary, service lines, diagnoses, eligibility result, notes, status timeline | Signals, lazy-loaded tabs, optimistic locking conflicts shown to the user |
| New claim wizard | 4 steps: member → provider → service lines → review; auto-saves a draft | Signal Forms / typed forms, async validators, idempotent submit |
| Eligibility check | Calls the flaky payer service; shows "verified", "not covered" or "payer unavailable, retrying" | The circuit breaker and fallback, visible in the UI |
| Dashboard | KPI tiles (open claims, denial rate, avg days to settle, SLA breaches) and charts by payer and status | AG Charts, cached aggregate queries |
| Notifications | A bell with live updates when your claims change status | Server-Sent Events fed by Kafka |
| Audit log | Who changed what and when, filterable | Event-driven audit service |
| Admin | Users and roles (lock, unlock, change role), plus CRUD for payers, providers and code sets | Role-based routes, reusable form components |

**Public landing page** at `/`, before login: a product-quality marketing page with live numbers from the API. Details in "Frontend design".

**Claim lifecycle** (enforced by a state machine in the domain layer, never by the UI)

`DRAFT → SUBMITTED → ELIGIBILITY_CHECK → IN_REVIEW → APPROVED | DENIED | PENDING_INFO`, then `APPROVED → PAID`. `PENDING_INFO` returns to `IN_REVIEW`. Every transition writes a history row and publishes an event.

**Data:** all patients and members are synthetic, generated by a seeder. No real PHI, ever, including in screenshots for your portfolio.

## Backend design

Five Spring Boot microservices sit behind one gateway. Each owns its own database, queries go over REST, and changes travel as Kafka events. The user-service is the only service that knows passwords; every other service just verifies the JWT it signed.

| Service | Responsibility | Talks to |
| --- | --- | --- |
| `gateway` | Single entry point: routing, JWT verification, rate limiting, correlation IDs, CORS | Redis, all services |
| `user-service` | Registration, login, JWT access + refresh tokens, roles, user admin, publishes the public key (JWKS) | Postgres `users_db`, Kafka (user events) |
| `claims-service` | The core domain: claims, lines, state machine, search, dashboard aggregates | Postgres `claims_db`, Redis, Kafka, eligibility-service |
| `eligibility-service` | Pretends to be an external payer system, with switches for latency and failure rate so you can break it on purpose | Postgres `eligibility_db` |
| `audit-service` | Consumes claim and user events, writes the audit log, pushes live notifications over SSE | Kafka, Postgres `audit_db` |

### How authentication works

1. **Register:** `POST /api/v1/auth/register` validates the email and a password policy, hashes the password with BCrypt, gives the default role `ANALYST`, and publishes `UserRegistered`.
2. **Login:** `POST /api/v1/auth/login` checks the hash, counts failed attempts (locks for 15 minutes after 5), and returns a **15-minute access token**. It also sets a **refresh token** in an HttpOnly, Secure cookie.
3. **Access token:** a JWT signed with RS256 (a private RSA key only user-service holds). Claims: `sub` (user public ID), `name`, `roles`, `iat`, `exp`, `iss`.
4. **Verify everywhere else:** the gateway and each service are Spring Security resource servers that fetch the public key from `GET /.well-known/jwks.json`. They never call user-service per request.
5. **Refresh:** `POST /api/v1/auth/refresh` swaps the refresh token for a new pair (rotation). Refresh tokens are stored hashed. If an old one is reused, the whole token family is revoked, because that means it was stolen.
6. **Logout:** revokes the refresh token and clears the cookie. Access tokens die on their own within 15 minutes.
7. **Service-to-service:** claims-service forwards the user's token to eligibility-service (token relay), so every call is tied to a real user.

Why RS256 and JWKS rather than one shared secret: services can verify tokens but can't create them, and you can rotate keys without redeploying everything. In real companies this job usually goes to Keycloak, Okta or Amazon Cognito. Building it yourself teaches what those products do, and because the other services depend only on the JWKS URL, swapping one in later changes nothing outside user-service.

**Who is who across services:** claims-service needs analysts' names for assignment, but must not query users\_db. It keeps a small `user_ref` read model filled from `users.changed` events. This pattern is called event-carried state transfer.

**Package layout inside each service** (a light hexagonal style)

```
com.claimpulse.claims
├── api/              controllers, request/response DTOs, exception handler
├── application/      use cases (services), transactions, ports (interfaces)
├── domain/           entities, value objects, ClaimStatus state machine, domain events
└── infrastructure/   JPA repositories, clients, Kafka outbox, Redis cache, security, config
```

**Best-practice patterns and where each one lives**

| Concept | Where in ClaimPulse | Implementation |
| --- | --- | --- |
| Authentication | user-service login, refresh, logout | Spring Security, BCrypt, Nimbus JOSE JWT (RS256), refresh-token rotation with reuse detection |
| Authorization | Every endpoint and screen | Roles in the JWT, `@PreAuthorize` in services, route guards in Angular |
| Brute-force protection | Login | Lockout after 5 failures + a stricter gateway rate limit on `/auth/login` |
| Timeout | Every call to eligibility-service | HTTP client read timeout + Resilience4j TimeLimiter (2s) |
| Retry with backoff + jitter | Transient eligibility failures (5xx, timeouts), never 4xx | Resilience4j Retry, 3 attempts, exponential backoff |
| Circuit breaker | Eligibility calls; opens at a 50% failure rate so a dead payer can't drag claims down | Resilience4j CircuitBreaker, state shown in Actuator and Grafana |
| Bulkhead | Caps concurrent eligibility calls | Resilience4j Bulkhead |
| Fallback / graceful degradation | Payer down → claim marked "eligibility pending", re-checked later | Fallback method + `@Scheduled` re-check job |
| Rate limiting | Per-user and per-IP limits at the edge | Spring Cloud Gateway `RequestRateLimiter` backed by Redis |
| Caching | Reference data and dashboard aggregates | Spring Cache + Redis, cache-aside with TTLs, evict on edits |
| Idempotency | Claim submit and bulk actions can be retried safely | `Idempotency-Key` header stored in Postgres with the response |
| Optimistic locking | Two analysts editing one claim | JPA `@Version`; API returns 409 and the UI shows a "reload" banner |
| Transactional outbox | A change and its event commit together or not at all | `outbox_event` table + a poller publishing to Kafka (claims and user services) |
| Event-carried state transfer | claims-service knows user names without calling user-service | `user_ref` table updated from `users.changed` |
| Idempotent consumer + DLQ | audit-service handles redelivered or bad events | Processed-event table; failed events go to a `.DLT` topic after retries |
| Validation + consistent errors | Every endpoint | Bean Validation; RFC 9457 `ProblemDetail` from one `@RestControllerAdvice` |
| API design | Versioned, documented, paginated | `/api/v1/...`, Spring Boot 4 API versioning, springdoc OpenAPI |
| Observability | Logs, metrics and traces linked by one trace ID; no PHI in logs | JSON logs with `traceId` and `userId`, Micrometer → Prometheus, OpenTelemetry → Tempo, logs → Loki, Grafana |
| Health + graceful shutdown | Kubernetes probes in phase 2 | Actuator liveness/readiness groups, `server.shutdown=graceful` |
| Configuration | Same image in every environment | Profiles + environment variables; secrets never in Git |
| Concurrency | Many slow I/O calls | Java 25 virtual threads (`spring.threads.virtual.enabled=true`) |
| Testing | Pyramid: unit → slice → integration | JUnit 5, Mockito, `@WebMvcTest` with mock JWTs, `@DataJpaTest`, Testcontainers (Postgres, Kafka, Redis), WireMock |

> Diagram: [System context](../mermaid/01-overview/01-system-context.md)

The only synchronous call between services is claims → eligibility, and that is exactly where the resilience patterns sit. Everything after a status change travels as an event, so audit-service can be down without blocking analysts.

## Frontend design

Use Angular 22 with Angular Material for the app shell and forms, AG Grid Community for the grid, and AG Charts Community for the dashboard. All three are free to use, so nothing in your portfolio depends on a licence.

**Why this stack, not PrimeNG or a paid suite**

| Library | Role | Decision |
| --- | --- | --- |
| Angular Material + CDK | Shell, navigation, forms, dialogs, snackbars, theming | Use it. It's the official library from the Angular team, accessible out of the box, and themeable with your own palette. |
| AG Grid Community | Work queue, audit log, admin tables | Use it. Version 36 is current, and the Infinite Row Model plus server-side filtering cover your needs without Enterprise. |
| AG Charts Community | Dashboard charts | Use it. Same vendor and theming as the grid. |
| PrimeNG | Alternative all-in-one suite | Skip. [PrimeNG 22 is no longer released under the MIT open-source license](https://javascript.plainenglish.io/primeng-22-whats-new-what-s-paid-0145d63e1bf8), so check its terms before using it, even in a learning project. |
| Kendo UI, Syncfusion | Commercial enterprise suites | Skip. Strong but paid, and they hide the Angular skills you want to show. |

**Frontend architecture**

- Standalone components, zoneless change detection, Signals for state. NgXs for app state (see "State management with NgXs" below).
- Folders: `core/` (auth, interceptors, layout shell), `shared/` (status badge, money pipe, confirm dialog), `features/` (work-queue, claim-detail, new-claim, dashboard, audit, admin), each lazy-loaded by route.
- Auth: login and register pages calling user-service through the gateway. The access token lives only in memory (a signal), never in localStorage; the refresh token is an HttpOnly cookie the browser sends automatically. A silent refresh runs before expiry, route guards check roles, and an interceptor attaches the token and retries once after a 401.
- Interceptors: auth token, `X-Correlation-Id`, `Idempotency-Key` on POSTs, global error → snackbar, loading indicator.
- Forms: [Signal Forms, which are stable in Angular 22](https://www.bacancytechnology.com/blog/angular-22), for the new-claim wizard, with async validators (for example, a member ID lookup).
- Live updates: an `EventSource` service for SSE notifications, with reconnect.
- Runtime config: `/assets/config.json` loaded at startup, so one image serves test, pre-prod and prod.
- Tests: component tests with the CLI's default runner; Playwright end-to-end for 3 critical flows (stretch).

**Healthcare UX rules to follow**

- A status is never shown by colour alone: always a badge with text and an icon.
- Money right-aligned with 2 decimals; one date format everywhere; claim numbers in a monospace font.
- Member IDs masked by default (`****4417`), revealed on click and the reveal audited.
- Dense grid by default, with a comfortable-density toggle.
- Every list has loading, empty and error states. Bulk and destructive actions ask for confirmation and say how many records they'll change.
- Full keyboard navigation and WCAG AA contrast.
- An environment ribbon in the top bar (TEST, PRE-PROD, hidden in PROD) driven by runtime config. Real companies do this, and it helps you see phase 2's environments.

**Layout:** left side nav (Dashboard, Work queue, New claim, Audit, Admin), top bar (claim-number search, notifications bell, environment ribbon, user menu), and a calm palette (deep teal primary, neutral greys, standard green/amber/red for status only).

### State management with NgXs

NgXs holds the state that several screens share; the grid's 100k rows never go in the store. AG Grid's datasource fetches pages straight from the API. Components read state as signals with `store.selectSignal(...)`, which [NGXS introduced in v17: it works like `select` but returns a signal instead of an observable](https://codeclimate.com/github/ngxs/store/publication/2024-04-05_announcing_ngxs_17/article.md/source).

| State | Holds | Key actions |
| --- | --- | --- |
| `AuthState` | Current user, roles, access token (in memory only), auth status | `Register`, `Login`, `RefreshToken`, `Logout` |
| `WorkQueueState` | Active filters, sort, selected rows, current saved view | `ApplyFilters`, `SelectView`, `SaveView`, `BulkChangeStatus`, `BulkAssign` |
| `ClaimDetailState` | The open claim, loading flag, edit-conflict flag | `LoadClaim`, `ChangeStatus`, `ReloadAfterConflict`, `CheckEligibility` |
| `ReferenceDataState` | Payers, providers, code sets (loaded once, cached) | `LoadReferenceData` |
| `NotificationsState` | Unread notifications, SSE connection status | `NotificationReceived`, `MarkRead`, `Reconnect` |
| `DashboardState` | KPI summary and chart series | `LoadDashboard` |
| `AdminUsersState` | User list for admins | `LoadUsers`, `LockUser`, `UnlockUser`, `ChangeRole` |

- **Plugins:** devtools (Redux DevTools in the browser), logger (dev only), storage (only UI preferences such as grid density and last saved view, never tokens).
- **Side effects** (API calls) live in action handlers that return the HTTP observable, so NgXs tracks when they finish and tests can wait on them.
- **Tests:** each state gets unit tests that dispatch actions against a mocked API and assert the new state.

### Landing page

The public page at `/` is what a recruiter sees first, so it is built like a real SaaS product page. It's lazy-loaded with its own public layout (no app shell), and prerendered at build time with Angular SSR, so Nginx serves ready-made HTML: fast first paint and proper SEO tags.

| Section | What it shows |
| --- | --- |
| Header | Logo, anchor links (Features, How it works, Security, FAQ), "Sign in" and "Get started" buttons; sticky, collapses to a menu on mobile |
| Hero | One-line value proposition, a supporting sentence, primary CTA "Create account", secondary "Sign in", and a real screenshot of the work queue |
| Live numbers | Claims processed today, average days to settle, eligibility checks: from a public, cached, rate-limited `GET /api/v1/public/stats`, labelled as demo data |
| Problem → solution | Three pain points of claims teams (backlogs, payer outages, no audit trail) and how ClaimPulse answers each |
| Features | Six cards: work queue, eligibility with automatic fallback, workflow + audit, live notifications, dashboard, role-based access |
| How it works | Three steps: submit → verify eligibility → adjudicate and pay |
| Built for every role | Tabs for Analyst, Supervisor and Admin, each with what they can do |
| Security and reliability | RS256 JWTs, full audit trail, circuit breakers, synthetic data only |
| FAQ | 5–6 questions in an accordion |
| Footer | GitHub repo, docs, "Built with" tech strip, and the running versions (web + API + environment) |

**Rules:** no invented testimonials, customer logos or compliance badges. Don't claim HIPAA compliance; say it's a demo built on synthetic data. Quality bar: Lighthouse 90+ for performance and accessibility, responsive from 360px to 1440px, dark mode, respects reduced motion, one `h1` and a proper heading order.

**Files:** `features/landing/landing.component.ts`, `hero`, `stats-strip`, `feature-grid`, `how-it-works`, `roles-tabs`, `faq`, `site-footer` components, `layouts/public-layout.component.ts`.

## Database schema

Each service owns its own database on one PostgreSQL server in the dev container (`users_db`, `claims_db`, `eligibility_db`, `audit_db`), with a separate DB user per service. No service reads another service's tables; it asks over the API or listens to events.

**users\_db** (user-service)

| Table | Purpose | Key columns | Constraints and indexes |
| --- | --- | --- | --- |
| `app_user` | Accounts | id, public\_id (UUID), email, password\_hash, full\_name, status (ACTIVE, LOCKED, DISABLED), failed\_attempts, locked\_until, last\_login\_at, version, audit columns | `email` unique (case-insensitive); `CHECK` on status |
| `role` | ANALYST, SUPERVISOR, ADMIN | id, name | `name` unique |
| `user_role` | Many-to-many | user\_id, role\_id | PK (user\_id, role\_id) |
| `refresh_token` | Rotating refresh tokens | id, user\_id, token\_hash, family\_id, expires\_at, revoked\_at, replaced\_by, user\_agent, created\_at | `token_hash` unique; index on (user\_id, revoked\_at) |
| `outbox_event` | `UserRegistered`, `UserRoleChanged`, `UserLocked` waiting for Kafka | same shape as in claims\_db | Partial index where published\_at is null |

The RSA signing key is never stored in the database. It comes from a mounted secret (a file in the dev container, a Kubernetes Secret in phase 2).

**claims\_db** also gets `user_ref` (user\_public\_id PK, full\_name, roles, active, updated\_at), filled only from `users.changed` events.

**claims\_db** (the core)

| Table | Purpose | Key columns | Constraints and indexes |
| --- | --- | --- | --- |
| `payer` | Insurance companies | id, code, name, plan\_type, active | `code` unique |
| `provider` | Doctors and clinics | id, npi (10 chars), name, specialty, city, state | `npi` unique |
| `member` | Insured patients (synthetic) | id, member\_no, first\_name, last\_name, dob, gender, payer\_id, plan\_code, coverage\_start, coverage\_end | `member_no` unique; FK to payer |
| `cpt_code`, `icd10_code` | Procedure and diagnosis code sets | code (PK), description, base\_rate (CPT only) | Seeded from CSV |
| `claim` | One claim | id, public\_id (UUID), claim\_no, member\_id, provider\_id, payer\_id, status, eligibility\_status, priority, billed\_amount, allowed\_amount, paid\_amount, service\_from, service\_to, submitted\_at, assigned\_to, version, audit columns | `claim_no` unique; `CHECK` on status; indexes on (status, payer\_id), (assigned\_to) for open claims only, (submitted\_at desc), and a `pg_trgm` index on claim\_no for quick search |
| `claim_line` | Service lines | id, claim\_id, line\_no, cpt\_code, units, charge, allowed | FK with cascade delete; unique (claim\_id, line\_no) |
| `claim_diagnosis` | ICD-10 codes on a claim | claim\_id, seq, icd10\_code | PK (claim\_id, seq) |
| `claim_status_history` | Every transition | id, claim\_id, from\_status, to\_status, reason, changed\_by, changed\_at | Index on (claim\_id, changed\_at) |
| `claim_note` | Analyst notes | id, claim\_id, author, body, created\_at |  |
| `saved_view` | A user's saved grid layouts | id, user\_id, name, grid\_state (JSONB), is\_default | unique (user\_id, name) |
| `idempotency_key` | Safe retries of POSTs | key (PK), request\_hash, status\_code, response\_body (JSONB), expires\_at | A cleanup job deletes expired keys |
| `outbox_event` | Events waiting for Kafka | id (UUID), aggregate\_type, aggregate\_id, event\_type, payload (JSONB), created\_at, published\_at | Partial index where published\_at is null |

**eligibility\_db:** `coverage` (member\_no, payer\_code, plan, active dates) and `eligibility_check` (request, result, latency\_ms, checked\_at).

**audit\_db:** `audit_entry` (event\_id unique, actor, action, entity\_type, entity\_id, before/after JSONB, occurred\_at) and `processed_event` (event\_id PK) for idempotent consumption.

**Conventions you'll follow**

- Flyway migrations named `V1__create_reference_tables.sql`, `V2__...`. Never edit a migration that has already run; add a new one.
- `snake_case` names; `bigint generated always as identity` for internal keys; a UUID `public_id` is the only ID exposed in URLs.
- Money is `numeric(12,2)`, never float. Timestamps are `timestamptz`, stored in UTC.
- Audit columns (created\_at/by, updated\_at/by) filled by JPA auditing from the logged-in user.
- `version` column for optimistic locking on `claim`.
- A seeder generates 100k claims with realistic distributions (more approvals than denials, a long tail of large bills), so performance work is meaningful.

## Delivery architecture

Every service is built once into an image, stored in JFrog, and deployed with one Helm chart whose values differ per environment. Test deploys on every merge. Pre-prod and prod deploy the same image digest after your approval.

**The three environments**

|  | Test | Pre-prod (UAT) | Prod |
| --- | --- | --- | --- |
| Purpose | Fast feedback for every merge | Release candidate checked like prod, with prod-like settings | The live app |
| Where | k3s cluster on one EC2 instance, namespace `claimpulse-test` | Same k3s cluster, namespace `claimpulse-preprod` | Amazon EKS cluster (own cluster), namespace `claimpulse` |
| Trigger | Merge to `main` | Tag `vX.Y.Z-rc.N` | Tag `vX.Y.Z` |
| Approval | None | You, via GitHub Environment `preprod` | You, via GitHub Environment `prod`, after pre-prod passes |
| Image source | JFrog `docker-dev-local`, tag = versioned snapshot (0.x.y-snapshot.N) | Promoted to `docker-release-local` | The same digest as pre-prod |
| Database | Postgres in-cluster (CloudNativePG), reseeded freely | Postgres in-cluster, data kept between releases | Amazon RDS for PostgreSQL |
| Replicas | 1 per service | 2 per service | 2+ per service with an autoscaler |
| Tests run | Smoke tests | Smoke + Playwright end-to-end + a short load test | Smoke tests only |

**Why this split:** an EKS cluster costs [about $73 a month for the control plane alone](https://www.cloudzero.com/blog/aws-eks-pricing/), before any nodes. Two EKS clusters for two months would eat most of your AWS credits. k3s on one EC2 instance gives test and pre-prod real Kubernetes for the cost of the instance. Prod on EKS gives you the managed-cluster experience companies use, for the one week you need it.

**Can GitHub host test, pre-prod and prod instead of AWS?** Only partly. GitHub can run your pipelines and hold each environment's approvals and secrets, but it doesn't run a long-lived Java backend:

- GitHub Pages is [a static site hosting service](https://docs.github.com/ja/enterprise-server@3.0/pages/getting-started-with-github-pages/about-github-pages) and [does not support server-side languages](https://help.github.com/articles/what-is-github-pages). It could host the Angular build, but not the services, Postgres or Kafka.
- An Actions runner is temporary: [each job can run for up to 6 hours, then it is terminated](https://docs.github.com/en/actions/reference/actions-limits). That is enough to spin up the whole app in a kind cluster inside a CI job, run end-to-end tests, and throw it away. It isn't a live site anyone can visit.

So use GitHub for the pipeline and for a throwaway test run per PR (a stretch item in week 11). For an always-on environment people can open, you need machines that run containers: AWS as planned, or your own computer exposed through a tunnel (only up while it's switched on).

**Kubernetes building blocks you'll use**

- Deployment, Service, ConfigMap, Secret, liveness/readiness/startup probes, resource requests and limits, HorizontalPodAutoscaler, PodDisruptionBudget.
- Gateway API for routing (`/` → web, `/api` → gateway). Don't use ingress-nginx: [maintenance ended in March 2026, after which there are no further releases, bug fixes, or security updates](https://www.infoq.com/news/2025/11/kubernetes-ingress-nginx). Use Traefik on k3s (bundled) and the AWS Load Balancer Controller on EKS.
- Operators for stateful parts: CloudNativePG (Postgres), Strimzi (Kafka). Plus the official Redis image. The JWT signing key is a Kubernetes Secret mounted only into user-service.
- One umbrella Helm chart, `charts/claimpulse`, with subcharts per service and `values-test.yaml`, `values-preprod.yaml`, `values-prod.yaml`.
- kube-prometheus-stack + Loki + Tempo in the cluster, so the Grafana dashboards from phase 1 keep working.

**JFrog layout**

- Docker: `docker-dev-local`, `docker-release-local`, `docker-hub-remote` (a proxy for base images, avoiding Docker Hub rate limits), and a `docker` virtual repo over all three.
- Helm: `helm-local` for your packaged chart.
- Maven and npm remotes, so CI resolves every dependency through JFrog.
- Kubernetes pulls images with an `imagePullSecret` that holds a read-only JFrog token.

### Versioning: every change becomes a new, numbered image

Every merge to `main` creates a new snapshot image with a version number, for each service that changed. Releases never rebuild: they re-tag a snapshot that already passed test.

- **One version source:** `version.txt` at the repo root holds the next release, for example `0.5.0`. Maven reads it through `${revision}`, and CI writes it into the Angular `package.json`.
- **Snapshot on every change:** CI computes `0.5.0-snapshot.<run number>` and pushes each changed service's image with that tag plus `sha-<7-char commit>`. It also deploys shared Maven jars to `libs-snapshot-local` as `0.5.0-SNAPSHOT`.
- **Traceable:** OCI labels on every image (`org.opencontainers.image.version`, `.revision`, `.created`), JFrog build info linking image → commit → CI run, and `/actuator/info` returning version, commit and build time.
- **Visible in the app:** the footer of the app and the landing page show the web version, the API version and the environment name, so you can see at a glance what runs where.
- **Releases:** tag `v0.5.0-rc.1` → the latest snapshots are re-tagged `0.5.0-rc.1` in `docker-release-local` and go to pre-prod. Tag `v0.5.0` → the same digests are re-tagged `0.5.0` and go to prod. CI then bumps `version.txt` to `0.6.0`. Stretch: let a release tool pick the bump from conventional commits (`feat:` → minor, `fix:` → patch).
- **Rules:** a tag is never overwritten (CI fails if it already exists), `latest` is never deployed, and Helm deploys by digest.

| Event | Image produced | Stored in | Deployed to |
| --- | --- | --- | --- |
| Merge #41 changes claims-service | `claims-service:0.5.0-snapshot.41` | `docker-dev-local` | Test, automatically |
| Merge #42 changes the web app | `web:0.5.0-snapshot.42` | `docker-dev-local` | Test, automatically |
| Tag `v0.5.0-rc.1` | Latest snapshot of every service re-tagged `0.5.0-rc.1` (no rebuild) | `docker-release-local` | Pre-prod, after approval |
| Tag `v0.5.0` | Same digests re-tagged `0.5.0` | `docker-release-local` | Prod, after approval |

To fit the JFrog free tier, the cleanup policy keeps the last 10 snapshots per service and every release.

**GitHub Actions workflows**

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `ci.yml` | Pull request | Matrix build + tests for 5 services and the web app, Testcontainers, Docker build (no push), Trivy scan, `helm lint` |
| `cd-test.yml` | Push to `main` | Build a new versioned snapshot image (0.x.y-snapshot.N) for each changed service, push it and build info to JFrog, package the chart to `helm-local`, `helm upgrade` into test, smoke tests |
| `release.yml` | Tag `v*` | Promote images dev → release; deploy to pre-prod (rc tags) or prod (final tags) after approval, pinned by digest; smoke tests |
| `rollback.yml` | Manual | `helm rollback` an environment to a chosen revision |

**How GitHub reaches each cluster:** test and pre-prod deploy jobs run on a self-hosted GitHub runner installed on the k3s instance, so the cluster API is never exposed to the internet. Prod jobs run on GitHub-hosted runners, sign in to AWS with OIDC, then `aws eks update-kubeconfig` and `helm upgrade`. No long-lived AWS keys anywhere.

> Diagram: [Pipeline overview](../mermaid/06-pipelines/15-pipeline-overview.md)

Only test deploys without a human. Pre-prod and prod each need your approval in GitHub, and prod always runs the exact digest that passed pre-prod.

## Tech stack, configuration and costs

Fix these versions on day 1 and don't upgrade mid-project unless a security fix forces it. The dev container pins them for you.

| Layer | Choice | Note |
| --- | --- | --- |
| Language | Java 25 (LTS) | Virtual threads, records, pattern matching |
| Backend | Spring Boot 4.1.x, Spring Cloud Gateway, Spring Security, Spring Data JPA, Spring Kafka | [Spring Boot 4.1.0 is the latest stable line, released 10 June 2026](https://www.issoh.co.jp/tech/details/10124/) |
| Identity | Your own user-service: Spring Security, BCrypt, Nimbus JOSE JWT (RS256), JWKS endpoint | Other services are OAuth2 resource servers pointed at the JWKS URL |
| Resilience | Resilience4j (circuit breaker, retry, time limiter, bulkhead) | Metrics exported to Prometheus |
| Data | PostgreSQL 17, Flyway, Redis, Apache Kafka (KRaft mode, no ZooKeeper) | All run as dev container services |
| Observability | Micrometer, OpenTelemetry, Prometheus, Grafana, Loki, Tempo | Locally, the single `grafana/otel-lgtm` container runs the whole stack |
| Frontend | Angular 22, Angular Material, AG Grid Community 36, AG Charts Community, NgXs (store + devtools, logger, storage plugins) | [AG Grid 36.1.0 is the latest release (Aug 2026)](https://www.ag-grid.com/whats-new/) |
| Testing | JUnit 5, Mockito, Testcontainers, WireMock, Playwright |  |
| Dev environment | Dev Containers (`devcontainer.json` + Docker Compose), VS Code or IntelliJ IDEA | See "Development environment" |
| Containers | Docker, multi-stage builds |  |
| Kubernetes | kind (inside the dev container), k3s (test + pre-prod), Amazon EKS (prod), Helm, Gateway API | Keep EKS on a version in standard support: [extended support costs six times as much](https://www.opslyft.com/blog/amazon-eks-pricing-explained) |
| Registry | JFrog Artifactory cloud, free tier |  |
| CI/CD | GitHub Actions, GitHub Environments, self-hosted runner, OIDC |  |

**Configuration rules**

- Spring profiles: `dev` (dev container), `test`, `preprod`, `prod`. Everything that differs is an environment variable (`DB_URL`, `KAFKA_BOOTSTRAP`, `REDIS_HOST`, `JWT_ISSUER`, `JWKS_URI`...).
- Secrets live in a gitignored `.devcontainer/.env` and a gitignored `secrets/` folder (the JWT private key) during phase 1, and in Kubernetes Secrets in phase 2. Stretch: External Secrets Operator pulling from AWS Secrets Manager.
- The Angular app reads `config.json` at runtime; the image never contains environment URLs.

**Cost guardrails**

- JFrog: the [free tier gives 2GB of storage and 10GB of transfer a month](https://jfrog.com/help/r/does-jfrog-offer-large-or-unlimited-data-storage-and-data-transfer-in-hosted-saas-plan/does-jfrog-offer-large-or-unlimited-data-storage-and-data-transfer-in-hosted-saas-plan). Six images per release fill that fast, so push only from `main`, share base layers, and run a cleanup policy that keeps the last 10 snapshots per service and every release.
- AWS: [new accounts get $100 in credits at sign-up and can earn up to $100 more](https://docs.aws.amazon.com/en_us/awsaccountbilling/latest/aboutv2/free-tier.html). If your account is older, you pay normal rates. Set Budgets alerts at $10, $25 and $50 on day 1.
- The k3s instance needs about 16GB RAM for two namespaces of this stack. Start it only while you study.
- EKS prod lives for about one week, then `terraform destroy` or `eksctl delete cluster`. Avoid NAT gateways; check Cost Explorer every Sunday.

## Development environment: dev containers

You develop inside a dev container from day 1. Your laptop runs only Docker, Git and an editor. Everything else (JDK, Maven, Node, Angular CLI, kubectl, Helm, kind, AWS CLI) lives in a container defined in the repo.

**Docker Compose vs dev container: they work together**

- A **dev container** is your toolbox: a container you code, build and run tests in. It's described by `.devcontainer/devcontainer.json`.
- **Docker Compose** starts several containers on one network. Here the dev container *is* one service in a Compose file (`workspace`), next to `postgres`, `redis`, `kafka` and `otel-lgtm`.
- Your Spring Boot services and `ng serve` run inside `workspace` during phase 1. They reach the infrastructure by service name (`postgres:5432`, `kafka:9092`, `redis:6379`), not `localhost`.
- In phase 2 the same apps run as images, first in Compose, then in kind and the AWS clusters.

```
.devcontainer/
├── devcontainer.json     what VS Code / IntelliJ opens; tools come from "features"
├── compose.yml           workspace + postgres + redis + kafka + otel-lgtm
├── post-create.sh        one-time setup: Angular CLI, JFrog CLI, Maven warm-up, JWT dev key
├── .env.example          DB passwords and ports (copy to .env, which is gitignored)
└── postgres/init.sql     creates users_db, claims_db, eligibility_db, audit_db + one user each
```

The shape of `devcontainer.json` (you'll type the full version on day 1):

```json
{
  "name": "claimpulse",
  "dockerComposeFile": "compose.yml",
  "service": "workspace",
  "workspaceFolder": "/workspaces/claimpulse",
  "features": {
    "ghcr.io/devcontainers/features/java:1": { "version": "25", "installMaven": true },
    "ghcr.io/devcontainers/features/node:1": { "version": "24" },
    "ghcr.io/devcontainers/features/docker-in-docker:2": {},
    "ghcr.io/devcontainers/features/kubectl-helm-minikube:1": {},
    "ghcr.io/devcontainers/features/aws-cli:1": {},
    "ghcr.io/devcontainers/features/github-cli:1": {}
  },
  "forwardPorts": [4200, 8080, 3000],
  "postCreateCommand": "bash .devcontainer/post-create.sh"
}
```

**Editor choice:** VS Code with the Dev Containers extension ("Reopen in Container"), or IntelliJ IDEA. IntelliJ [can use dev containers to edit, build, and run your projects](https://jetbrains.com/help/idea/2024.1/connect-to-devcontainer.html), and [supports multiple container connections configured with Docker Compose](https://jetbrains.com/help/idea/2024.1/connect-to-devcontainer.html), so the Compose-based setup works in both. I'd suggest IntelliJ for the Java services and VS Code for Angular, both attached to the same container.

**Docker inside the dev container (needed for Testcontainers, image builds and kind)**

Testcontainers needs a Docker daemon. [Adding the Docker-in-Docker feature to devcontainer.json is one way to give it one](https://www.docker.com/blog/streamlining-local-development-with-dev-containers-and-testcontainers-cloud/). The alternative is Docker-outside-of-Docker, which [uses your machine's Docker daemon through the mounted socket: lower overhead and reuses your machine's cache, but has bind-mounting limitations](https://code.visualstudio.com/remote/advancedcontainers/use-docker-kubernetes). Use **Docker-in-Docker**: it keeps everything self-contained, and kind (a Kubernetes cluster made of Docker containers) runs cleanly inside it in phase 2. The cost is extra disk and a privileged container, which is fine on a personal laptop.

**Hardware:** 16GB RAM is the minimum for this stack and 32GB is comfortable. Give Docker Desktop 10–12GB. If your laptop struggles, GitHub Codespaces runs the same `devcontainer.json` in the cloud (check its pricing before relying on it).

**Daily use**

| Task | How |
| --- | --- |
| Start working | Open the repo → "Reopen in Container"; all services start with it |
| Run a service | IntelliJ run configuration, or `./mvnw spring-boot:run -Dspring-boot.run.profiles=dev` |
| Run the frontend | `ng serve --host 0.0.0.0`, open `localhost:4200` on your laptop (port forwarded) |
| Database | `psql -h postgres -U claims claims_db`, or the IntelliJ database tool pointed at `postgres` |
| Grafana | `localhost:3000` (forwarded from `otel-lgtm`) |
| Tests with Testcontainers | `./mvnw verify`; containers start inside Docker-in-Docker |
| Reset everything | "Rebuild Container", or `docker compose down -v` from your laptop for a clean database |

Why this matters for your career: a new teammate clones the repo and is coding in minutes, and "works on my machine" goes away. In phase 2 the same container definition can drive CI (stretch), so local and CI use identical tools.

## Roadmap at a glance

Three gates mark the plan: v0.1.0 running in the dev container at the end of week 8, automatic test plus approved pre-prod at the end of week 12, and v1.0.0 in prod at the end of week 13.

> Roadmap: see the week tables below.

If a week slips, drop its stretch items first and use Sunday to catch up. Don't push a gate into the next month.

## Phase 1 day by day: build the application (weeks 1–8)

Each row names the files you type that day; I give you reference code for them in our session. Items marked *stretch* are the first to drop if you fall behind.

### Week 1 (30 Nov – 6 Dec): dev container and user registration

By Sunday: you code entirely inside the dev container, and user-service registers users safely.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Repo + dev container | `README.md`, `.gitignore`, `.editorconfig`, `.devcontainer/devcontainer.json`, `.devcontainer/compose.yml`, `.devcontainer/.env.example`, `.devcontainer/postgres/init.sql` | "Reopen in Container" works; `java -version` and `node -v` print inside it; `psql -h postgres` connects |
| Tue | Finish the toolbox | `.devcontainer/post-create.sh`, editor extensions in `devcontainer.json`, forwarded ports, a throwaway Testcontainers test | A Testcontainers test passes inside the container |
| Wed | user-service skeleton | `services/user-service/pom.xml`, `UserServiceApplication.java`, `application.yml`, `application-dev.yml`, `db/migration/V1__users.sql` | Flyway creates all users\_db tables |
| Thu | Registration | `domain/User.java`, `Role.java`, `UserRepository.java`, `api/dto/RegisterRequest.java` (password policy), `application/RegistrationService.java` (BCrypt), `api/AuthController.java`, `api/GlobalExceptionHandler.java` | A duplicate email returns a clean 409 ProblemDetail |
| Fri | Tests | `RegistrationServiceTest.java` (Mockito), `AuthControllerTest.java` (`@WebMvcTest`), `UserRepositoryIT.java` (Testcontainers) | All green |
| Sat | Admin bootstrap + API docs | `seed/AdminBootstrap.java` (first admin from env vars), `api/UserAdminController.java`, `OpenApiConfig.java`. *Stretch:* email verification token printed to the log | Swagger UI lists every user endpoint |
| Sun | Review | `docs/learning-log.md`, a Bruno or Postman collection | Log + collection committed |

### Week 2 (7 – 13 Dec): JWT, gateway and the login screen

By Sunday: you can register and log in from Angular, and every request passes through the gateway with a verified token.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Issue tokens | `security/JwtKeyProvider.java` (RSA key from `secrets/`), `security/JwtTokenService.java` (Nimbus, RS256, 15 min), `POST /auth/login`, `application/LoginAttemptService.java` (lockout) | Login returns a JWT whose claims you can read on jwt.io |
| Tue | Refresh, logout, JWKS | `application/RefreshTokenService.java` (hashed, rotation, reuse detection), `POST /auth/refresh`, `POST /auth/logout`, `GET /.well-known/jwks.json`, `GET /api/v1/users/me` | Reusing an old refresh token revokes the whole family |
| Wed | Gateway | `services/gateway/pom.xml`, `application.yml` (routes + `jwk-set-uri`), `CorrelationIdFilter.java`, `RateLimiterConfig.java` (Redis; strict on `/auth/login`), CORS | A bad token gets 401 at the gateway; a login burst gets 429 |
| Thu | Angular workspace + shell | `web/` via Angular CLI, `app.config.ts`, `app.routes.ts`, `core/layout/shell.component.ts`, `styles/_theme.scss`, `core/config/app-config.service.ts` | Shell renders in light and dark; NgXs devtools show the store |
| Fri | Login + register UI | `features/auth/login.component.ts`, `register.component.ts` (Signal Forms, password strength), `core/auth/auth.state.ts`, `auth.interceptor.ts`, `role.guard.ts` | Register → login → the shell shows your name and role |
| Sat | Hardening | Refresh-token cookie (HttpOnly, Secure, SameSite), silent refresh, `error.interceptor.ts`, `loading.interceptor.ts`, security tests in user-service | A page reload keeps you logged in; no token in localStorage |
| Sun | Review | Draw the login → refresh → logout flow yourself | Diagram in `docs/` |

### Week 3 (14 – 20 Dec): claims-service foundation

By Sunday: claims-service serves a secured, searchable API over 100k seeded claims, through the gateway.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Skeleton + security | `services/claims-service/pom.xml`, `application.yml`, `V1__reference_tables.sql`, `V2__claims.sql`, `config/SecurityConfig.java` (resource server on the JWKS URL), `JwtRoleConverter.java` | No token → 401; valid token → 200 |
| Tue | Domain model | `domain/BaseEntity.java`, `Payer`, `Provider`, `Member`, `Claim`, `ClaimLine`, `ClaimStatus` (allowed transitions), `config/JpaAuditingConfig.java` (auditor = JWT `sub`) | Unit tests prove illegal transitions throw |
| Wed | Seed data | `*Repository.java`, `seed/DataSeeder.java` (Datafaker + JDBC batch), `seed/cpt.csv`, `seed/icd10.csv` | 100k claims seeded in under a minute |
| Thu | API layer | `api/dto/*` (records), `api/mapper/ClaimMapper.java` (MapStruct), `api/ClaimController.java`, `GlobalExceptionHandler.java`, `@PreAuthorize` rules | Bad input returns a clean RFC 9457 error |
| Fri | Grid search API | `api/dto/GridRequest.java`, `application/ClaimSearchService.java`, `infrastructure/ClaimSpecifications.java` | `POST /api/v1/claims/search` sorts and filters 100k rows in under 300ms |
| Sat | Tests + gateway route | `ClaimControllerTest.java` (mock JWTs), `ClaimSearchIT.java` (Testcontainers), gateway route for `/api/v1/claims/**` | Search works through the gateway with a real login |
| Sun | Review | Update the collection with the auth flow | Committed |

### Week 4 (21 – 27 Dec): the work queue

By Sunday: a portfolio-quality AG Grid work queue. Christmas Friday is a light day.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Grid + datasource | `core/api/claims-api.service.ts`, `features/work-queue/work-queue.component.ts`, `claims.datasource.ts` (Infinite Row Model) | Grid scrolls 100k rows smoothly |
| Tue | Renderers + formatting | `shared/cell-renderers/status-badge.component.ts`, `shared/pipes/money.pipe.ts`, column defs, pinned columns | Statuses show as badges with text and icon |
| Wed | Filters + quick search | `grid-filter.mapper.ts`, quick-search box, backend filter types | Filters work server-side on 100k rows |
| Thu | Saved views | Backend `V3__saved_view.sql`, `SavedViewController.java`; frontend view picker | A saved view restores columns, filters and sort |
| Fri | Light day (25 Dec) | Read the AG Grid row model docs | — |
| Sat | Polish | Loading/empty/error overlays, density toggle, keyboard navigation. *Stretch:* CSV export | Queue looks portfolio-ready |
| Sun | Review | Screenshots for your log | Committed |

### Week 5 (28 Dec – 3 Jan): claim detail, workflow and admin

By Sunday: analysts can work a claim end to end and admins can manage users. New Year's Day is light.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Claim detail | `features/claim-detail/claim-detail.component.ts`, `claim-detail.state.ts` (NgXs state), tab components (lines, diagnoses, history) | Detail page lazy-loads from a grid click |
| Tue | Workflow backend | `application/ClaimWorkflowService.java`, `PATCH /claims/{id}/status`, status history, `@Version` → 409 | Illegal transitions are rejected by the API |
| Wed | Workflow UI | Action bar, `shared/confirm-dialog`, conflict banner | Two tabs editing one claim show the 409 correctly |
| Thu | Bulk actions | `POST /claims/bulk-status`, `POST /claims/bulk-assign` (supervisors only), grid row selection, assignee picker | 100 claims reassigned in one action |
| Fri | Light day (1 Jan) | Read about distributed transactions and why the outbox exists | — |
| Sat | Admin screens | user-service admin API (list, lock, unlock, change role; ADMIN only), `features/admin/users`, payers/providers CRUD, role-based nav | An admin locks a user, who then can't log in |
| Sun | Review | Learning log | Committed |

### Week 6 (4 – 10 Jan): fault tolerance and caching

By Sunday: a flaky payer you can break on purpose without breaking ClaimPulse.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Eligibility service | `services/eligibility-service/` skeleton, `V1__coverage.sql`, `EligibilityController.java`, `ChaosSettings.java` (latency + error-rate switches) | You can make it fail 50% of calls |
| Tue | The client | `infrastructure/EligibilityClient.java` (HTTP Interface, timeouts, token relay) | Claims-service calls it with the user's token |
| Wed | Resilience4j | `application.yml` circuit breaker, retry, time limiter, bulkhead; `EligibilityService.java` with fallback; `EligibilityRecheckJob.java` | With the payer down, claims save as "eligibility pending" |
| Thu | Failure tests | `EligibilityClientTest.java` (WireMock: slow, 500, timeout); Actuator circuit breaker endpoints | Tests prove the circuit opens and recovers |
| Fri | Caching + idempotency | `config/CacheConfig.java` (Redis, TTLs), `@Cacheable`/`@CacheEvict`, `V4__idempotency.sql`, `IdempotencyFilter.java` | A retried submit returns the same response, no duplicate |
| Sat | UI + experiment | Eligibility panel in claim detail; flip chaos on and off and watch the circuit | Your write-up of what broke and what users saw |
| Sun | Review | Learning log | Committed |

### Week 7 (11 – 17 Jan): events, audit and live notifications

By Sunday: every change becomes an event; audit and notifications run without slowing anyone down.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Claims outbox | `V5__outbox.sql`, `domain/event/ClaimStatusChanged.java`, `infrastructure/outbox/OutboxWriter.java`, `OutboxPublisher.java` | Status changes land on `claims.status-changed` |
| Tue | User events + read model | user-service outbox → `users.changed`; claims-service `V6__user_ref.sql`, `UserEventListener.java` | Renaming a user updates claim screens with no sync call |
| Wed | Audit service | `services/audit-service/` skeleton, `ClaimEventListener.java`, `UserEventListener.java`, `ProcessedEventRepository.java`, `KafkaErrorConfig.java` (retries + DLT) | A duplicate event is ignored; a bad one lands in the DLT |
| Thu | Audit screen | `AuditController.java`; Angular `features/audit` grid | Logins, role changes and status changes all appear |
| Fri | Live notifications | `NotificationController.java` (SSE), gateway route; Angular `notification.service.ts` (EventSource + reconnect), bell | A change in tab A pops a notification in tab B |
| Sat | Event tests | Testcontainers Kafka IT for outbox → consumer, DLT test | Green |
| Sun | Review | Learning log | Committed |

### Week 8 (18 – 24 Jan): observability, final features, phase 1 gate

By Sunday: v0.1.0 tagged, with one trace following a request across every service.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Logging + tracing | JSON logging for all 5 services (`traceId`, `userId`, never PHI); OpenTelemetry config across gateway → user/claims → eligibility → Kafka → audit | One trace in Tempo shows the whole path; logs searchable by trace ID |
| Tue | Metrics + dashboards | Custom metrics (`auth_login_failures_total`, `claims_status_changes_total`), circuit breaker panels, `infra/grafana/dashboards/claimpulse.json` | Dashboard shows logins, errors and breaker state |
| Wed | Landing page, part 1 | `layouts/public-layout.component.ts`, `features/landing/*` (header, hero, problem → solution, feature grid, how it works), prerender config | `/` loads fast before login, on mobile and desktop |
| Thu | New-claim wizard | `features/new-claim/*` (Signal Forms, async member validator, idempotent submit, NgXs actions) | A new claim flows through every state |
| Fri | Dashboard + public stats | `DashboardController.java` (cached aggregates), `PublicStatsController.java` (cached, rate-limited, no PHI), `features/dashboard/*` (KPI tiles, AG Charts) | Landing page and dashboard show the same live numbers |
| Sat | Landing page, part 2 + release | Roles tabs, security section, FAQ, footer with versions; Lighthouse audit; bug bash. *Stretch:* Playwright smoke test. Tag `v0.1.0` | Lighthouse 90+ for performance and accessibility; every core screen works end to end |
| Sun | Phase 1 gate | Retro: what to fix before shipping | Retro in the log |

## Phase 2 day by day: pipelines, Kubernetes and three environments (weeks 9–13)

Phase 2 starts from a working, tested app, so all your energy goes into delivery.

### Week 9 (25 – 31 Jan): Docker images, CI and JFrog

By Sunday: every PR is tested in CI, and every merge pushes scanned, SHA-tagged images to JFrog.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Java service images | `services/*/Dockerfile` (one multi-stage pattern for all 5: Maven build → layered jar → JRE, non-root, container-aware JVM flags; build info + git commit exposed at /actuator/info), `.dockerignore` | Each image under \~250MB; a code-only change rebuilds in seconds |
| Tue | Web image + app Compose | `web/Dockerfile` (Node build → unprivileged Nginx), `web/nginx.conf`, `web/docker-entrypoint.sh` (writes `config.json`), `infra/compose.apps.yml` | The whole app runs from images only |
| Wed | CI workflow | `.github/workflows/ci.yml` (matrix over services, caches, Testcontainers, path filters, `concurrency`), branch protection | A failing test blocks the merge |
| Thu | JFrog setup | Repos (Docker local/remote/virtual, Helm, Maven, npm), GitHub OIDC integration, `.mvn/settings.xml`, `.npmrc` | CI resolves all dependencies through JFrog |
| Fri | Push images | `.github/workflows/cd-test.yml` part 1: Buildx with GHA cache, push versioned snapshot tags (version.txt + run number) for changed services only, `jf rt build-publish`, Trivy gate | Each merge produces a new numbered image for every changed service, with build info |
| Sat | Registry hygiene | Cleanup policy (last 10 snapshots per service, all releases), image promotion dry run. *Stretch:* SBOM generation | Storage under the free-tier limit |
| Sun | Review | Trace one commit: PR → CI → image layers in JFrog | Trace in the learning log |

### Week 10 (1 – 7 Feb): Kubernetes fundamentals on kind

By Sunday: all of ClaimPulse runs on a kind cluster inside your dev container, from raw YAML you wrote.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | First Deployment | `kind-config.yaml`, `k8s/sandbox/user-deployment.yaml`, `user-service.yaml`, `user-configmap.yaml`, `jwt-secret.yaml` | `kubectl port-forward` reaches user-service |
| Tue | Probes, resources, debugging | Liveness/readiness/startup probes, requests and limits; practise `describe`, `logs`, `exec`, `events` | You diagnose 3 deliberately broken pods |
| Wed | Stateful parts | CloudNativePG `Cluster` (4 databases), Strimzi `Kafka` (single node), Redis | Data services healthy in their namespace |
| Thu | All services + routing | Remaining Deployments/Services; Gateway API `Gateway` + `HTTPRoute`s (`/` → web, `/api` → gateway) | App works in the browser through the cluster |
| Fri | Secrets + registry | JFrog `imagePullSecret`, JWT signing key Secret mounted only into user-service | Images pulled from JFrog, not loaded by hand |
| Sat | Break it | Kill pods during a login and a status change; watch retries and the circuit breaker | Write-up of what Kubernetes healed and what it didn't |
| Sun | Review | Draw how a request travels from browser to pod | Diagram committed |

### Week 11 (8 – 14 Feb): Helm and production readiness

By Sunday: one `helm install` brings up everything, with autoscaling, safe rollouts and in-cluster observability.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | Chart skeleton | `charts/claimpulse/Chart.yaml`, `values.yaml`, `templates/_helpers.tpl` | `helm template` renders valid YAML |
| Tue | Subcharts + values | One subchart per service, `values-local.yaml` | `helm install` replaces all your raw YAML |
| Wed | Safe operations | HPA (metrics-server), PodDisruptionBudget, rolling updates with `maxUnavailable: 0`, `preStop` + graceful shutdown | Killing pods during a load test causes no failed requests |
| Thu | Observability in-cluster | kube-prometheus-stack, Loki, Tempo via Helm; `ServiceMonitor`s; your dashboards imported | Same Grafana dashboards as in phase 1 |
| Fri | Chart in CI | `helm lint` + package + push to JFrog `helm-local` in `cd-test.yml` | Chart versioned in JFrog per commit. Stretch: install the chart in a kind cluster inside a CI job and run e2e tests on every PR |
| Sat | Environment values | `values-test.yaml`, `values-preprod.yaml`, `values-prod.yaml`. *Stretch:* NetworkPolicies | Diff between environments is only values |
| Sun | Review | Learning log | Committed |

### Week 12 (15 – 21 Feb): AWS test and pre-prod

By Sunday: merges deploy to test automatically; a release candidate reaches pre-prod after your approval and passes end-to-end tests.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | AWS + k3s host | Budget alerts, IAM user, security group, EC2 instance (\~16GB RAM) with k3s, Session Manager access | `kubectl get nodes` works |
| Tue | Cluster bootstrap | Self-hosted runner as a service (label `k3s`), namespaces `claimpulse-test` and `claimpulse-preprod`, operators, pull secrets | A workflow job runs on your instance |
| Wed | Deploy to test | `cd-test.yml` part 2: `helm upgrade --install` with `values-test.yaml` + SHA, smoke tests | Merge to `main` → test updated, no manual steps |
| Thu | Pre-prod release path | `.github/workflows/release.yml`: on `vX.Y.Z-rc.N`, promote images in JFrog, Environment `preprod` approval, deploy by digest | `v0.9.0-rc.1` runs in pre-prod with 2 replicas each |
| Fri | Pre-prod quality gates | `e2e/` Playwright tests (register, login, search, status change), `load/smoke.js` (k6) | A failing e2e test blocks the release |
| Sat | Rollback | `.github/workflows/rollback.yml` (`helm rollback`); ship a broken rc on purpose and roll back | Rollback takes one workflow run |
| Sun | Review + cost | Stop the instance; check Cost Explorer | Spend noted |

### Week 13 (22 – 28 Feb): prod on EKS and finishing

By Sunday: v1.0.0 runs in prod on EKS, documented and demoed, and the expensive parts are torn down.

| Day | Focus | Files you type | Done when |
| --- | --- | --- | --- |
| Mon | EKS cluster | `infra/eks/cluster.yaml` (eksctl) or `infra/terraform/` (*stretch*), managed node group of 2, AWS Load Balancer Controller, GitHub OIDC role | `kubectl get nodes` shows 2 nodes |
| Tue | Prod data | RDS PostgreSQL with 4 databases, security groups, `values-prod.yaml` pointing at RDS; Kafka and Redis in-cluster; prod JWT key | Flyway migrations applied to RDS |
| Wed | Prod release path | `release.yml` prod job: tag `vX.Y.Z` → Environment `prod` approval → same digest as pre-prod → smoke tests | A dry-run release succeeds |
| Thu | Release v1.0.0 | Full path: PR → test → rc → pre-prod → approval → prod. Alerts for 5xx rate, login failure spikes and an open circuit | v1.0.0 live on the load balancer URL |
| Fri | Hardening + docs | Dependabot, actions pinned to SHAs, `README.md`, `docs/architecture.md`, `docs/runbook.md` (deploy, rollback, rotate the JWT key) | Docs merged |
| Sat | Demo + teardown | Demo video, LinkedIn or blog post; delete EKS + RDS; stop the k3s instance | Bill checked, nothing left running |
| Sun | Retrospective | What was hard, what to keep; plan phase 3 (AWS CodePipeline, Argo CD) | Retro in the log |

## How we work each day

Start each session by telling me the day code (for example "W3D5"), what you finished last time, and any errors. I reply with that day's reference pack, and you type it.

**What a day's reference pack contains**

1. **Concept in 5 minutes:** what the day's pattern is and why companies use it.
2. **Configuration steps:** commands, dependencies, and YAML/properties changes, in order.
3. **Reference code:** every file on that day's list, complete and commented where it matters.
4. **Verify:** commands or clicks that prove it works (curl, test run, Grafana panel, `kubectl` output).
5. **Break it:** one deliberate failure to cause and fix, such as stopping Redis, flooding the API, or killing a pod.
6. **Interview angle:** 2–3 questions this day's work prepares you to answer.

**Your daily loop (about 90 minutes)**

1. 10 min: read the concept, then say back in two lines what you're building and why.
2. 60 min: type the files yourself. Rename things and add your own comments. Ask me when stuck for more than 15 minutes.
3. 10 min: verify, commit, push.
4. 10 min: add 3–5 lines to `docs/learning-log.md`: what you learned, what broke, how you fixed it.

**Repo conventions from day 1**

- Monorepo: `services/` (gateway, user, claims, eligibility, audit), `web/`, `infra/`, `charts/`, `.github/workflows/`, `docs/`.
- Short feature branches → PR → squash-merge to `main`, even working alone. From week 5, CI must pass before merging.
- Conventional commits (`feat:`, `fix:`, `ci:`, `chore:`, `docs:`), so release notes write themselves.
- Image tags: a versioned snapshot (0.x.y-snapshot.N) on every merge, a release version (0.x.y) when tagged. Never deploy `latest`.

**Definition of done for the whole project**

- [ ] Analysts and supervisors can log in, work the queue, change statuses, and see live notifications.
- [ ] With the payer service failing, ClaimPulse keeps working and shows "eligibility pending".
- [ ] One trace in Grafana follows a request across all four services and Kafka.
- [ ] A merge to `main` reaches test with no manual steps.
- [ ] A release candidate reaches pre-prod after approval and passes e2e tests.
- [ ] The same image digest reaches prod on EKS after approval; rollback takes one workflow run.
- [ ] No long-lived AWS or JFrog keys are stored in GitHub.
- [ ] README, architecture diagrams and a runbook are in the repo.
- [ ] EKS and RDS are deleted and the bill is checked.
