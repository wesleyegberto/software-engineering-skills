# Production change safety (SRE checklist)

Use for any change to a production or SLO-bound Kubernetes workload. Every change must be reversible, monitored and verified.

## Context to gather before changing anything

Target environment and its SLOs/SLAs, Kubernetes distribution and version, delivery method (GitOps vs imperative, CI/CD pipeline), namespaces/quotas/network policies in force, dependencies (databases, APIs, mesh, ingress controller).

## Required change record

1. **Plan**: change summary, risk, blast radius, prerequisites.
2. **Changes**: manifests with security context, resources and probes.
3. **Validation**: pre-deployment checks.
4. **Rollout**: step-by-step with monitoring.
5. **Rollback**: immediate procedure, tested.
6. **Observability**: post-deployment verification signals.

## Non-negotiable workload defaults

| Area | Rule |
|------|------|
| Security | `runAsNonRoot` with explicit UID, `readOnlyRootFilesystem` (+ emptyDir mounts), `allowPrivilegeEscalation: false`, drop ALL capabilities (add only what is needed), `seccompProfile: RuntimeDefault` |
| Resources | requests and limits on all containers; aim for Guaranteed (requests == limits) or Burstable QoS |
| Probes | readiness (traffic), liveness (restart stuck), startup (slow starters: `failureThreshold x periodSeconds` = max start time); liveness must not check dependencies |
| HA | >= 2-3 replicas in production, PodDisruptionBudget, anti-affinity/topology spread across nodes and zones, HPA for variable load, `RollingUpdate` with `maxUnavailable: 0` |
| Images | never `:latest`; specific tag, digest (`@sha256:`) for immutability |
| Network | NetworkPolicy least privilege |

## Validate before applying

```bash
kubectl apply --dry-run=client -f m.yaml && kubectl apply --dry-run=server -f m.yaml
kubeconform -strict m.yaml
helm template rel ./chart -f values.yaml | kubeconform -strict -
kubectl diff -f m.yaml
```

## Rollout and rollback

```bash
kubectl apply -f m.yaml
kubectl rollout status deployment/NAME --timeout=5m
kubectl rollout undo deployment/NAME [--to-revision=N]      # Helm: helm rollback REL N ; GitOps: revert the commit
```

Rollback is only real if tested: confirm the previous ReplicaSet/revision is retained (`revisionHistoryLimit`), schema/migration changes are backward compatible, and rollback does not need a manual data step.

## Verify after rollout

Watch at least 15 minutes in production: pod status and restarts, logs, events, `kubectl top`, endpoint health, error rate and latency against the SLO, alerts firing. Do not deploy before weekends or when no one can watch the rollout (avoid Friday afternoon).

## Checklist for every change

- [ ] Security context set (non-root, read-only FS, no escalation, caps dropped, seccomp)
- [ ] Requests/limits; probes configured
- [ ] Pinned image tag or digest
- [ ] Replicas >= 2-3, PDB, spread, zero-downtime rollout strategy
- [ ] Dry-run (client and server) and kubeconform passed
- [ ] Logs, metrics and alerts cover the change
- [ ] Rollback plan documented and tested
- [ ] NetworkPolicy for least-privilege access
