---
name: mtls-configuration
description: Configure mutual TLS for zero-trust service-to-service traffic - Istio PeerAuthentication and DestinationRule, cert-manager CA issuers, SPIFFE/SPIRE workload identity, Linkerd automatic mTLS, PERMISSIVE to STRICT migration, certificate rotation and handshake debugging. Use when securing internal service communication, rolling out strict mTLS, managing workload certificates and rotation, or debugging TLS handshake and 503/connection reset errors in a mesh.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# mTLS Configuration

Authorization (who may call what) is a separate layer: `k8s-security-policies` (AuthorizationPolicy, NetworkPolicy). Traffic routing: `istio-traffic-management`.

## Choose the approach

| Situation | Use |
|-----------|-----|
| Already running Istio | PeerAuthentication (mesh-wide `STRICT` in `istio-system`, namespace/workload overrides) + `ISTIO_MUTUAL` DestinationRules; Istio's built-in CA, or plug in your own root via cert-manager `istio-csr` |
| Want minimal mesh, automatic mTLS | Linkerd (on by default for meshed pods, identity via its trust anchor) |
| Workloads across clusters/clouds/VMs, need strong portable identity | SPIFFE/SPIRE (SVIDs), federate trust domains |
| mTLS for non-mesh apps or external clients | cert-manager `Certificate` + app-level TLS config |

Certificate hierarchy: offline root CA (long-lived) -> cluster intermediate CA -> short-lived workload certs (24h or less, auto-rotated). Never use self-signed leaf certs in production.

## Migration to STRICT (do not flip it directly)

1. Inject sidecars everywhere in scope; confirm all pods in the namespace are meshed (non-meshed clients break under STRICT).
2. Apply `PERMISSIVE` mesh-wide, watch telemetry for plaintext traffic (`connection_security_policy` != `mutual_tls` in Istio metrics, Kiali security view).
3. Move namespaces to `STRICT` one at a time, starting with low-risk ones; keep port-level `PERMISSIVE` exceptions only for probes/legacy ports, documented.
4. DestinationRule `tls.mode: ISTIO_MUTUAL` is auto-applied on modern Istio; explicit DRs with `DISABLE` or wrong mode are a frequent cause of failures.
5. Finish with default-deny AuthorizationPolicy using principals (`cluster.local/ns/<ns>/sa/<sa>`).

## Rotation and monitoring

- Alert on certificate expiry (cert-manager `certmanager_certificate_expiration_timestamp_seconds`, istiod `citadel_server_root_cert_expiry_timestamp`); plan root rotation (overlapping trust bundles) well before expiry.
- Check a workload cert: `istioctl proxy-config secret deploy/<app> -o json`; Linkerd: `linkerd identity -n <ns>`; pods pick up rotated certs without restart in the mesh (restart only for CA/root changes needing a bundle refresh).

## Debugging

```bash
istioctl x describe pod <pod>                       # effective mTLS mode and policies
kubectl get peerauthentication,destinationrule -A
istioctl proxy-config secret deploy/<app>           # cert chain, validity
istioctl proxy-config log deploy/<app> --level debug
kubectl logs deploy/<app> -c istio-proxy | grep -i tls
linkerd viz edges deployment -n <ns>; linkerd viz tap deploy/<app> --to deploy/<backend>
```

Typical causes: client not meshed while server is STRICT (connection reset), clock skew (certs "not yet valid"), mismatched trust domain/root after CA change, DestinationRule overriding TLS mode, probes hitting a STRICT port without rewrite.

## Which reference to load

`references/templates.md` for YAML: Istio STRICT PeerAuthentication, DestinationRule, cert-manager issuers with Istio, SPIFFE/SPIRE deployment, Linkerd.
