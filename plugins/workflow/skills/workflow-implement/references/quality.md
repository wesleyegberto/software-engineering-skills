# Quality: tests, verification and review

Used by `workflow-implement` in the small-plan shortcut (Step 0) and in Steps 3, 4 and 5. Each unit agent already runs tests and verification for its own unit; this file defines what the orchestrator checks on top of that. The code review and the check against the PRD and the spec happen once, on the whole feature, after every unit is done ("Feature-level verification").

## Table of contents

- Testing rules
- Acceptance scenarios
- Reading a unit's quality result
- Feature-level gates (Step 5)
- Feature-level verification
- Recording the result

## Testing rules

Shared by every stack and by the small-plan shortcut:

- The smallest suite that would catch a real regression. Coverage is informational, never a goal.
- Reuse existing test infrastructure; extend existing test files before creating new ones.
- Pure logic: unit test, one per rule or boundary (parameterized: at most 8 rows).
- Orchestration and CRUD: integration test per flow on the real stack (real internal collaborators, real or containerized database); fake only the process boundary (external HTTP, broker, clock).
- Frontend: Testing Library through user-visible behavior; mock only the network boundary.
- Acceptance scenarios drive the test level: see the next section. The units write the E2E tests; the feature gates (Step 5) run them once, on the whole feature.
- No tests for getters, DTOs, mappers, wiring, config, styling or framework behavior.
- Every test must name the real bug it catches; delete the ones that cannot.

## Acceptance scenarios

The single source of this rule: `/workflow-implement` pastes this section into each unit prompt (`agent-prompt.md`) and the workflow factory reads it from here for its implementers. Edit it here only.

- The unit's acceptance criteria are scenario ids (`SC-3`) with one test-level tag each; their Given/When/Then are under "Scenarios of this unit" in the prompt, copied from `spec.md`. An enabler may instead have its own short criteria (`E1-AC1`).
- Write at least one test per `[unit]` and `[integration]` scenario, at that level: Given = arrange (with the scenario's data), When = act, Then/And = assert. An Examples table is one parameterized test.
- Put the scenario id in the test name or in a comment on the test (e.g. `// SC-3`).
- Implement the spec items the unit lists under "Delivers" (`API-n`, `DATA-n`, `INT-n`, `NFR-n`) exactly as `spec.md` describes them.
- `[e2e]`: write the test only if the project already has an E2E setup; otherwise report the scenario as not automated. `[manual]`: no test; report it for the user to check.
- A plan without `spec.md` writes its criteria inline (`S2-AC1` with Given/When/Then, or a plain bullet): treat each as one scenario, with its id or its text.

## Reading a unit's quality result

After each unit agent returns, open `artifacts/<stack>/<slug>/` and read the quality file (`quality.md`). If it is missing, the unit skipped its quality phase: mark it ⚠️ Partial ("quality phase not run") and do not treat it as done.

Extract into `implementation-status.md`:

| Column | Value |
|--------|-------|
| Tests | `✅ n/n` (passed/total), `❌ n failing`, or `—` if not run |
| Review | `—` here: filled once every unit is done, from the feature verification (see "Recording the result") |

Then compare the unit's "Scenario tests" lines with its acceptance criteria in `plan.md`: a `[unit]` or `[integration]` scenario with no line, or with a failing test, is unmet. Confirm it in the code, not in the report: Grep each such `SC-n` id in the files the unit changed (`git status --porcelain -uall`, or the unit's file list) and in the test files of its "Scenario tests" lines; an id found nowhere has no test. Send the unit back once with the missing ids (same agent, if it is still running; otherwise a targeted fix agent with the scenarios), then mark it ⚠️ Partial if they are still missing. This is an objective floor, done before any reviewer looks at the code; the feature reviewer still checks that each test asserts its scenario. Keep the lines: the feature reviewer starts from them.

A unit is ✅ Done only when it meets the Definition of Done of `conventions.md`; what you check here is that its tests pass, its gates did not fail and every `[unit]`/`[integration]` scenario has a passing test. The code review item of that definition is met by the feature-level verification, not per unit. Otherwise mark it ⚠️ Partial and list the pending items under "Known issues / follow-up" of the Final Report.

## Feature-level gates (Step 5)

