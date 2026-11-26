# 16 · CI on every pull request (`ci.yml`)

**What this shows:** the checks that must pass before anything can merge into `main`. Nothing is pushed to JFrog and nothing is deployed from a PR.

## 16.1 Job graph

```mermaid
flowchart TD
    pr(["pull_request to main"]) --> changes["changes job<br/>path filters decide what changed:<br/>services/*, web/, charts/, .github/"]

    changes --> mtx

    subgraph mtx["backend matrix: one job per changed service"]
        b1["checkout · setup-java 25<br/>Maven cache"] --> b2["./mvnw verify<br/>unit + slice tests"]
        b2 --> b3["Integration tests<br/>Testcontainers: Postgres, Kafka, Redis"]
        b3 --> b4["Upload test reports"]
    end

    changes --> fe

    subgraph fe["frontend job (if web/ changed)"]
        f1["setup-node 24 · npm cache · npm ci"] --> f2["lint"] --> f3["unit tests (headless)"] --> f4["production build + prerender"]
    end

    changes --> img

    subgraph img["image job (per changed service)"]
        i1["docker buildx build<br/>cache: type=gha<br/>push: false"] --> i2["Trivy scan<br/>fail on CRITICAL"]
    end

    changes --> chart["chart job<br/>helm lint · helm template"]

    mtx & fe & img & chart --> gate{"All required checks green?"}
    gate -->|"yes + 1 review"| merge(["Squash-merge allowed"])
    gate -->|"no"| block(["Merge button blocked"])

    pr -.-> conc["concurrency: ci-PR-number<br/>a new push cancels the old run"]
```

## 16.2 Branch protection on `main`

| Setting | Value |
| --- | --- |
| Require a pull request | Yes, squash-merge only |
| Required status checks | `backend`, `frontend`, `image`, `chart` (only those that ran) |
| Require branches up to date | Yes |
| Force pushes / deletions | Blocked |
| Commit messages | Conventional commits (`feat:`, `fix:`, `ci:` ...) |

## 16.3 Stretch: throwaway environment inside CI

```mermaid
sequenceDiagram
    autonumber
    participant J as CI job (GitHub-hosted runner)
    participant K as kind cluster (inside the runner)
    participant P as Playwright

    J->>J: Build images locally (not pushed)
    J->>K: kind create cluster, kind load docker-image
    J->>K: helm install claimpulse -f values-ci.yaml
    J->>K: Wait for all pods Ready
    J->>P: Run e2e: register, login, search, change status
    P-->>J: Results + screenshots as artifacts
    J->>K: Cluster disappears with the runner
    Note over J,K: Free on public repos. Lives at most 6 hours. Not a site anyone can visit.
```
