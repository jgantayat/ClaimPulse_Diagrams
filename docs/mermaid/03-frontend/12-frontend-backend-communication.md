# 12 · Frontend ↔ backend communication

**What this shows:** the path every browser request takes, the interceptor chain, silent token refresh, how AG Grid pages through 100k claims, and the live notification stream.

## 12.1 Network path

```mermaid
flowchart LR
    subgraph browser["Browser"]
        ng["Angular app"]
    end
    subgraph edge["Same origin: https://claimpulse.../"]
        nginx["Nginx (web image)<br/>serves /, /app/* static files"]
        route["Ingress / Gateway API route<br/>/api/* to gateway"]
    end
    gw["gateway"]
    svc["user · claims · audit services"]

    ng -->|"GET /, /app/*"| nginx
    ng -->|"XHR /api/v1/*<br/>Bearer JWT + refresh cookie"| route
    route --> gw --> svc
```

Serving the app and the API from **one origin** means the refresh cookie can be `SameSite=Strict` and no CORS is needed in test, pre-prod or prod. (In the dev container, `ng serve` uses a proxy config to get the same effect.)

## 12.2 Interceptor chain (outgoing request, top to bottom)

```mermaid
flowchart TD
    call(["ClaimsApiService.search()"]) --> i1["correlationInterceptor<br/>adds X-Correlation-Id"]
    i1 --> i2["authInterceptor<br/>adds Authorization: Bearer token from AuthState"]
    i2 --> i3["idempotencyInterceptor<br/>adds Idempotency-Key on marked POSTs"]
    i3 --> i4["loadingInterceptor<br/>increments the global spinner counter"]
    i4 --> net(["HTTP to /api/v1/..."])
    net --> resp{"Response"}
    resp -->|"2xx"| okp["Return data"]
    resp -->|"401"| ref["authInterceptor: refresh once, then retry<br/>(see 12.3)"]
    resp -->|"other errors"| err["errorInterceptor<br/>ProblemDetail to friendly snackbar<br/>keeps correlationId for support"]
```

## 12.3 Silent refresh and the 401 retry

```mermaid
sequenceDiagram
    autonumber
    participant C as Component
    participant I as authInterceptor
    participant A as AuthState
    participant G as gateway
    participant U as user-service

    Note over A: Timer fires 60 s before the access token expires
    A->>G: POST /api/v1/auth/refresh (cookie sent automatically)
    G->>U: Forward
    U-->>A: 200 new access token + rotated cookie
    A->>A: patchState(accessToken), reschedule timer

    Note over C,U: If a request still hits an expired token (laptop slept)
    C->>I: GET /api/v1/claims/123
    I->>G: Bearer old token
    G-->>I: 401
    I->>A: dispatch RefreshToken (shared: parallel 401s wait for ONE refresh)
    A->>G: POST /auth/refresh
    alt refresh OK
        G-->>A: new token
        I->>G: Retry GET /claims/123 with the new token
        G-->>C: 200
    else refresh fails
        A->>A: dispatch Logout
        A-->>C: Navigate to /login with returnUrl
    end
```

## 12.4 AG Grid Infinite Row Model ↔ search API

```mermaid
sequenceDiagram
    autonumber
    participant Grid as AG Grid
    participant DS as ClaimsDatasource
    participant WQ as WorkQueueState
    participant API as POST /api/v1/claims/search
    participant DB as claims_db

    Grid->>DS: getRows(startRow 0, endRow 100, sortModel, filterModel)
    DS->>WQ: read quick search + saved view filters
    DS->>API: { startRow, endRow, sortModel, filterModel, quickSearch }
    API->>API: Map filterModel to JPA Specification<br/>whitelist sortable columns
    API->>DB: SELECT ... WHERE ... ORDER BY ... OFFSET 0 LIMIT 100<br/>+ COUNT for lastRow
    DB-->>API: 100 rows, total 100000
    API-->>DS: { rows, lastRow: 100000 }
    DS-->>Grid: successCallback(rows, lastRow)
    Note over Grid,DS: User scrolls: Grid asks for 100-200, 200-300 ...<br/>Blocks are cached, so scrolling back doesn't refetch
    Grid->>DS: Filter changed: purge cache, start again from row 0
```

## 12.5 API surface used by the frontend

| Area | Method + path | Used by |
| --- | --- | --- |
| Auth | `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout` | AuthState |
| Me | `GET /api/v1/users/me` | App shell |
| Users (admin) | `GET /api/v1/users`, `PATCH /api/v1/users/{id}/roles`, `/lock`, `/unlock` | AdminUsersState |
| Claims | `POST /api/v1/claims/search`, `GET /api/v1/claims/{id}`, `POST /api/v1/claims` | Queue, detail, wizard |
| Workflow | `PATCH /api/v1/claims/{id}/status`, `POST /api/v1/claims/bulk-status`, `/bulk-assign` | Detail, queue |
| Eligibility | `POST /api/v1/claims/{id}/eligibility-check` | Detail |
| Saved views | `GET/POST/DELETE /api/v1/saved-views` | WorkQueueState |
| Reference | `GET /api/v1/reference/{payers,providers,cpt,icd10}` | ReferenceDataState |
| Dashboard | `GET /api/v1/dashboard/summary` | DashboardState |
| Public | `GET /api/v1/public/stats` (no auth, cached, rate-limited) | Landing page |
| Audit | `GET /api/v1/audit` | Audit grid |
| Live | `GET /api/v1/notifications/stream` (SSE) | NotificationsState |
| Version | `GET /actuator/info` (via gateway, public fields only) | Footer |
