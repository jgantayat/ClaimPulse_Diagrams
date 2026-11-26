# 07 · Events: transactional outbox, Kafka, audit and live notifications

**What this shows:** how a change in one service reaches others reliably, without distributed transactions, and how audit-service turns events into an audit trail and live browser notifications.

## 7.1 Why an outbox (the "dual write" problem)

```mermaid
flowchart LR
    subgraph bad["Without outbox: two separate writes"]
        b1["Update claim in DB"] --> b2["Publish to Kafka"]
        b2 -.->|"app crashes between them"| b3["DB says APPROVED,<br/>nobody was told"]
    end
    subgraph good["With outbox: one transaction"]
        g1["Update claim"] --> g2["Insert outbox_event"]
        g2 --> g3["COMMIT both together"]
        g3 --> g4["Poller publishes later<br/>retries until Kafka accepts"]
    end
```

## 7.2 Outbox publisher loop

```mermaid
flowchart TD
    tick(["@Scheduled every 1 s"]) --> fetch["SELECT ... FROM outbox_event<br/>WHERE published_at IS NULL<br/>ORDER BY created_at LIMIT 100<br/>FOR UPDATE SKIP LOCKED"]
    fetch --> any{"Rows found?"}
    any -->|"no"| done(["Wait for next tick"])
    any -->|"yes"| send["Send each to Kafka<br/>key = aggregate_id (keeps order per claim)<br/>headers: eventId, eventType, traceparent"]
    send --> ack{"Broker acknowledged?<br/>acks=all, idempotent producer"}
    ack -->|"yes"| mark["UPDATE published_at = now()"]
    ack -->|"no"| keep["Leave row unpublished<br/>it is retried next tick"]
    mark --> done
    keep --> done
    clean(["Nightly job"]) --> del["Delete rows published > 7 days ago"]
```

`FOR UPDATE SKIP LOCKED` lets two replicas of claims-service run the poller without sending the same row twice. Delivery is **at least once**, so consumers must handle duplicates (7.4).

## 7.3 Event contract

```json
{
  "eventId": "9b2f8c1e-5b1a-4d47-9a52-1f0f6b2f3c11",
  "eventType": "ClaimStatusChanged",
  "eventVersion": 1,
  "occurredAt": "2027-01-12T10:41:07Z",
  "aggregateId": "0f3c9a10-...",
  "actor": { "userId": "u-123", "name": "Jay" },
  "data": { "claimNo": "CLM-104233", "from": "IN_REVIEW", "to": "APPROVED", "reason": null }
}
```

| Topic | Key | Producer | Consumers | Partitions (dev) |
| --- | --- | --- | --- | --- |
| `users.changed` | userPublicId | user-service | claims-service (user_ref), audit-service | 3 |
| `claims.status-changed` | claim publicId | claims-service | audit-service | 3 |
| `*.DLT` | same | Spring Kafka error handler | you, manually | 1 |

## 7.4 Idempotent consumer with retries and a dead-letter topic

```mermaid
sequenceDiagram
    autonumber
    participant K as Kafka claims.status-changed
    participant L as audit-service listener
    participant DB as audit_db
    participant S as SSE hub
    participant D as claims.status-changed.DLT

    K->>L: Deliver event (eventId E1)
    L->>DB: INSERT processed_event(E1) ... ON CONFLICT DO NOTHING
    alt Row inserted (first time)
        L->>DB: INSERT audit_entry (same transaction)
        L->>L: COMMIT
        L->>S: Push notification to the claim's assignee and supervisors
        L-->>K: Commit offset
    else Conflict (duplicate delivery)
        L-->>K: Skip, commit offset
    end

    Note over K,D: A poison event (bad JSON or a bug)
    K->>L: Deliver event E2
    L->>L: Fails, retry 1, retry 2, retry 3 (backoff 1 s, 2 s, 4 s)
    L->>D: DefaultErrorHandler sends E2 to the DLT with the exception in headers
    L-->>K: Commit offset, keep consuming
```

## 7.5 Event-carried state transfer: the user_ref read model

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin (browser)
    participant U as user-service
    participant K as Kafka users.changed
    participant C as claims-service
    participant CDB as claims_db.user_ref

    A->>U: Change Priya's role to SUPERVISOR
    U->>U: Update user + outbox UserRoleChanged (one transaction)
    U--)K: Poller publishes
    K->>C: UserEventListener receives
    C->>CDB: UPSERT user_ref (name, roles, active, updated_at)<br/>ignore if event is older than stored updated_at
    Note over C,CDB: Assignee pickers and claim screens now read names<br/>from claims_db only. No call to user-service.
```

## 7.6 Live notifications over Server-Sent Events

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (NotificationsState)
    participant G as gateway
    participant AU as audit-service
    participant K as Kafka

    B->>G: GET /api/v1/notifications/stream<br/>Accept: text/event-stream, Bearer JWT
    G->>AU: Route (long-lived connection)
    AU->>AU: Register emitter for this userId
    AU-->>B: event: ping (every 25 s keep-alive)
    K->>AU: ClaimStatusChanged for a claim assigned to this user
    AU-->>B: event: claim-status { claimNo, to, actor }
    B->>B: Dispatch NotificationReceived, bell shows 1
    Note over B,AU: Connection drops (deploy, network)
    B->>B: EventSource reconnects with backoff, sends Last-Event-ID
    B->>G: GET /stream again
```
