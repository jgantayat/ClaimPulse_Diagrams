# 10 · Frontend architecture (Angular 22 + NgXs)

**What this shows:** how the Angular app is organised: layouts, lazy-loaded routes, guards, the NgXs store, and how a component, the store and the API work together.

## 10.1 Structure and routes

```mermaid
flowchart TB
    root["AppComponent<br/>app.config.ts: provideRouter, provideHttpClient(interceptors),<br/>provideStore(NgXs states + plugins), APP_INITIALIZER loads config.json"]

    root --> pub["PublicLayout<br/>header + footer, no app shell"]
    root --> shell["AppShell layout<br/>side nav · top bar · env ribbon · bell"]

    pub --> r1["/ · Landing page<br/>prerendered"]
    pub --> r2["/login"]
    pub --> r3["/register"]

    shell --> g1{"authGuard<br/>logged in?"}
    g1 -->|"no"| r2
    g1 -->|"yes"| r4["/app/dashboard"]
    g1 -->|"yes"| r5["/app/queue<br/>work queue (AG Grid)"]
    g1 -->|"yes"| r6["/app/claims/:id<br/>claim detail"]
    g1 -->|"yes"| r7["/app/claims/new<br/>4-step wizard"]
    g1 -->|"yes"| g2{"roleGuard<br/>ADMIN?"}
    g1 -->|"yes"| g3{"roleGuard<br/>SUPERVISOR or ADMIN?"}
    g2 --> r8["/app/admin/users<br/>/app/admin/reference-data"]
    g3 --> r9["/app/audit"]
```

Every route under `features/` is lazy-loaded with `loadComponent` / `loadChildren`, so the landing page downloads none of the app code.

## 10.2 Folder layout

```text
web/src/app/
├── core/            auth (AuthState, guards, interceptors), config, api clients, notifications
├── layouts/         public-layout, app-shell
├── shared/          status-badge, money pipe, confirm-dialog, empty/error states
├── state/           NgXs states shared across features (ReferenceDataState, NotificationsState)
└── features/
    ├── landing/     hero, stats-strip, feature-grid, how-it-works, roles-tabs, faq, site-footer
    ├── auth/        login, register
    ├── work-queue/  grid, datasource, filter mapper, saved views (WorkQueueState)
    ├── claim-detail/ tabs, action bar, conflict banner (ClaimDetailState)
    ├── new-claim/   wizard steps (Signal Forms)
    ├── dashboard/   KPI tiles, charts (DashboardState)
    ├── audit/       audit grid
    └── admin/       users, reference data (AdminUsersState)
```

## 10.3 NgXs store map

```mermaid
flowchart LR
    subgraph store["NgXs Store"]
        auth["AuthState<br/>user, roles, accessToken (memory)"]
        wq["WorkQueueState<br/>filters, sort, selection, view"]
        cd["ClaimDetailState<br/>claim, loading, conflict"]
        rd["ReferenceDataState<br/>payers, providers, codes"]
        nt["NotificationsState<br/>unread, connection"]
        db["DashboardState<br/>KPIs, series"]
        au["AdminUsersState<br/>users"]
    end

    subgraph plugins["Plugins"]
        dev["devtools"]
        logp["logger (dev only)"]
        stor["storage: UI prefs only<br/>never tokens"]
    end

    store --- plugins
    shellc["App shell"] -->|"selectSignal"| auth & nt
    queue["Work queue"] -->|"selectSignal / dispatch"| wq & rd
    detail["Claim detail"] -->|"selectSignal / dispatch"| cd & rd
    dash["Dashboard"] --> db
    adminp["Admin"] --> au
    wq -.->|"BulkChangeStatus succeeded"| cd
```

## 10.4 One NgXs round trip: loading a claim

```mermaid
sequenceDiagram
    autonumber
    participant Cmp as ClaimDetailComponent
    participant St as Store
    participant CS as ClaimDetailState
    participant Api as ClaimsApiService
    participant Http as HttpClient + interceptors

    Cmp->>St: dispatch(new LoadClaim(id))
    St->>CS: @Action(LoadClaim)
    CS->>CS: patchState({ loading: true })
    CS->>Api: getClaim(id)
    Api->>Http: GET /api/v1/claims/{id}
    Http-->>Api: 200 claim JSON
    Api-->>CS: Claim
    CS->>CS: patchState({ claim, loading: false })
    St-->>Cmp: selectSignal(ClaimDetailState.claim) updates
    Cmp->>Cmp: Template re-renders (zoneless, signal-driven)
```

## 10.5 Rules

- The 100k grid rows never enter the store; AG Grid's datasource calls the API page by page.
- Access tokens live only in `AuthState` memory. The refresh token is an HttpOnly cookie that JavaScript can't read.
- Components never call `HttpClient` directly: component → action → state → API service.
- `config.json` is loaded before the app starts, so one image works in test, pre-prod and prod.
