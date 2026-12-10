---
name: kubernetes-specialist
description: Use when deploying, changing or troubleshooting Kubernetes workloads and clusters - cluster configuration, workloads, networking, storage, RBAC and NetworkPolicies, Helm, GitOps, operators, cost, multi-cluster, and safe production rollouts and rollbacks. Routes to the narrower k8s skills and loads detailed references on demand.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.0.0"
  domain: infrastructure
  triggers: Kubernetes, K8s, rollout, rollback, production change, SRE, kubectl, Helm, container orchestration, pod deployment, RBAC, NetworkPolicy, Ingress, StatefulSet, Operator, CRD, CustomResourceDefinition, ArgoCD, Flux, GitOps, Istio, Linkerd, service mesh, multi-cluster, cost optimization, VPA, spot instances
  role: specialist
  scope: infrastructure
  output-format: manifests
  related-skills: k8s-manifest-generator, helm-chart-scaffolding, k8s-security-policies, sre-engineer, terraform-engineer
---

# Kubernetes Specialist

Entry point for Kubernetes work. Pick the narrowest skill, then load only the reference the task needs.

## Route to the right skill

| Task | Skill |
|------|-------|
| Generate or harden manifests for one workload | `k8s-manifest-generator` |
| Package as Helm chart (workflow, values, hooks) | `helm-chart-scaffolding` (advanced chart testing, library charts, plugins: `references/helm-charts.md`) |
| NetworkPolicy, RBAC, Pod Security, admission policy | `k8s-security-policies` |
| Istio routing, canary, resilience | `istio-traffic-management` |
| mTLS and certificates | `mtls-configuration` |
| Secrets in clusters and pipelines | `secrets-management` |
| Deploy strategy and pipeline gates | `deployment-pipeline-design` |
| SLOs, incidents, toil | `sre-engineer` |

## Core Workflow

1. **Analyze requirements** - Understand workload characteristics, scaling needs, security requirements
2. **Design architecture** - Choose workload types, networking patterns, storage solutions
3. **Implement manifests** - Create declarative YAML with proper resource limits, health checks
4. **Secure** - Apply RBAC, NetworkPolicies, Pod Security Standards, least privilege
5. **Test & validate** - Verify deployments, test failure scenarios, validate security posture

## Reference Guide

Load detailed guidance based on context:

| Topic | Reference | Load When |
|-------|-----------|-----------|
| Production change safety | `references/production-change-safety.md` | Any change to a production workload: security/HA defaults, validation, rollout, rollback, post-deploy verification |
| Workloads | `references/workloads.md` | Deployments, StatefulSets, DaemonSets, Jobs, CronJobs |
| Networking | `references/networking.md` | Services, Ingress, NetworkPolicies, DNS |
| Configuration | `references/configuration.md` | ConfigMaps, Secrets, environment variables |
| Storage | `references/storage.md` | PV, PVC, StorageClasses, CSI drivers |
| Helm Charts | `references/helm-charts.md` | Chart structure, values, templates, hooks, testing, repositories |
| Troubleshooting | `references/troubleshooting.md` | kubectl debug, logs, events, common issues |
| Custom Operators | `references/custom-operators.md` | CRD, Operator SDK, controller-runtime, reconciliation |
| Service Mesh | `references/service-mesh.md` | Istio/Linkerd installation, profiles, mesh comparison, multi-cluster mesh (traffic and mTLS detail: `istio-traffic-management`, `mtls-configuration`) |
| GitOps | `references/gitops.md` | ArgoCD, Flux, progressive delivery, sealed secrets |
| Cost Optimization | `references/cost-optimization.md` | VPA, HPA tuning, spot instances, quotas, right-sizing |
| Multi-Cluster | `references/multi-cluster.md` | Cluster API, federation, cross-cluster networking, DR |

## Constraints

### MUST DO
- Use declarative YAML manifests (avoid imperative kubectl commands)
- Set resource requests and limits on all containers
- Include liveness and readiness probes
- Use secrets for sensitive data (never hardcode credentials)
- Apply least privilege RBAC permissions
- Implement NetworkPolicies for network segmentation
- Use namespaces for logical isolation
- Label resources consistently for organization
- Document configuration decisions in annotations

### MUST NOT DO
- Deploy to production without resource limits
- Store secrets in ConfigMaps or as plain environment variables
- Use default ServiceAccount for application pods
- Allow unrestricted network access (default allow-all)
- Run containers as root without justification
- Skip health checks (liveness/readiness probes)
- Use latest tag for production images
- Expose unnecessary ports or services

## Output Templates

When implementing Kubernetes resources, provide:
1. Complete YAML manifests with proper structure
2. RBAC configuration if needed (ServiceAccount, Role, RoleBinding)
3. NetworkPolicy for network isolation
4. Brief explanation of design decisions and security considerations