Run each gate yourself, on the whole tree, for every detected stack (fullstack: run both). Use the project's own scripts; a gate that is not configured is recorded as "not configured", not as passed. Never report a result from a command that did not run.

| Stack | Gates |
|-------|-------|
| Java | `./mvnw verify` / `./gradlew build` (compile + tests); static analysis if configured (Checkstyle, SpotBugs, PMD); dependency scan if configured (OWASP Dependency-Check) |
| Node.js / NestJS | `npx tsc --noEmit` (TypeScript), `lint` script, `build` script, test script, `npm audit --omit=dev` |
| Next.js | as Node.js, with `next build` as the build gate |
| React | as Node.js |
| Python | `ruff check`, `mypy`/`pyright` if configured, `pytest`, `pip-audit`/`bandit` if available |

**End-to-end suite.** When `spec.md` has `[e2e]` scenarios, also run the project's E2E command once, on the whole feature (Playwright, Cypress, Selenium, ...: the one the codebase analysis names; start the application first if its setup requires it). No E2E setup: record "not configured" and list those scenarios as manual checks. The E2E suite runs here, not per unit: a unit rarely completes a whole journey.

Failed build, type-check, lint, tests or E2E suite are blockers. Audit findings are reported, never auto-upgraded.

## Feature-level verification

Run once, after the tests and gates pass (or after the last fix round). Read-only: the verification reports, it does not edit code. This is the only code review of the feature: the units skip theirs. The checks (scenarios, PRD coverage, spec items, integration between units, architecture, scope, tests, code review with security) and the output format (findings, acceptance matrix, assessment) live in the skill `workflow:workflow-verify`, mode `feature`; do not copy them here. The code review skill is the stack's: `java:java-code-review` for Java, `python:python-code-review` for Python, `programming-skills:code-review-expert` for the other stacks (fullstack: list one skill per stack and the files it covers; the verification applies each to its own files).

Load the skill **in this session** with the Skill tool; do not wrap it in a subagent. This session orchestrated the implementation, so the skill acts as coordinator: it spawns the clean-context verifiers itself (one, or one per review lens for a large feature), merges their findings and writes the report. Do not read the code or judge it yourself while it runs. Pass these inputs (do not pass `context`: this is not a clean session):

```
Skill: workflow:workflow-verify, mode `feature`

- Feature folder: .specs/features/<date>-<feature-name>/ (prd.md, spec.md, plan.md, architecture.md for L/XL)
- Diff to verify: `git diff <base>...HEAD` (the base branch the work started from), or, when
  uncommitted, `git diff HEAD` plus the untracked files (`git status --porcelain -uall`; read them
  with the Read tool)
- Conventions (read only if an id or status is unclear): <absolute path of workflow-intake/references/conventions.md>
- Implementation status: implementation-status.md has the units, the files per unit and the
  "Scenario tests" each unit reported (the verifiers start from them, but check them in the code)
- Test suite: <result of Step 5, item 1; always a pass here: the verification runs only after tests and gates pass>
- Code review skill: <review skill of the stack, see above; fullstack: `stack → skill → files` per stack>
- Output: write the findings, the acceptance matrix and the assessment to
  .specs/features/<date>-<feature-name>/review.md, then summarize in at most five lines.
- Re-review (only after a fix round): changed files <list>; previous report review.md
```

The skill writes only `review.md`; no other file, no code. Recording the result in the tracker is yours (next section).

## Recording the result

The findings and the matrix live only in `review.md`. From it, update `implementation-status.md` (nothing else in it):

- **Review column** of each unit row (enablers and stories), from the findings owned by that unit: any critical or high → `❌ Changes required`; only medium or low → `⚠️ Minor fixes`; none → `✅ Approved`. A `cross-unit` finding changes no cell; it goes in the Final Report. After a re-review, update only the units owning the changed files.
- **Feature Review**: a two-line summary pointing to the report:

```markdown
## Feature Review
**Assessment:** Approved | Approved with minor fixes | Requires changes — C Critical, H High, M Medium, L Low; X / Y scenarios met. Matrix and findings: [review.md](review.md)
```

Tick the matching acceptance-criteria checkboxes in `plan.md` only for rows that are ✅ Met and whose tests pass. Leave the rest unticked.
