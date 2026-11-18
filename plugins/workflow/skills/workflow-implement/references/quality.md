# Quality: tests, verification and review

Used by `workflow-implement` in the small-plan shortcut (Step 0) and in Steps 3, 4 and 5. Each unit agent already runs tests, verification and review for its own unit; this file defines what the orchestrator checks on top of that.

## Table of contents

- Testing rules
- Reading a unit's quality result
- Feature-level gates (Step 5)
- Feature-level reviewer prompt
- Acceptance matrix

## Testing rules

Shared by every stack and by the small-plan shortcut:

- The smallest suite that would catch a real regression. Coverage is informational, never a goal.
- Reuse existing test infrastructure; extend existing test files before creating new ones.
- Pure logic: unit test, one per rule or boundary (parameterized: at most 8 rows).
- Orchestration and CRUD: integration test per flow on the real stack (real internal collaborators, real or containerized database); fake only the process boundary (external HTTP, broker, clock).
- Frontend: Testing Library through user-visible behavior; mock only the network boundary.
- Acceptance scenarios drive the test level: each `[unit]` and `[integration]` scenario of the plan (`S2-AC1`) has at least one test at that level, built from its Given (arrange), When (act) and Then/And (assert); an Examples table is one parameterized test. The scenario id goes in the test name or in a comment on the test.
- E2E only for scenarios tagged `[e2e]` (usually the main happy path and flows that cross units), and only when the project has an E2E setup; otherwise they are listed as not automated. `[manual]` scenarios get no test and go to the user's checklist.
- No tests for getters, DTOs, mappers, wiring, config, styling or framework behavior.
- Every test must name the real bug it catches; delete the ones that cannot.

## Reading a unit's quality result

After each unit agent returns, open `artifacts/<stack>/<slug>/` and read the quality file (`quality.md`). If it is missing, the unit skipped its quality phase: mark it ⚠️ Partial ("quality phase not run") and do not treat it as done.

Extract into `implementation-status.md`:

| Column | Value |
|--------|-------|
| Tests | `✅ n/n` (passed/total), `❌ n failing`, or `—` if not run |
| Review | `✅ Approved`, `⚠️ Minor fixes`, `❌ Changes required`, or `—` if not run |

A unit is ✅ Done only when its tests pass, its gates did not fail and no Critical or High finding is unresolved. Otherwise mark it ⚠️ Partial and list the pending items in the Notes of the Final Report.

## Feature-level gates (Step 5)

Run each gate yourself, on the whole tree, for every detected stack (fullstack: run both). Use the project's own scripts; a gate that is not configured is recorded as "not configured", not as passed. Never report a result from a command that did not run.

| Stack | Gates |
|-------|-------|
| Java | `./mvnw verify` / `./gradlew build` (compile + tests); static analysis if configured (Checkstyle, SpotBugs, PMD); dependency scan if configured (OWASP Dependency-Check) |
| Node.js / NestJS | `npx tsc --noEmit` (TypeScript), `lint` script, `build` script, test script, `npm audit --omit=dev` |
| Next.js | as Node.js, with `next build` as the build gate |
| React | as Node.js |
| Python | `ruff check`, `mypy`/`pyright` if configured, `pytest`, `pip-audit`/`bandit` if available |

Failed build, type-check, lint or tests are blockers. Audit findings are reported, never auto-upgraded.

## Feature-level reviewer prompt

Spawn once, after the tests and gates pass (or after the last fix round). Read-only: the reviewer reports, it does not edit.

```
Agent:
  subagent_type: programming-skills:code-reviewer
  description: "Feature review: <Feature Name>"
  prompt: |
    Review the whole <Feature Name> feature as one change, not story by story. Each unit was already
    reviewed on its own; look for what only shows up across units.

    ## Read first
    - .specs/features/<date>-<feature-name>/spec.md (legacy: 01-requirements.md or exploration.md)
    - .specs/features/<date>-<feature-name>/plan.md (acceptance criteria and architectural decisions)
    - .specs/features/<date>-<feature-name>/implementation-status.md (units and files per unit)
    - The diff of the feature: `git diff <base>...HEAD`, or `git status` + `git diff` when uncommitted.

    ## Check
    1. Acceptance criteria: for every scenario of every unit in plan.md (by id, e.g. S2-AC1), decide
       Met / Partially met / Not met / Not verifiable, with the test that proves it (test name) or, for
       [manual] and non-automated [e2e] scenarios, the code that delivers it (file:line). A [unit] or
       [integration] scenario without a test is at most Partially met. Then check the "Spec Coverage"
       table of plan.md: every AC-n of spec.md is covered by scenarios that are Met.
    2. Integration between units: contracts between stories (API shapes, events, types, migrations
       order) agree on both sides; no unit relies on something another unit changed incompatibly.
    3. Duplication and inconsistency across units: same logic implemented twice, divergent naming or
       error handling.
    4. Plan conformance: architectural decisions of plan.md respected; unapproved deviations flagged.
    5. Scope: nothing implemented beyond the plan.
    6. Tests: critical flows covered once at the right level; flag missing coverage of a core flow and
       redundant or trivial tests (mock-heavy tests, getters, mappers).
    7. Security and data safety across the whole change (authz on every new entry point, input
       validation, secrets, migrations that cannot be rolled back).

    ## Output
    Findings with severity (Critical, High, Medium, Low), file:line, and a specific fix. Then the
    acceptance matrix (below) and an overall assessment: Approved / Approved with minor fixes /
    Requires changes. Do not edit any file.
```

Save the answer to `.specs/features/<date>-<feature-name>/review.md`.

## Acceptance matrix

Append to `implementation-status.md` under "Feature Review":

```markdown
## Feature Review
**Assessment:** Approved | Approved with minor fixes | Requires changes
**Findings:** C Critical | H High | M Medium | L Low   (details in review.md)

| Scenario | Level | Spec | Status | Evidence |
|----------|-------|------|--------|----------|
| S1-AC1 | integration | AC-1 | ✅ Met / ⚠️ Partial / ❌ Not met / ❔ Not verifiable | <test name, or file:line for manual/e2e> |

**Manual checks for the user:** <the `[manual]` scenarios and the `[e2e]` ones without an automated test, with their Given/When/Then, or "None">
```

Tick the matching acceptance-criteria checkboxes in `plan.md` only for rows that are ✅ Met and whose tests pass. Leave the rest unticked. The plan's "Definition of Done" is global: tick it only when every unit is done.
