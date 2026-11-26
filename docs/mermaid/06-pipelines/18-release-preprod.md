# 18 · Release candidate to PRE-PROD (`release.yml`, rc tags)

**What this shows:** how a release candidate is promoted, without rebuilding, into the pre-prod (UAT) namespace after your approval, and the quality gates it must pass there.

```mermaid
flowchart TD
    tag(["git tag v0.5.0-rc.1 · git push --tags"]) --> parse["Parse tag<br/>version 0.5.0 · rc 1"]
    parse --> collect["Read the snapshot currently running in TEST<br/>for every service (from the test values)"]
    collect --> promote

    subgraph promote["Promote in JFrog (no rebuild)"]
        pr1["jf rt build-promote / docker copy<br/>docker-dev-local to docker-release-local"] --> pr2["Add tag 0.5.0-rc.1<br/>digest unchanged"]
        pr2 --> pr3["Record digests in release-manifest.json<br/>(attached to the GitHub pre-release)"]
    end

    promote --> appr{"GitHub Environment: preprod<br/>Required reviewer: you<br/>(can wait up to 30 days)"}
    appr -->|"rejected"| stop(["Release stops"])
    appr -->|"approved"| dep

    subgraph dep["deploy · runs-on: self-hosted k3s"]
        d1["helm upgrade -n claimpulse-preprod<br/>-f values-preprod.yaml<br/>images pinned by digest"] --> d2["Flyway migrations run on kept data"]
        d2 --> d3["Rollout status · 2 replicas each"]
    end

    dep --> gates

    subgraph gates["Pre-prod quality gates"]
        q1["Smoke tests"] --> q2["Playwright e2e<br/>register · login · search · status change · wizard"]
        q2 --> q3["k6 load smoke<br/>p95 under 800 ms, errors under 1%"]
    end

    gates -->|"all pass"| ready(["rc.1 is a valid candidate<br/>safe to tag v0.5.0"])
    gates -->|"any fail"| fix(["helm rollback preprod<br/>fix on main, tag v0.5.0-rc.2"])
```

**Why rebuild nothing:** the image that reaches pre-prod is byte-for-byte the one that already ran in test. If you rebuilt, you'd be testing a different artifact than the one you ship.
