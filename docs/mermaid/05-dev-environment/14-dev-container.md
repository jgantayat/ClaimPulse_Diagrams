# 14 · Development environment: dev container + Docker Compose

**What this shows:** how your laptop, the dev container and the infrastructure containers fit together during phase 1, and how the same setup grows into kind (local Kubernetes) in phase 2.

## 14.1 Layout

```mermaid
flowchart TB
    subgraph laptop["Your laptop: Docker Desktop · Git · VS Code or IntelliJ"]
        editor["Editor<br/>attached to the dev container"]
        browser["Browser<br/>localhost:4200 · :8080 · :3000"]

        subgraph compose["Docker Compose network: claimpulse-dev"]
            subgraph ws["workspace container (the dev container)"]
                tools["JDK 25 · Maven · Node 24 · Angular CLI<br/>kubectl · Helm · kind · AWS CLI · gh · jf"]
                apps["Running in phase 1:<br/>gateway :8080 · user :8081 · claims :8082<br/>eligibility :8083 · audit :8084 · ng serve :4200"]
                dind["Docker-in-Docker daemon<br/>Testcontainers · image builds · kind"]
            end
            pg[("postgres:5432<br/>4 databases")]
            rd[("redis:6379")]
            kf{{"kafka:9092<br/>KRaft"}}
            lgtm["otel-lgtm<br/>Grafana :3000"]
        end
    end

    editor --> ws
    browser -->|"forwarded ports"| apps
    browser -->|"forwarded :3000"| lgtm
    apps --> pg & rd & kf
    apps -->|"OTLP"| lgtm
    dind -->|"throwaway containers"| tc["Testcontainers:<br/>Postgres, Kafka, Redis for tests"]
    dind -->|"phase 2"| kind["kind cluster<br/>nodes are containers"]
```

Inside the network, apps reach infrastructure by **service name** (`postgres`, `kafka`, `redis`), not `localhost`.

## 14.2 First-time start

```mermaid
sequenceDiagram
    autonumber
    actor J as You
    participant E as Editor
    participant D as Docker Desktop
    participant W as workspace container

    J->>E: Open repo, "Reopen in Container"
    E->>D: docker compose -f .devcontainer/compose.yml up
    D->>D: Pull postgres, redis, kafka, otel-lgtm images
    D->>D: Build workspace image + install features<br/>(java, node, docker-in-docker, kubectl-helm, aws-cli, github-cli)
    D->>W: Start, mount repo at /workspaces/claimpulse
    W->>W: postgres/init.sql creates 4 DBs + users
    W->>W: post-create.sh: Angular CLI, JFrog CLI, Maven warm-up,<br/>generate dev JWT key pair into secrets/
    E-->>J: Terminal and editor now run inside the container
```

## 14.3 Files

```text
.devcontainer/
├── devcontainer.json     features, forwarded ports, extensions, postCreateCommand
├── compose.yml           workspace + postgres + redis + kafka + otel-lgtm
├── post-create.sh        one-time setup
├── .env.example          copy to .env (gitignored)
└── postgres/init.sql     users_db, claims_db, eligibility_db, audit_db + users
```
