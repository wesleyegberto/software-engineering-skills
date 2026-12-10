# GitHub Actions security hardening checklist

Use for every new or reviewed workflow.

## Permissions and secrets

- Workflow-level `permissions: contents: read`; widen per job only (`id-token: write` for OIDC, `packages: write`, `pull-requests: write`, `security-events: write`).
- Secrets only through `env`/`with`, never echoed, never in artifacts or job outputs; use environment-scoped secrets and protection rules (required reviewers, branch restriction) for production.
- Prefer OIDC to long-lived cloud keys: AWS IAM role with trust policy on the GitHub OIDC provider, Azure workload identity federation, GCP workload identity provider. Requires `id-token: write`.
- Never interpolate untrusted input (`github.event.pull_request.title`, branch names, issue bodies) directly in `run:` scripts; pass through `env:` and quote. Be careful with `pull_request_target` and `workflow_run`: they run with secrets against fork code.

## Action pinning

- Never `@main`/`@latest`. Trade-off: major tag (`@v4`) is low-maintenance; full commit SHA is the only immutable reference (use for third-party and security-sensitive actions, keep a `# v4.1.2` comment, update with Dependabot/Renovate).
- Prefer first-party (`actions/*`) and verified publishers; audit third-party actions before adoption.
- Enable Dependabot for `github-actions` ecosystem.

## Concurrency, caching, retention

- Deploy jobs: `concurrency: { group: deploy-${{ github.ref }}, cancel-in-progress: false }`. PR builds: `cancel-in-progress: true`.
- Use the setup-* built-in cache or `actions/cache` keyed on `hashFiles('**/lockfile')` with `restore-keys` fallback.
- Set `retention-days` on artifacts; set `timeout-minutes` on every job.

## Scanning and supply chain

- Dependency review on PRs, CodeQL on push/PR/schedule, container scan (Trivy) before push, SBOM generation, image signing (cosign) where required, secret scanning with push protection.
- Validate workflows with `actionlint` (and `zizmor` for security lint); test risky changes in a fork first.
- Protect production: environments with required reviewers, branch protection, no hardcoded credentials.

## Self-hosted runners

Only for private repos or trusted workflows; ephemeral runners, no persistent credentials, network-segmented.
