---
name: gitlab-ci-patterns
description: GitLab CI/CD pipeline patterns - stages and rules, Docker build and push, multi-environment deploys with manual gates, Terraform pipelines, security scanning templates, caching, DAG and dynamic child pipelines. Use when creating or optimizing .gitlab-ci.yml, configuring GitLab Runners, deploying to Kubernetes from GitLab, or migrating a pipeline to GitLab CI.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# GitLab CI Patterns

Architecture (stages, gates, rollout strategy) is in `deployment-pipeline-design`; the GitHub equivalent is `github-actions-templates`; secrets in `secrets-management`.

## Defaults to apply

1. Pin image tags (`node:20`, digest for release images), never `latest`.
2. `rules:` instead of `only/except`; enable merge request pipelines (`workflow:rules` to avoid duplicate branch + MR pipelines).
3. `needs:` (DAG) to start jobs as soon as their inputs are ready instead of waiting for the whole stage.
4. Cache is for dependencies (key on lock-file hash via `cache:key:files`, `policy: pull` in consumers); artifacts are for build outputs passed between jobs (set `expire_in`).
5. `environment:` on deploy jobs for tracking and rollback; `when: manual` + protected environments for production.
6. Secrets as masked/protected CI/CD variables or an external secret store (Vault `id_tokens`/OIDC); never in the repo or job logs.
7. Include GitLab security templates (SAST, dependency/container scanning, secret detection) rather than hand-rolling scanners.
8. Reuse with `include:` and `extends:`/hidden jobs; use parent-child pipelines for monorepos and generated pipelines.
9. Use `resource_group` to serialise deploys per environment; `interruptible: true` on cancellable CI jobs.

## Which reference to load

| Need | Reference |
|------|-----------|
| Basic pipeline, Docker build/push, multi-environment deploy, Terraform pipeline, security scanning templates | `references/pipeline-templates.md` |
| Cache strategies, dynamic child pipelines | `references/caching-and-child-pipelines.md` |
