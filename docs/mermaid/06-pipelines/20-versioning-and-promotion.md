# 20 · Versioning and image promotion

**What this shows:** how every change becomes a new numbered image, and how one image travels from test to prod without being rebuilt.

## 20.1 Git history and the versions it produces

```mermaid
gitGraph
    commit id: "0.5.0-snapshot.39"
    commit id: "0.5.0-snapshot.40"
    branch feat-bulk-assign
    checkout feat-bulk-assign
    commit id: "feat: bulk assign"
    checkout main
    merge feat-bulk-assign id: "0.5.0-snapshot.41"
    branch fix-grid-sort
    checkout fix-grid-sort
    commit id: "fix: grid sort"
    checkout main
    merge fix-grid-sort id: "0.5.0-snapshot.42" tag: "v0.5.0-rc.1"
    branch fix-rc-bug
    checkout fix-rc-bug
    commit id: "fix: found in UAT"
    checkout main
    merge fix-rc-bug id: "0.5.0-snapshot.43" tag: "v0.5.0-rc.2 and v0.5.0"
    commit id: "chore: version 0.6.0"
    commit id: "0.6.0-snapshot.45"
```

Every merge into `main` produces a snapshot. The rc and final tags point at commits whose images already exist: once `v0.5.0-rc.2` passes pre-prod, `v0.5.0` is tagged on the **same commit**, so prod gets the same digests. CI then bumps `version.txt`, and the next snapshots are `0.6.0-snapshot.N`.

## 20.2 Life of one image

```mermaid
flowchart LR
    build["Merge #42<br/>build once"] --> s["claims-service:0.5.0-snapshot.42<br/>+ sha-abc1234<br/>digest sha256:7f3e..."]
    s -->|"docker-dev-local"| test["TEST"]
    s -->|"promote: copy + tag"| rc["claims-service:0.5.0-rc.1<br/>same digest 7f3e..."]
    rc -->|"docker-release-local"| pre["PRE-PROD"]
    rc -->|"tag"| fin["claims-service:0.5.0<br/>same digest 7f3e..."]
    fin --> prod["PROD"]
```

## 20.3 Tag rules

| Rule | Why |
| --- | --- |
| A tag is never overwritten; CI fails if it exists | `0.5.0` must mean the same bytes forever |
| `latest` is never deployed | You can't tell what's running |
| Helm deploys by digest (`image@sha256:...`) | Even a moved tag can't change what runs |
| Only changed services get a new snapshot | Saves build time and JFrog storage |
| Cleanup: keep the last 10 snapshots per service, every release | Fits the JFrog free tier (2 GB) |
| Version visible at runtime (`/actuator/info`, app footer) | Check what runs in each environment at a glance |
