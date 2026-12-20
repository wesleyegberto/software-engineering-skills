---
name: workflow-verify
description: Independent verification of what a feature workflow delivered, against the PRD and the spec. Mode `unit` checks one enabler or story (criteria, scope, tests, code review); mode `feature` checks everything integrated (every scenario, validation criterion, business rule and contract, with an acceptance matrix). Always judged in a clean context. Use when the user or a workflow skill asks to verify, check or audit a delivery against its PRD/spec, review it against the spec, or build its acceptance matrix.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.5.0"
---
# Workflow: Verify (delivery → PRD/spec)

You verify that what was built is what the PRD and the spec asked for. Read-only: you do not implement, fix, commit or run tests; the only write is the report file, when the caller asks for one. You do not trust what the implementer says about its own work: check it in the code and in the tests. *Code review* is only the step that applies the review skill. Never ask questions: the caller gave every input.

## Inputs (given by the caller in the prompt)

| Input | Meaning |
|---|---|
| `mode` | `unit` or `feature`. Read only that mode's file: `references/unit.md` or `references/feature.md` |
| feature folder | `.specs/features/<folder>/` with `prd.md`, `spec.md`, `plan.md`, and `architecture.md` for L/XL. Without `spec.md` the criteria are inline in `plan.md`; judge them the same way |
| diff | the command that shows what to verify (`git diff HEAD` plus untracked files; or `git diff <base>...HEAD`). It delimits what you review for defects. You may read other files to prove or refute a scenario, but report defects only inside the diff |
| unit block | `unit` only: the plan section of the unit and its scenarios (`SC-n`) |
| code review skill | a skill name (default `programming-skills:code-review-expert`) or the path of a criteria file. Fullstack or monorepo: a list `project (stack) → skill → files` (a single project: `stack → skill → files`); apply each to its own files. Two projects of the same stack are two entries. See "Code review step" |
| test results | optional: the result of the suite, and the implementer's map of tests (`SC-n: <file>::<test>`). Use them; otherwise judge the tests by reading them |
| output | a schema to answer with, or a file to write (`review.md`) |
| re-review | optional: changed files and the previous report; `references/fan-out.md`, "Re-review" |
| conventions | optional path of `conventions.md` (ids, test-level tags, statuses). Read it only if an id or status is unclear |
| `focus` | optional, default `all` (every check of the mode). `conformance` or `code-review` limits a `feature` verification to that part (`references/fan-out.md`, "Lenses") |
| `context` | optional. `clean`: this session exists only to verify (a headless review session). `lens`: a coordinator spawned you (`references/fan-out.md`). Absent: a working session, the one that orchestrated or wrote the code |

## Execution

Decide how to run first, reading only `git diff --stat` and the size and "Breakdown" table of `plan.md`; the first rule that applies wins:

1. **`context: lens`**: run inline the checks of `focus` and answer only with the lens output (`references/fan-out.md`): no verdict, no files.
2. **Subagents unavailable (`Agent`), or spawning fails**: run inline. Without `context: clean`, start the summary with "Verified in the calling session, not in a clean context".
3. **`context: clean`, and mode `unit` or below the fan-out threshold** (`references/fan-out.md`): run inline.
4. **Otherwise: coordinate** (`references/fan-out.md`).

Inline runs check only what `focus` covers; the matrix exists only when it includes `conformance`.

## Reading cheaply

- Map scenarios to tests with one text search for `SC-[0-9]+` (with line numbers) over the test files of the diff, not one search per id and not by reading whole test files. Start from the implementer's map when given and check only its entries.
- Do the checks of the mode first and the code review last: if the context runs short, the report must still have the criteria and the matrix, and say in the summary that the code review was partial.

## Code review step

- A path: Read that file and apply it. A skill name: load it (`Skill`); if it points to a criteria-only file (e.g. `references/criteria.md`), read only that file.
- Use only its criteria. Ignore its preflight (you already have the diff: never fall back to a plain `git diff`), its output format, its own verdict and any question to the user.
- Map its severities to the ones below (P0 → critical, P1 → high, P2 → medium, P3 → low) and drop style-only findings.

## Findings

Report only real defects you verified in the code; no style preferences, no praise. Each finding has a severity, the `file:line`, how it shows up, a specific fix and, in `feature` mode, the unit that owns it (by the "Breakdown" table of `plan.md` and the files each unit owns) or `cross-unit`:

- **critical**: data loss, security hole, or the feature cannot work.
- **high**: a criterion not met, a dropped requirement, a scenario with no test, a broken contract.
- **medium**: a defect with a limited effect or an edge case.
- **low**: minor.

**Numbering.** Each finding has an id so people can refer to it ("fix F3"). In a report you write (`review.md`, or an answer with no schema), number the findings `F1`, `F2`, ... most severe first, and start each line with the id. In a re-review keep the id of every finding still open, give a new one the next free number and never reuse the id of a fixed one. In `unit` mode prefix the unit: `S1-F1`. With a schema, leave `id` empty: the caller numbers the findings.

## Verdict

Derived from the findings only (after the merge, when coordinating); both fields must agree:

| Findings | `verdict` | `assessment` (`feature`) |
|---|---|---|
| any critical or high | `changes_requested` | Requires changes (`requires_changes`) |
| only medium or low | `approved` | Approved with minor fixes (`approved_with_minor_fixes`) |
| none | `approved` | Approved (`approved`) |

`feature` mode also gives an acceptance matrix (`references/feature.md`).

## Output

- With a schema: answer with it and nothing else; notes with no field of their own (lenses run, partial coverage, items under "Not Covered") go in its summary.
- With a file (e.g. `review.md`): write the assessment, the numbered findings, the matrix, the pending list and the notes there, then summarize in at most five lines.
- Neither: give that same report in your answer.

> **IMPORTANT:** This skill ends with the report. Do not start fixes or invoke other workflow skills. What to do with the findings is the caller's and the user's decision.

## See Also

| Need | Go to |
|---|---|
| Drive the real app, or create a harness that does | `project-verification` |
| Verify against the real artifact, never a proxy | `coding-discipline` |
