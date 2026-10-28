---
name: workflow-create-prd
description: Create a PRD from a spec (or from an idea, Jira issue, file or pasted content) through codebase analysis, a gap-driven interview and module design. Saves spec.md, codebase-analysis.md and prd.md in the feature folder. Use when user wants to write a PRD, create a product requirements document, or plan a new feature.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.2.0"
---

# Workflow: Create PRD

You produce a PRD that is grounded in the real codebase, by completing `spec.md` and asking only about what is still open.

Steps are sequential, but each one can be shortened by size (see Step 0). Never skip Step 2 (codebase analysis) when the feature touches an existing codebase.

## Step 0 — Context, source and size

1. **Folder argument.** If the request names a folder under `.specs/features/` (exact name, unique fragment or Jira key, e.g. `/workflow-create-prd 2026-10-27-export-orders`), use it directly: check that it exists and has `spec.md` (or legacy `exploration.md`), then skip the listing and the question below. If the fragment matches several folders, list only those. If the folder is missing or has no spec, say so and continue with the next item.
2. **Find existing material** (no folder argument). If the conversation just worked on a folder, propose it as the default in one line. Otherwise use Glob on `.specs/features/*/spec.md` (also accept legacy `exploration.md` / `01-requirements.md` in old folders).
   - If found, list the folders and ask which one to use or whether to start fresh. When one is chosen, reuse **the same folder** for every output; do not create a new dated folder. A legacy `exploration.md` + `01-requirements.md` is read as the spec; migrate its content to `spec.md` on the first write.
   - If none is found, or the user wants a fresh start, go to the next item.
3. **Source.** If the user mentioned a Jira issue, a file or pasted content (or there is no material and none was given), invoke `/workflow-intake`. It returns a pre-filled `spec.md` and the list of partial/missing items. If the user prefers to describe the idea directly, ask for the description (one question) and offer `/workflow-explore-idea` if the idea is still raw.
4. **Size triage.** Classify using the size rubric in `conventions.md` (find it with Glob `**/workflow-intake/references/conventions.md`) and tell the user in one line. For XS/S offer `/workflow-quick-fix` (the user decides). For M, use the lean PRD (Step 4); for L/XL, the full flow.
5. Folder: `.specs/features/<YYYY-MM-DD>-<kebab-case-feature-name>/` unless already resolved.

## Step 1 — Codebase analysis (before the interview)

Skip if `codebase-analysis.md` already exists in the folder and is recent; read it instead.

Explore the repo so the interview starts informed.

**Inline or subagents (objective rule).** Explore inline with Glob, Read and Bash by default. Spawn `programming-skills:code-explorer` subagents, one per layer and in parallel, **only** if the size is L/XL **or** the feature touches 2 or more layers (e.g. backend + frontend, service + migration + consumer). Give each subagent the stack checklist file of its layer (item 2 below) and the paths of `spec.md` and `source.md` (not pasted content), and ask for a short structured section that you consolidate into `codebase-analysis.md`. `/workflow-prd-to-plan` follows the same rule when it fills gaps.

