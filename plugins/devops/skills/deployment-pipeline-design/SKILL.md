---
name: deployment-pipeline-design
description: Design multi-stage CI/CD and continuous delivery pipelines - stage layout, approval gates, rolling/blue-green/canary/feature-flag strategy choice, automated rollback, post-deploy verification and DORA metrics. Use when architecting deployment workflows, adding gates or progressive delivery to a pipeline, choosing a deployment strategy, planning rollback, or setting up GitOps promotion across environments.
metadata:
  scope: infrastructure
  version: "2.0.0"
  related-skills: terraform-engineer
---

# Deployment Pipeline Design

Platform syntax lives in `github-actions-templates` and `gitlab-ci-patterns`; secrets in `secrets-management`; release-time resilience in `release-it`.

## Stage flow

Source -> Build (once, immutable artifact) -> Test (unit, integration, security scan) -> Staging deploy -> E2E/smoke -> Approval gate -> Production deploy (strategy) -> Verification -> Automated rollback on failure.

Principles: build once and promote the same artifact (digest, not rebuilt); fail fast (cheap tests first, independent jobs in parallel); environment parity; every deploy reversible; deploy small and often.

## Choose the deployment strategy

| Strategy | Use when | Cost / risk |
|----------|----------|-------------|
| Rolling | stateless service, backward-compatible change, default | brief mixed-version window; slow rollback |
| Blue-green | need instant rollback or DB-compatible cutover, can afford 2x capacity | schema changes must work for both versions |
| Canary | high traffic, measurable SLI, want blast-radius control | needs metrics-driven analysis and traffic splitting (mesh/ingress, Argo Rollouts, Flagger) |
| Feature flag | decouple deploy from release, per-cohort rollout | flag debt; test both paths; remove flags after rollout |

Database changes: expand/contract (additive migration first, code, then cleanup) so any version can roll back.

## Choose the approval gate

| Gate | Use when |
|------|----------|
| None (auto) | non-production, or production with strong automated verification and rollback |
| Manual approval | production for regulated/high-risk services (use platform environments with required reviewers) |
| Time window | avoid peak and Friday-afternoon deploys; allow emergency override with audit |
| Multi-approver | compliance (four-eyes), security-sensitive changes |

Gates should be rare and meaningful; a gate nobody reads is theatre. Prefer automated gates (tests, SLO burn, scan results) before human gates.

## Verification and rollback rules

- Define rollback triggers before deploying: failed health/readiness, error rate or latency above a threshold for N minutes, SLO burn rate, failed smoke test.
- Automate rollback to the previous artifact; keep the previous version deployable (retain images, charts).
- Verify after deploy with SLIs (error rate, p95 latency, saturation) and wait for metric stabilisation before declaring success (observe at least one scrape/evaluation window; 15 minutes for production).
- Track DORA: deployment frequency, lead time, change failure rate, MTTR; plus pipeline success rate and duration.

## Which reference to load

| Need | Reference |
|------|-----------|
| Manual / time-based / multi-approver gate YAML; rolling, blue-green, canary, feature-flag implementations | `references/approval-gates-and-strategies.md` |
| Full multi-stage pipeline example, automated and manual rollback, post-deploy Prometheus check | `references/orchestration-and-rollback.md` |
