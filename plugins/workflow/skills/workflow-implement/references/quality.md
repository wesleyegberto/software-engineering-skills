# Quality: tests, verification and review

Used by `workflow-implement` in the small-plan shortcut (Step 0) and in Steps 3, 4 and 5. Each unit agent already runs tests, verification and review for its own unit; this file defines what the orchestrator checks on top of that.

## Table of contents

- Testing rules
- Acceptance scenarios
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
| Review | `✅ Approved`, `⚠️ Minor fixes`, `❌ Changes required`, or `—` if not run |

Then compare the unit's "Scenario tests" lines with its acceptance criteria in `plan.md`: a `[unit]` or `[integration]` scenario with no line, or with a failing test, is unmet. Confirm it in the code, not in the report: Grep each such `SC-n` id in the files the unit changed (`git status --porcelain -uall`, or the unit's file list) and in the test files of its "Scenario tests" lines; an id found nowhere has no test. Send the unit back once with the missing ids (same agent, if it is still running; otherwise a targeted fix agent with the scenarios), then mark it ⚠️ Partial if they are still missing. This is an objective floor, done before any reviewer looks at the code; the reviewer still checks that each test asserts its scenario. Keep the lines: the feature reviewer starts from them.

A unit is ✅ Done only when its tests pass, its gates did not fail, every `[unit]`/`[integration]` scenario has a passing test, and no Critical or High finding is unresolved. Otherwise mark it ⚠️ Partial and list the pending items in the Notes of the Final Report.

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
    - .specs/features/<date>-<feature-name>/prd.md (validation criteria VC-n, business rules BR-n)
    - .specs/features/<date>-<feature-name>/spec.md (use cases, scenarios SC-n, contracts, NFRs, PRD coverage)
    - .specs/features/<date>-<feature-name>/architecture.md (size L/XL only: modules, components, impacts)
    - .specs/features/<date>-<feature-name>/plan.md (units, the scenarios and spec items each delivers, "Breakdown")
    - .specs/features/<date>-<feature-name>/implementation-status.md (units, files per unit, and the
      "Scenario tests" each unit reported: start from them)
    - The diff of the feature: `git diff <base>...HEAD`, or `git status` + `git diff` when uncommitted.

    ## Check
    1. Acceptance scenarios: for every SC-n of spec.md (and every E<n>-AC<m> of plan.md), decide
       Met / Partially met / Not met / Not verifiable, with the test that proves it (test name) or, for
       [manual] and non-automated [e2e] scenarios, the code that delivers it (file:line). A [unit] or
       [integration] scenario without a test is at most Partially met. Older plans have no SC-n: their
       criteria are the `S<n>-AC<m>` (or plain bullets) of each unit in plan.md, with the Given/When/Then
       written there; judge those the same way, by their id or text.
    1b. PRD coverage: every VC-n and BR-n of prd.md is proven by at least one Met scenario (the "PRD
       Coverage" table of spec.md links them). One left with no Met scenario is a High finding,
       unless the table marks it `not covered: <reason>` (then list it in the assessment).
    2. Spec items: every API-n, DATA-n, INT-n and NFR-n of spec.md is implemented as specified (the
       "Breakdown" table of plan.md says which unit owns it). An item no unit delivered is a High
       finding ("dropped requirement").
    3. Integration between units: contracts between stories (API shapes, events, types, migrations
       order) agree on both sides; no unit relies on something another unit changed incompatibly.
    4. Duplication and inconsistency across units: same logic implemented twice, divergent naming or
       error handling.
    5. Architecture conformance: the decisions of architecture.md (L/XL) or of the spec's "Architectural
       Decisions" (S/M) are respected; unapproved deviations flagged.
    6. Scope: nothing implemented beyond the spec and the plan.
    7. Tests: critical flows covered once at the right level; flag missing coverage of a core flow and
       redundant or trivial tests (mock-heavy tests, getters, mappers).
    8. Security and data safety across the whole change (authz on every new entry point, input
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

| Scenario | Unit | Level | Proves | Status | Evidence |
|----------|------|-------|--------|--------|----------|
| SC-1 | S1 | integration | VC-1 | ✅ Met / ⚠️ Partial / ❌ Not met / ❔ Not verifiable | <test name, or file:line for manual/e2e> |

(Older plans: one row per `S<n>-AC<m>` criterion, "Proves" empty.)

**Manual checks for the user:** <the `[manual]` scenarios and the `[e2e]` ones without an automated test, with their Given/When/Then, or "None">
```

Tick the matching acceptance-criteria checkboxes in `plan.md` only for rows that are ✅ Met and whose tests pass. Leave the rest unticked. The plan's "Definition of Done" is global: tick it only when every unit is done.
