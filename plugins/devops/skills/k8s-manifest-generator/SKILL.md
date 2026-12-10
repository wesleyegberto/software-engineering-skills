---
name: k8s-manifest-generator
description: Generate production-ready Kubernetes manifests (Deployment, StatefulSet, Service, ConfigMap, Secret, PVC, CronJob) with security contexts, probes, resources, labels and validation. Use when creating or reviewing Kubernetes YAML, turning an application description into manifests, hardening an existing manifest, or choosing between workload types.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Kubernetes Manifest Generator

Packaging as a chart: `helm-chart-scaffolding`. Cluster-level policies (NetworkPolicy, RBAC, PSS, Gatekeeper): `k8s-security-policies`. Production change safety (rollout/rollback): `kubernetes-specialist` reference `production-change-safety.md`.

## 1. Gather requirements (ask only what is missing)

Workload type (stateless / stateful / batch), image and **pinned tag or digest**, ports, config and secrets, storage, external exposure, CPU/memory, scaling, health endpoints, target namespace and cluster version.

## 2. Choose the workload kind

| Need | Kind |
|------|------|
| Stateless service | Deployment (+ HPA) |
| Stable identity or per-replica storage | StatefulSet + headless Service + `volumeClaimTemplates` |
| One per node (agents, log shippers) | DaemonSet |
| Run to completion / scheduled | Job / CronJob (`concurrencyPolicy`, `startingDeadlineSeconds`, history limits) |
| Helper container sharing pod lifecycle | sidecar (native sidecar `initContainers` with `restartPolicy: Always` on 1.29+) |

## 3. Non-negotiable defaults

```yaml
spec:
  template:
    spec:
      securityContext: { runAsNonRoot: true, runAsUser: 1000, fsGroup: 1000, seccompProfile: { type: RuntimeDefault } }
      automountServiceAccountToken: false      # unless the pod calls the API
      containers:
        - name: app
          image: registry/app:1.4.2             # never :latest
          securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: [ALL] } }
          resources: { requests: { cpu: 100m, memory: 128Mi }, limits: { memory: 256Mi } }
          readinessProbe: {}                    # fill in: gates traffic
          livenessProbe: {}                     # fill in: restarts only truly stuck processes
          startupProbe: {}                      # slow starters: failureThreshold x periodSeconds = max start time
```

- Read-only root FS needs `emptyDir` mounts for `/tmp` and any write path.
- Memory limit = request for predictable behavior; be careful with CPU limits (throttling); requests == limits gives Guaranteed QoS.
- Liveness must not depend on downstream services (cascading restarts); readiness may.
- Production: >= 2 replicas, `PodDisruptionBudget`, topology spread or anti-affinity across zones/nodes, `RollingUpdate` with `maxUnavailable: 0`, `terminationGracePeriodSeconds` plus a `preStop` sleep so endpoints drain.
- Config in ConfigMap, credentials in Secret (generated or from an external secret store, never committed; see `secrets-management`). Standard labels: `app.kubernetes.io/name|instance|version|component|part-of|managed-by`.

## 4. Validate

```bash
kubectl apply --dry-run=server -f manifest.yaml     # needs cluster; --dry-run=client otherwise
kubeconform -strict -summary manifest.yaml           # kubeval is unmaintained
kube-score score manifest.yaml
kube-linter lint manifest.yaml
```

## Troubleshooting quick map

Pod not starting: `kubectl describe pod` (events: image pull, scheduling, quota), `kubectl get events --sort-by=.lastTimestamp`. Service unreachable: `kubectl get endpoints <svc>` empty means selector/label or readiness mismatch. Config not loading: names, namespace, key names. Deeper cases: `kubernetes-specialist` troubleshooting reference.

## Which reference to load

| Need | Reference |
|------|-----------|
| Full Deployment, Service, ConfigMap, Secret, PVC YAML recipes | `references/resource-recipes.md` |
| Labels/annotations, multi-resource file organisation, stateless/stateful/job/multi-container patterns | `references/organization-and-patterns.md` |
| Exhaustive Deployment spec options / Service types and networking | `references/deployment-spec.md`, `references/service-spec.md` |
| Starting-point files | `assets/deployment-template.yaml`, `assets/service-template.yaml`, `assets/configmap-template.yaml` |
