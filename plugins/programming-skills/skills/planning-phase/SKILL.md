---
name: planning-phase
description: Guides the technical planning of a feature from a PRD or spec, covering project docs loading, searching for reusable code, deciding architecture, data model and migrations, API contracts, testing approach and complexity estimate. Use when planning the implementation of a feature, designing its architecture, or checking reuse and breaking changes before breaking work into tasks. Used as a guide by /workflow-specify and /workflow-plan, but works standalone.
metadata:
  author: Wesley Egberto
  version: "2.0.0"
  scope: design
---

# Planning Phase

Turn an approved PRD/spec into technical decisions that other agents can execute. Research before designing: reuse what exists, follow the documented stack, and be concrete (names, schemas, error codes), not abstract.

**Inputs:** PRD or spec (required); `docs/project/index.md` and `docs/business/index.md` (if present); the codebase.
**Output:** the decisions below, written into the caller's plan (e.g. `plan.md`, `codebase-analysis.md`). This skill defines no file layout of its own.

Detail, examples and checklists for each step are in `references/`, one file per topic, linked below.

## Planning Progress

Copy and track:

```
- [ ] 1. Project docs and constraints
- [ ] 2. Code reuse search
- [ ] 3. Architecture
- [ ] 4. Data model and migrations
- [ ] 5. API contracts
- [ ] 6. Testing approach
- [ ] 7. Complexity estimate
- [ ] 8. Self-check
```

## 1. Project docs and constraints

See [references/project-docs.md](references/project-docs.md). Grounding rules for all steps: [references/grounding-rules.md](references/grounding-rules.md).

Read `docs/project/index.md` and open only the documents relevant to the feature; without docs, infer from dependency files, migrations and routes. Record the constraints that bind the design (language/framework, database and ORM, auth, API style, naming, migration tool). Never propose a technology that contradicts them; if the docs and the code disagree, say so and ask.

## 2. Code reuse search

See [references/code-reuse.md](references/code-reuse.md).

Before designing any component, search the code for: similar features, services/repositories/validators, data models to extend, UI components and hooks, API patterns. Use Grep/Glob with synonyms of the feature's vocabulary, not only its name.

Record each find as `path` plus how to reuse it (use as is, extend, copy the pattern). Reuse over rebuild. Fewer than 5 finds in a mature codebase usually means the search was too narrow; broaden the keywords and check shared libraries.

## 3. Architecture

See [references/architecture.md](references/architecture.md).

Define, per layer touched: components to create or modify, their responsibilities, boundaries, and transaction scope; the pattern the project already uses (do not introduce a new one without a reason); cross-cutting concerns (auth, validation, logging, error handling). Prefer deep modules: a small, stable interface hiding the complexity. Name concrete classes/files/routes. "A backend and a frontend" is not a design.

## 4. Data model and migrations

See [references/data-model-and-migrations.md](references/data-model-and-migrations.md) (schema-change signals, breaking-change table, migration tool detection).

List entities, relationships and constraints; add a Mermaid `erDiagram` when more than one entity is involved. Check the existing migrations (tool, naming, location) and plan new ones. Classify every schema change as breaking or safe; a breaking change needs an expand/contract plan, not a single migration.

## 5. API contracts

See [references/api-contracts.md](references/api-contracts.md).

Per endpoint or message: method and route (or topic), request and response schema with validation rules, status/error codes, auth, pagination, idempotency where relevant. Follow the style already used by the project's API. Skip this step for deliveries with no API.

## 6. Testing approach

See [references/testing-approach.md](references/testing-approach.md).

Decide what is tested and at which level; no global coverage target. Test behavior through the public interface, prefer integration tests with real collaborators over unit tests with internal mocks, parameterize rules with many input combinations, and skip trivial code (getters, DTOs, mappers, wiring). Cover each acceptance criterion once, at the cheapest level that proves it.

## 7. Complexity estimate

See [references/complexity-estimate.md](references/complexity-estimate.md) (tiers and adjustment factors).

Estimate the task count as tasks per layer (frontend + backend + database + tests + docs). Adjust upward for migrations, each external integration, authn/authz changes, file uploads and real-time features. A medium feature is roughly 20 to 30 tasks; above 40 suggest splitting the scope.

## 8. Self-check

Fix and re-check until all hold:

- [ ] Every decision is consistent with the documented stack and existing patterns.
- [ ] Each reuse find has a path and a reuse strategy.
- [ ] Every schema change is classified as breaking or safe.
- [ ] Every contract has schemas, validation and error codes.
- [ ] Every PRD capability maps to at least one component or contract.
- [ ] The testing approach names levels and targets, not "write tests".
- [ ] Nothing is speculated: every claim about existing code was read, with the file cited.

## Common mistakes

See [references/common-mistakes.md](references/common-mistakes.md) for the table with symptoms and fixes, and [references/worked-example.md](references/worked-example.md) for a worked example of a complete plan.

See also `coding-discipline` for stating assumptions and verifiable goals in the plan.
