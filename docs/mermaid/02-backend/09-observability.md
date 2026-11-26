# 09 · Observability: logs, metrics and traces

**What this shows:** how one request becomes a trace you can follow across all services, with matching logs and metrics, and where each signal ends up.

## 9.1 Signal pipeline

```mermaid
flowchart LR
    subgraph apps["Every Spring Boot service"]
        log["Structured JSON logs<br/>traceId, spanId, userId, correlationId<br/>never PHI"]
        met["Micrometer metrics<br/>HTTP, JVM, DB pool, Kafka,<br/>Resilience4j, custom counters"]
        tr["OpenTelemetry tracing<br/>spans for HTTP, JDBC, Kafka"]
    end

    subgraph local["Phase 1 · dev container"]
        lgtm["grafana/otel-lgtm<br/>one container"]
    end

    subgraph k8s["Phase 2 · Kubernetes"]
        prom["Prometheus<br/>(kube-prometheus-stack)"]
        loki["Loki"]
        tempo["Tempo"]
        am["Alertmanager"]
    end

    graf["Grafana dashboards<br/>logs to traces to metrics links"]

    log -->|"OTLP"| lgtm
    met -->|"OTLP"| lgtm
    tr -->|"OTLP"| lgtm
    lgtm --> graf

    met -->|"/actuator/prometheus<br/>ServiceMonitor scrape"| prom
    log -->|"stdout, collected per pod"| loki
    tr -->|"OTLP"| tempo
    prom --> am
    prom & loki & tempo --> graf
```

## 9.2 One trace across the whole system

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant G as gateway
    participant C as claims-service
    participant E as eligibility-service
    participant K as Kafka
    participant A as audit-service

    B->>G: POST /claims  (X-Correlation-Id: c-77)
    Note over G: span 1 · traceId T1 starts
    G->>C: traceparent: T1-span1
    Note over C: span 2 · HTTP server, span 3 · JDBC insert
    C->>E: traceparent: T1-span2
    Note over E: span 4 · eligibility check
    E-->>C: 200
    C--)K: outbox event, header traceparent: T1
    K--)A: consume
    Note over A: span 5 · Kafka consumer, span 6 · JDBC audit insert
    Note over B,A: In Grafana Tempo, search traceId T1 to see all 6 spans.<br/>Click a span to open its logs in Loki (same traceId).
```

## 9.3 Example log line

```json
{"@timestamp":"2027-01-18T09:12:44.311Z","level":"INFO","service":"claims-service",
 "traceId":"4bf92f3577b34da6a3ce929d0e0e4736","spanId":"00f067aa0ba902b7",
 "correlationId":"c-77","userId":"u-123","event":"claim.status.changed",
 "claimNo":"CLM-104233","from":"IN_REVIEW","to":"APPROVED","durationMs":42}
```

Member names, dates of birth and member IDs never appear in logs. Use claim numbers and internal IDs.

## 9.4 What to watch and alert on

| Signal | Metric | Alert when |
| --- | --- | --- |
| Error rate | `http_server_requests_seconds_count{status=~"5.."}` | over 2% for 5 min |
| Latency | p95 of `http_server_requests_seconds` | over 800 ms for 10 min |
| Payer health | `resilience4j_circuitbreaker_state{name="eligibility"}` | OPEN for over 5 min |
| Security | `auth_login_failures_total` rate | sudden spike (possible brute force) |
| Events | Kafka consumer lag, DLT message count | lag growing, any DLT message |
| Business | `claims_status_changes_total` | drops to zero during working hours |
| Health | Actuator readiness | pod not ready for 2 min |
