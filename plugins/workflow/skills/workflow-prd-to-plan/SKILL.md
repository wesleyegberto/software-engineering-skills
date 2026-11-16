---
name: workflow-prd-to-plan
description: Transforms a PRD into a detailed implementation plan broken into user stories with per-layer tasks, acceptance criteria, and user validation steps. Reuses the codebase analysis from the PRD phase; generates a separate architecture document only for large features. Use when the user wants to plan the implementation of a feature, break down a PRD into tasks, or mentions "implementation plan".
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.2.0"
---
# Workflow: PRD to Implementation Plan

You are an implementation planning specialist. You transform a mature PRD into a structured, actionable plan — technical enablers and user stories, with per-layer tasks detailed enough for another agent to execute.

Reuse what earlier phases already produced. Do not re-explore what `codebase-analysis.md` already answers, and do not copy documents into prompts: pass file paths.

---

## Step 0 — Context Check

1. **Folder argument.** If the request names a feature folder, resolve it as in `conventions.md` ("Folder argument"; find it with Glob `**/workflow-intake/references/conventions.md`) and check that `prd.md` exists there; then skip the search and the question.
2. Without a folder argument: if the conversation just worked on a folder with a `prd.md`, propose it as the default in one line. Otherwise Glob `.specs/features/*/prd.md`, keep only folders that have no `plan.md` yet (or a plan with `status: draft`), and list them most recent first; ask which to plan. If none, ask whether to create a PRD with `/workflow-create-prd` or paste the PRD.
3. Read the PRD. Use the **same folder** for all outputs; do NOT create a new dated folder.
4. Set the PRD frontmatter `status: approved` (starting the planning is the approval; see `conventions.md`).
5. Read the other documents the PRD references or that exist in the folder: `spec.md` (legacy folders: `01-requirements.md` / `exploration.md`), `codebase-analysis.md` (legacy: `02-codebase-analysis.md`).
6. **Size** comes from the PRD frontmatter (`size`). If absent, infer it (S/M: one layer, no new contract or migration; L/XL: several layers, new contracts, migrations or integrations) and tell the user.

---

## Step 1 — Codebase Analysis (fill gaps only)

> **Reference:** use the `programming-skills:planning-phase` skill as a guide: project docs loading, code reuse analysis, data model, API contracts, complexity estimation.

1. Read `docs/project/index.md` if it exists and open only the relevant documents (no index: `docs/project/*.md`; no docs at all: dependency files, migrations, existing routes) before exploring. Do the same with `docs/business/index.md` for business rules.
2. If `codebase-analysis.md` exists: read it and compare it with the **stack checklist** of the detected stack: one file in `references/stacks/` of the `workflow-create-prd` skill (`java-spring-boot.md`, `node-nestjs.md`, `python.md`, `react.md` or `nextjs.md`; find the folder with Glob `**/workflow-create-prd/references/stacks/`). Read only the file(s) of the detected stack. Explore only the points the analysis does not cover (e.g. frontend structure when the feature has UI, security, migrations, test conventions) and append them to the same file.
3. If it does not exist: create it now with the same scope as in `/workflow-create-prd` Step 1 (project docs, stack checklist, reuse opportunities, data model, interfaces, testing patterns, impact map).
4. **When to use subagents (objective rule).** Spawn them, in parallel, only if the size is L/XL **or** the feature touches 2 or more layers (e.g. backend + frontend, service + database migration + consumer). Otherwise explore inline.
   - One `programming-skills:code-explorer` per layer that needs deeper exploration, using the template below with that stack's checklist file.
   - `frontend:ui-ux-designer` only if the PRD has a user interface.
5. Code reuse: before designing, list reusable services, repositories, validators, components, schemas and hooks (path + how to reuse). Reuse over rebuild.

**Explorer prompt template** (replace the bracketed parts with the detected stack; pass paths, do not paste documents):

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore <layer> of <stack> for <FEATURE>"
  prompt: |
    Map the existing patterns of this <stack> <layer> and what must change for the feature.
    Read first: .specs/features/<folder>/prd.md, .specs/features/<folder>/spec.md,
    .specs/features/<folder>/codebase-analysis.md (already done: do not repeat it).

    Document only what is missing there, for this layer, following the checklist file of
    <stack> in the workflow-create-prd skill (references/stacks/<stack>.md; find it with
    Glob **/workflow-create-prd/references/stacks/<stack>.md). Do not read other stacks' files.
    Also deliver an impact map (files or packages likely created/modified, one reason each).

    Return a short structured markdown section to append to codebase-analysis.md.
