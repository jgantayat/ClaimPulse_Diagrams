# ClaimPulse · Architecture and flow diagrams

Reference diagrams for **ClaimPulse**, a healthcare claims platform made of five Spring Boot microservices, an Angular 22 + NgXs frontend, PostgreSQL, Redis and Kafka, delivered through GitHub Actions and JFrog to Kubernetes in three environments (test, pre-prod, prod).

Every diagram is written in [Mermaid](https://mermaid.js.org/), so GitHub renders it as a picture right inside the Markdown file, and you can still edit it as text. Rendered SVG copies are in [`svg/`](svg/) for slides or offline viewing.

## Index

### 1 · Overview
| # | File | What it explains |
| --- | --- | --- |
| 01 | [System context](01-overview/01-system-context.md) | Every building block and who talks to whom |
| 02 | [Microservice communication](01-overview/02-microservices-communication.md) | REST vs Kafka traffic, and one action traced end to end |

### 2 · Backend (services and best practices)
| # | File | What it explains |
| --- | --- | --- |
| 03 | [Authentication and authorization](02-backend/03-authentication-flow.md) | Register, login + lockout, refresh-token rotation, JWKS verification, logout |
| 04 | [Request lifecycle inside a service](02-backend/04-claims-service-request-lifecycle.md) | Layers, filter chain, validation, security, error contract |
| 05 | [Claim lifecycle state machine](02-backend/05-claim-lifecycle-state-machine.md) | Allowed status moves and what each transition does |
| 06 | [Fault tolerance (eligibility)](02-backend/06-resilience-eligibility.md) | Bulkhead, time limiter, circuit breaker, retry, fallback, re-check job |
| 07 | [Events, outbox, audit, notifications](02-backend/07-events-outbox-audit-notifications.md) | Transactional outbox, idempotent consumer, DLT, read model, SSE |
| 08 | [Caching, idempotency, locking, rate limiting](02-backend/08-caching-idempotency-locking-ratelimit.md) | Cache-aside, Idempotency-Key, optimistic locking, token bucket |
| 09 | [Observability](02-backend/09-observability.md) | Logs, metrics, traces, one trace across all services, alerts |

### 3 · Frontend
| # | File | What it explains |
| --- | --- | --- |
| 10 | [Frontend architecture](03-frontend/10-frontend-architecture.md) | Layouts, lazy routes, guards, NgXs store map, one action round trip |
| 11 | [User flows](03-frontend/11-frontend-user-flows.md) | Journey per role, landing page sections, wizard, status change |
| 12 | [Frontend ↔ backend communication](03-frontend/12-frontend-backend-communication.md) | Network path, interceptors, silent refresh, AG Grid paging, API list |

### 4 · Data
| # | File | What it explains |
| --- | --- | --- |
| 13 | [Database design](04-database/13-database-design.md) | Database per service, ER diagrams, Flyway migrations, conventions |

### 5 · Development environment
| # | File | What it explains |
| --- | --- | --- |
| 14 | [Dev container](05-dev-environment/14-dev-container.md) | Laptop, dev container, Compose services, Docker-in-Docker, kind |

### 6 · Pipelines and environments
| # | File | What it explains |
| --- | --- | --- |
| 15 | [Pipeline overview](06-pipelines/15-pipeline-overview.md) | Commit to prod across all environments, environment matrix, OIDC |
| 16 | [CI on pull requests](06-pipelines/16-ci-pull-request.md) | Checks that gate every merge, branch protection |
| 17 | [CD to TEST](06-pipelines/17-cd-test-environment.md) | Snapshot image per change, JFrog, Helm deploy, smoke tests |
| 18 | [Release to PRE-PROD](06-pipelines/18-release-preprod.md) | Promotion without rebuild, approval, e2e and load gates |
| 19 | [Release to PROD + rollback](06-pipelines/19-release-prod-and-rollback.md) | EKS release by digest, zero-downtime rollout, rollback |
| 20 | [Versioning and promotion](06-pipelines/20-versioning-and-promotion.md) | Git history to versions, life of one image, tag rules |
| 21 | [Kubernetes topology](06-pipelines/21-kubernetes-topology.md) | What runs where in test, pre-prod and prod |

## Suggested reading order

New to the project: 01 → 02 → 03 → 04 → 10 → 12 → 15. Then dip into the rest as you build each part.

## Legend

| Shape | Meaning |
| --- | --- |
| Rectangle | Service, component or step |
| Cylinder | Database or cache |
| Hexagon | Kafka topic / message broker |
| Diamond | Decision or approval gate |
| Rounded box | Start / end of a flow |
| Solid arrow | Synchronous call or main path |
| Dotted arrow | Asynchronous, cached, or optional path |

## Editing the diagrams

- Edit the Mermaid block in any `.md` file; GitHub re-renders it on push.
- Live editor for trying changes: <https://mermaid.live>.
- To regenerate the SVGs locally:

```bash
npm i -g @mermaid-js/mermaid-cli
for f in $(find . -name '*.md' -not -name README.md); do
  mmdc -i "$f" -o "svg/$(basename "$f" .md).md" -e svg
done
```

## Conventions used in the diagrams

| Item | Value |
| --- | --- |
| Services and dev ports | gateway 8080 · user 8081 · claims 8082 · eligibility 8083 · audit 8084 · web 4200 (dev) |
| API prefix | `/api/v1/...` |
| Kafka topics | `users.changed`, `claims.status-changed`, dead letters `*.DLT` |
| Image tags | `X.Y.Z-snapshot.N` on every merge, `X.Y.Z-rc.N` for pre-prod, `X.Y.Z` for prod |
| Environments | test and pre-prod on k3s (EC2), prod on Amazon EKS with RDS |

All data in ClaimPulse is synthetic. No real patient information is used anywhere.
