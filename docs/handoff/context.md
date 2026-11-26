# Context and decisions so far

Written at the end of the planning session (26 Nov 2026) so any Claude session (claude.ai, Claude Code in VS Code) can continue without re-asking. The detailed plan is [`../plan/claimpulse-roadmap.md`](../plan/claimpulse-roadmap.md).

## Goal

Jay wants hands-on depth in delivery: Dockerfiles, JFrog Artifactory, GitHub Actions pipelines, Kubernetes, and deployments to test, pre-prod and prod on AWS. He also wants a meaningful, real-world, data-heavy application that shows off Angular (AG Grid) and backend best practices. He codes everything himself from daily reference code.

## Timeline

13 weeks, **Mon 30 Nov 2026 → Sun 28 Feb 2027**, about 15 hours a week around a full-time job.

- **Phase 1 (weeks 1–8):** build the app inside a dev container. Gate: v0.1.0 running end to end.
- **Phase 2 (weeks 9–13):** images, CI, JFrog, Kubernetes (kind → Helm), test + pre-prod on k3s (EC2), prod on EKS. Gate: v1.0.0 in prod, then teardown.
- Phase 3 (later, optional): move pipelines to AWS CodePipeline/CodeBuild; Argo CD.

## Decisions, in the order they were made

| # | Decision | Why |
| --- | --- | --- |
| 1 | App = **ClaimPulse**, a healthcare claims console | Matches Jay's billing/claims domain experience; data-heavy, good for AG Grid |
| 2 | **Microservices**: gateway, user, claims, eligibility, audit; DB per service | Practise real service-to-service problems; eligibility-service is a deliberately flaky payer so the circuit breaker has something to protect against |
| 3 | **Own user-service** for auth (BCrypt, RS256 JWT 15 min, rotating refresh tokens in HttpOnly cookie, JWKS) instead of Keycloak | Jay asked for it; teaches what Keycloak/Okta/Cognito do |
| 4 | Backend patterns: Resilience4j (timeout, retry, circuit breaker, bulkhead, fallback), Redis cache-aside, idempotency keys, optimistic locking, transactional outbox + Kafka, idempotent consumers + DLT, event-carried state transfer (`user_ref`), RFC 9457 errors, OpenTelemetry/Prometheus/Loki/Tempo | "Real-world application with all best practices" |
| 5 | Frontend: Angular 22, **NgXs** (Jay's choice), Angular Material, AG Grid Community 36, AG Charts | PrimeNG 22 dropped the MIT licence; Material + AG Grid are free |
| 6 | **Industry-standard landing page** at `/`, prerendered, Lighthouse 90+, no fake testimonials or compliance claims | Jay's requirement |
| 7 | **Dev container** from day 1 (Compose-based: workspace + Postgres + Redis + Kafka + otel-lgtm; Docker-in-Docker) | Jay wants to learn it and not depend on local installs |
| 8 | **Three environments:** TEST (k3s namespace, auto), PRE-PROD/UAT (k3s namespace, approval), PROD (EKS + RDS, approval) | EKS costs about $73/month per cluster, so only prod gets one, for one week |
| 9 | **A new numbered image on every change:** `X.Y.Z-snapshot.N` per merge, promoted without rebuild to `X.Y.Z-rc.N` and `X.Y.Z`, deployed by digest, tags immutable | Jay's requirement |
| 10 | GitHub alone can't host live environments (Pages is static, runners live ≤ 6 h); GitHub runs pipelines and approvals, AWS hosts | Jay asked |
| 11 | Ingress-nginx is retired (Mar 2026), so routing uses Gateway API (Traefik on k3s, AWS LB Controller on EKS) | Current best practice |
| 12 | Claim status `ELIGIBILITY_PENDING` added (payer down → fallback → scheduled re-check) | Introduced in the diagrams; plan text still describes it as an eligibility flag |
| 13 | Diagrams: Mermaid set done (58 diagrams, `docs/mermaid/`); Archify versions to be generated locally because the cloud session couldn't run downloaded code | Jay wants the SyncTank style |

## Where things live

- Plan (editable doc in claude.ai): "ClaimPulse — DevOps Learning Roadmap (13 Weeks)". A Markdown export is in `docs/plan/`.
- Diagrams: `docs/mermaid/` now, `docs/architecture/` once Archify runs.
- Application code: a separate repo, to be created on week 1, day 1 (`.devcontainer/` first).

## How daily sessions work

Jay sends a day code (e.g. `W1D1`). The reply has: the concept in 5 minutes, configuration steps, complete reference code for that day's files (he types it himself), verify commands, one "break it" exercise, and 2–3 interview questions.
