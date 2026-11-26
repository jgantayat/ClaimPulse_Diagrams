# 05 · Claim lifecycle state machine

**What this shows:** every status a claim can have and the only moves allowed between them. The rules live in the domain layer (`ClaimStatus`), never in the UI, so the API rejects illegal moves even if someone calls it directly.

```mermaid
stateDiagram-v2
    [*] --> DRAFT : analyst starts the wizard
    DRAFT --> SUBMITTED : submit (Idempotency-Key)
    DRAFT --> [*] : discard draft

    SUBMITTED --> ELIGIBILITY_CHECK : automatic
    ELIGIBILITY_CHECK --> IN_REVIEW : payer confirms coverage
    ELIGIBILITY_CHECK --> DENIED : payer says not covered
    ELIGIBILITY_CHECK --> ELIGIBILITY_PENDING : payer unavailable (fallback)
    ELIGIBILITY_PENDING --> ELIGIBILITY_CHECK : re-check job, every 5 min

    IN_REVIEW --> APPROVED : analyst approves (supervisor if above threshold)
    IN_REVIEW --> DENIED : analyst denies with a reason
    IN_REVIEW --> PENDING_INFO : information missing
    PENDING_INFO --> IN_REVIEW : information received

    APPROVED --> PAID : payment posted
    PAID --> [*]
    DENIED --> [*]
```

## What every transition does

```mermaid
flowchart LR
    a["Request:<br/>change status"] --> b{"Allowed by<br/>state machine?"}
    b -->|"no"| x["422 IllegalTransition"]
    b -->|"yes"| c{"Role allowed?<br/>e.g. approvals above<br/>threshold need SUPERVISOR"}
    c -->|"no"| y["403"]
    c -->|"yes"| d["In ONE transaction:<br/>1. update claim, version + 1<br/>2. insert claim_status_history<br/>3. insert outbox_event ClaimStatusChanged"]
    d --> e["Commit"]
    e --> f["Outbox poller publishes to Kafka"]
    f --> g["audit-service writes the audit entry<br/>and notifies open browsers"]
```

## Allowed transitions table

| From | To | Who | Extra rule |
| --- | --- | --- | --- |
| DRAFT | SUBMITTED | Analyst | All required fields present |
| SUBMITTED | ELIGIBILITY_CHECK | System | Immediately after submit |
| ELIGIBILITY_CHECK | IN_REVIEW / DENIED / ELIGIBILITY_PENDING | System | Depends on the payer response or fallback |
| ELIGIBILITY_PENDING | ELIGIBILITY_CHECK | System | Scheduled re-check |
| IN_REVIEW | APPROVED | Analyst, Supervisor | Supervisor required above the amount threshold |
| IN_REVIEW | DENIED | Analyst, Supervisor | Reason code required |
| IN_REVIEW | PENDING_INFO | Analyst, Supervisor | Note required |
| PENDING_INFO | IN_REVIEW | Analyst | – |
| APPROVED | PAID | System | Payment posted |
