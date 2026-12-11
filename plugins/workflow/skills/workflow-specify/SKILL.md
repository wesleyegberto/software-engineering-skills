---
name: workflow-specify
description: Turns an approved PRD into the technical specification of the feature, grounded in the real codebase. Analyzes the code (codebase-analysis.md), asks only the open technical questions, and writes spec.md with use cases, Given/When/Then test scenarios tagged by test level (unit, integration, e2e, manual), API, data, integrations and NFRs, plus architecture.md with modules, components and impacts for large features. Second step of the feature workflow (idea → PRD → spec → plan → implementation). Use when the user says "specify", "write the spec", "technical spec", "use cases", "test scenarios", or wants to continue after /workflow-explore-idea.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "2.0.0"
---

# Workflow: Specify (PRD → spec)

You turn the product view (`prd.md`) into the system's behavior (`spec.md`): use cases, the test scenarios that prove them, and the technical contracts — grounded in the existing code. For size L/XL you also produce `architecture.md`, with architecture decisions only.

Shared rules (documents, ids, test-level tags, statuses, folder argument, legacy folders) are in `conventions.md`; find it with the file pattern `**/workflow-intake/references/conventions.md` and read it first. `size-triage.md` and `coverage-check.md`, in the same folder, are read only at the steps that cite them. Pass file paths to subagents, never pasted documents.

## Step 0 — Context

1. **Folder.** Locate it as in `conventions.md` ("Folder argument"); it needs `prd.md` or a legacy product document (item 2). None: offer `/workflow-explore-idea`.
2. **Legacy folder** (`conventions.md`, "Legacy folders"; this skill is the only one that migrates them). Tell the user, then (`git mv` when tracked):
   - `02-codebase-analysis.md` / `03-architecture.md`: rename to `codebase-analysis.md` / `architecture.md`;
   - `exploration.md` or `01-requirements.md` and no `prd.md`: treat it as the old product `spec.md` below;
   - product `spec.md` (`status: explored`/`specified`) and no `prd.md`: rename it to `prd.md`, add the PRD frontmatter and ids (`J-n`, `BR-n`, `VC-n`) to what is already there, and move technical content (API, data, NFRs) under "Technical Notes";
   - product `spec.md` with a `prd.md` (the old pair, or a PRD the factory derived from it): merge into `prd.md` whatever product content of the old `spec.md` it lacks, technical content under "Technical Notes"; the old `spec.md` is then replaced by the new spec in Step 7.
   Then continue.
3. Read `prd.md`. If its "Open Questions" are not empty, list them and ask the user, in one prompt, to answer or defer them (`AskUserQuestion`); record the answers in the PRD before going on.
4. Set the PRD frontmatter `status: approved` (starting the specification is the approval; see `conventions.md`).
5. **Size** comes from the PRD frontmatter. If absent, classify it with `size-triage.md` and tell the user. For XS/S offer `/workflow-quick-fix`.
6. If `spec.md` already exists with `status: draft`, continue it: keep its ids and complete what is missing.

## Step 1 — Codebase analysis

If `codebase-analysis.md` already exists in the folder, read it and explore only the points it does not cover.

**Inline or subagents (objective rule).** Explore inline by default (search and read files, run shell commands). Spawn subagents, one per layer and in parallel, **only** if the size is L/XL **or** the feature touches 2 or more layers (e.g. backend + frontend, service + migration + consumer):
- one `programming-skills:code-explorer` per layer, with the template below;
- `frontend:ui-ux-designer` only if the PRD has a user-facing journey with screens.

