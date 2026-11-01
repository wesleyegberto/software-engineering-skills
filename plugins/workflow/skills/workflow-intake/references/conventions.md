# Workflow conventions

Shared by all `workflow-*` skills. Find this file with Glob `**/workflow-intake/references/conventions.md`.

## Size triage

Classify the work in one line and tell the user. The skills only suggest a path; the user decides.

| Size | Signal | Path |
|------|--------|------|
| XS/S | bug or small adjustment, up to about 3 files, one layer, no contract/schema change, no design decision | offer `/workflow-quick-fix` |
| M | small feature, one layer, no new contract or migration | lean interview, lean PRD, one approval gate in the plan, no `architecture.md` |
| L/XL | several layers, new contracts, migrations or integrations | full flow, separate approval gates, `architecture.md` |

A change is **not** a quick fix when it touches more than about 3 files or more than one layer, changes an API/schema/event contract, needs a design decision (several valid approaches with trade-offs), or has unclear scope.

The `size` frontmatter value in `prd.md` and `plan.md` uses the same labels: `XS | S | M | L | XL`.

## Maturity checklist

Shared by `/workflow-explore-idea` (interview) and `/workflow-intake` (gap report). Classify each item as covered, partial or missing, and ask only about the rest:

problem · target users · proposed solution · alternatives considered (and why this one) · non-negotiable requirements · main use cases · acceptance criteria · dependencies and risks · success criteria · scope (smallest increment that delivers value) and out of scope. Add API, data, integrations and NFRs when they apply to the delivery type.

## Questions

Use `AskUserQuestion`; group **independent** questions in one call (up to 4). Ask one at a time only when an answer changes the next question.

## Status values (frontmatter `status`, always lowercase)

| File | Values and who sets them |
|------|--------------------------|
| `spec.md` | `explored` (explore-idea) → `specified` (create-prd) |
| `prd.md` | `draft` (create-prd) → `approved` (prd-to-plan, when the user starts planning from it) |
| `plan.md` | `draft` (prd-to-plan) → `implementing` (implement, when the user starts it) → `done` (implement, at the final report) |

Status is also used to keep lists short: planning lists only PRDs without a plan (or with a `draft` plan); implementation lists only plans that are not `done`. Resuming an interrupted implementation is driven by `implementation-status.md`.

## Folder argument

Every skill that follows another accepts a feature folder as argument (e.g. `/workflow-prd-to-plan 2026-10-27-export-orders`): exact name, unique fragment or Jira key (folders created from Jira start with the lowercase key). When given, use it and skip the search and the question. Validate that the folder exists and has the file the step needs; otherwise say so. A fragment matching several folders lists only those.

## Project folders (`/workflow-setup`)

`/workflow-setup` configures four folders and the CLAUDE.md block that points to them: `.specs/features/` (feature history), `.specs/fixes/` (past fixes), `docs/project/` (living project docs, entry point `index.md`) and `docs/business/` (business rules and processes, entry point `index.md`). A folder counts as configured when it exists. Skills read the indexes when they exist and never fail when they do not.
