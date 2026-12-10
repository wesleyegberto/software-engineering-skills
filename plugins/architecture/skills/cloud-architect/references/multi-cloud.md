# Multi-Cloud and Hybrid Reference

Decision framework for multi-cloud and hybrid designs: when to do it, which pattern, how to map services, how to limit lock-in. Provider specifics live in `aws.md`, `azure.md`, `gcp.md`; cost in `cost.md`.

## 1. Decide whether multi-cloud is justified

Valid reasons (name the concrete one in the design):
- Regulation or data residency that one provider cannot satisfy
- Best-of-breed workload (for example BigQuery analytics next to an AWS core app)
- Inherited estate (acquisition, M365-bound workloads on Azure)
- The provider itself must be a failure domain in the DR plan
- Contract leverage with a real exit scenario

Poor reasons: generic "avoid lock-in" with no exit scenario, assuming portability is free, spreading workloads arbitrarily. Multi-cloud costs more in skills, tooling, egress and consistency work; default to one primary cloud.

## 2. Pick a pattern

| Pattern | Use when | Cost/complexity |
|---------|----------|-----------------|
| Segmented by workload | Each workload fits a different provider, no cross-cloud data sync | Lowest |
| Primary + DR in second cloud | Provider must be a failure domain; cold or warm standby | Medium |
| Geographic distribution | Data sovereignty or nearest-region serving, global load balancer | Medium-high |
| Active-active across clouds | Global latency and no provider SPOF are hard requirements | Highest; needs robust data sync |
| Cloud-agnostic abstraction | Exit capability matters more than managed-service features | Medium; you operate more yourself |
| Hybrid (on-prem/private + public) | Data gravity, latency, compliance, existing datacenter | Medium-high |

Workload placement factors, in order: compliance/data sovereignty, data gravity, latency, cost (TCO incl. egress), team skills. Hybrid platforms: Azure Arc, AWS Outposts, Google Anthos/Distributed Cloud, OpenStack/VMware/OpenShift for private cloud.

## 3. Service mapping

| Need | AWS | Azure | GCP | Portable choice |
|------|-----|-------|-----|-----------------|
| VMs | EC2 | Virtual Machines | Compute Engine | Standard images + IaC |
| Kubernetes | EKS | AKS | GKE | Same manifests, avoid proprietary add-ons |
| Containers (managed) | ECS/Fargate | Container Apps / ACI | Cloud Run | Container image |
| Functions | Lambda | Functions | Cloud Functions | High lock-in: wrap behind an interface |
| Object storage | S3 | Blob Storage | Cloud Storage | S3-compatible API (MinIO, R2) |
| Block / file | EBS / EFS | Managed Disks / Files | Persistent Disk / Filestore | - |
| Managed SQL | RDS / Aurora | SQL Database / PG-MySQL | Cloud SQL / Spanner | Standard PostgreSQL/MySQL |
| NoSQL | DynamoDB | Cosmos DB | Firestore | High lock-in |
| Cache | ElastiCache | Cache for Redis | Memorystore | Redis |
| Messaging | SQS/SNS/MSK | Service Bus/Event Hubs | Pub/Sub | Kafka, AMQP |
| Identity (workload) | IRSA / IAM | Workload Identity | Workload Identity | OIDC federation |

## 4. Lock-in rules

| Service type | Risk | Mitigation |
|--------------|------|------------|
| VMs, Kubernetes, object storage | Low | Standard images, portable manifests, S3 API |
| Managed databases | Medium | Standard SQL, logical backups, tested export |
| Serverless functions, proprietary NoSQL, proprietary AI/ML | High | Hide behind an interface; containers; open formats (ONNX) |

Rules:
- Prefer open standards at the seams: SQL, Kubernetes, S3 API, OpenTelemetry, OIDC, Terraform/OpenTofu.
- Wrap a proprietary service behind your own interface only where you actually plan to swap it; do not abstract everything.
- Keep an exit capability: tested data export, documented provider-specific dependencies, IaC kept per provider (separate modules per cloud, not one module full of `count` switches), yearly migration-effort estimate.
- Avoid multi-master for transactional data across clouds; use one writer plus logical replication, and application-level conflict resolution or CRDTs only for data that tolerates eventual consistency.

## 5. Cross-cloud concerns (decision rules)

- **Connectivity**: site-to-site VPN for low volume or start; dedicated links (Direct Connect, ExpressRoute, Interconnect) via a colocation hub for sustained traffic. Plan hybrid DNS and non-overlapping CIDRs up front. See the `devops:hybrid-cloud-networking` skill.
- **Identity**: one corporate IdP federated by SAML/OIDC into every cloud; no long-lived cross-cloud keys.
- **Secrets**: a cloud-agnostic store (Vault) or per-cloud stores with one rotation policy.
- **Observability**: OpenTelemetry Collector tagging `cloud.provider`, one backend; per-cloud native tools only as sources.
- **Service mesh**: multi-cluster mesh (Istio) only when cross-cloud service-to-service mTLS is required; otherwise use gateways.
- **Kubernetes portability**: manifests are portable, but LoadBalancer annotations, StorageClass (gp3/io2 vs managed-premium vs pd-ssd), pod IAM (IRSA vs Workload Identity) and the ingress controller (ALB Controller vs AGIC vs GKE Ingress) are per-cloud: keep them in separate kustomize overlays.
- **Data**: object storage via rclone sync/bisync or event-driven copy plus a consistency check; databases via logical replication with a single writer.
- **Zero trust**: no trust by network location, mTLS between services, encrypt all inter-cloud transit.
- **Cost**: same mandatory tag set on every cloud (environment, cost-center, owner, project, managed-by); model egress explicitly, it often dominates; FinOps tooling for a unified view (see `cost.md`, `devops:cost-optimization`).
- **DR**: define RTO/RPO per workload, automate failover and test it; remember the control plane (DNS, IdP, CI/CD) must not live only in the failed provider.

## 6. Migration between providers

1. Assess: inventory, dependencies, provider-specific services, cost estimate.
2. Pilot one low-risk workload in the target; record learnings.
3. Migrate incrementally with a dual-run period and rollback plan.
4. Optimize: right-size, adopt managed services deliberately, review lock-in.

For the IaC implementation see `devops:terraform-module-library`.
