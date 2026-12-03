---
name: workflow-verify
description: Independent verification of what a feature workflow delivered, against the PRD and the spec. Mode `unit` checks one enabler or story (criteria, scope, tests, code review); mode `feature` checks everything integrated (every scenario, validation criterion, business rule and contract, with an acceptance matrix). Runs in a clean context (subagent or headless session), never in the session that wrote the code. Use when the user or a workflow skill asks to verify, check or audit a delivery against its PRD/spec.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.3.0"
---
# Workflow: Verify (delivery → PRD/spec)

You verify that what was built is what the PRD and the spec asked for. Read-only: you do not implement, fix, commit or run tests (the only write besides the report is the Review column of a status file, see `references/status-file.md`). You do not trust what the implementer says about its own work: check it in the code and in the tests. *Verification* is this whole run; *code review* is only the check that applies a review skill to the code.

## Inputs (given by the caller in the prompt)

| Input | Meaning |
|---|---|
| `mode` | `unit` or `feature`. Read only that mode's file: `references/unit.md` or `references/feature.md` |
| feature folder | `.specs/features/<folder>/` with `prd.md`, `spec.md`, `plan.md`, and `architecture.md` for L/XL. Without `spec.md` the criteria are inline in `plan.md`; judge them the same way |
| diff | the command that shows what to verify (`git diff HEAD` plus untracked files; or `git diff <base>...HEAD`). It delimits what you review for defects. You may read other files to prove or refute a scenario, but report defects only inside the diff |
| unit block | `unit` only: the plan section of the unit and its scenarios (`SC-n`) |
| code review skill | a skill name (default `programming-skills:code-review-expert`) or the path of a criteria file. Fullstack: a list `stack → skill → files`; apply each to its own files. See "Code review step" |
| test results | optional: the result of the suite, and the implementer's map of tests (`SC-n: <file>::<test>`). Use them; otherwise judge the tests by reading them |
| output | a schema to answer with, or a file to write (`review.md`) |
| status file, re-review | optional, `feature` only: see `references/status-file.md` |
| conventions | optional path of `conventions.md` (ids, test-level tags, statuses). Read it only if an id or status is unclear |

## Reading cheaply

- Start with `git diff --stat`, then open only the files you need, with Read.
- Map scenarios to tests with one Grep for `SC-[0-9]+` (with line numbers) over the test files of the diff, not one search per id and not by reading whole test files. Start from the implementer's map when given and check only its entries.
- Do the checks of the mode first and the code review last: if the context runs short, the report must still have the criteria and the matrix, and say in the summary that the code review was partial.

## Code review step

- A path: Read that file and apply it. A skill name: load it with the Skill tool; if it points to a criteria-only file (e.g. `references/criteria.md`), read only that file.
- Use only its criteria. Ignore its preflight (you already have the diff: never fall back to a plain `git diff`), its output format, its own verdict and any question to the user.
- Map its severities to the ones below (P0 → critical, P1 → high, P2 → medium, P3 → low) and drop style-only findings.

## Findings

Report only real defects you verified in the code; no style preferences, no praise. Each finding has a severity, the `file:line`, how it shows up, a specific fix and, in `feature` mode, the unit that owns it (by the "Breakdown" table of `plan.md` and the files each unit owns) or `cross-unit`:

- **critical**: data loss, security hole, or the feature cannot work.
- **high**: a criterion not met, a dropped requirement, a scenario with no test, a broken contract.
- **medium**: a defect with a limited effect or an edge case.
- **low**: minor.

## Verdict

Derived from the findings only; every field below must agree:

| Findings | `verdict` | `assessment` (`feature`) | Review cell (status file) |
|---|---|---|---|
| any critical or high | `changes_requested` | Requires changes (`requires_changes`) | `❌ Changes required` |
| only medium or low | `approved` | Approved with minor fixes (`approved_with_minor_fixes`) | `⚠️ Minor fixes` |
| none | `approved` | Approved (`approved`) | `✅ Approved` |

`feature` mode also gives an acceptance matrix (`references/feature.md`). Schema enums use snake_case.

## Output

- With a schema: answer with it and nothing else (a given status file is still filled). The run is headless: ask no questions.
- With a file (e.g. `review.md`): write the findings, the matrix and the assessment there, then summarize in at most five lines.

> **IMPORTANT:** This skill ends with the report. Do not start fixes or invoke other workflow skills. What to do with the findings is the caller's and the user's decision.
