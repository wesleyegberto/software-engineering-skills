# Quality: tests, verification and review

Used by `workflow-implement` (small-plan shortcut, Steps 3, 4 and 5). Unit agents test and verify their own unit; this file defines what the orchestrator checks on top. The code review and the check against the PRD and the spec run once, on the whole feature ("Feature-level verification").

## Definition of Done

Applies to every enabler and story, in `/workflow-implement` and in the factory; plans do not repeat it. A unit is done when:

- all its tasks are completed;
- every acceptance scenario of the unit has a passing test at its tagged level, named or commented with the scenario id (`[manual]` ones, and `[e2e]` ones without an E2E setup, listed for the user);
- its spec items (`**Delivers:**`) are implemented as `spec.md` describes them;
- the code review has no unresolved Critical or High finding (factory: per unit; `/workflow-implement`: once on the whole feature, after every unit);
- the build, lint and test gates did not fail, and no regression was introduced;
- the documentation it affects is updated.

## Testing rules

- The smallest suite that would catch a real regression. Coverage is informational, never a goal.
- Reuse existing test infrastructure; extend existing test files before creating new ones.
- Pure logic: unit test, one per rule or boundary (parameterized: at most 8 rows).
- Orchestration and CRUD: integration test per flow on the real stack (real internal collaborators, real or containerized database); fake only the process boundary (external HTTP, broker, clock).
- Frontend: Testing Library through user-visible behavior; mock only the network boundary.
- No tests for getters, DTOs, mappers, wiring, config, styling or framework behavior.
- Every test must name the real bug it catches; delete the ones that cannot.
- **Never weaken a check to make it pass.** When a test, lint rule, type check, coverage threshold or gate fails, fix the cause in the code. Do not edit a test to fit a wrong result or loosen an assertion; skip or delete a test (`@Disabled`, `xfail`, `.skip`); add a suppression (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); lower a threshold or narrow what a check covers; or bypass a gate (`-DskipTests`, `--no-verify`). Change a test only when the expected behavior itself changed. If the rule is wrong or the check cannot apply, stop and report it as a blocker with the evidence: the user decides.

## Acceptance scenarios

Single source of this rule: pasted into each unit prompt (`agent-prompt.md`) and read by the workflow factory. Edit it here only.

