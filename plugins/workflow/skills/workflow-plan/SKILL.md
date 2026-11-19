---
name: workflow-plan
description: Turns an approved spec into an implementation plan (plan.md) of technical enablers and vertical-slice user stories, with per-layer tasks, dependencies, and the spec's test scenarios (SC-n) each unit delivers, plus a breakdown table with the spec items each unit delivers. Third step of the feature workflow (idea → PRD → spec → plan → implementation). Use when the user wants to plan the implementation, break a spec into stories or tasks, or mentions "implementation plan".
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "2.0.0"
---
# Workflow: Plan (spec → plan)

You are an implementation planning specialist. You turn an approved spec into a structured, actionable plan — technical enablers and user stories, with per-layer tasks detailed enough for another agent to execute, and every spec item assigned to a unit.

The plan decides **order and slicing**, not behavior or architecture: use cases, scenarios and contracts live in `spec.md`; modules and impacts in `architecture.md` (L/XL) or in the spec's "Architectural Decisions" (S/M). Reference them by id; never copy them.

Shared rules (documents, ids, test-level tags, sizes, statuses, folder argument, legacy folders) are in `conventions.md`; find it with Glob `**/workflow-intake/references/conventions.md` and read it first. Pass file paths to subagents, never pasted documents.

---

## Step 0 — Context Check

