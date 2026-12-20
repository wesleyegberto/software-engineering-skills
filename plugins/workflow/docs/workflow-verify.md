# `/workflow-verify`: how it works

You rarely run this skill by hand. `/workflow-implement` and the factory call it. The [plugin README](../README.md#skills) describes it with the other skills.

**Goal:** an independent, read-only check of a delivery against the PRD and the spec, always judged in a clean context. It never edits code.

## Modes

| Mode | Called by | Checks |
|------|-----------|--------|
| `unit` | the factory, after each unit | the unit's acceptance criteria, scope, tests that name their scenario, plus a code review with the stack's review skill |
| `feature` | `/workflow-implement` (Step 5, loaded directly in its session) and the factory (after the integration, plan `verifying`) | every scenario, validation criterion, business rule and contract of the PRD and the spec, the contracts between units, what no unit delivered; produces findings, an acceptance matrix and an assessment |

## How it judges

- Invoked from a working session (`/workflow-implement`, or by hand), it coordinates. It spawns one clean subagent. For a large feature (big diff, L/XL, fullstack) it spawns one subagent per review lens in parallel: one conformance lens with the acceptance matrix, and one code-review lens per stack. It merges their findings into one verdict.
- In a clean headless session (the factory, `context: clean`) it runs the checks itself. It splits into lenses only above the same size threshold.

## Finding ids

Every finding has an id, so you can say "fix F3" or "ignore F5". Findings are numbered `F1`, `F2`, ... most severe first, in `review.md` (`/workflow-implement`) and in `verify.md` (the factory, also shown on the dashboard and in `wfactory status`). A re-review keeps the id of each finding still open and never reuses the id of one that was fixed. In the factory, the review of one unit numbers its findings with the unit as prefix (`S1-F1`), and the fix prompt sent back to the implementer lists them by id. The model does not number findings in the factory: the tool does, so ids are always unique and ordered.

## Verify step of `/workflow-implement`

After all stories are done, one pass runs over the whole feature:

1. `verify.sh` runs the full test suite and the gates (build or type-check, lint, audit) of every detected stack and project. It records the real results in `verification.md`. An `[e2e]` suite runs once when the spec has such scenarios.
2. A failing test or gate is mapped to its story by the scenario ids in the test names. You choose between an automatic fix (a targeted agent with the failing output) and reviewing it yourself.
3. With tests and gates green, `workflow-verify` (mode `feature`) runs in the same session. It writes `review.md` with the acceptance matrix.
4. Critical and High findings and "not met" criteria are fixed like failures. Medium and Low go to "Known issues / follow-up". At most 2 fix rounds in total. Then the run reports what is still open and stops.

Per-unit checks are lighter. Each unit runs its own tests and gates, and `quality_result.py` and `unit_check.py` check the result and the working tree. The unit's code is not reviewed until this pass.
