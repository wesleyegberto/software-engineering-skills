---
name: helm-chart-scaffolding
description: Create, structure, validate and package Helm charts for Kubernetes applications - Chart.yaml, values design and schema, template helpers, dependencies, multi-environment values, hooks and tests, packaging and OCI publishing. Use when creating a Helm chart, templating Kubernetes manifests, managing per-environment values, adding chart dependencies or hooks, or debugging helm template, lint and install failures.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Helm Chart Scaffolding

Base manifests and their security/probe defaults: `k8s-manifest-generator`. Rollout/rollback safety for releases: `kubernetes-specialist` reference `production-change-safety.md`.

## Workflow

1. `helm create <name>` then prune unused templates; or copy `assets/Chart.yaml.template` and `assets/values.yaml.template`. Layout details: `references/chart-structure.md`.
2. Chart.yaml: `apiVersion: v2`, `version` (chart SemVer, bump on every chart change) separate from `appVersion` (the app image version).
3. Design `values.yaml` as the public API of the chart: flat and documented with comments, sensible secure defaults (the `k8s-manifest-generator` baseline: non-root, read-only FS, resources, probes), image as `repository`/`tag`/`digest`, every optional resource behind `enabled`. Add `values.schema.json` so bad values fail at `helm lint`/`install`.
4. Templates: shared names/labels in `_helpers.tpl` (`include`, not copy-paste), `{{- ... -}}` whitespace control, `toYaml | nindent N` for blocks, `required "msg" .Values.x` for mandatory values, `checksum/config` pod annotation to roll pods when a ConfigMap changes, `NOTES.txt`.
5. Dependencies: pin exact or tight ranges in `Chart.yaml`, `helm dependency update` commits `Chart.lock`; gate with `condition:`/`tags:`; configure subcharts under their name key in values; `global:` for cross-chart values.
6. Environments: one chart, layered values files (`values.yaml` + `values-prod.yaml`, `-f` order matters, last wins); never fork the chart per environment; no secrets in values files (`secrets-management`, External Secrets, helm-secrets/SOPS).
7. Hooks and tests: `helm.sh/hook` for migrations (`pre-upgrade`, with `hook-delete-policy`), `helm test` pods in `templates/tests/`; hooks are not part of the release manifest, so they are not rolled back.
8. Validate before publishing:

```bash
helm lint ./chart --strict
helm template rel ./chart -f values-prod.yaml --debug | kubeconform -strict -
helm install rel ./chart --dry-run --debug
./scripts/validate-chart.sh ./chart
```

9. Package and publish: `helm package`, OCI registry (`helm push chart.tgz oci://registry/charts`) preferred over index.yaml repos; sign with `--sign` / provenance if required.

## Gotchas

- CRDs in `crds/` are installed once and never upgraded or deleted by Helm: manage CRD upgrades separately.
- `helm upgrade --install --atomic --wait --timeout` for safe CI deploys (rolls back on failure); `helm rollback rel N` for manual rollback.
- `lookup` returns empty under `helm template` and `--dry-run`, do not make logic depend on it without a fallback.
- Changing selector labels breaks upgrades (immutable); keep `selectorLabels` minimal and stable.

## Troubleshooting

`helm template --debug` (render errors), `helm get manifest rel` (what was applied), `helm dependency list`, `helm history rel`, `kubectl get events --sort-by=.lastTimestamp`.

## Which reference to load

| Need | Reference |
|------|-----------|
| Directory layout and file conventions | `references/chart-structure.md` |
| Step-by-step Chart.yaml, values, template, helper examples | `references/chart-build-steps.md` |
| Dependencies, packaging, multi-env values, hooks/tests, conditional/looped/global template patterns | `references/dependencies-packaging-hooks.md` |
| Starter files / validation | `assets/*.template`, `scripts/validate-chart.sh` |
