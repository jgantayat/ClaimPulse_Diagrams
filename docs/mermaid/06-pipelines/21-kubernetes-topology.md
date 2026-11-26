# 21 · Kubernetes topology per environment

**What this shows:** what runs where once deployed: test and pre-prod side by side on one k3s cluster, and prod on its own Amazon EKS cluster with managed data.

## 21.1 Test and pre-prod: k3s on one EC2 instance

```mermaid
flowchart TB
    user(["Browser"]) -->|"http(s)://EC2 public DNS<br/>test.* / preprod.* host names"| traefik

    subgraph ec2["EC2 instance (~16 GB RAM) · k3s"]
        traefik["Traefik<br/>Gateway API implementation"]
        runner["Self-hosted GitHub runner<br/>(systemd service)"]

        subgraph ops["shared operators"]
            cnpgop["CloudNativePG operator"]
            strop["Strimzi operator"]
            mon["kube-prometheus-stack · Loki · Tempo"]
        end

        subgraph nst["namespace claimpulse-test · 1 replica each"]
            tweb["web"] --- tgw["gateway"]
            tgw --- tus["user"] & tcs["claims"] & tes["eligibility"] & tas["audit"]
            tpg[("CNPG Postgres<br/>4 DBs")]
            trd[("Redis")]
            tkf{{"Kafka (Strimzi, 1 node)"}}
        end

        subgraph nsp["namespace claimpulse-preprod · 2 replicas each"]
            pweb["web"] --- pgw["gateway"]
            pgw --- pus["user"] & pcs["claims"] & pes["eligibility"] & pas["audit"]
            ppg[("CNPG Postgres<br/>4 DBs, data kept")]
            prd[("Redis")]
            pkf{{"Kafka (Strimzi, 1 node)"}}
        end
    end

    traefik -->|"HTTPRoute test"| tweb & tgw
    traefik -->|"HTTPRoute preprod"| pweb & pgw
    runner -->|"helm upgrade"| nst & nsp
    jf[("JFrog")] -.->|"image pulls"| nst & nsp
```

## 21.2 Prod: Amazon EKS

```mermaid
flowchart TB
    user(["Browser"]) --> alb["Application Load Balancer<br/>AWS Load Balancer Controller"]

    subgraph vpc["AWS VPC"]
        subgraph eks["EKS cluster · managed node group (2 nodes)"]
            subgraph ns["namespace claimpulse"]
                web["web x2"]
                gw["gateway x2"]
                us["user x2"]
                cs["claims x2-4 (HPA)"]
                es["eligibility x2"]
                as["audit x2"]
                kf{{"Kafka (Strimzi)"}}
                rd[("Redis")]
                sec["Secrets:<br/>JWT private key (user only)<br/>DB credentials · JFrog pull"]
            end
            obs["kube-prometheus-stack · Loki · Tempo"]
        end
        rds[("Amazon RDS PostgreSQL<br/>users_db · claims_db<br/>eligibility_db · audit_db")]
    end

    alb -->|"/"| web
    alb -->|"/api"| gw
    gw --> us & cs & as
    cs --> es
    us & cs & es & as --> rds
    us & cs --> kf --> as
    cs --> rd
    gw --> rd
    gha(["GitHub Actions<br/>OIDC role gh-deploy-prod"]) -->|"helm upgrade"| ns
```

## 21.3 What every Deployment carries (from the Helm chart)

| Setting | Value | Why |
| --- | --- | --- |
| `startupProbe` | `/actuator/health/liveness`, up to 60 s | Slow JVM start isn't treated as a crash |
| `readinessProbe` | `/actuator/health/readiness` | No traffic until DB and Kafka are reachable |
| `livenessProbe` | `/actuator/health/liveness` | Restart a stuck JVM |
| `resources` | requests 250m CPU / 512Mi, limits 1 CPU / 768Mi | Scheduling + protection from noisy neighbours |
| `strategy` | RollingUpdate, maxSurge 1, maxUnavailable 0 | Zero downtime |
| `PodDisruptionBudget` | minAvailable 1 (pre-prod/prod) | Node drains don't take a service down |
| `HPA` | claims: 2 to 4 pods at 70% CPU (prod) | Absorb load |
| `preStop` | sleep 10 s + graceful shutdown | Finish in-flight requests |
| `securityContext` | non-root, read-only root filesystem | Least privilege |
| Image | `jfrog.../claims-service@sha256:...` | Deploy exactly what was tested |
