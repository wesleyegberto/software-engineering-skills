---
name: feature-development
description: Generic feature development process - orient in the codebase, plan the change, implement, test, verify with real command output and hand off - for any technology that has no feature-development skill of its own. Use it for Angular, Ruby/Rails, PHP/Laravel, Go, Rust, .NET/C#, Kotlin, Swift and any other stack that is not Java, Node, Python, React or Next.js (those have java-feature-development, node-feature-development, python-feature-development, react-feature-development and nextjs-feature-development). Use when the user asks to implement a feature, endpoint, screen, job or integration in such a stack, or when the workflow factory or /workflow-implement starts a unit in one.
license: MIT
metadata:
  author: Wesley Egberto
  version: "1.0.0"
  scope: implementation
  role: orchestrator
---

# Feature Development (any stack)

One process for the stacks that have no `*-feature-development` skill of their own: Angular, Ruby/Rails, PHP/Laravel, Go, Rust, .NET/C#, Kotlin, Swift and the like. **Not for** Java, Node, Python, React or Next.js: use `java-feature-development`, `node-feature-development`, `python-feature-development`, `react-feature-development` or `nextjs-feature-development` there.

It does not know the technology. It knows how to build a feature well in any of them: learn the project's conventions first, change as little as the feature needs, test at the right level, and report only what a command proved. The knowledge of the technology comes from the project itself and from the knowledge skills available for it (below).

## Modes

- **Interactive** (a person asked): do Phases 0 to 2, show the plan, ask once for approval (`AskUserQuestion`), then go on.
- **Workflow mode.** If the prompt contains a section named **"Pre-supplied context (workflow mode)"** (sent by `/workflow-implement` or the workflow factory), the requirements, the codebase analysis and the architecture are already approved. Do **not** interview anyone, skip Phases 0 to 2 and every approval checkpoint, read the files the prompt lists, and start at Phase 3. You run unattended: ask nothing, do not commit, push or open a PR. If a required file is missing or contradicts the story, stop and say so instead of guessing.
- **External review.** If the prompt also has an **"External review (factory mode)"** section, an independent reviewer and the orchestrator's own test run follow your work: skip Phase 6 and still run Phases 4 and 5.

When the prompt gives its own instructions for the outputs (the handoff, the Quality result block, where artifacts go), follow them over this file.

## Rules

1. **Verified means executed.** Never say something builds, passes or works unless a command ran and you saw its result.
2. **Never weaken a check to make it pass.** When a test, lint rule, type check, coverage threshold or gate fails, fix the cause in the code. Do not edit a test to fit a wrong result or loosen an assertion; skip or delete a test (`@Disabled`, `xfail`, `.skip`); add a suppression (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); lower a threshold or narrow what a check covers; or bypass a gate (`-DskipTests`, `--no-verify`). Change a test only when the expected behavior itself changed. If the rule is wrong or the check cannot apply, stop and report it as a blocker with the evidence: the user decides.
2. **Conventions before code.** Imitate what the project already does; do not import another stack's habits.
3. **Smallest change.** Only what the unit or feature asks. No drive-by refactors, no new dependency unless the feature cannot be built without it.
4. **Reuse.** Search for an existing service, helper, component or test fixture before writing one (`programming-skills:anti-duplication`).
5. **Stay in your project.** In a monorepo, work in the unit's project folder and run its commands from there; touch other projects only for what the tasks ask.
6. **Never enter plan mode on your own.** This skill is the plan. Execute it.

## Phase 0 — Find the inputs

Read `references/workflow-inputs.md` and follow it (skip it in workflow mode). It asks whether documentation exists, looks for the feature's workflow documents in `.specs/features/<date>-<slug>/`, and says what to do with each. In this skill it maps like this:

- **`plan.md`:** the plan is the scope; skip Phases 1 and 2 and start at Phase 3 with the unit's tasks (and `codebase-analysis.md`'s `## Projects` table for the project, stack and test command). In Phase 7, say which units are done and which are next.
- **`spec.md` without a plan:** the spec is the requirements: no interview; do the **Codebase** part of Phase 1 and plan the slice in Phase 2.
- **`prd.md` only:** its journeys and rules are the requirements; interview only for what is missing, then the **Codebase** part.
- **Nothing:** Phase 1 in full.

## Phase 1 — Explore (documents missing, or gaps in them)

**Requirements** (only when there is no spec or plan). Ask the user **one question at a time** (`AskUserQuestion`), and only what the code cannot answer: the purpose and business domain; the contract (endpoints, screens, commands, events and their payloads); the acceptance criteria as Given/When/Then scenarios; the data and persistence; the integrations; the non-functional requirements (latency, security, audit, tenancy); what is out of scope. If the request already answers them, say so and skip.

**Codebase** (always; if `codebase-analysis.md` exists, read it and explore only its gaps):

