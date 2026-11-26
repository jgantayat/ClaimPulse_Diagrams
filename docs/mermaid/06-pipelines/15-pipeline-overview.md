# 15 · Delivery pipeline overview (all environments)

**What this shows:** the whole path from a commit to production, and which workflow, approval and image version belongs to each environment. Files 16–19 zoom into each stage.

## 15.1 Commit to production

```mermaid
flowchart TB
    dev(["Developer<br/>feature branch"]) -->|"open PR"| ci

    subgraph ci["ci.yml · every PR"]
        direction LR
        c1["Build + unit tests<br/>5 services + web"] --> c2["Integration tests<br/>Testcontainers"]
        c2 --> c3["Docker build<br/>no push"] --> c4["Trivy scan · helm lint"]
    end

    ci -->|"all green, review, squash-merge"| main(["main"])

    main --> cdt

    subgraph cdt["cd-test.yml · every merge to main"]
        direction LR
        t1["Detect changed services"] --> t2["Build image<br/>0.5.0-snapshot.N + sha-abc1234"]
        t2 --> t3["Scan, push to JFrog<br/>docker-dev-local + build info"]
        t3 --> t4["Package Helm chart<br/>push to helm-local"]
        t4 --> t5["helm upgrade<br/>namespace claimpulse-test"]
        t5 --> t6["Smoke tests"]
    end

    cdt --> TEST[["TEST<br/>k3s on EC2<br/>auto"]]

    rc(["git tag v0.5.0-rc.1"]) --> rel1

    subgraph rel1["release.yml · rc tag"]
        direction LR
        p1["Promote: re-tag latest snapshots<br/>0.5.0-rc.1 in docker-release-local"] --> p2{"Approval<br/>Environment: preprod"}
        p2 --> p3["helm upgrade by digest<br/>namespace claimpulse-preprod"]
        p3 --> p4["Smoke + Playwright e2e<br/>+ k6 load smoke"]
    end

    rel1 --> PRE[["PRE-PROD<br/>k3s on EC2<br/>approved"]]

    fin(["git tag v0.5.0"]) --> rel2

    subgraph rel2["release.yml · final tag"]
        direction LR
        q1["Re-tag the SAME digests<br/>0.5.0"] --> q2{"Approval<br/>Environment: prod"}
        q2 --> q3["OIDC to AWS<br/>helm upgrade on EKS"]
        q3 --> q4["Smoke tests<br/>bump version.txt to 0.6.0"]
    end

    rel2 --> PROD[["PROD<br/>Amazon EKS + RDS<br/>approved"]]

    PROD -. "problem?" .-> rb["rollback.yml<br/>helm rollback"]
    TEST -. "ready for UAT" .-> rc
    PRE -. "candidate passed" .-> fin
```

## 15.2 Environment matrix

| | Test | Pre-prod (UAT) | Prod |
| --- | --- | --- | --- |
| Trigger | Merge to `main` | Tag `vX.Y.Z-rc.N` | Tag `vX.Y.Z` |
| Workflow | `cd-test.yml` | `release.yml` | `release.yml` |
| GitHub Environment | `test` (no reviewers) | `preprod` (you approve) | `prod` (you approve, tags only) |
| Image tag | `0.5.0-snapshot.N` | `0.5.0-rc.N` | `0.5.0` |
| JFrog repo | `docker-dev-local` | `docker-release-local` | `docker-release-local` |
| Cluster | k3s on EC2, namespace `claimpulse-test` | same k3s, namespace `claimpulse-preprod` | Amazon EKS, namespace `claimpulse` |
| Runner | self-hosted on the k3s instance | self-hosted on the k3s instance | GitHub-hosted, OIDC to AWS |
| Database | CloudNativePG in-cluster, reseeded freely | CloudNativePG, data kept | Amazon RDS |
| Replicas | 1 | 2 | 2+ with HPA |
| Tests after deploy | Smoke | Smoke + e2e + load smoke | Smoke |
| Helm values | `values-test.yaml` | `values-preprod.yaml` | `values-prod.yaml` |

## 15.3 Secrets and identity in the pipeline

```mermaid
flowchart LR
    gha["GitHub Actions job"] -->|"OIDC token<br/>(repo + environment claims)"| jf["JFrog<br/>OIDC integration"]
    gha -->|"OIDC token"| sts["AWS STS<br/>AssumeRoleWithWebIdentity"]
    sts --> role["IAM role per environment<br/>gh-deploy-prod"]
    role --> eks["EKS API"]
    gha -->|"runs on"| shr["Self-hosted runner<br/>on the k3s instance"]
    shr -->|"local kubeconfig"| k3s["k3s API<br/>(never exposed to the internet)"]
    note["No long-lived JFrog or AWS keys<br/>stored in GitHub secrets"] -.-> gha
```
