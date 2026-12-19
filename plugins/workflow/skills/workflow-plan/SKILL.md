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

Shared rules (documents, ids, test-level tags, statuses, folder argument) are in `conventions.md`; find it with the file pattern `**/workflow-intake/references/conventions.md` and read it first. `size-triage.md` and `coverage-check.md`, in the same folder, are read only at the steps that cite them. Pass file paths to subagents, never pasted documents.

---

## Step 0 — Context Check

1. **Folder.** Locate it as in `conventions.md` ("Folder argument"); it needs `spec.md`. A folder with only `prd.md`: offer `/workflow-specify` first.
2. Read `spec.md`, `codebase-analysis.md` and, for L/XL, `architecture.md`. Read `prd.md` only for context (goals, scope): every requirement you must plan is in the spec. Use the **same folder** for all outputs.
3. **Open questions.** If the spec's "Open Questions" are not empty, list them and ask the user to answer or defer them before planning.
4. Set the spec frontmatter `status: approved` (and `architecture.md`'s, when present): starting the planning is the approval (see `conventions.md`).
5. **Size** comes from the spec frontmatter (or the PRD's). If absent, infer it with `size-triage.md` and tell the user.
6. If `plan.md` already exists with `status: draft`, continue it: keep its unit ids and complete what is missing. Do not overwrite a plan that is `implementing` or later; tell the user.
7. **Legacy folder** (a `spec.md` without `SC-n` scenarios, or the old file names; `conventions.md`, "Legacy folders"): tell the user and offer `/workflow-specify`, which migrates it. Do not plan from it.

---

## Step 1 — Codebase analysis (gaps only)

`/workflow-specify` already produced `codebase-analysis.md`. Explore only what planning needs and the analysis does not answer: exact files and packages to change, test file locations, migration naming, build or CI changes. Append what you find to the same file.

Use subagents only if the size is L/XL **and** the analysis has a real gap in 2 or more layers: one `programming-skills:code-explorer` per layer, with the explorer template of `/workflow-specify` (find it with the file pattern `**/workflow-specify/SKILL.md`, "Explorer prompt template").

Code reuse: before slicing, list the reusable services, repositories, validators, components, schemas and hooks (path + how to reuse) that the tasks will use. Reuse over rebuild.

> **Reference:** the `programming-skills:planning-phase` skill helps with reuse analysis and complexity estimation.

---

## Step 2 — Technical Enablers

Identify infrastructure or architectural work that must exist before stories (schema/migrations, auth middleware, API scaffolding, shared SDK setup, CI/CD changes, E2E setup when the spec has `[e2e]` scenarios and the project has none).

```
## Enabler N: <Title>
**Project:** <folder of the project, monorepo only — e.g. apps/api>
**Depends on:** <Enabler M — or "none">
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
**Project:** <folder of the project, monorepo only — e.g. apps/web>
**Depends on:** <Enabler N, Story M — or "none">

### Security
- <authn/authz rule (who may do this, ownership checks), input validation, sensitive data in the response, rate limit, audit log; "none" only if the story has no endpoint, data access or user input>

### Tasks
1. [ ] **[Layer]** <task — what and why>

### Acceptance Criteria
- [ ] **SC-1**
- [ ] **SC-2**
- [ ] **SC-4**
```

Rules for the acceptance criteria of a story:

- They are the **ids of the spec scenarios** the story delivers, one per line, and nothing else: the title, the test-level tag and the Given/When/Then stay in `spec.md` (the implementer receives them copied from there), so the plan cannot drift from it.
- **Monorepo.** `codebase-analysis.md` starts with a `## Projects` table (folder, stack, test command, touched): take every unit's `**Project:**` from its Folder column. When it lists more than one project (a folder with its own `pom.xml`, `package.json`, `pyproject.toml`...), every unit says which project it works in with `**Project:** <folder>` (optionally `**Stack:** java|node|nextjs|react|angular|python|ruby|php|go|rust|dotnet`). The factory and `/workflow-implement` use that line to pick the agent, the skills and the test command of the unit, and to run them in that folder. A vertical slice that crosses projects has two shapes: one story per project, the later one depending on the earlier (API story → UI story; the `SC-n` scenarios go to the story that closes the slice, the earlier ones keep their own short criteria), which is the default; or, when splitting would leave a half-working story, one story that lists every project it changes, **main one first** (`**Project:** apps/web, apps/api`): the agent and the skills come from the main project, and each listed project is tested and verified on its own. The task tags (`**[Layer]**`) stay as they are. A tag can also ask the factory for more skills: `**[Security]**`, `**[Infra]**` (devops), `**[Data]**`, `**[Docs]**`, `**[Architecture]**`, `**[Performance]**` and `**[Planning]**` load the matching kind, and so do the domain tags `**[AI]**`, `**[Big-Data]**`, `**[Mobile]**`, `**[UX]**`, `**[API]**`, `**[Messaging]**`, `**[Observability]**`, `**[Cloud]**` and `**[E2E]**`; the project can change the tags in `.wfactory/resolution.toml`. Single-project repositories omit the line.
- Dependencies go one way only: each unit lists what it depends on (`**Depends on:**`); there is no `Blocks` line.
- Every `SC-n` of the spec is delivered by exactly one unit. A scenario that needs two stories means the slicing is wrong: re-slice, or split the scenario in the spec (ask the user).
- A story with more than about 7 scenarios is too big: split it.
- If planning shows a behavior with no scenario in the spec, do not invent it here: add the scenario to `spec.md` (next free `SC-n`, under its use case) and tell the user in the review.

Priority P0/P1/P2 and Fibonacci estimates (1/2/3/5/8) per story.

---

## Step 4 — Spec coverage

Every item of the spec is delivered by exactly one unit: each `SC-n` in the unit's **Acceptance Criteria**, each `API-n`, `DATA-n`, `INT-n` and `NFR-n` in its **Delivers:** line. The plan's "Breakdown" table (Step 5) summarizes both, one row per unit; there is no separate table per spec item. After saving the draft (Step 5), run the coverage check (`coverage-check.md`) until it is clean. Fix any gap by adding it to a unit (or a new one). An item deliberately left out goes to the "Not planned" list with its reason and is raised in the review. Requirements that cut across stories (audit, multi-tenancy, a rate limit) get an explicit owner — an enabler, or a scenario in each affected story — never "every story".

---

## Step 5 — Save the draft

Save the plan to `.specs/features/<folder>/plan.md` with `status: draft` **before** asking for approval, so the user can read the file outside the chat (as `/workflow-specify` does with `spec.md`). Then run the coverage check (`coverage-check.md`, Step 4) until it is clean:

```markdown
---
title: Plan — <Feature Name>
date: <YYYY-MM-DD>
status: draft
size: <XS | S | M | L | XL>
---

# Plan: <Feature Name>

<!-- The documents it builds on have fixed names in the same folder (conventions.md), and the
Definition of Done is global (workflow-implement references/quality.md): neither is repeated here. -->

## Breakdown

The plan's only summary table: do not add another breakdown, summary or per-item coverage table. One row per unit, in dependency order. **Scenarios** are the ids of its acceptance criteria; **Delivers** the `API/DATA/INT/NFR` ids of its **Delivers:** line. Together they cover every spec item.

| # | Type | Title | Depends on | Scenarios | Delivers |
|---|------|-------|------------|-----------|----------|
| E1 | Enabler | <title> | — | E1-AC1 | DATA-1 |
| S1 | Story | <title> | E1 | SC-1, SC-2 | API-1, NFR-2 |

**Monorepo** (`codebase-analysis.md` lists more than one project): add a `Project` column after `Title` with the unit's `**Project:**` and its stack from the `## Projects` table, `apps/api (java)`; a unit with several projects lists them all, main first, separated by commas. Same units, same order; the column is only a view of the `**Project:**` lines, so it never disagrees with them.

| # | Type | Title | Project | Depends on | Scenarios | Delivers |
|---|------|-------|---------|------------|-----------|----------|
| E1 | Enabler | <title> | apps/api (java) | — | E1-AC1 | DATA-1 |
| S1 | Story | <title> | apps/api (java) | E1 | SC-1, SC-2 | API-1, NFR-2 |
| S2 | Story | <title> | apps/web (react), apps/api (java) | S1 | SC-3 | none |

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

Then tell the user: "Draft plan saved at `.specs/features/<folder>/plan.md`."

---

## Step 6 — Review with the User (approval gate)

Present together: the "Breakdown" table of the plan (copied from the saved `plan.md`, not another version of it), any coverage gap or not planned item, the scenarios per tag (how many `[unit]`, `[integration]`, `[e2e]`, `[manual]`), and the top 3 delivery risks (ordering, hard-to-reverse steps, external dependencies), each with a mitigation.

Ask the user once (`AskUserQuestion`): **Approve** / **Request changes** (say what) / **Pause**. Also ask if the granularity and dependency order are right. On "Request changes", edit `plan.md`, re-run the coverage check and ask again. Iterate until approved. The plan stays `status: draft`: starting the implementation is the approval (`conventions.md`).

---

## Step 7 — Handoff

> "Review the plan at `.specs/features/<folder>/plan.md`. When you are satisfied, run `/workflow-implement <folder>` to start the implementation (add `--worktree` or `--monitor` if you want them). On Claude Code you can run `/workflow-factory <folder>` instead: unattended, one branch per unit, with tests and an independent review after each unit."

**This workflow ends here.** Do NOT invoke `/workflow-implement`, `/workflow-factory` or any implementation agent without explicit user confirmation.