- The unit's acceptance criteria are scenario ids (`SC-3`) with one test-level tag each; their Given/When/Then are under "Scenarios of this unit" in the prompt, copied from `spec.md`. An enabler may instead have its own short criteria (`E1-AC1`).
- Write at least one test per `[unit]` and `[integration]` scenario, at that level: Given = arrange (with the scenario's data), When = act, Then/And = assert. An Examples table is one parameterized test.
- Put the scenario id in the test name or in a comment on the test (e.g. `// SC-3`).
- Implement the spec items the unit lists under "Delivers" (`API-n`, `DATA-n`, `INT-n`, `NFR-n`) exactly as `spec.md` describes them.
- `[e2e]`: write the test only if the project already has an E2E setup; otherwise report the scenario as not automated. The feature gates run the E2E suite once. `[manual]`: no test; report it for the user to check.
- A plan without `spec.md` writes its criteria inline (`S2-AC1` with Given/When/Then, or a plain bullet): treat each as one scenario, with its id or its text.

## Reading a unit's quality result

`scripts/quality_result.py <folder> <unit> --record` applies the rules below (and writes the result to `implementation-status.md` through `scripts/impl_status.py`); the prose is its specification and the manual path. After each unit returns, read `artifacts/<stack>/<slug>/quality.md`. Missing: the unit skipped its quality phase, so mark it ⚠️ Partial ("quality phase not run").

In `implementation-status.md`, set Tests to `✅ n/n` (passed/total), `❌ n failing`, or `—` if not run. Review stays `—` until "Recording the result".

Then compare the unit's "Scenario tests" lines with its acceptance criteria in `plan.md`: a `[unit]`/`[integration]` scenario with no line, or a failing test, is unmet. Confirm in the code, not the report: search for each such `SC-n` in the files the unit changed (`git status --porcelain -uall`, or its file list) and in the test files of its "Scenario tests"; an id found nowhere has no test. Send the unit back once with the missing ids (same agent if still running, otherwise a targeted fix agent), then mark it ⚠️ Partial if still missing. Keep the lines: the feature reviewer starts from them.

✅ Done here means the Definition of Done minus its code review item (met by the feature verification): tests pass, gates did not fail, every `[unit]`/`[integration]` scenario has a passing test. Otherwise ⚠️ Partial, with the pending items under "Known issues / follow-up" of the Final Report.

## Unit-level verification in a monorepo

A unit may mark several projects (`**Project:** apps/api, apps/web`, main first in `plan.md`). Its agent verifies each one on its own with `verify.sh --project <folder>` and writes one "Quality result" block per project in `quality.md`. When you read it (above), the unit is ✅ only if every project's block is clean; a failing project makes the unit ⚠️ Partial or ❌ Failed with that project named.

## Feature-level gates (Step 5)

Run the gates with the verify script in the `scripts/` folder of `workflow-implement` (resolve it from that skill's base directory), from the project root (`WORKTREE_ROOT` in worktree mode):

```bash
bash <workflow-implement base dir>/scripts/verify.sh --out .specs/features/<date>-<feature-name>/verification.md
```

Without `--stack` or `--project` it verifies every detected stack (fullstack: both) and, in a monorepo whose root has no build file of its own (or only groups workspaces), every project below it; each row names its project (`java (apps/api)`). `--project <folder>[:stack]` (repeatable) verifies only those folders, running the gates from each one: this is what a unit does for the projects it marks. It runs only what the project configures, records a gate that is not configured as NOT CONFIGURED (not passed), takes test counts and coverage from the report files, and appends the tail of each failing log. Exit code 1 means a blocking gate failed. Never report a result from a command that did not run: a gate the script does not cover (Makefile target, custom script) you run yourself and record.

What the script runs per stack:

| Stack | Gates |
|-------|-------|
| Java | wrapper or `mvn`/`gradle`: build (`clean verify -DskipTests` / `assemble`); Checkstyle, SpotBugs, PMD if configured; tests (+ JaCoCo if configured); OWASP Dependency-Check if configured; heuristic secrets scan of `src/` (informational, `src/test` ignored) |
| Node.js / NestJS / React | package manager from the lockfile; `typecheck` script or `tsc --noEmit`; `lint`, `build` and `test` scripts; `npm audit --omit=dev` (pnpm/yarn equivalent) |
| Next.js | as Node.js; the `build` script is the `next build` gate |
| Angular | as Node.js (detected by `angular.json`); the `test` script must run headless in CI |
| Go | `go build ./...`, `go vet ./...`, `golangci-lint` if configured, `go test ./...`, `govulncheck` if installed |
| Rust | `cargo build --all-targets`, `cargo fmt --check` and `cargo clippy -D warnings` if installed, `cargo test`, `cargo audit` if installed |
| .NET | `dotnet build`, `dotnet test --no-build`, `dotnet list package --vulnerable` |
| Ruby | `rubocop` if `.rubocop.yml`; `rspec` (or `rake test`); `bundler-audit` if installed |
| PHP | `phpstan` and `phpcs` if configured; `composer test` or `phpunit`; `composer audit` |
| Python | via `uv run`/`poetry run` when used; `ruff check` and `ruff format --check`, `mypy`/`pyright` if configured, `pytest` (+ `--cov` with pytest-cov), `pip-audit`/`bandit` if available |

**End-to-end suite.** When `spec.md` has `[e2e]` scenarios, run the project's E2E command once (the one the codebase analysis names; start the application first if needed). No E2E setup: record "not configured" and list those scenarios as manual checks.

Failed build, type-check, lint, tests or E2E suite are blockers. Audit findings are reported, never auto-upgraded.

## Feature-level verification

The only code review of the feature, run once after tests and gates pass (or after the last fix round). Its checks and output format live in `workflow:workflow-verify`, mode `feature`; do not copy them here. Review skill per stack: `java:java-code-review` (Java), `python:python-code-review` (Python), `programming-skills:code-review-expert` (others); fullstack or monorepo: one entry per project (`apps/api (java)`; per stack when there is one project) with the skill and the files it covers, so two projects of the same stack are reviewed apart.

Load it **in this session** (`Skill`), not in a subagent: it coordinates its own clean-context verifiers and merges their findings. Do not read or judge the code yourself while it runs. Inputs (no `context`: this is not a clean session):

```
Skill: workflow:workflow-verify, mode `feature`

- Feature folder: .specs/features/<date>-<feature-name>/ (prd.md, spec.md, plan.md, architecture.md for L/XL)
- Diff to verify: `git diff <base>...HEAD`, or, when uncommitted, `git diff HEAD` plus the untracked
  files (`git status --porcelain -uall`; read them)
- Conventions (read only if an id or status is unclear): <absolute path of workflow-intake/references/conventions.md>
- Implementation status: implementation-status.md (units, files per unit, "Scenario tests" lines; check them in the code)
- Test suite: <result of Step 5, item 1>
- Code review skill: <see above; fullstack or monorepo: `project (stack) → skill → files`>
- Output: write the findings, the acceptance matrix and the assessment to
  .specs/features/<date>-<feature-name>/review.md, then summarize in at most five lines.
- Re-review (only after a fix round): changed files <list>; previous report review.md
```

It writes only `review.md`. Recording the result is yours.

## Recording the result

Findings and matrix live only in `review.md`. From it, update `implementation-status.md`:

- **Review column** of each unit (`scripts/impl_status.py set <folder> <unit> --review approved|minor|required`), from the findings it owns: any Critical/High → `❌ Changes required`; only Medium/Low → `⚠️ Minor fixes`; none → `✅ Approved`. `cross-unit` findings change no cell; they go in the Final Report. After a re-review, update only the units owning the changed files.
- **Feature Review**:

```markdown
## Feature Review
**Assessment:** Approved | Approved with minor fixes | Requires changes — C Critical, H High, M Medium, L Low; X / Y scenarios met. Matrix and findings: [review.md](review.md)
```

Tick acceptance-criteria checkboxes in `plan.md` only for rows ✅ Met whose tests pass.
