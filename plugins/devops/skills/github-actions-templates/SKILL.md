---
name: github-actions-templates
description: Production-ready GitHub Actions workflows - test, Docker build and push, Kubernetes deploy, matrix builds, reusable workflows, security scanning, environment approvals - plus the security hardening checklist (least-privilege permissions, action pinning, OIDC, concurrency). Use when creating, reviewing or hardening GitHub Actions CI/CD workflows, setting up reusable workflow templates, or wiring cloud deployments from GitHub.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# GitHub Actions Templates

Pipeline architecture (stages, gates, strategies) is in `deployment-pipeline-design`; GitLab equivalent is `gitlab-ci-patterns`; secrets in `secrets-management`.

## Before writing a workflow, decide

- Type and triggers: CI (`pull_request`, `push` to main), CD (`push` tags / `workflow_dispatch` / `workflow_run`), scheduled scans. Limit with `paths`/`branches`.
- Target and auth: cloud provider and whether OIDC is available (default to OIDC).
- Hosted vs self-hosted runners; expected duration and cache needs; approval requirements (GitHub environments).

## Defaults to apply

1. `permissions: contents: read` at workflow level, widen per job.
2. Pin actions (major tag minimum, SHA for third-party), never `@main`/`@latest`.
3. `concurrency` (cancel for PRs, do not cancel for deploys) and `timeout-minutes` on all jobs.
4. Cache through the setup action or `actions/cache` keyed on lock-file hash.
5. Build once, upload artifact/image by digest, deploy that exact artifact.
6. Matrix for versions/OS; `fail-fast: false` when you want the full compatibility picture.
7. Reusable workflows (`workflow_call`) for repeated pipelines, composite actions for repeated steps; pass secrets explicitly or `secrets: inherit` only within the same org.
8. Production deploys use an `environment:` with required reviewers; verify and roll back after deploy.
9. Lint with `actionlint` before merging.

## Which reference to load

| Need | Reference |
|------|-----------|
| Templates: test workflow, Docker build/push (GHCR/ECR), Kubernetes deploy, matrix build | `references/workflow-templates.md` |
| Reusable workflow definition and call, Trivy/CodeQL scanning, deployment with approvals | `references/reusable-security-deploy.md` |
| Security checklist: permissions, pinning policy, OIDC, untrusted-input injection, concurrency, retention, supply chain | `references/security-hardening.md` |
