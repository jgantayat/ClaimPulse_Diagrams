# 19 · Release to PROD and rollback (`release.yml`, `rollback.yml`)

**What this shows:** the final release into Amazon EKS using exactly the digests that passed pre-prod, and how to roll back.

## 19.1 Prod release

```mermaid
flowchart TD
    tag(["git tag v0.5.0"]) --> check{"Did v0.5.0-rc.N pass pre-prod?<br/>(latest rc release + green gates)"}
    check -->|"no"| refuse(["Workflow fails:<br/>no validated candidate"])
    check -->|"yes"| retag["Re-tag the rc digests as 0.5.0<br/>in docker-release-local<br/>(same digests, nothing rebuilt)"]
    retag --> appr{"GitHub Environment: prod<br/>Required reviewer: you<br/>Deployment branch rule: tags v* only"}
    appr -->|"approved"| auth["OIDC to AWS<br/>assume role gh-deploy-prod"]
    auth --> kube["aws eks update-kubeconfig"]
    kube --> helm["helm upgrade -n claimpulse<br/>-f values-prod.yaml<br/>images by digest · --atomic"]
    helm --> mig["Flyway migrations on RDS<br/>(additive only)"]
    mig --> roll["Rolling update<br/>maxUnavailable 0 · PDB · readiness probes"]
    roll --> smoke["Smoke tests on the public URL"]
    smoke -->|"pass"| done["GitHub release v0.5.0 published<br/>version.txt bumped to 0.6.0 via PR"]
    smoke -->|"fail"| auto["--atomic rolls back automatically<br/>alert raised"]
```

## 19.2 Zero-downtime rolling update inside EKS

```mermaid
sequenceDiagram
    autonumber
    participant H as Helm
    participant D as Deployment claims-service
    participant N as New pod (0.5.0)
    participant O as Old pod (0.4.0)
    participant LB as Load balancer / Service

    H->>D: New pod template (image digest 0.5.0)
    D->>N: Create 1 extra pod (maxSurge 1)
    N->>N: startupProbe, then readinessProbe passes
    LB->>N: Start sending traffic
    D->>O: Terminate one old pod
    O->>O: preStop sleep 10 s (LB stops routing)<br/>graceful shutdown finishes in-flight requests
    Note over D,O: Repeat until every pod runs 0.5.0
```

## 19.3 Rollback

```mermaid
flowchart LR
    trigger(["Bad release noticed<br/>alert or smoke failure"]) --> how{"How?"}
    how -->|"automatic"| atomic["helm --atomic during deploy<br/>reverts the failed upgrade"]
    how -->|"manual"| wf["rollback.yml<br/>workflow_dispatch<br/>inputs: environment, revision"]
    wf --> appr{"Approval<br/>(same environment rules)"}
    appr --> hr["helm rollback claimpulse REVISION<br/>-n namespace"]
    hr --> smoke["Smoke tests"]
    smoke --> note["Database: migrations were additive,<br/>so old code still works on the new schema"]
```
