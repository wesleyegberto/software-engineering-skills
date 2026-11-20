# Workflow conventions

Shared by all `workflow-*` skills. Find this file with Glob `**/workflow-intake/references/conventions.md`.

## Flow and documents

```
/workflow-explore-idea → prd.md → /workflow-specify → spec.md (+ architecture.md for L/XL) → /workflow-plan → plan.md → /workflow-implement
```

Each fact lives in one file. A later document links to the ids of an earlier one; it never copies its text.

| File | Owns (what) | Written by | Approved by |
|------|-------------|------------|-------------|
| `source.md` | Original text of a Jira issue, pasted content or external file (immutable snapshot) | `/workflow-intake` | — |
| `prd.md` | **Product:** problem, users, goals and success metrics, high-level user journeys, business rules, validation criteria, scope | `/workflow-explore-idea` (pre-filled by `/workflow-intake`) | product / requester |
| `codebase-analysis.md` | Current code: patterns, reuse opportunities, data model, interfaces, testing patterns, impact map | `/workflow-specify` | — |
| `spec.md` | **System behavior:** use cases, test scenarios (Given/When/Then), API, data, integrations, UI states, NFRs; architectural decisions for size S/M | `/workflow-specify` | tech lead |
| `architecture.md` | **Only for L/XL. Only architecture:** modules and architectural components, their responsibilities and boundaries, impacts on existing modules, decisions and risks | `/workflow-specify` | tech lead |
| `plan.md` | **Execution:** enablers, stories, tasks, a breakdown with the scenarios and spec items each unit delivers | `/workflow-plan` | tech lead |

File names are fixed: every document of a feature lives in its folder under the name above, so the documents do not link to each other in their frontmatter.

Implementation agents read `plan.md`, `spec.md`, `codebase-analysis.md` and `architecture.md`. They do not read `prd.md`: everything they need from it is in the spec, linked by id.

## Ids

Ids make each requirement traceable from the PRD to the tests. They are stable: never renumber after the document is approved; append new ones and mark removed ones `(dropped: <reason>)`.

| Id | Where | What |
|----|-------|------|
| `J-n` | `prd.md` | User journey |
| `BR-n` | `prd.md` | Business rule |
| `VC-n` | `prd.md` | Validation criterion (business-level "done when") |
| `UC-n` | `spec.md` | Use case (links to `J-n`) |
| `SC-n` | `spec.md` | Test scenario, Given/When/Then, with one test-level tag (links to `UC-n`, `VC-n`, `BR-n` or `NFR-n`) |
| `API-n`, `DATA-n`, `INT-n`, `NFR-n` | `spec.md` | Endpoint or message, entity or schema change, external integration, non-functional requirement |
| `E<n>`, `S<n>` | `plan.md` | Enabler, story |
| `E<n>-AC<m>` | `plan.md` | Technical criterion of an enabler that no spec scenario covers |

Coverage chain, checked at each step: every `J-n`, `BR-n` and `VC-n` of the PRD is covered by the spec (`/workflow-specify`); every `SC-n`, `API-n`, `DATA-n`, `INT-n` and `NFR-n` of the spec is delivered by a unit of the plan (`/workflow-plan`); every scenario has a test or a manual check (`/workflow-implement`). The id checks of the first two links are automated by `wfactory check <folder>` (the factory shipped in this plugin, `factory/`), which `/workflow-specify`, `/workflow-plan`, `/workflow-implement` and the factory run; ids on a `(dropped: <reason>)` line and plan rows marked `not planned: <reason>` are not gaps.

## Test-level tags

Every `SC-n` has exactly one:

- `[unit]` — pure rule or calculation (validator, policy, state machine).
- `[integration]` — a flow through the real stack (endpoint + service + database), faking only the process boundary (external HTTP, broker, clock).
- `[e2e]` — a user journey through the running application (browser or deployed API). The main happy path and flows that cross several units; usually one or two per feature.
- `[manual]` — cannot be automated at a reasonable cost (visual check, third-party sandbox, email received). Rare.

## Size triage

Classify the work in one line and tell the user. The skills only suggest a path; the user decides.

| Size | Signal | Path |
|------|--------|------|
| XS/S | bug or small adjustment, up to about 3 files, one layer, no contract/schema change, no design decision | offer `/workflow-quick-fix` |
| M | small feature, one layer, no new contract or migration | lean PRD (half a page), lean spec (only the sections that apply, architectural decisions inside it), one approval gate per step, no `architecture.md` |
| L/XL | several layers, new contracts, migrations or integrations | full flow, `architecture.md`, separate approval gates |

A change is **not** a quick fix when it touches more than about 3 files or more than one layer, changes an API/schema/event contract, needs a design decision (several valid approaches with trade-offs), or has unclear scope.

The `size` frontmatter value in `prd.md`, `spec.md` and `plan.md` uses the same labels: `XS | S | M | L | XL`.

## PRD maturity checklist

Shared by `/workflow-explore-idea` (interview), `/workflow-intake` (gap report) and the factory's readiness stage. Classify each item as covered, partial or missing, and ask only about the rest:

problem · target users · goals and success metrics · proposed solution and alternatives considered (and why this one) · user journeys · business rules · validation criteria · non-negotiable requirements and constraints · dependencies and risks · scope (smallest increment that delivers value) and out of scope.

Technical items (API, data, integrations, NFRs, UI states) are not PRD items: `/workflow-specify` covers them.

## Questions

Use `AskUserQuestion`; group **independent** questions in one call (up to 4). Ask one at a time only when an answer changes the next question.

## Status values (frontmatter `status`, always lowercase)

| File | Values and who sets them |
|------|--------------------------|
| `prd.md` | `draft` (explore-idea) → `approved` (specify, when the user starts specifying from it) |
| `spec.md` | `draft` (specify) → `approved` (plan, when the user starts planning from it) |
| `plan.md` | `draft` (plan) → `implementing` (implement, when the user starts it) → `done` (implement, at the final report) |

Status is also used to keep lists short: specifying lists only PRDs without a spec (or with a `draft` spec); planning lists only specs without a plan (or with a `draft` plan); implementation lists only plans that are not `done`. Resuming an interrupted implementation is driven by `implementation-status.md`.

## Legacy folders

Folders from earlier versions are still read:

- `spec.md` with `status: explored` or `specified` and no `prd.md` was the product document: `/workflow-specify` renames it to `prd.md` (keeping its content, adding ids) before writing the new `spec.md`.
- `spec.md` (`explored`/`specified`) together with a `prd.md` (`draft`/`approved`): the old pair. `/workflow-plan` plans from both.
- `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md`, `03-architecture.md`: read when the new names are absent; new files are written with the new names.

## Folder argument

Every skill that follows another accepts a feature folder as argument (e.g. `/workflow-plan 2026-10-27-export-orders`): exact name, unique fragment or Jira key (folders created from Jira start with the lowercase key). When given, use it and skip the search and the question. Validate that the folder exists and has the file the step needs; otherwise say so. A fragment matching several folders lists only those.

## Project folders (`/workflow-setup`)

`/workflow-setup` configures four folders and the CLAUDE.md block that points to them: `.specs/features/` (feature history), `.specs/fixes/` (past fixes), `docs/project/` (living project docs, entry point `index.md`) and `docs/business/` (business rules and processes, entry point `index.md`). A folder counts as configured when it exists. Skills read the indexes when they exist and never fail when they do not.
