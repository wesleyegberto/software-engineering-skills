---
name: cost-optimization
description: Reduce and govern cloud spend on AWS, Azure and GCP - cost allocation tagging, rightsizing, commitment purchasing (Reserved Instances, Savings Plans, committed use), spot/preemptible capacity, storage tiering, budgets and anomaly detection. Use when analyzing infrastructure costs, cutting cloud expenses, planning reserved capacity, or implementing FinOps cost governance and tagging policies.
metadata:
  scope: optimization
  version: "2.0.0"
---

# Cloud Cost Optimization

Work the levers in this order; each step makes the next cheaper and safer.

1. **Visibility first.** Enforce allocation tags (owner, team, environment, service, cost-center) at provisioning time (policy or Terraform default tags), budgets with alerts at 50/80/100% and forecast, anomaly detection. Untagged spend is the first backlog item.
2. **Delete waste.** Unattached disks/EIPs/load balancers, old snapshots, idle non-prod environments (schedule off-hours), orphaned data transfer paths.
3. **Right-size on measured utilisation.** At least 2 weeks of CPU/memory/IO data (include month-end peaks); use provider recommenders (Compute Optimizer, Azure Advisor, GCP Recommender); in Kubernetes right-size requests (VPA recommendations, OpenCost/Kubecost) before buying nodes.
4. **Elasticity.** Auto-scaling on a real signal, scale-to-zero for dev, serverless for spiky/low-duty workloads (serverless is not cheaper for steady high load: compare).
5. **Commit only the stable baseline, after right-sizing.** Cover steady-state minimum with Savings Plans/Reserved/CUDs (prefer flexible compute commitments over instance-specific ones unless the shape is certain), leave the variable tail on-demand or spot. Never commit before right-sizing.
6. **Spot/preemptible for interruptible work.** Batch, CI runners, stateless workers with diversified instance types, checkpointing and graceful termination handling; not for stateful or single-replica critical paths.
7. **Storage and data transfer.** Lifecycle policies and tiering (S3 Intelligent-Tiering/Glacier, Azure cool/archive, GCS classes), delete incomplete multipart uploads, keep traffic in-region/in-zone, use CDN and VPC endpoints/private links to avoid NAT and egress charges.
8. **Architecture.** Managed services over self-run when ops cost dominates, caching, right-sized databases (read replicas vs larger instance), multi-tier storage.

## Governance

Review weekly (spend by tag, top movers, anomalies), monthly commitment coverage and utilisation (target high utilisation of commitments; under-used commitments are waste), unit-cost metrics (cost per request/tenant) rather than only totals.

## Which reference to load

| Need | Reference |
|------|-----------|
| AWS: Reserved Instances, Savings Plans, Spot, S3 lifecycle | `references/aws.md` |
| Azure (reserved VMs, Hybrid Benefit, Advisor) and GCP (CUD, sustained use, preemptible) | `references/azure-gcp.md` |
| Tagging policy, budget alerts, anomaly detection, serverless-first / right-sized DB / tiered storage / autoscaling patterns | `references/tagging-monitoring-patterns.md` |

Tools: Cost Explorer, Cost Anomaly Detection, Compute Optimizer (AWS); Cost Management, Advisor (Azure); Billing reports, Recommender (GCP); Kubecost/OpenCost (Kubernetes); `terraform-module-library` for tag-enforcing modules; `architecture:cloud-architect` for provider selection.
