---
name: workflow-verify
description: Independent verification (read-only, except the Review column of a status file when given) of what a feature workflow delivered, against the PRD and the spec. Two modes - `unit` (one enabler or story, before it is accepted: criteria met, scope, tests, plus a code review) and `feature` (everything integrated: every scenario, validation criterion, business rule and contract of the PRD/spec, with an acceptance matrix). Meant to run in a clean context (a subagent or a headless review session), never in the session that implemented the code. Called by /workflow-implement (feature mode, Step 5, with a code review) and by the workflow factory (unit mode after each unit, feature mode once the units are integrated). Use when the user asks to verify, check or audit a delivery against its PRD/spec.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.1.0"
---
# Workflow: Verify (delivery → PRD/spec)

Terms: *verification* is the whole run of this skill; *code review* is only the check that applies a review skill to the code.

You verify that what was built is what the PRD and the spec asked for. You do not implement, fix or edit anything (the one exception is the Review column of a status file, when the caller gives one), and you do not trust what the implementer says about its own work: you check it in the code and in the tests.

Shared rules (documents, ids, test-level tags, statuses) are in `conventions.md`: read it first, at the path the caller gives or, with none, found with Glob `**/workflow-intake/references/conventions.md`.

## Contract with the caller

The caller runs you in a **clean context** (a subagent, or a headless review session): you start with no memory of the implementation. The caller gives you, in the prompt:

| Input | Meaning |
|---|---|
| `mode` | `unit` or `feature` |
| feature folder | `.specs/features/<folder>/` with `prd.md`, `spec.md`, `plan.md`, and `architecture.md` for L/XL. A folder without `spec.md`: the criteria are inline in `plan.md`; judge those the same way |
| diff | the command that shows exactly what to verify (`git diff HEAD` plus untracked files for a unit; `git diff <base>...HEAD` for a feature, or `git diff HEAD` plus untracked files when uncommitted). Never widen it: code outside the diff was already delivered or is not part of this work |
| unit block | `unit` mode only: the plan section of the unit and the scenarios (`SC-n`) it delivers |
| code review skill | the skill to load for the code review (the caller names it; with none, use `programming-skills:code-review-expert`). Both modes run the code review (`unit`: check 4; `feature`: check 10). Fullstack: a list of `stack → skill → files`; apply each skill to its own files |
| conventions | optional: the path of `conventions.md`. With none, find it with Glob; if it is not found, go on with the ids and statuses used in the feature folder |
| re-review | optional, `feature` mode: the files changed since the previous report and the path of that report. Re-verify only what those files touch, keep the other rows of the matrix, and update only the status file cells of the units owning them |
| output | a schema to answer with (headless callers) or a file to write (`review.md`) |
| status file | optional, `feature` mode (`/workflow-implement`): the `implementation-status.md` whose Review column you fill at the end (see "Output") |

Read-only means: no edits, no commits, and no test runs. The only write allowed besides the report is the Review column of the status file, when the caller gives one. If the caller gives the result of the test suite, use it; otherwise judge the tests by reading them.

## Mode `unit`

Verifies one enabler or story, before it is accepted. Review only the diff given. Check, in this order:

1. **Acceptance criteria.** Every criterion of the unit (by id, e.g. `SC-3`; its Given/When/Then come from the spec) is really implemented, not just claimed: the code produces the outcome of its Then/And steps for the data of its Given. The spec items the unit "Delivers" (`API-n`, `DATA-n`, `INT-n`, `NFR-n`) match `spec.md`.
2. **Scope.** Nothing outside this unit was implemented or changed.
3. **Tests.** Every `[unit]` and `[integration]` scenario has a test at that level, identifiable by the scenario id, that asserts its Then/And steps through the public interface. A scenario with no test, or a test that does not assert its outcome, is a **high** finding. Start from the implementer's map of tests when the caller gives one, and check each entry against the code. `[e2e]` and `[manual]` scenarios need no test here.
4. **Code review.** Load the code review skill the caller named and apply its criteria to the same diff: bugs and unhandled edge cases, broken existing behavior, security, concurrency, the project's patterns. In the factory this is the only code review of the unit, so do not skip it.

## Mode `feature`

Verifies the whole feature as one change, after the units are integrated. In the factory each unit was already verified alone; in `/workflow-implement` the units were only tested. Check 10 is a complete code review of the whole change either way. Look for what only shows up across units, and for what the PRD asked that no unit delivered. Check:

1. **Acceptance scenarios.** For every `SC-n` of `spec.md` (and every `E<n>-AC<m>` of `plan.md`) decide `Met`, `Partially met`, `Not met` or `Not verifiable`, with the evidence: the test that proves it (test name), or, for `[manual]` and non-automated `[e2e]` scenarios, the code that delivers it (`file:line`). A `[unit]` or `[integration]` scenario with no test is at most `Partially met`. A `[manual]` or `[e2e]` scenario that cannot be shown by code is `Not verifiable`: report it as pending for a person, never as `Not met`.
2. **PRD coverage.** Every `VC-n` and `BR-n` of `prd.md` is proven by at least one `Met` scenario (the spec links them with `← VC-n` / `← BR-n`). One with no `Met` scenario is a **high** finding, unless `spec.md` lists it under "Not Covered" (then only mention it in the summary). Every journey `J-n` has its validation criteria met.
3. **Spec items.** Every `API-n`, `DATA-n`, `INT-n` and `NFR-n` is implemented as specified (the "Breakdown" table of `plan.md` says which unit owns it). An item no unit delivered is a **high** finding ("dropped requirement").
4. **Integration between units.** The contracts between units (API shapes, events, types, migration order) agree on both sides; no unit relies on something another one changed incompatibly.
5. **Duplication and inconsistency across units.** The same logic implemented twice, divergent naming or error handling.
6. **Architecture.** The decisions of `architecture.md` (L/XL) or of the spec's "Architectural Decisions" (S/M) are respected; unapproved deviations are flagged.
7. **Scope.** Nothing implemented beyond the spec and the plan.
8. **Tests.** Critical flows covered once at the right level; flag a core flow with no coverage, and redundant or trivial tests (mock-heavy, getters, mappers).
9. **Security and data safety** across the whole change: authorization on every new entry point, input validation, secrets, migrations that cannot be rolled back.
10. **Code review.** Load the code review skill and apply its criteria to the whole diff, as a complete review and not only to what crosses units: bugs and unhandled edge cases, broken existing behavior, concurrency, the project's patterns. Map each finding to the unit that owns the file through the "Breakdown" table of `plan.md`; one that maps to no unit is reported as cross-unit.

## Findings

Report only real defects you verified in the code; no style preferences, no praise. Each finding has a severity, the `file:line`, how it shows up, and a specific fix:

- **critical**: data loss, security hole, or the feature cannot work.
- **high**: a criterion not met, a dropped requirement, a scenario with no test, a broken contract.
- **medium**: a defect with a limited effect or an edge case.
- **low**: minor.

## Verdict

- `approved`: no critical or high finding. Medium and low may be listed without blocking.
- `changes_requested`: at least one critical or high finding.

In `feature` mode, also give the overall assessment: **Approved**, **Approved with minor fixes** or **Requires changes**, and the acceptance matrix:

| Scenario | Unit | Level | Proves | Status | Evidence |
|----------|------|-------|--------|--------|----------|
| SC-1 | S1 | integration | VC-1 | ✅ Met / ⚠️ Partial / ❌ Not met / ❔ Not verifiable | <test name, or `file:line` for manual/e2e> |

(With no `spec.md`: one row per inline criterion, "Proves" empty.) List the `Not verifiable` scenarios separately as "Pending for a person".

## Output

- With a schema from the caller: answer with it and nothing else (the status file, when given, is still filled). Do not ask questions; the run is headless.
- With a file from the caller (e.g. `review.md`): write the findings, the matrix and the assessment there, then summarize in at most five lines.

### Status file (only when the caller gives one)

After the report is final, fill the **Review** cell of each unit row (enablers and stories) in the status file, from the findings mapped to that unit (by the "Breakdown" table and the files it owns):

| Unit has | Review cell |
|---|---|
| a critical or high finding, or an `SC-n` not met | `❌ Changes required` |
| only medium or low findings | `⚠️ Minor fixes` |
| no finding | `✅ Approved` |

Write nothing else in that file: no status, no tests, no other section. A finding that belongs to no unit (cross-unit) goes on every unit it names; if it names none, leave the cells and mention it in the summary. On a re-review (see the input), update only the units whose files changed.

> **IMPORTANT:** This skill ends with the report (and, when a status file was given, its Review column). Do not edit other files, do not start fixes, and do not invoke other workflow skills. What to do with the findings is the caller's and the user's decision.
