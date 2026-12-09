# Workflow conventions

Shared by all `workflow-*` skills. Find this file with the file pattern `**/workflow-intake/references/conventions.md`. Rules used by a single step live next to it, in the same folder, and are read only at that step:

| File | Read by |
|------|---------|
| `size-triage.md` | the size rubric: `/workflow-explore-idea`, `/workflow-intake`, `/workflow-quick-fix`; `/workflow-specify` and `/workflow-plan` only when the frontmatter has no `size` |
| `coverage-check.md` | `/workflow-specify` and `/workflow-plan` after saving, `/workflow-implement` before starting |
| `prd-template.md` | the `prd.md` template and the PRD maturity checklist |

## Flow and documents

```
/workflow-explore-idea → prd.md → /workflow-specify → spec.md (+ architecture.md for L/XL) → /workflow-plan → plan.md → /workflow-implement
```

Each fact lives in one file. A later document links to the ids of an earlier one; it never copies its text. File names are fixed, so documents do not link to each other in their frontmatter.

| File | Owns | Written by | Approved by |
|------|------|------------|-------------|
| `source.md` | Immutable snapshot of a Jira issue, pasted content or external file | `/workflow-intake` | — |
| `prd.md` | **Product:** problem, users, goals and metrics, journeys, business rules, validation criteria, scope | `/workflow-explore-idea` (pre-filled by `/workflow-intake`) | product / requester |
| `codebase-analysis.md` | Current code: patterns, reuse, data model, interfaces, testing patterns, impact map | `/workflow-specify` | — |
| `spec.md` | **System behavior:** use cases, test scenarios (Given/When/Then), API, data, integrations, UI states, NFRs; architectural decisions for S/M | `/workflow-specify` | tech lead |
| `architecture.md` | **L/XL only, architecture only:** modules and components, responsibilities and boundaries, impacts, decisions and risks | `/workflow-specify` | tech lead |
| `plan.md` | **Execution:** enablers, stories, tasks, the scenarios and spec items each unit delivers | `/workflow-plan` | tech lead |

Implementation agents read `plan.md`, `spec.md`, `codebase-analysis.md` and `architecture.md`, never `prd.md`: what they need from it is in the spec, linked by id.

## Ids

Ids trace each requirement from the PRD to the tests. They are stable: never renumber after approval; append new ones and mark removed ones `(dropped: <reason>)`.

| Id | Where | What |
|----|-------|------|
| `J-n`, `BR-n`, `VC-n` | `prd.md` | User journey, business rule, validation criterion (business-level "done when") |
| `UC-n` | `spec.md` | Use case (links to `J-n`) |
| `SC-n` | `spec.md` | Test scenario, Given/When/Then, one test-level tag (links to `UC-n`, `VC-n`, `BR-n` or `NFR-n`) |
| `API-n`, `DATA-n`, `INT-n`, `NFR-n` | `spec.md` | Endpoint or message, entity or schema change, external integration, non-functional requirement |
| `E<n>`, `S<n>` | `plan.md` | Enabler, story |
| `E<n>-AC<m>` | `plan.md` | Technical criterion of an enabler that no spec scenario covers |

Coverage chain: the spec covers every `J-n`, `BR-n`, `VC-n`; the plan delivers every `SC-n`, `API-n`, `DATA-n`, `INT-n`, `NFR-n`; every scenario gets a test or a manual check. Checked by tool (`coverage-check.md`).

## Test-level tags

Every `SC-n` has exactly one:

- `[unit]` — pure rule or calculation (validator, policy, state machine).
- `[integration]` — a flow through the real stack (endpoint + service + database), faking only the process boundary (external HTTP, broker, clock).
- `[e2e]` — a user journey through the running application (browser or deployed API): the main happy path and flows that cross several units; usually one or two per feature.
- `[manual]` — cannot be automated at a reasonable cost (visual check, third-party sandbox, email received). Rare.

## Status values (frontmatter `status`, always lowercase)

| File | Values and who sets them |
|------|--------------------------|
| `prd.md` | `draft` (explore-idea) → `approved` (specify, on starting from it) |
| `spec.md` | `draft` (specify) → `approved` (plan, on starting from it) |
| `plan.md` | `draft` (plan) → `implementing` (implement or factory, on starting) → `verifying` (factory, while the integrated feature is verified) → `done` (implement or factory, at the final report) |

`size` (in `prd.md`, `spec.md`, `plan.md`) is one of `XS | S | M | L | XL`. Resuming an interrupted implementation is driven by `implementation-status.md` (factory: `factory.json`).

## Questions

Ask the user (`AskUserQuestion`); group **independent** questions in one call (up to 4). Ask one at a time only when an answer changes the next question.

## Folder argument

Every skill that follows another accepts a feature folder as argument (e.g. `/workflow-plan 2026-10-27-export-orders`): exact name, unique fragment or Jira key (folders created from Jira start with the lowercase key). When given, use it and skip the search. Validate that it exists and has the file the step needs; a fragment matching several folders lists only those.

**Without an argument:** if the conversation just worked on a folder with the needed file, propose it in one line. Otherwise list the files matching `.specs/features/*/<file>`, keep the folders the step can act on (below), list them most recent first and ask. None: offer the previous step.

| Skill | Needs | Lists |
|-------|-------|-------|
| `/workflow-explore-idea` | — | PRDs with `status: draft` (continue one, or start a new feature) |
| `/workflow-specify` | `prd.md` | no `spec.md`, or a `draft` one |
| `/workflow-plan` | `spec.md` | no `plan.md`, or a `draft` one (only `prd.md`: offer `/workflow-specify`) |
| `/workflow-implement` | `plan.md` | plans not `done`, marking those with an in-progress `implementation-status.md` |
| `/workflow-factory-run` | `prd.md`, `source.md`, `spec.md` or `plan.md` | plans not `done` (or no plan yet), marking those with a `factory.json` |

## Legacy folders

A folder from an earlier version has an `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md` or `03-architecture.md`, or a `spec.md` with `status: explored`/`specified` or with no `SC-n` scenarios. Only `/workflow-specify` migrates it (its Step 0, "Legacy folder"; the factory's spec stage follows it); every other skill says so and offers `/workflow-specify`, without reading the old files. A `plan.md` with no `spec.md` is not legacy: it is a hand-written plan with its criteria inline.

## Project docs

`/workflow-setup` creates `.specs/features/`, `.specs/fixes/`, `docs/project/` and `docs/business/` (entry points `index.md`). Skills read those indexes when they exist and never fail when they do not.