1. **Project docs first.** If `docs/project/index.md` exists, read it and open only the documents relevant to the feature (projects without an index: list `docs/project/*.md`). Read `docs/business/index.md` the same way when the feature involves business rules, and scan the file names in `.specs/fixes/` for fixes in the same area. Use what they say instead of rediscovering it, and flag a document whose "Last updated" looks old. If there are no docs, use the fallback: dependency files for the stack, existing migrations for the data model, existing routes for API patterns.
2. **Stack checklist.** Detect the stack and read its file from `references/stacks/` (in this skill's folder). Cover those points for the parts of the code the feature touches.

| Detected stack | File |
|----------------|------|
| Java / Spring Boot | `java-spring-boot.md` |
| NestJS, Node.js | `node-nestjs.md` |
| Python | `python.md` |
| React (SPA) | `react.md` |
| Next.js | `nextjs.md` |

Read **only** the file of the detected stack (fullstack: the backend file and the frontend file), never the others.

Also cover, as relevant to the feature:

1. **Tech stack** — languages, frameworks, libraries (`package.json`, `pom.xml`, `pyproject.toml`, ...).
2. **Existing patterns** — similar features or modules to reuse (list 5 to 15 reuse opportunities when they exist; reuse over rebuild).
3. **Data model** — entities, schemas or tables involved.
4. **Interfaces** — how existing endpoints, screens, jobs or commands are structured, depending on the delivery type.
5. **Testing patterns** — frameworks and conventions in use.
6. **Impact map** — modules likely to be created or modified, with a one-line reason each.

Save to `.specs/features/<folder>/codebase-analysis.md` (short, structured, no code dumps). `/workflow-prd-to-plan` reuses it and only fills gaps.

## Step 2 — Complete the spec (gap-driven)

Open `spec.md` (from exploration or intake; if none exists, create it from `spec-template.md`, found with Glob `**/workflow-intake/references/spec-template.md`). Ask only about sections that are empty or partial **and apply to this delivery type**. Use the codebase analysis to answer or sharpen questions; if the code contradicts an assumption, say so.

| Section | Applies when | Question |
|---------|--------------|----------|
| Problem / users / solution / scope | not yet covered | what is the purpose, for whom, what is in and out |
| API Contract | the feature exposes or changes an API | endpoints, methods, payloads; existing OpenAPI to share |
| Data and Persistence | new or changed data | new entities or extensions, schema |
| Integrations | calls external services, queues, other services | integration contracts |
| Non-Functional Requirements | relevant to the feature | latency, throughput, security, multi-tenancy, audit, transactions |
| Acceptance Criteria | not yet covered | when is it done |
| UI / UX | the feature has a user interface | screens, states, references |

How to ask:
- `AskUserQuestion`; group **independent** questions in one call (up to 4); one at a time only when an answer changes the next.
- Do not repeat anything already answered by the spec, the source or the code.
- For a delivery with no API (UI-only, job, CLI, refactor), skip the API section instead of asking it.

Then a short deep-dive, only if needed: conflicting assumptions (code vs requirement), underspecified areas, edge cases (invalid input, empty states, authorization), integration gaps.

Update `spec.md` in place and set `status: specified`.

## Step 3 — Module design

Sketch the main modules to build or modify. Look for deep modules: those that hide a lot of functionality behind a simple, stable, testable interface. Confirm with the user (one question) that the modules match their expectations and which ones need tests.

## Step 4 — Write the PRD

Save to `.specs/features/<folder>/prd.md`, using the template below, with this frontmatter. Right after it, the document starts with the title `# PRD: <Feature Name>` (same name as `title`):

```markdown
---
title: <Feature Name>
date: <YYYY-MM-DD>
status: draft
size: <S | M | L>
source: <jira:KEY | file path | pasted | none>
spec: spec.md
---
```

Rules to keep the PRD light:
- **Each fact lives in one file.** Problem detail, API contract, data, NFRs and out of scope are owned by `spec.md`; in the PRD write a 1 to 3 line summary and link to it. Do not copy.
- The PRD references `spec.md` and, when it exists, `source.md`. It does not reference `codebase-analysis.md` or `architecture.md` (they come after the PRD).
- Size M: omit "Further Notes" and keep "User Stories" to a short list.
- Do not include code file paths or code snippets; they go stale fast. Links to the other `.specs/` documents in the same folder are fine.

After saving, ask:

> "PRD saved at `.specs/features/<folder>/prd.md`. Review it and tell me what to adjust. When ready, run `/workflow-prd-to-plan <folder>` (or say 'plan this feature')."

**This workflow ends here.** Do NOT invoke `/workflow-prd-to-plan` or any implementation agent. Wait for the user.

<prd-template>

# PRD: <Feature Name>

## Related Documents

- Detailed requirements: [spec.md](spec.md)
- Original source: [source.md](source.md) (only if it exists)

## Problem Statement

The problem the user faces, from the user's perspective (1 to 3 lines; detail in the spec).

## Solution

The solution, from the user's perspective (1 to 3 lines; detail in the spec).

## User Stories

A numbered list of user stories at capability level, one line each. Cover every capability of the feature; `/workflow-prd-to-plan` breaks them into implementable stories. Format:

1. As an <actor>, I want <capability>, so that <benefit>

## Implementation Decisions

- The modules to build or modify, and their interfaces
- Technical clarifications from the developer
- Architectural decisions
- Schema changes
- API contracts (summary; full contract in the spec)
- Specific interactions

## Testing Decisions

- What makes a good test (external behavior, not implementation details)
- Which modules will be tested
- Prior art for tests in the codebase

## Out of Scope

Summary (1 to 3 lines; full list in the spec).

## Further Notes

Only when relevant (omit for size M).

</prd-template>
