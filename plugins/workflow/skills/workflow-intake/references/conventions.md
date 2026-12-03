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

Coverage chain, checked at each step: every `J-n`, `BR-n` and `VC-n` of the PRD is covered by the spec (`/workflow-specify`); every `SC-n`, `API-n`, `DATA-n`, `INT-n` and `NFR-n` of the spec is delivered by a unit of the plan (`/workflow-plan`); every scenario has a test or a manual check (`/workflow-implement`). The first two links are checked mechanically ("Coverage check" below).

## Definition of Done

Applies to every enabler and story, in `/workflow-implement` and in the factory; plans do not repeat it. A unit is done when:

- all its tasks are completed;
- every acceptance scenario of the unit has a passing test at its tagged level, named or commented with the scenario id (`[manual]` ones, and `[e2e]` ones without an E2E setup, listed for the user);
- its spec items (`**Delivers:**`) are implemented as `spec.md` describes them;
- the code review has no unresolved Critical or High finding (in the factory, per unit; in `/workflow-implement`, once on the whole feature, after every unit);
- the build, lint and test gates did not fail, and no regression was introduced;
- the documentation it affects is updated.

## Coverage check

Run by `/workflow-specify` (after saving the spec), `/workflow-plan` (after saving the plan), `/workflow-implement` (before starting) and the factory (on the documents it writes). Check by tool, not from memory:

```bash
uv run --project <factory> wfactory check <folder>
```

`<factory>` is the `factory/` folder of the workflow plugin, `../../factory` from any `workflow-*` skill's base directory (it holds `pyproject.toml`). Exit code 1 means gaps, listed one per line:

- **spec:** PRD ids (`J-n`, `BR-n`, `VC-n`) absent from `spec.md`; duplicated scenario ids; scenarios without exactly one test-level tag; open questions; for L/XL, a missing `architecture.md`.
- **plan:** each `SC-n` in no unit's acceptance criteria or in more than one; ids the plan cites that the spec lacks; `API/DATA/INT/NFR` ids in no unit's block; units without `### Acceptance Criteria`.

Not gaps: ids on a `(dropped: <reason>)` line, PRD items under the spec's "Not Covered" (`- <id> — not covered: <reason>`), and spec items in the plan's "Not planned" list (`- <id> — not planned: <reason>`). Legacy folders (a spec without scenario ids) are reported as not checked.

Without `uv`, check by hand: Grep the ids of the earlier document in its body (not its frontmatter) — `\b(J|BR|VC)-[0-9]+` in `prd.md` for the spec, `\b(SC|API|DATA|INT|NFR)-[0-9]+` in `spec.md` for the plan — and confirm each one in the later document.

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
| `plan.md` | `draft` (plan) → `implementing` (implement, when the user starts it) → `verifying` (factory, while the integrated feature is verified against the PRD and the spec, until the user concludes) → `done` (implement, or factory-run, at the final report) |

Resuming an interrupted implementation is driven by `implementation-status.md` (factory: `factory.json`).

## Legacy folders

Only `/workflow-specify` (and the factory's spec stage, which follows it) reads folders from earlier versions, and it migrates them before writing the new `spec.md` (Step 0, "Legacy folder"):

- **Product document:** a `spec.md` with `status: explored` or `specified` (alone, or next to a `prd.md`: the old pair), or an `exploration.md` / `01-requirements.md`. It becomes or is merged into `prd.md`.
- **Old names:** `02-codebase-analysis.md` and `03-architecture.md` are renamed to `codebase-analysis.md` and `architecture.md`.

Every other skill expects the current format. On a legacy folder (one of the files above, or a `spec.md` with no `SC-n` scenarios) it says so and offers `/workflow-specify`; it does not read the old files itself. A `plan.md` with no `spec.md` at all is not legacy: it is a hand-written plan with its criteria inline (see `quality.md`, "Acceptance scenarios").

## Folder argument

Every skill that follows another accepts a feature folder as argument (e.g. `/workflow-plan 2026-10-27-export-orders`): exact name, unique fragment or Jira key (folders created from Jira start with the lowercase key). When given, use it and skip the search and the question. Validate that the folder exists and has the file the step needs; otherwise say so. A fragment matching several folders lists only those.

**Without an argument:** if the conversation just worked on a folder with the file the step needs, propose it as the default in one line. Otherwise Glob `.specs/features/*/<file>`, keep only the folders the step can act on (table below), list them most recent first and ask which one. None: offer the previous step.

| Skill | Needs | Lists |
|-------|-------|-------|
| `/workflow-explore-idea` | — | PRDs with `status: draft` (continue one, or start a new feature) |
| `/workflow-specify` | `prd.md` | no `spec.md`, or a `draft` one |
| `/workflow-plan` | `spec.md` | no `plan.md`, or a `draft` one (a folder with only `prd.md`: offer `/workflow-specify`) |
| `/workflow-implement` | `plan.md` | plans not `done`, marking those with an in-progress `implementation-status.md` |
| `/workflow-factory-run` | `prd.md`, `source.md`, `spec.md` or `plan.md` | plans not `done` (or no plan yet), marking those with a `factory.json` |

## Project folders (`/workflow-setup`)

`/workflow-setup` configures four folders and the CLAUDE.md block that points to them: `.specs/features/` (feature history), `.specs/fixes/` (past fixes), `docs/project/` (living project docs, entry point `index.md`) and `docs/business/` (business rules and processes, entry point `index.md`). A folder counts as configured when it exists. Skills read the indexes when they exist and never fail when they do not.