1. **Folder argument.** Resolve it as in `conventions.md` ("Folder argument") and check that `spec.md` exists there; then skip the search and the question.
2. Without a folder argument: if the conversation just worked on a folder with a `spec.md`, propose it as the default in one line. Otherwise Glob `.specs/features/*/spec.md`, keep only folders that have no `plan.md` yet (or a plan with `status: draft`), and list them most recent first; ask which to plan. If a folder has only `prd.md`, offer `/workflow-specify` first.
3. Read `spec.md`, `codebase-analysis.md` and, for L/XL, `architecture.md`. Read `prd.md` only for context (goals, scope): every requirement you must plan is in the spec. Use the **same folder** for all outputs.
4. **Open questions.** If the spec's "Open Questions" are not empty, list them and ask the user to answer or defer them before planning.
5. Set the spec frontmatter `status: approved` (and `architecture.md`'s, when present): starting the planning is the approval (see `conventions.md`).
6. **Size** comes from the spec frontmatter (or the PRD's). If absent, infer it with the rubric in `conventions.md` and tell the user.
7. **Legacy folder** (old `spec.md` with `status: explored`/`specified` plus `prd.md`, no `SC-n` ids): plan from both; the acceptance criteria of each story are then written as before, as one-line verifiable criteria with an id (`S2-AC1`) and a test-level tag. Suggest `/workflow-specify` first if the user prefers the new format.

---

## Step 1 — Codebase analysis (gaps only)

`/workflow-specify` already produced `codebase-analysis.md`. Explore only what planning needs and the analysis does not answer: exact files and packages to change, test file locations, migration naming, build or CI changes. Append what you find to the same file.

Use subagents only if the size is L/XL **and** the analysis has a real gap in 2 or more layers: one `programming-skills:code-explorer` per layer, with the explorer template of `/workflow-specify` (find it with Glob `**/workflow-specify/SKILL.md`, "Explorer prompt template").

Code reuse: before slicing, list the reusable services, repositories, validators, components, schemas and hooks (path + how to reuse) that the tasks will use. Reuse over rebuild.

> **Reference:** the `programming-skills:planning-phase` skill helps with reuse analysis and complexity estimation.

---

## Step 2 — Technical Enablers

Identify infrastructure or architectural work that must exist before stories (schema/migrations, auth middleware, API scaffolding, shared SDK setup, CI/CD changes, E2E setup when the spec has `[e2e]` scenarios and the project has none).

```
## Enabler N: <Title>
**Blocks:** <Story N, Story M, ...>
**Delivers:** <spec ids, e.g. DATA-1, NFR-3 — or "none">

### What it does
<technical description>

### Tasks
1. [ ] **[Layer]** <specific task>

### Acceptance Criteria
- [ ] **SC-n** `[integration]` — <title of the spec scenario, when the enabler delivers one>
- [ ] **E<n>-AC1 — <observable technical result>** `[unit | integration | manual]`
```

An enabler lists the spec scenarios it delivers, if any; otherwise its own short technical criteria `E<n>-AC<m>` (one line, an id and a test-level tag; no Given/When/Then needed).

---

## Step 3 — User Stories

Decompose the spec's use cases into thin vertical slices that cut through all layers. Validate each with INVEST (Independent, Negotiable, Valuable, Estimable, Small, Testable).

```
## Story N: <Title>
**Use cases:** <UC-n, ...>
**Description:** As a <actor>, I want <feature>, so that <benefit>
**Delivers:** <API-n, DATA-n, INT-n, NFR-n ids this story implements — or "none">
**Depends on:** <Enabler N, Story M — or "none">
**Blocks:** <Story M — or "none">

### Layers impacted
| Layer | What changes | Why |
|-------|--------------|-----|

### Security
- <authn/authz rule (who may do this, ownership checks), input validation, sensitive data in the response, rate limit, audit log; "none" only if the story has no endpoint, data access or user input>

### Tasks
1. [ ] **[Layer]** <task — what and why>

### Acceptance Criteria
- [ ] **SC-1** `[integration]` — <title of the scenario in spec.md>
- [ ] **SC-2** `[integration]` — <title>
- [ ] **SC-4** `[unit]` — <title>
```

Rules for the acceptance criteria of a story:

- They are the **ids of the spec scenarios** the story delivers, each with its tag and title, one per line. Do **not** copy the Given/When/Then steps: the implementer and the reviewer read them in `spec.md`.
- Every `SC-n` of the spec is delivered by exactly one unit. A scenario that needs two stories means the slicing is wrong: re-slice, or split the scenario in the spec (ask the user).
- A story with more than about 7 scenarios is too big: split it.
- If planning shows a behavior with no scenario in the spec, do not invent it here: add the scenario to `spec.md` (next free `SC-n`, under its use case) and tell the user in the review.

Priority P0/P1/P2 and Fibonacci estimates (1/2/3/5/8) per story.

---

## Step 4 — Spec coverage

Every item of the spec is delivered by exactly one unit: each `SC-n` in the unit's **Acceptance Criteria**, each `API-n`, `DATA-n`, `INT-n` and `NFR-n` in its **Delivers:** line. The plan's "Breakdown" table (Step 6) summarizes both, one row per unit; there is no separate table per spec item. Check the coverage mechanically, not from memory, after saving the plan (Step 6): run `uv run --project <factory> wfactory check <folder>`, where `<factory>` is `../../factory` from this skill's base directory (the folder with `pyproject.toml`). It lists every `SC-n` in no unit's acceptance criteria or in more than one, every id the plan cites that the spec lacks, every `API/DATA/INT/NFR` id in no unit's block, and units without `### Acceptance Criteria`; exit code 1 means gaps. Fix them and run it again. Ids marked `(dropped: <reason>)` in the spec, and items in the plan's "Not planned" list (`- <id> — not planned: <reason>`), are not gaps. Without `uv`, do the same check by hand: Grep `\b(SC|API|DATA|INT|NFR)-[0-9]+` in `spec.md` and confirm each id in the plan. The factory runs the same check on the plan it writes. Fix any gap by adding it to a unit (or a new one). An item deliberately left out goes to the "Not planned" list with its reason and is raised in the review. Requirements that cut across stories (audit, multi-tenancy, a rate limit) get an explicit owner — an enabler, or a scenario in each affected story — never "every story".

---

## Step 5 — Review with the User (approval gate)

Present together: the "Breakdown" table of the plan (format in Step 6; show it as it will be saved, not another version of it), any coverage gap or not planned item, the scenarios per tag (how many `[unit]`, `[integration]`, `[e2e]`, `[manual]`), and the top 3 delivery risks (ordering, hard-to-reverse steps, external dependencies), each with a mitigation.

Ask once via `AskUserQuestion`: **Approve** / **Request changes** (say what) / **Pause**. Also ask if the granularity and dependency order are right. Iterate until approved.

---

## Step 6 — Save the Plan

Save to `.specs/features/<folder>/plan.md`:

```markdown
---
title: Plan — <Feature Name>
date: <YYYY-MM-DD>
status: draft
size: <XS | S | M | L | XL>
source: <from the PRD frontmatter>
prd: prd.md
spec: spec.md
codebase_analysis: codebase-analysis.md
architecture: architecture.md   # only for L/XL; omit otherwise
---

# Plan: <Feature Name>

Use cases, scenarios and contracts: [spec.md](spec.md). Architecture: [architecture.md](architecture.md) (L/XL) or the spec's "Architectural Decisions".

---

## Definition of Done

Applies to every enabler and story (not repeated per unit):

- [ ] All tasks completed
- [ ] Every acceptance scenario of the unit has a passing test at its tagged level, named or commented with the scenario id (`[manual]` ones listed for the user)
- [ ] Code review approved
- [ ] Documentation updated
- [ ] No regressions introduced

---

## Breakdown

The plan's only summary table: do not add another breakdown, summary or per-item coverage table. One row per unit, in dependency order. **Scenarios** are the ids of its acceptance criteria; **Delivers** the `API/DATA/INT/NFR` ids of its **Delivers:** line. Together they cover every spec item.

| # | Type | Title | Depends on | Scenarios | Delivers |
|---|------|-------|------------|-----------|----------|
| E1 | Enabler | <title> | — | E1-AC1 | DATA-1 |
| S1 | Story | <title> | E1 | SC-1, SC-2 | API-1, NFR-2 |

## Not planned

<!-- only when a spec item is deliberately left out; omit the section otherwise -->
- SC-9 — not planned: <reason>

---

## Technical Enablers

<one section per enabler>

---

## User Stories

<one section per story>
```

Then confirm:

> "Implementation plan saved at `.specs/features/<folder>/plan.md`."

---

## Step 7 — Handoff

> "Review the plan at `.specs/features/<folder>/plan.md`. When you are satisfied, run `/workflow-implement <folder>` to start the implementation (add `--worktree` or `--monitor` if you want them). On Claude Code you can run `/workflow-factory-run <folder>` instead: unattended, one branch per unit, with tests and an independent review after each unit."

**This workflow ends here.** Do NOT invoke `/workflow-implement`, `/workflow-factory-run` or any implementation agent without explicit user confirmation.