1. Identify the project: the build file (`go.mod`, `Cargo.toml`, `Gemfile`, `composer.json`, `*.csproj`, `angular.json`, `build.gradle*`, `Package.swift`...), the module layout, the test framework and the command that runs the tests, the linter and formatter. A monorepo has several: find each project folder.
2. Read the project's own guidance: `CLAUDE.md`/`AGENTS.md`, `README`, contributing notes.
3. Find the **closest existing feature** (a similar endpoint, screen, command or job) and read it end to end: where each layer lives, naming, error handling, validation, logging, how it is wired and how it is tested. That is the template. List 5 to 15 things to reuse, and the files the feature will likely touch.
4. Look for a knowledge skill for the technology among the skills available to you (for example `frontend:angular-expert` for Angular) and load the ones that fit. Use them for idioms; the project's conventions still win.

**Save it, so it can be reused.** Only where the project keeps such documents: if `.specs/features/` exists, or the workflow skills (`workflow-specify`, `workflow-plan`) are among your available skills, save the exploration in `.specs/features/<date>-<slug>/`; otherwise keep the notes in the conversation, or where the user says. When you interviewed, write a short `prd.md` (template: `**/workflow-intake/references/prd-template.md` when that skill is installed; otherwise a few lines: purpose, journeys, business rules, acceptance criteria); always write `codebase-analysis.md`, starting with a `## Projects` table and then the conventions, the template feature, the reuse list and the impact map:

```
## Projects
| Folder | Stack | Test command | Touched |
|--------|-------|--------------|---------|
| . | go | `go test ./...` | yes |
```

The workflow skills and the factory, when installed, read exactly these files. Never overwrite a document that exists. In workflow mode none of this is written: the documents are already there.

## Phase 2 — Plan the change

With a `plan.md` the plan is already made: take the unit's tasks and skip this phase. Otherwise list the files to create or modify and why, in a few bullets: the layers touched, the data or contract changes (migrations, schemas, API shapes), what is reused, the tests to add and at which level. Keep it to one vertical slice that can be verified on its own. Interactive with no plan: show it and ask once. Workflow mode: take it from the plan and spec you were given.

## Phase 3 — Implement

- Follow the template from Phase 1: same structure, same error and validation style, same dependency direction.
- Validate input at the boundary and handle the failure paths the spec names; never trust the client. Authorization and ownership checks belong on the server, before reading or changing a resource.
- No secrets, tokens or credentials in code or logs. No dead code, no TODOs left behind.
- Schema or data changes use the project's migration tool and are backward compatible.
- Build as you go (the compile or type-check command) rather than at the end.

## Phase 4 — Test

Use `programming-skills:tests-expert` for strategy. The rules that apply here:

- **The smallest suite that would catch a real regression.** Coverage is information, never the goal.
- Reuse the project's test infrastructure and extend existing test files before creating new ones.
- Pure logic: a unit test per rule or boundary. Flows through the real stack (endpoint, service, database): an integration test per flow, faking only the process boundary (external HTTP, broker, clock).
- When the unit lists acceptance scenarios (`SC-n`), write at least one test per `[unit]` and `[integration]` scenario at that level and put the id in the test name or in a comment on it. `[e2e]` only if the project already has an end-to-end setup; `[manual]` has no test: report it.
- No tests for getters, DTOs, mappers, wiring, configuration, styling or framework behavior. Each test must name the real bug it catches.

## Phase 5 — Verify

1. Run the project's test command (the prompt gives it when the factory started you; otherwise the one from Phase 1). Typical ones, when the project sets nothing else: Go `go test ./...`; Rust `cargo test`; .NET `dotnet test`; Ruby `bundle exec rspec` (or `rake test`); PHP `composer test` or `vendor/bin/phpunit`; Angular `npm test`.
2. Run the quality gates with `$VERIFY` = `bash <skill base dir>/scripts/verify.sh` from the project root: build, type-check, lint, tests and audit, with real exit codes and counts. In a monorepo pass the project: `$VERIFY --project <folder>`. A gate the project does not configure is reported as not configured, not as passed.
3. Fix what failed and run it again, at most **2 fix rounds**. What is still failing after that goes into the report as unresolved; never hide it.

## Phase 6 — Review (interactive only)

Read your own diff as a reviewer with `programming-skills:code-review-expert`: correctness, security, error handling, duplication, missing tests. Fix Critical and High findings, then say what was left. In workflow mode the review is not yours.

## Phase 7 — Hand off

Summarize: files created and modified, what each acceptance criterion or scenario got (verified, unmet, left for manual check; with a plan, which units are done and which are next), blockers. Then end with a block filled from real command output (a monorepo: one per project, headed `## Quality result — <folder>`), unless the prompt gives another format:

```
## Quality result
Build/type-check: PASS | FAIL | not configured
Lint: PASS | FAIL | not configured
Tests: <passed>/<total>   Coverage (new code): <%|n/a>
Security audit: <N findings | not run>
Review: left to the feature-level review | done: <findings left>
Fix rounds used: 0-2   Unresolved items: <list or "None">
Scenario tests:
- SC-3 [integration]: <test file>::<test name> — PASS | FAIL
- SC-5 [manual]: no test (manual check)
```

## See Also

| Need | Go to |
|---|---|
| Assumptions, minimal code, surgical changes, verifiable goals | `coding-discipline` |
| Drive the real app for UI, CLI or service behavior | `project-verification` |
| Script non-trivial or repeated work | `build-the-lever` |