- **Project docs first.** If `docs/project/index.md` exists, read it and open only the documents relevant to the feature (no index: list `docs/project/*.md`). Read `docs/business/index.md` the same way when the PRD has business rules, and scan the file names in `.specs/fixes/` for fixes in the same area. Use what they say instead of rediscovering it, and flag a document whose "Last updated" looks old. No docs: use dependency files, existing migrations and existing routes.
- **Projects (always write this).** Find the projects of the repository: the root and, in a monorepo, every folder with its own build file (`pom.xml`, `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `Gemfile`, `composer.json`, `*.csproj`...; `pnpm-workspace.yaml`, `turbo.json`, `nx.json` or `workspaces` point to them). Start `codebase-analysis.md` with this table, one row per project, so the plan and the factory reuse it instead of detecting again (a single project: one row with folder `.`):

  ```
  ## Projects
  | Folder | Stack | Test command | Touched |
  |--------|-------|--------------|---------|
  | apps/api | java | `cd apps/api && ./mvnw test` | yes |
  | apps/web | nextjs | `cd apps/web && npm test` | yes |
  ```
  `Stack` is one of `java`, `node`, `nextjs`, `react`, `angular`, `python`, `ruby`, `php`, `go`, `rust`, `dotnet`; `Touched` says whether this feature changes the project. Read the stack checklist below for every touched project.
- **Stack checklist.** Detect the stack and read **only** its file in `references/stacks/` (this skill's folder; fullstack: the backend and the frontend file):

| Detected stack | File |
|----------------|------|
| Java / Spring Boot | `java-spring-boot.md` |
| NestJS, Node.js | `node-nestjs.md` |
| Python | `python.md` |
| React (SPA) | `react.md` |
| Next.js | `nextjs.md` |

- **Also cover**, as relevant: tech stack; existing patterns and 5 to 15 reuse opportunities (reuse over rebuild); data model; interfaces (endpoints, screens, jobs or commands); **testing patterns** (frameworks, test locations, whether an E2E setup exists — the `[e2e]` tag depends on it); impact map (modules likely created or modified, one reason each).

Save to `.specs/features/<folder>/codebase-analysis.md` (short, structured, no code dumps).

**Explorer prompt template** (replace the bracketed parts):

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore <layer> of <stack> for <FEATURE>"
  prompt: |
    Map the existing patterns of this <stack> <layer> and what must change for the feature.
    Read first: .specs/features/<folder>/prd.md and, if it exists,
    .specs/features/<folder>/codebase-analysis.md (do not repeat what it already covers).

    Follow the checklist of <stack> (find it with the file pattern
    **/workflow-specify/references/stacks/<stack>.md); do not read other stacks' files.
    Also cover the testing patterns (frameworks, locations, E2E setup) and deliver an impact map
    (files or packages likely created/modified, one reason each).

    Return a short structured markdown section to append to codebase-analysis.md.
```

**UX prompt** (only with screens): read the same files; deliver user flows per journey, component hierarchy, loading/empty/error states, accessibility notes, responsive behavior; use `frontend:frontend-design` for guidance. Short markdown output, appended to `codebase-analysis.md`.

## Step 2 — Technical interview (gap-driven)

From the PRD (including its "Technical Notes") and the codebase analysis, list the technical decisions the spec needs and that neither answers. Ask only those, and only for what applies to this delivery:

| Topic | Applies when | Question |
|-------|--------------|----------|
| API contract | the feature exposes or changes an API or event | endpoints/messages, payloads, errors; existing OpenAPI to reuse |
| Data | new or changed data | new entities or extensions, retention, migration of existing data |
| Integrations | external services, queues, other teams | contracts, failure behavior |
| NFRs | relevant to the feature | latency, throughput, security, multi-tenancy, audit, transactions |
| UI | the PRD has screens | states, references |
| Design decision | several valid approaches with trade-offs | which one (give your recommendation and why) |

Ask the user (`AskUserQuestion`), grouping independent questions (up to 4). If the code contradicts the PRD, say so and ask. Do not re-ask product questions the PRD answers.

## Step 3 — Use cases and contracts

Write the body of `spec.md` from the template `references/spec-template.md` (this skill's folder):

- **Use cases** `UC-n`: one or more per PRD journey (`← J-n`): actor, preconditions, main flow, alternative and exception flows. System-level: what the actor does and what the system answers, observable from outside; no classes or file paths.
- **Contracts**, only the sections that apply: `API-n`, `DATA-n`, `INT-n`, UI states, `NFR-n`. Each `NFR-n` is measurable and says how it is verified (a scenario, a gate, or manual).
- Ground everything in the codebase analysis: follow existing conventions (routes, error format, naming, migrations).

## Step 4 — Test scenarios

Under each use case, write the scenarios that prove it. They are the contract for the plan, the implementer, the tests and the reviewer: each becomes at least one test (or a manual check), the plan assigns each to a unit, and the reviewer checks each by id.

- **Id** `SC-n`, numbered across the whole spec; stable after approval.
- **Given / When / Then** in Markdown (Gherkin style, not `.feature` files). One behavior per scenario: a single `When`. `Then` and `And` describe only what can be observed from outside (response, persisted state, event published, screen content), never internal calls.
- **Declarative, concrete.** Business language ("submits the order"), not UI mechanics ("clicks the blue button"). Concrete data in `Given` (`a cart with 2 items in stock`, `user with role VIEWER`).
- **Examples table** when the same rule holds for several inputs: it becomes one parameterized test, so at most 8 rows, each a different rule or boundary.
- **Coverage per use case:** the main flow and each alternative/exception flow that matters; at least one failure or edge scenario per use case (invalid input, not found, unauthorized, empty state, limit). Every `VC-n` and `BR-n` of the PRD is proven by at least one scenario.
- **Test-level tag**, exactly one per scenario (`conventions.md`, "Test-level tags"). Choose the lowest level that proves the behavior. Use `[e2e]` only for the main happy path and flows that cross units, and only when the project has (or the feature will add) an E2E setup; otherwise `[integration]`. `[manual]` only when automation is unreasonable.
- **Links:** `← VC-n`, `← BR-n` or `← NFR-n` for what the scenario proves. A scenario with no link is fine when it details an edge case of its use case.
- Size M: usually 3 to 7 scenarios per use case is enough; more than 10 in one use case means it should be split.

## Step 5 — Architecture

### Size S/M

Do not create `architecture.md` and do not spawn an architecture agent. Write the "Architectural Decisions" section of `spec.md` yourself, grounded in `codebase-analysis.md`: modules and components to create or modify, their responsibilities, and the impacts on existing modules, in a few bullets.

### Size L/XL

Spawn the architecture agent and save its output to `.specs/features/<folder>/architecture.md`. In `spec.md`, the "Architectural Decisions" section is one line linking to it.

```
Agent:
  subagent_type: "programming-skills:principal-software-engineer"
  description: "Design architecture for <FEATURE>"
  prompt: |
    Design the architecture of this <stack> feature, grounded in the existing patterns.
    Read first: .specs/features/<folder>/spec.md (use cases, contracts, NFRs),
    .specs/features/<folder>/codebase-analysis.md and .specs/features/<folder>/prd.md.

    Write .specs/features/<folder>/architecture.md following the template found with the file pattern
    **/workflow-specify/references/architecture-template.md. Architecture decisions only:
    modules and architectural components (new or changed, responsibility, interfaces, which
    UC/API/INT/NFR ids each delivers), impacts (existing modules, data migration strategy,
    contract compatibility, other teams, operations), decisions with their trade-offs, and
    risks with a mitigation each. Do not repeat endpoints, payloads, tables or scenarios: link
    to their ids in spec.md.

    Load the `architecture:system-design-architect` skill (`Skill`) to guide decisions, when it is available.
```

Estimate complexity once the architecture is known: above roughly 40 tasks of work, suggest splitting the scope before planning.

## Step 6 — PRD coverage

Every `J-n` of the PRD is linked from a use case (`← J-n`) and every `BR-n` and `VC-n` from at least one scenario (`← VC-n`); there is no coverage table to fill. After saving the spec (Step 7), run the coverage check (`coverage-check.md`) until it is clean. Fix any gap (add a use case or a scenario, or the back-link). If a PRD item is deliberately not covered, list it under "Not Covered" as `- <id> — not covered: <reason>` and raise it in the review below. "Open Questions" must be empty before handing off; anything still open goes to the review as a question.

## Step 7 — Save and review with the user

Save `spec.md` with `status: draft` (and `architecture.md` for L/XL).

### Size S/M — one gate

Present together: a short summary of the codebase analysis (reuse, impact), the use cases and the number of scenarios per tag, the architectural decisions, the result of the coverage check (gaps and "Not Covered" items), and the top technical risks with a mitigation each. Ask the user once (`AskUserQuestion`): **Approve** / **Request changes** (say what) / **Pause**.

### Size L/XL — two gates

1. `architecture.md`: modules and components, impacts, decisions, risks. Approve / Request changes / Pause.
2. `spec.md`: use cases, scenarios per tag, contracts, NFRs, PRD coverage. Approve / Request changes / Pause.

On "Request changes", revise the relevant file and re-ask. Do not move on until approved.

## Step 8 — Handoff

> "Spec saved at `.specs/features/<folder>/spec.md` (and `architecture.md`). When you are satisfied, run `/workflow-plan <folder>` (or say 'plan this feature') to break it into enablers and stories."

**This workflow ends here.** Do NOT invoke `/workflow-plan` or any implementation agent. Wait for the user.
