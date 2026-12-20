# Coordinating the verification

## Table of contents

- Fan-out threshold
- Subagents
- Lenses
- Lens output
- Re-review
- Merge

As coordinator you never read the code or judge it: the subagents verify in a clean context, you only split the work and merge what they return. A lens (`context: lens`) reads only "Lenses", "Lens output" and, when given a re-review, "Re-review".

## Fan-out threshold

From `git diff --stat` of the given diff (skip lockfiles and generated files) and `plan.md`/`spec.md`. Mode `feature` is above the threshold when any of these holds:

- more than **1500 changed lines** (insertions + deletions);
- more than **40 files**;
- the feature size is **L or XL** (`spec.md`/`plan.md`);
- the code review skill is a list with **more than one entry** (fullstack, or a monorepo with several projects).

Mode `unit` is never split: a unit is small by design.

## Subagents

Spawn them as general-purpose subagents (`Agent`, `subagent_type: general-purpose`), all in one message so they run in parallel. Subagents never write files: each answers in its final message, and you write the report.

- **Below the threshold**: one subagent, `focus` as you were given it (default `all`).
- **Above the threshold**: one subagent per lens (next section), at most **5** in total. If the split by unit would exceed 5, merge the smallest groups of the same stack until it fits.

Prompt of each subagent (fill the `<...>`; pass the other inputs through verbatim, except `output`):

```
Load the `workflow:workflow-verify` skill (`Skill`) and follow its mode `<unit|feature>`.

- context: lens
- focus: <all | conformance | code-review>
- Feature folder: <path>
- Diff to verify: <diff command>
- Files in your scope: <code-review lens only: the files it reviews; the rest of the diff is out of scope>
- Code review skill: <unless focus is conformance: its skill or criteria path>
- <unit block | test results | implementer's map of tests | conventions | re-review: as given to you>

You are read-only: do not edit, write or create files, do not run tests.
Answer only with the lens output of `references/fan-out.md` ("Lens output").
```

## Lenses

| `focus` | Checks | Reads |
|---|---|---|
| `all` | every check of the mode | everything the mode needs |
| `conformance` | `references/feature.md` 1–7: acceptance scenarios, PRD coverage, spec items, integration between units, architecture, scope, tests | PRD, spec, plan, architecture, the tests |
| `code-review` | `references/feature.md` 8, including its always-checks | only the diff of its files and the code they need; not the PRD |

Above the threshold: exactly one `conformance` lens (the matrix needs the whole feature) and one `code-review` lens per entry of the code review list (a project of a monorepo, or a stack); if one entry's files alone exceed 1500 changed lines, split them by unit (the files each unit owns, "Breakdown" table of `plan.md`) into groups under that size.

A lens reports defects only inside its scope. `conformance` reports no code-quality findings; `code-review` decides no scenario status.

## Lens output

```markdown
## Lens: <all | conformance | code-review> <scope: stack and units, or "whole diff">
Coverage: complete | partial — <what was not checked, and why>

### Findings
- **<critical|high|medium|low>** `<file:line>` — <how it shows up> — Fix: <specific fix> — Unit: <id | cross-unit> (feature only)

### Acceptance matrix      (feature mode, focus `all` or `conformance` only)
<the table of `references/feature.md`>

### Pending for a person   (same)
### Notes                  (same: VC-n / BR-n listed under "Not Covered", anything the coordinator must mention)
```

No findings: write "None". No verdict and no finding ids: the coordinator derives the first and numbers the second.

## Re-review

Given the changed files and the previous report: re-verify only the scenarios, spec items and code those files touch, and copy the other matrix rows from the previous report.

As coordinator: send the re-review to the `conformance` lens (or the single subagent), spawn only the `code-review` lenses whose files intersect the changed files, and keep the previous findings on files outside the changed ones.

## Merge

1. **Collect.** Wait for every subagent. If the `conformance` lens (or the single subagent) failed or returned no matrix, spawn it once more. If it fails again, the verification is incomplete: verdict `changes_requested`, one **critical** `cross-unit` finding "verification incomplete: conformance lens failed", no matrix. A `code-review` lens that failed or came back `partial` is not re-run: name what it did not cover in the summary.
2. **Deduplicate.** Two findings on the same file, within a few lines, with the same cause are one: keep the highest severity and the more specific fix.
3. **Number.** After deduplicating, number the findings as `SKILL.md` ("Numbering") says. In a re-review, findings kept from the previous report keep their ids.
4. **Owner.** Keep the unit each lens gave; a finding without one gets it from the "Breakdown" table of `plan.md` and the files each unit owns, or `cross-unit`.
5. **Matrix.** Taken as is from the `conformance` lens (or the single subagent); never edited by you.
6. **Verdict.** From the merged findings only, with the table of `SKILL.md`.
7. **Output.** As `SKILL.md` ("Output") says; the summary lists the lenses that ran and any partial coverage.
