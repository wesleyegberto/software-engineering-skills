---
name: k8s-security-policies
description: Kubernetes security policy design - Pod Security Standards (replacement of removed PodSecurityPolicy), default-deny NetworkPolicy, least-privilege RBAC, admission control with Gatekeeper or Kyverno, and Istio mTLS/AuthorizationPolicy. Use when securing a cluster or namespace, isolating networks between workloads, writing or auditing RBAC, enforcing pod security or compliance (CIS, NIST), or debugging a denied request or a NetworkPolicy that does not work.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Kubernetes Security Policies

Pod-level hardening for a single workload is in `k8s-manifest-generator`; mesh mTLS in `mtls-configuration`; secrets in `secrets-management`.

## Layering order (apply in this order)

1. **Pod Security Admission** (PodSecurityPolicy was removed in 1.25). Label every namespace: `pod-security.kubernetes.io/enforce|audit|warn: <level>`. `restricted` requires runAsNonRoot, seccompProfile RuntimeDefault, allowPrivilegeEscalation false, capabilities drop ALL (example in `k8s-manifest-generator`).
   - `restricted` for application namespaces (target); `baseline` when legacy workloads need migration time (set `enforce: baseline`, `warn/audit: restricted` to see what would break); `privileged` only for system namespaces (CNI, CSI, node agents).
2. **NetworkPolicy**: default-deny ingress and egress per namespace, then allow explicitly: app tiers, DNS (UDP/TCP 53 to kube-dns), monitoring scrape, ingress controller. Requires a CNI that enforces NetworkPolicy (Calico, Cilium, etc.); with a non-enforcing CNI policies are silently ignored. Egress to cloud metadata (169.254.169.254) should be blocked for workloads that do not need it.
3. **RBAC**: namespaced Role + RoleBinding by default; ClusterRole only for cluster-scoped resources; bind to groups, not individuals; dedicated ServiceAccount per workload (not `default`), `automountServiceAccountToken: false` unless needed. Avoid wildcards, and treat as privileged: `secrets` get/list, `pods/exec`, `escalate`, `bind`, `impersonate`, `create pods` (can mount anything), `nodes/proxy`.
4. **Admission policy** (Gatekeeper or Kyverno): enforce what PSA cannot: allowed registries, required labels/limits, no `:latest`, signed images. Roll out in `audit`/`warn` mode first, then enforce.
5. **Mesh**: STRICT mTLS plus AuthorizationPolicy default-deny (see `mtls-configuration`).
6. **Quotas**: ResourceQuota and LimitRange per tenant namespace; audit logging; etcd secrets encryption; image scanning in CI.

## Compliance mapping

CIS Kubernetes Benchmark: RBAC authorization, audit logging, PSS, network policies, secrets encryption at rest, node authentication (scan with kube-bench). NIST: defense in depth, segmentation, monitoring, access control.

## Troubleshooting

```bash
kubectl auth can-i list pods --as system:serviceaccount:<ns>:<sa> -n <ns>   # effective RBAC
kubectl auth can-i --list --as system:serviceaccount:<ns>:<sa> -n <ns>
kubectl describe networkpolicy -n <ns>                                      # selectors match pod labels?
kubectl label ns <ns> --list | grep pod-security                            # PSA level
```

NetworkPolicy "not working": CNI does not enforce; policy `podSelector` does not match; DNS egress missing after default-deny; namespaceSelector needs the `kubernetes.io/metadata.name` label. Pod rejected: read the PSA/Gatekeeper message in the event, fix the pod spec instead of loosening the level.

## Which reference to load

| Need | Reference |
|------|-----------|
| Default-deny, frontend-to-backend, DNS NetworkPolicies; Role/ClusterRole/RoleBinding; Gatekeeper ConstraintTemplate and Constraint; Istio PeerAuthentication and AuthorizationPolicy | `references/policy-templates.md` |
| RBAC patterns (read-only, namespace admin, CI deployer, audit) | `references/rbac-patterns.md` |
| NetworkPolicy starter file | `assets/network-policy-template.yaml` |
