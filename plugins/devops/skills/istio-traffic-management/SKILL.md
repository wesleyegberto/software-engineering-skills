---
name: istio-traffic-management
description: Configure Istio traffic management - VirtualService routing, DestinationRule subsets, canary and blue-green traffic splitting, circuit breakers and outlier detection, retries and timeouts, mirroring, fault injection, ingress Gateway, load balancing, and istioctl debugging. Use when implementing service mesh traffic policy, progressive delivery on Istio, resilience policies, or debugging mesh routing that does not behave as expected.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Istio Traffic Management

Security (mTLS, AuthorizationPolicy): `mtls-configuration`. Kubernetes-native edge routing without a mesh: Gateway API (see `kubernetes-specialist` networking reference). Rollout strategy choice: `deployment-pipeline-design`.

## Resource model

Client -> Gateway -> VirtualService (routing: match, weight, retry, timeout, mirror, fault) -> DestinationRule (policy after routing: subsets, load balancing, connection pool, outlier detection, TLS) -> Service/pods. ServiceEntry adds external hosts to the mesh.

## Decisions

| Goal | Use |
|------|-----|
| Version split / canary | DestinationRule `subsets` by `version` label + VirtualService weighted routes; shift 1 -> 5 -> 25 -> 50 -> 100 while watching error rate and latency; automate with Argo Rollouts or Flagger |
| Header-based dark launch / testers | VirtualService `match` on header, default route to stable |
| Protect a failing dependency | `outlierDetection` (ejects bad endpoints) plus `connectionPool` limits; this is Istio's circuit breaker |
| Transient failures | `retries` (attempts 2-3, `perTryTimeout`, `retryOn: 5xx,connect-failure,reset`) only for idempotent calls |
| Bound latency | `timeout` on the route; client timeout must exceed the sum of retry budget |
| Test with real traffic | `mirror` + `mirrorPercentage` to a shadow service (responses discarded; make sure the shadow has no side effects) |
| Chaos | `fault.delay` / `fault.abort` on a percentage of requests, in test environments |
| Sticky sessions | `consistentHash` (header, cookie, source IP) |
| Edge | Gateway + VirtualService bound by `gateways:`; TLS termination via credentialName secret |

## Rules and pitfalls

- Subset labels must exist on pods before the VirtualService references them, otherwise 503 (`NR`/`UH` flags). Keep the DestinationRule apply before or together with the VirtualService.
- Retry multiplication: app retries x sidecar retries x upstream retries cascade into overload; set retries in one place and cap them.
- Always set timeouts; the default route timeout is disabled (0s).
- One DestinationRule per host (conflicting rules are merged unpredictably); a VirtualService host must match the Service or Gateway host.
- Canary percentages apply per request, not per user; use header or cookie hashing for user-consistent canaries.
- Start simple, add policy incrementally, validate with `istioctl analyze` before apply.

## Debugging

```bash
istioctl analyze -n <ns>                        # config problems
istioctl proxy-status                           # xDS sync state
istioctl proxy-config routes deploy/<app> -o json
istioctl proxy-config clusters|endpoints deploy/<app>
istioctl proxy-config log deploy/<app> --level debug
```

Envoy response flags in access logs: `UH` no healthy upstream, `NR` no route, `UF` upstream failure, `URX` retry limit, `UO` overflow (circuit breaker).

## Which reference to load

`references/templates.md` for full YAML: basic routing, canary, circuit breaker, retry/timeout, mirroring, fault injection, ingress Gateway, load balancing.
