# 06 · Fault tolerance: calling the flaky payer (eligibility)

**What this shows:** how claims-service protects itself when eligibility-service (standing in for an external insurance system) is slow or down. Resilience4j wraps the call in five layers, and a fallback keeps the claim moving.

## 6.1 The protection layers, outside to inside

```mermaid
flowchart LR
    caller["EligibilityService.check(claim)"] --> bh

    subgraph r4j["Resilience4j decorators (order matters)"]
        bh["Bulkhead<br/>max 20 concurrent calls<br/>reject extra immediately"] --> tl["TimeLimiter<br/>give up after 2 s"]
        tl --> cb["CircuitBreaker<br/>sliding window 20 calls<br/>open at 50% failures<br/>stay open 30 s"]
        cb --> rt["Retry<br/>3 attempts<br/>backoff 200 ms x2 + jitter<br/>only on 5xx / timeout / IO"]
    end

    rt --> http["EligibilityClient<br/>HTTP Interface<br/>connect 500 ms, read 1.5 s<br/>forwards user JWT + trace headers"]
    http --> es["eligibility-service<br/>(chaos: latency + error rate)"]

    bh -->|"bulkhead full"| fb
    tl -->|"timeout"| fb
    cb -->|"open: CallNotPermitted"| fb
    rt -->|"all attempts failed"| fb
    fb["Fallback<br/>status = ELIGIBILITY_PENDING<br/>enqueue re-check"]
```

**Why this order:** the bulkhead stops a pile-up of threads first; the time limiter caps total waiting; the circuit breaker counts the outcome of the whole retried call; retries only happen while the circuit is closed. 4xx responses (for example "member not found") are business answers, so they are **never** retried and **don't** count as failures.

## 6.2 Circuit breaker states

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN : failure rate >= 50% over the last 20 calls<br/>or slow calls >= 50%
    OPEN --> HALF_OPEN : after 30 s wait
    HALF_OPEN --> CLOSED : 5 trial calls mostly succeed
    HALF_OPEN --> OPEN : trial calls fail
    note right of OPEN
        Calls are rejected instantly.
        The fallback runs. No load reaches the payer,
        giving it time to recover.
    end note
```

## 6.3 Three scenarios in one picture

```mermaid
sequenceDiagram
    autonumber
    participant C as claims-service
    participant R as Resilience4j
    participant E as eligibility-service
    participant DB as claims_db
    participant J as EligibilityRecheckJob

    Note over C,E: Scenario A · healthy payer
    C->>R: check(claim)
    R->>E: POST /eligibility/checks
    E-->>R: 200 COVERED
    R-->>C: COVERED
    C->>DB: status IN_REVIEW

    Note over C,E: Scenario B · one blip, retry saves it
    C->>R: check(claim)
    R->>E: attempt 1
    E-->>R: 503
    R->>R: wait 200 ms + jitter
    R->>E: attempt 2
    E-->>R: 200 COVERED
    R-->>C: COVERED

    Note over C,E: Scenario C · payer down, circuit opens
    C->>R: check(claim)
    R->>E: attempts 1 to 3 time out
    R->>R: failure rate crosses 50%, circuit OPEN
    R-->>C: fallback()
    C->>DB: status ELIGIBILITY_PENDING, add to recheck queue
    C-->>C: Analyst sees "payer unavailable, will retry automatically"

    loop every 5 minutes
        J->>R: re-check pending claims (small batch)
        alt circuit still OPEN
            R-->>J: rejected instantly, try next run
        else payer back (HALF_OPEN then CLOSED)
            R->>E: trial calls
            E-->>R: 200
            J->>DB: status IN_REVIEW or DENIED
        end
    end
```

## 6.4 Config sketch (`application.yml`)

```yaml
resilience4j:
  circuitbreaker.instances.eligibility:
    sliding-window-size: 20
    failure-rate-threshold: 50
    slow-call-duration-threshold: 1500ms
    slow-call-rate-threshold: 50
    wait-duration-in-open-state: 30s
    permitted-number-of-calls-in-half-open-state: 5
    ignore-exceptions: [com.claimpulse.claims.infrastructure.PayerBusinessException]
  retry.instances.eligibility:
    max-attempts: 3
    wait-duration: 200ms
    enable-exponential-backoff: true
    exponential-backoff-multiplier: 2
    enable-randomized-wait: true
  timelimiter.instances.eligibility.timeout-duration: 2s
  bulkhead.instances.eligibility.max-concurrent-calls: 20
```

## How you'll see it working

- `GET /actuator/circuitbreakers` shows the state; Grafana panel "Eligibility circuit" shows CLOSED / OPEN / HALF_OPEN over time.
- Flip `ChaosSettings` on eligibility-service (50% errors, 3 s latency) and watch claims switch to ELIGIBILITY_PENDING instead of failing.
