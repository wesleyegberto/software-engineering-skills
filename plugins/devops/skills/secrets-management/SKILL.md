---
name: secrets-management
description: Secure secrets management for CI/CD and Kubernetes - choosing between Vault, AWS Secrets Manager, Azure Key Vault, GCP Secret Manager and native GitHub/GitLab secrets, OIDC instead of static credentials, rotation, External Secrets Operator, and secret scanning (gitleaks, TruffleHog). Use when handling credentials in pipelines, rotating secrets, removing hardcoded or leaked secrets, or securing CI/CD environments.
metadata:
  scope: infrastructure
  version: "2.0.0"
---

# Secrets Management

## Choose the mechanism

| Situation | Use |
|-----------|-----|
| CI job needs cloud access (AWS/Azure/GCP) | OIDC federation (short-lived token, no stored key); see `github-actions-templates` security reference |
| Multi-cloud / need dynamic secrets, leases, PKI, audit | HashiCorp Vault (JWT/OIDC auth from CI, dynamic DB credentials) |
| Single cloud, native integration, managed rotation | AWS Secrets Manager / Azure Key Vault / GCP Secret Manager |
| A few static values per repo/environment | GitHub environment secrets / GitLab protected + masked variables |
| Secrets consumed by Kubernetes pods | External Secrets Operator (or CSI driver) syncing from the manager; Sealed Secrets/SOPS when secrets must live in Git |
| Terraform | Reference by data source/ARN; remember values land in state, so encrypt and restrict the backend |

## Rules

1. Never commit secrets; one secret set per environment; least-privilege, per-pipeline identity.
2. Prefer short-lived and dynamic credentials over rotated static ones; if static, automate rotation and design consumers to reload (version staging labels, dual-credential overlap window).
3. Scope production secrets to protected branches/environments with required approval; do not expose to fork PRs.
4. Mask in logs, never pass as command-line args (visible in `ps`), never write to artifacts or caches, disable `set -x` around them.
5. Audit logging on the secret store; alert on unusual reads.
6. Scan: pre-commit hook plus CI scan (gitleaks/TruffleHog, platform push protection). A leaked secret is compromised: rotate first, then remove from history.
7. Kubernetes Secrets are base64, not encryption: enable etcd encryption at rest, RBAC on `secrets`, avoid env vars where files work.

## Which reference to load

| Need | Reference |
|------|-----------|
| Vault setup, GitHub Actions / GitLab CI with Vault, AWS Secrets Manager store/retrieve, Terraform | `references/vault-and-cloud-managers.md` |
| GitHub org/repo/environment secrets, GitLab protected and masked variables | `references/platform-secrets.md` |
| Automated and manual rotation, External Secrets Operator manifests, pre-commit and CI scanning | `references/rotation-eso-scanning.md` |
