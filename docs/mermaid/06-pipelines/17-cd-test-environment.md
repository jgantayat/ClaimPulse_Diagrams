# 17 · Continuous delivery to TEST (`cd-test.yml`)

**What this shows:** what happens after every merge to `main`: a new numbered snapshot image for each changed service, stored in JFrog, deployed automatically to the test namespace, then smoke-tested.

## 17.1 Flow

```mermaid
flowchart TD
    push(["push to main<br/>(a PR was merged)"]) --> ver["Compute version<br/>version.txt = 0.5.0<br/>run number = 41<br/>tag = 0.5.0-snapshot.41"]
    ver --> chg["Which services changed?<br/>e.g. claims-service, web"]
    chg --> loop

    subgraph loop["For each changed service (matrix)"]
        m1["mvn verify / npm build"] --> m2["docker buildx build<br/>OCI labels: version, revision, created"]
        m2 --> m3["Trivy scan, fail on CRITICAL"]
        m3 --> m4{"Tag already exists<br/>in JFrog?"}
        m4 -->|"yes"| m5["Fail: tags are immutable"]
        m4 -->|"no"| m6["jf docker push<br/>claims-service:0.5.0-snapshot.41<br/>claims-service:sha-abc1234"]
        m6 --> m7["jf rt build-publish<br/>build info: image to commit to run"]
    end

    loop --> vals["Write the new tags into the deploy values<br/>(unchanged services keep their last tag)"]
    vals --> chart["helm package charts/claimpulse<br/>version 0.5.0-snapshot.41 to helm-local"]
    chart --> dep

    subgraph dep["deploy job · environment: test · runs-on: self-hosted k3s"]
        d1["helm upgrade --install claimpulse<br/>-n claimpulse-test -f values-test.yaml<br/>--set image digests --atomic --timeout 10m"] --> d2["kubectl rollout status (all deployments)"]
        d2 --> d3["Smoke tests<br/>/actuator/health/readiness · login · search"]
    end

    d3 -->|"pass"| ok(["Test now runs 0.5.0-snapshot.41<br/>footer shows the version"])
    d3 -->|"fail"| rb(["--atomic rolls back automatically<br/>workflow fails, you get notified"])
```

## 17.2 Timeline of one run

```mermaid
sequenceDiagram
    autonumber
    participant GH as GitHub Actions
    participant JF as JFrog
    participant R as Self-hosted runner (k3s EC2)
    participant K as k3s · claimpulse-test

    GH->>GH: Build + test changed services
    GH->>JF: Push claims-service:0.5.0-snapshot.41 (OIDC auth)
    GH->>JF: Publish build info
    GH->>JF: Push Helm chart 0.5.0-snapshot.41
    GH->>R: Start deploy job (environment: test)
    R->>K: helm upgrade --atomic
    K->>JF: Pull image by digest (imagePullSecret, read-only token)
    K->>K: Rolling update, readiness probes gate traffic
    R->>K: Smoke tests through the Gateway API route
    R-->>GH: Success, deployment recorded on environment "test"
```
