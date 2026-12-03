# Mode `feature`

## Table of contents

- Checks
- Acceptance matrix

## Checks

Verifies the whole feature as one change, after the units are integrated. In the factory each unit was already verified alone; in `/workflow-implement` the units were only tested. Look for what only shows up across units and for what the PRD asked that no unit delivered. Check, in this order (the code review is last):

1. **Acceptance scenarios.** For every `SC-n` of `spec.md` (and every `E<n>-AC<m>` of `plan.md`) decide `Met`, `Partially met`, `Not met` or `Not verifiable`, with the evidence: the test that proves it (test name), or, for `[manual]` and non-automated `[e2e]` scenarios, the code that delivers it (`file:line`). A `[unit]` or `[integration]` scenario with no test is at most `Partially met`. A `[manual]` or `[e2e]` scenario that cannot be shown by code is `Not verifiable`: report it as pending for a person, never as `Not met`. Every `Not met` or `Partially met` row is also a **high** finding of the unit that owns the scenario.
2. **PRD coverage.** Every `VC-n` and `BR-n` of `prd.md` is proven by at least one `Met` scenario (the spec links them with `← VC-n` / `← BR-n`). One with no `Met` scenario is a **high** finding, unless `spec.md` lists it under "Not Covered" (then only mention it in the summary).
3. **Spec items.** Every `API-n`, `DATA-n`, `INT-n` and `NFR-n` is implemented as specified (the "Breakdown" table of `plan.md` says which unit owns it). An item no unit delivered is a **high** finding ("dropped requirement").
4. **Integration between units.** The contracts between units (API shapes, events, types, migration order) agree on both sides; no unit relies on something another one changed incompatibly. The same concept named or handled differently across units (naming, error handling, logic implemented twice) is a finding too.
5. **Architecture.** The decisions of `architecture.md` (L/XL) or of the spec's "Architectural Decisions" (S/M) are respected; unapproved deviations are flagged.
6. **Scope.** Nothing implemented beyond the spec and the plan.
7. **Tests.** Critical flows covered once at the right level; flag a core flow with no coverage, and redundant or trivial tests (mock-heavy, getters, mappers).
8. **Code review.** Apply the code review skill (see "Code review step" in `SKILL.md`) to the whole diff, as a complete review and not only to what crosses units. Always check, whatever the skill says: authorization on every new entry point, input validation at the boundaries, no secrets in code, and migrations that can be rolled back.

## Acceptance matrix

Status: ✅ Met (`met`), ⚠️ Partial (`partial`), ❌ Not met (`not_met`), ❔ Not verifiable (`not_verifiable`).

| Scenario | Unit | Level | Proves | Status | Evidence |
|----------|------|-------|--------|--------|----------|
| SC-1 | S1 | integration | VC-1 | ✅ Met | <test name, or `file:line` for manual/e2e> |

With no `spec.md`: one row per inline criterion, "Proves" empty. List the `Not verifiable` scenarios separately as "Pending for a person".
