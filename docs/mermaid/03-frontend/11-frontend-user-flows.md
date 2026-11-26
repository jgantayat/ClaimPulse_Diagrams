# 11 · Frontend user flows (screens and navigation)

**What this shows:** how each type of user moves through the app, from the landing page to their daily work.

## 11.1 Journey map

```mermaid
flowchart TD
    land["Landing page /"] -->|"Get started"| reg["Register"]
    land -->|"Sign in"| login["Login"]
    reg -->|"201 created"| login
    login -->|"success"| role{"Role?"}

    role -->|"ANALYST"| queue["Work queue<br/>default view: my assigned claims"]
    role -->|"SUPERVISOR"| dash["Dashboard<br/>KPIs, SLA breaches"]
    role -->|"ADMIN"| admin["Admin: users"]

    dash --> queue
    queue -->|"click a row"| detail["Claim detail"]
    queue -->|"select rows"| bulk["Bulk assign / status<br/>(supervisor)"]
    queue -->|"New claim"| wiz["New claim wizard"]
    detail -->|"Approve / Deny / Pending info"| detail
    detail -->|"Check eligibility"| elig["Eligibility panel"]
    wiz -->|"Submit"| detail
    admin --> users["Lock / unlock / change role"]
    admin --> refd["Reference data"]
    admin --> audit["Audit log"]

    bell(("Notification bell<br/>on every app screen")) -.-> detail
```

## 11.2 Landing page sections (top to bottom)

```mermaid
flowchart TB
    h["Header: logo · Features · How it works · Security · FAQ · Sign in · Get started"]
    h --> hero["Hero: value proposition · Create account · Sign in · work-queue screenshot"]
    hero --> stats["Live numbers strip<br/>GET /api/v1/public/stats (cached, demo data)"]
    stats --> prob["Problem to solution: backlogs · payer outages · no audit trail"]
    prob --> feat["Feature grid: 6 cards"]
    feat --> how["How it works: Submit, Verify eligibility, Adjudicate and pay"]
    how --> roles["Built for every role: Analyst · Supervisor · Admin tabs"]
    roles --> sec["Security and reliability"]
    sec --> faq["FAQ accordion"]
    faq --> cta["Final call to action band"]
    cta --> foot["Footer: GitHub · docs · Built with · web/API version · environment"]
```

## 11.3 New claim wizard

```mermaid
stateDiagram-v2
    [*] --> Member
    Member --> Provider : member found and covered on service date
    Provider --> ServiceLines : provider NPI valid
    ServiceLines --> Review : at least 1 line, CPT codes valid, totals > 0
    Review --> ServiceLines : edit
    Review --> Submitting : Submit (Idempotency-Key created once)
    Submitting --> Done : 201 created
    Submitting --> Review : 400 errors shown on fields
    Submitting --> Submitting : network error, retry with the SAME key
    Done --> [*] : go to claim detail
    note right of Member
        Draft auto-saved every 10 s,
        so a refresh doesn't lose work.
    end note
```

## 11.4 Status change from claim detail

```mermaid
flowchart LR
    click["Analyst clicks Approve"] --> confirm["Confirm dialog<br/>shows claim no. and amount"]
    confirm -->|"cancel"| stay["Nothing changes"]
    confirm -->|"confirm"| disp["dispatch ChangeStatus"]
    disp --> api["PATCH /claims/{id}/status<br/>with version"]
    api -->|"200"| ok["Badge updates · toast · history timeline grows"]
    api -->|"409"| conf["Conflict banner: changed by someone else · Reload"]
    api -->|"422"| bad["Toast: move not allowed from this status"]
    api -->|"403"| forb["Toast: needs a supervisor above this amount"]
```
