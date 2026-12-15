# Verifiable goals

## Prove it works

Verify every output by checking the real thing directly: run the feature, read the actual value, inspect the diff. Proxies do not count: file mtimes, self-reports, cached output, "it compiles". When a check fails, suspect the observation method before the system.

When the real artifact is a running app and nothing scripts how to drive it, create a verify skill (see `project-verification`). Script the check when you can. A deterministic script that reruns the comparison beats a one-time look. Keep its output where the human can see it. Commit it only when the trail must be auditable later.

## Turn the task into a goal

| Request | Verifiable goal |
|---|---|
| Add validation | Tests for invalid inputs fail, then pass |
| Fix the bug | A test reproduces it, then passes |
| Refactor X | Tests pass before and after |
| Make it faster | A baseline and a measurement with the same method (see `performance-measurement`) |

Strong criteria let you loop independently. Weak criteria ("make it work") need constant clarification.

## Sequence into verifiable units

Order work as small units that each end in a checkable state. Do not advance until the current one is green.

- In a sweep, migration or run of similar edits, each unit is a bracket: known-good state, one change, run the check, proceed. Run the per-unit check even when a tool does the edits.
- Deliver in the order that proves the work: failing test first, then the fix. Subtraction before the reshape. Baseline before treatment. Each commit lands on its own.

Plan format:

```
1. [step] -> verify: [check]
2. [step] -> verify: [check]
```