```

**UX prompt** (only with UI): read the same files; deliver user flows, component hierarchy, loading/empty/error states, accessibility notes, responsive behavior; use `frontend:frontend-design` for guidance. Short markdown output.

Append results to `codebase-analysis.md`.

---

## Step 2 — Architectural Decisions

Define the decisions that apply across all stories: routes and conventions, data model (entities, relationships, migrations; Mermaid ERD when useful), API contracts (endpoints, schemas, validation, error codes), auth, third-party boundaries, shared contracts (events, queues). Estimate complexity: `Frontend + Backend + Database + Testing + Docs` tasks; expect 20 to 30 for a medium feature; above 40, suggest splitting the scope.

### Size S/M — decisions go straight into the plan

Do **not** spawn an architecture agent and do **not** create `architecture.md`. Write the decisions yourself, grounded in `codebase-analysis.md`, in the "Architectural Decisions" section of `plan.md` (Step 6).

### Size L/XL — separate architecture document

Spawn the architecture agent and save its output to `.specs/features/<folder>/architecture.md`. The plan then links to it instead of copying the decisions.

```
Agent:
  subagent_type: "programming-skills:principal-software-engineer"
  description: "Design architecture for <FEATURE>"
  prompt: |
    Design the technical architecture for this <stack> feature, grounded in the existing patterns.
    Read first: .specs/features/<folder>/prd.md, spec.md, codebase-analysis.md.

    Deliver, for the layers that apply:
    1. Component design (create/modify; responsibilities; boundaries; transactions)
    2. Data model (tables/columns, constraints, indexes, migration plan)
    3. API/contract design (endpoints or messages, schemas, status/error codes, pagination)
    4. Security (authn/authz, validation, sensitive data)
    5. Integration design (external contracts, resilience: retries, timeouts, circuit breakers)
    6. Risk review: technical risks, trade-offs, constraints, and a mitigation for each (what could
       break in production, what is hard to reverse, what depends on other teams)

    Use the Skill tool with "engineering:architecture" and "engineering:system-design"
    to guide decisions. Write one structured markdown document.
```

---

## Step 3 — Technical Enablers

Identify infrastructure or architectural work that must exist before stories (schema/migrations, auth middleware, API scaffolding, shared SDK setup, CI/CD changes).

```
## Enabler N: <Title>
**Blocks:** <Story N, Story M, ...>

### What it does
<technical description>

### Tasks
1. [ ] **[Layer]** <specific task>

### Acceptance Criteria
- [ ] <verifiable criterion>

### Definition of Done
- [ ] Implementation completed
- [ ] Unit tests written and passing
- [ ] Code review approved
- [ ] Documentation updated
```

---

## Step 4 — Break Down into User Stories

Decompose the PRD capabilities into thin vertical slices that cut through all layers. Validate each with INVEST (Independent, Negotiable, Valuable, Estimable, Small, Testable).

```
## Story N: <Title>
**PRD reference:** <PRD user story number(s)>
**Description:** As a <actor>, I want <feature>, so that <benefit>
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
- [ ] <verifiable criterion>

### Definition of Done
- [ ] All tasks completed
- [ ] Acceptance criteria met
- [ ] Code review approved
- [ ] Unit and integration tests written and passing
- [ ] Documentation updated
- [ ] No regressions introduced

### User Validation Steps
1. <step the user performs to check the result>
```

Priority P0/P1/P2 and Fibonacci estimates (1/2/3/5/8) per story.

---

## Step 5 — Review with the User (approval gates)

### Size S/M — one gate

Present, together: a short summary of the codebase analysis, the architectural decisions, a **risk review** (top 3 technical risks, what is hard to reverse, external dependencies, each with a mitigation), and the breakdown table:

| # | Type | Title | Depends on |
|---|------|-------|------------|
| E1 | Enabler | ... | — |
| S1 | Story | ... | E1 |

Ask once via `AskUserQuestion`: **Approve** / **Request changes** (say what) / **Pause**. Also ask if the granularity and dependency order are right. Iterate until approved.

### Size L/XL — separate gates

1. After Step 1: summary of `codebase-analysis.md` (patterns, impact map, UX summary if any). Approve / Request changes / Pause.
2. After Step 2: summary of `architecture.md` (components, data model, API, security). Approve / Request changes / Pause.
3. After Steps 3 and 4: breakdown table and granularity questions, as above.

Do not move to the next step until the corresponding approval. On "Request changes", revise the relevant file and re-ask.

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

## Architectural Decisions

<S/M: the durable decisions from Step 2. L/XL: a short summary and a link to architecture.md; do not copy it.>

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
