# 04 · Inside a service: the request lifecycle (claims-service)

**What this shows:** the layers of a ClaimPulse service and everything a request passes through, from the gateway filters to the database and back. user-service, eligibility-service and audit-service use the same layout.

## 4.1 Layers (light hexagonal architecture)

```mermaid
flowchart TB
    subgraph api["api · the outside world"]
        ctl["Controllers<br/>ClaimController, SavedViewController"]
        dto["Request / response DTOs (records)<br/>Bean Validation annotations"]
        adv["GlobalExceptionHandler<br/>RFC 9457 ProblemDetail"]
        map["MapStruct mappers"]
    end

    subgraph app["application · use cases"]
        svc["ClaimWorkflowService<br/>ClaimSearchService<br/>EligibilityService"]
        tx["@Transactional boundaries"]
        ports["Ports (interfaces)<br/>EligibilityPort, EventPublisherPort"]
    end

    subgraph domain["domain · pure business rules, no Spring"]
        ent["Claim, ClaimLine, Member, Payer"]
        sm["ClaimStatus state machine"]
        ev["Domain events<br/>ClaimStatusChanged"]
    end

    subgraph infra["infrastructure · adapters"]
        repo["JPA repositories + Specifications"]
        client["EligibilityClient<br/>HTTP Interface + Resilience4j"]
        outbox["OutboxWriter / OutboxPublisher"]
        cache["Redis cache config"]
        kafkaIn["UserEventListener<br/>users.changed"]
        sec["SecurityConfig<br/>JwtRoleConverter"]
    end

    ctl --> dto
    ctl --> svc
    ctl --> map
    adv -.-> ctl
    svc --> ent
    svc --> sm
    svc --> ports
    ports -. implemented by .-> client
    ports -. implemented by .-> outbox
    svc --> repo
    repo --> db[("claims_db")]
    outbox --> db
    client --> es["eligibility-service"]
    kafkaIn --> repo
```

**Dependency rule:** arrows point inward. The domain knows nothing about HTTP, JPA annotations aside, Kafka or Redis. Infrastructure implements the ports the application defines, so you can swap Kafka or the HTTP client without touching business rules.

## 4.2 What happens to one request

```mermaid
flowchart TD
    in(["HTTP request from the browser"]) --> g1

    subgraph gw["gateway filter chain"]
        g1["CorrelationIdFilter<br/>reuse or create X-Correlation-Id"] --> g2["JWT verification<br/>signature, exp, iss"]
        g2 --> g3["RequestRateLimiter<br/>Redis token bucket per user"]
        g3 --> g4["Route by path<br/>/api/v1/claims/** to claims-service"]
    end

    g4 --> s1

    subgraph svc["claims-service"]
        s1["Servlet filters<br/>tracing span, MDC: traceId, userId"] --> s2["Spring Security<br/>resource server re-verifies the JWT"]
        s2 --> s3["IdempotencyFilter<br/>POST with Idempotency-Key?"]
        s3 --> s4["Controller<br/>@Valid request DTO"]
        s4 --> s5["@PreAuthorize<br/>role and ownership check"]
        s5 --> s6["Application service<br/>@Transactional"]
        s6 --> s7["Domain<br/>state machine rules"]
        s7 --> s8["Repository<br/>@Version optimistic lock"]
        s8 --> s9["OutboxWriter<br/>same transaction"]
        s9 --> s10["Map entity to response DTO"]
    end

    s10 --> out(["200 / 201 response<br/>X-Correlation-Id echoed"])

    g2 -->|"bad token"| e401["401"]
    g3 -->|"too many requests"| e429["429 + Retry-After"]
    s2 -->|"bad token"| e401
    s4 -->|"invalid input"| e400["400 ProblemDetail<br/>field errors listed"]
    s5 -->|"wrong role"| e403["403 ProblemDetail"]
    s7 -->|"illegal transition"| e422["422 ProblemDetail"]
    s8 -->|"stale version"| e409["409 ProblemDetail<br/>reload and retry"]
```

## 4.3 Error contract (same in every service)

Every error leaves `GlobalExceptionHandler` as an RFC 9457 `ProblemDetail`:

```json
{
  "type": "https://claimpulse.dev/problems/illegal-status-transition",
  "title": "Illegal status transition",
  "status": 422,
  "detail": "A claim in DRAFT cannot move to APPROVED.",
  "instance": "/api/v1/claims/0f3c.../status",
  "correlationId": "7d1e...",
  "errors": []
}
```

| Exception | HTTP | When |
| --- | --- | --- |
| `MethodArgumentNotValidException` | 400 | Bean Validation failed (lists each field) |
| `AuthenticationException` | 401 | Missing, bad or expired token |
| `AccessDeniedException` | 403 | Role or ownership check failed |
| `NotFoundException` | 404 | Unknown claim / user |
| `ObjectOptimisticLockingFailureException` | 409 | Someone else changed the record first |
| `DuplicateResourceException` | 409 | Unique constraint, e.g. email |
| `IllegalTransitionException` | 422 | State machine rejected the move |
| `CallNotPermittedException` | 503 (only where no fallback exists) | Circuit breaker open |
| Anything else | 500 | Logged with the correlation ID, no stack trace in the response |
