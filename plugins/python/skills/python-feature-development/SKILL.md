---
name: python-feature-development
description: Orchestrate end-to-end Python backend feature development from idea or plan to reviewed, committed code. Use this skill proactively when the user wants to implement a feature, endpoint, service, module, or integration in a Python application — even if they just say "implement this", "add this endpoint", "build this service", "develop this plan", or "create this API". Works with any Python framework (FastAPI, Django, Flask) and sync or async code. Spawns parallel specialist subagents for codebase exploration, architecture planning, implementation, testing, and code review, then guides the user through approval, commit, and optional PR creation.
license: MIT
metadata:
  author: Wesley Egberto
  version: "1.3.1"
  domain: backend
  triggers: Python, FastAPI, Django, Flask, feature, implement, build, endpoint, API, service, module, backend
  role: orchestrator
  scope: implementation
  output-format: code + summary
  related-skills: python-expert, python-design-patterns, python-project-structure, python-type-safety, python-testing-patterns, terminal-monitor
---

# Python Backend Feature Development Orchestrator

## Objective

Orchestrate the complete development of a Python backend feature — from requirements through architecture planning, implementation, testing, review, and delivery. Uses specialized subagents running in parallel where possible to accelerate the workflow without sacrificing quality.

---

## Subagent Team

This skill **starts a team of specialist subagents** to parallelize and accelerate the implementation. Before proceeding, inform the user which agents will be used:

```
This skill will coordinate a team of specialist subagents to implement your feature:

  🔍 Code Explorer        — maps the existing codebase, patterns, and impact areas
  🏗️  Backend Architect    — designs the module structure, API, data model, and security
  🐍 Python Developer     — implements routes/views, services, repositories, and models
  🧪 Test Automator       — writes a focused suite: unit tests for pure logic, integration tests per flow (no mocks of internal collaborators)
  🔎 Code Reviewer        — reviews for correctness, security, performance, and consistency

Agents run in parallel where possible to save time. After tests and review, the build, lint, tests with coverage and dependency audit are run and recorded.
Each agent will open in a dedicated terminal pane (tmux or iTerm2) so you can follow progress in real time.

Shall I start the team and begin the feature development workflow?
1. Yes — let's go
2. No — I'll implement manually
```

Present this message to the user and wait for confirmation (`AskUserQuestion`) before continuing.
If the user selects option 2, stop and let them proceed on their own.

---

## Terminal Monitoring

Each agent step MUST open a dedicated terminal pane before launching so the user can follow progress in real time.

use skill `programming-skills:terminal-monitor` — handles detection (tmux / iTerm2 / none) and pane opening. Call it once per agent with the parameters below.

### Pane parameters per step

| Step | `mode` | `label` | `pane-name` | `output-file` |
|------|--------|---------|------------|---------------|
| 2 – Code Explorer | `subagent` | `🔍 Code Explorer` | `🔍 explorer` | `.python-dev/codebase-analysis.md` |
| 3 – Backend Architect | `subagent` | `🏗️ Backend Architect` | `🏗️ architect` | `.python-dev/architecture.md` |
| 4 – Python Developer | `subagent` | `🐍 Python Developer` | `🐍 python` | `.python-dev/implementation.md` |
| 5a – Test Automator | `subagent` | `🧪 Test Automator` | `🧪 tests` | `.python-dev/tests.md` |
| 5b – Code Reviewer | `subagent` | `🔎 Code Reviewer` | `🔎 reviewer` | `.python-dev/review.md` |

---

## Workflow mode (pre-supplied context)

If the prompt that invoked this skill contains a section named **"Pre-supplied context (workflow mode)"** (sent by `/workflow-implement`), the requirements, codebase analysis and architecture were already produced and approved by the workflow plugin (`spec.md`, `codebase-analysis.md`, `plan.md` and, for large features, `architecture.md`). In that case this section **overrides** the rules below that forbid skipping steps:

1. Do **not** interview the user and skip Phases 1 to 3 and PHASE CHECKPOINT 1.
2. Read the files listed in the prompt. Do not copy them: write one-line pointers to them in the `.python-dev/` phase files that later steps expect, and run `$SESSION step 4`. When a later step says to insert the full contents of one of those phase files into a subagent prompt, give the subagent the **path** of the supplied file instead and tell it to read that file first (requirements: the story in `plan.md` and the use cases and scenarios it lists in `spec.md`; codebase analysis: `codebase-analysis.md`; architecture: `architecture.md`, or the "Architectural Decisions" section of `spec.md` (older plans: of `plan.md`) when there is no `architecture.md`).
3. Continue at **Phase 4** (implementation), then run the quality phase (tests, verification, review, bounded fix loop) as written. In workflow mode you run unattended inside a subagent: do **not** ask the user anything (`AskUserQuestion`), so PHASE CHECKPOINTS 2 and 3 are not stops (write their summaries into the phase files and your final report instead), and do **not** commit, push or open a PR: in Phase 6, skip the delivery summary and the approval, commit and PR sub-steps: run `$SESSION finish --dest <artifact destination the prompt gives> --only "implementation.md quality.md"`, which moves only those two files and deletes `.python-dev/` (the other phase files and `state.json` are working copies; the orchestrator reads only those two). If you cannot spawn subagents, run each quality step inline, in the same order and with the same instructions.
4. If a required file is missing or contradicts the story, stop and ask instead of guessing.

**External review.** If the prompt also contains a section named **"External review (factory mode)"** (sent by the workflow factory), an independent reviewer and the orchestrator's own test run follow your work. In that case skip this skill's code review: do not spawn the code reviewer, do not write its review file and do not run the review part of the fix loop. Still write the tests, run them and run the verification step, and still fix failed tests and failed verification gates within the bounded fix loop. In the quality summary, where the code review findings would go, write that the code review was left to the external reviewer.

When no such section is present, ignore this one and follow the full flow.

---

## Behavioral rules

1. **Execute steps in order.** Do NOT skip ahead, reorder, or merge steps.
2. **Write output files.** Each step MUST produce its output file in `.python-dev/` before the next step begins. Read from prior step files — do NOT rely on context window memory.
3. **Stop at checkpoints.** When you reach a `PHASE CHECKPOINT`, you MUST stop and wait for explicit user approval (`AskUserQuestion`). Do NOT continue automatically.
4. **Halt on failure.** If any agent errors or a step cannot be completed, STOP immediately and ask the user how to proceed.
5. **Architecture before code.** The `backend-architect` step MUST complete and be approved before implementation begins. Do NOT skip or merge it with implementation.
6. **Never enter plan mode autonomously.** Do NOT call `EnterPlanMode` — this skill IS the plan. Execute it.
7. **Verified means executed.** Never describe code as built, tested or passing unless a command ran and its result is in a phase file.

---

## Scripts

Two scripts ship in this skill's `scripts/` folder. Resolve them from this skill's base directory and run them from the project root:

- `$SESSION` = `bash <skill base dir>/scripts/feature-session.sh python` is the only writer of `.python-dev/state.json`; never create or edit that file by hand. Commands: `status`, `init "<feature>"`, `archive`, `step <step> [<phase>]`, `done <step>`, `fix-round`, `pause`, `resume`, `finish`.
- `$VERIFY` = `bash <skill base dir>/scripts/verify.sh` runs the quality gates and records their real results (exit codes, test counts, coverage).

---

## Pre-flight Checks

### 1. Check for existing session

Run `$SESSION status`.

- `status=in_progress` or `status=paused`: ask the user (`AskUserQuestion`):

  ```
  Found an in-progress Python feature session:
  Feature: [feature from status]
  Current step: [step from status]

  1. Resume from where we left off
  2. Start fresh (archives the existing session to .python-dev/archive/)
  ```

  Resume: run `$SESSION resume` and continue at the reported step, reading the phase files already in `.python-dev/`. Start fresh: run `$SESSION archive`.
- `status=complete`: ask whether to archive it (`$SESSION archive`) and start fresh.

### 2. Initialize state

Run `$SESSION init "$ARGUMENTS"`. It creates `.python-dev/state.json` with the feature, its slug and today's date, which later name the artifact folder.

`$FEATURE` is the full content of `$ARGUMENTS`.

### 3. Find the inputs (not in workflow mode)

Read `references/workflow-inputs.md` and follow it before Phase 1. It asks the user whether documentation already exists (any format), looks for the feature's workflow documents in `.specs/features/`, and, when it finds a plan or a spec, has you proceed as the **Workflow mode** section above describes (skipping the interview and the analysis it already covers) instead of starting from zero. When it finds nothing, go on with Phase 1.

---

## Phase 1: Discovery (Step 1) — Interactive

### Step 1: Requirements Gathering

Gather requirements by asking the user (`AskUserQuestion`). Ask ONE question at a time — do NOT dump all questions at once.

**Questions to ask (in order):**

1. **Feature description**: "Describe the feature to be built. What is its purpose, and which package or module does it belong to?"
2. **API contract**: "Describe the API surface needed: HTTP methods, endpoint paths, request/response payloads. If there's an existing API spec (OpenAPI, Swagger), share it. If this is not a web-facing feature, describe the function/CLI signature instead."
3. **Acceptance criteria**: "What are the key acceptance criteria? When is this feature 'done'?"
4. **Data and persistence**: "What data needs to be persisted? Describe the data model — new tables/collections, fields, relationships. Share existing ORM models or schema if available (SQLAlchemy, Django ORM, Pydantic, etc.)."
5. **Integrations**: "Does this feature call external services, message queues (Celery, RQ, Kafka), third-party APIs, or other microservices? If so, describe the integration contracts."
6. **Non-functional requirements**: "Any NFRs to consider? (e.g., latency SLA, rate limiting, authentication/authorization requirements, async vs. sync execution, background job processing)"
7. **Out of scope**: "What is explicitly OUT of scope for this feature?"

After gathering answers, write:

**Output file:** `.python-dev/requirements.md`

```markdown
# Requirements: $FEATURE

## Feature Description

[From Q1]

## API Contract

[From Q2 — endpoints, methods, request/response shapes, or CLI/function signature]

## Acceptance Criteria

- [ ] [Criterion 1]
- [ ] [Criterion 2]

## Data and Persistence

[From Q4 — models, relationships, schema changes]

## Integrations

[From Q5 — external services, queues, third-party APIs]

## Non-Functional Requirements

[From Q6 — latency, rate limiting, auth, async execution]

## Out of Scope

[From Q7]
```

Run `$SESSION done 1` and `$SESSION step 2`.

---

## Phase 2: Codebase Analysis (Step 2)

### Step 2: Codebase Exploration

Read `.python-dev/requirements.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔍 Code Explorer`, `pane-name: 🔍 explorer`, `output-file: .python-dev/codebase-analysis.md`

Launch the codebase explorer:

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore Python codebase for $FEATURE"
  prompt: |
    You are a codebase explorer. Analyze this Python project to map existing
    patterns and identify exactly what needs to change to implement this feature.

    ## Feature Requirements
    (Read `.python-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## What to explore and document:

    1. **Project structure**: Package/module layout — how routers/views, services,
       repositories, models, schemas, and config are structured. Note whether it's
       organized by layer or by domain/feature (`src/` layout, Django apps, etc.).

    2. **Framework and runtime**: Which framework is in use (FastAPI, Django, Flask,
       or none), Python version, and package manager (uv, poetry, pip). Note the
       `pyproject.toml` or `requirements.txt` structure.

    3. **ORM / Database layer**: Which ORM or query tool is used (SQLAlchemy, Django
       ORM, Tortoise, raw SQL via psycopg/asyncpg), how models/schemas are defined,
       and where migrations live (Alembic, Django migrations).

    4. **Routing patterns**: How routes/views are defined and registered, how path
       params, query strings, and request bodies are validated (Pydantic, DRF
       serializers, marshmallow).

    5. **Middleware / dependency patterns**: Authentication (JWT, session, OAuth),
       dependency injection (FastAPI `Depends`, Django middleware), validation,
       error handling middleware, logging setup.

    6. **Service layer patterns**: How business logic is organized, sync vs. async
       usage, how dependencies are composed or injected.

    7. **Error handling**: Custom exception classes vs. standard exceptions, how
       they're caught (global exception handlers, try/except patterns), response
       error shapes.

    8. **Testing patterns**: Test setup (pytest, unittest), how integration/API
       tests are structured (httpx `TestClient`, Django `TestCase`, fixtures,
       factories), mocking patterns, test file naming and location conventions.

    9. **Impact map**: List the specific modules/files/directories that will likely
       be created or modified for this feature, with a brief reason for each.

    Write your findings as a structured markdown document with clear headings.
    Focus on what a developer needs to know to implement this feature consistently
    with the existing codebase.
```

Save the output to:

**Output file:** `.python-dev/codebase-analysis.md`

Run `$SESSION done 2` and `$SESSION step 3`.

---

## Phase 3: Architecture Planning (Step 3)

### Step 3: Backend Architecture Design

Read `.python-dev/requirements.md` and `.python-dev/codebase-analysis.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🏗️ Backend Architect`, `pane-name: 🏗️ architect`, `output-file: .python-dev/architecture.md`

Launch the architecture agent:

```
Agent:
  subagent_type: "architecture:backend-architect"
  description: "Design Python backend architecture for $FEATURE"
  prompt: |
    You are a backend architect. Design the detailed technical architecture for this
    Python feature, grounded in the existing codebase patterns.

    ## Feature Requirements
    (Read `.python-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Existing Codebase Patterns
    (Read `.python-dev/codebase-analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Architecture Deliverables

    Provide ALL of the following:

    ### 1. Module / Component Design
    Map each component that needs to be created or modified:
    - **Router/View**: route paths, HTTP methods, request validation, response shapes
    - **Service(s)**: business logic responsibilities, sync/async boundaries, transaction handling
    - **Repository / Data access**: query patterns, ORM usage
    - **Model / Schema**: data structure, field types, validations, relationships (ORM model + Pydantic/serializer schema)
    - **Dependencies / Middleware**: any new dependency injections or middleware needed (auth guards, rate limiting, logging)

    ### 2. Data Model
    - New tables/collections with field definitions and types
    - Relationships (foreign keys, many-to-many, embedded documents)
    - Indexing strategy for query performance
    - Migration content (Alembic revision, Django migration)

    ### 3. API Design
    - Complete REST API specification: endpoint, HTTP method, request body schema,
      response schema, HTTP status codes, error responses
    - Pagination/filtering strategy if collections are returned
    - Input validation rules per field (Pydantic model / DRF serializer)

    ### 4. Security Design
    - Which endpoints require authentication/authorization
    - Role or permission requirements
    - Input sanitization strategy
    - Sensitive data handling (what NOT to return in responses)
    - Rate limiting if applicable

    ### 5. Integration Design
    - External service/queue contracts and how they will be called (sync HTTP client,
      Celery task, message broker)
    - Async vs. sync integration strategy
    - Resilience strategy (retries, circuit breakers, timeouts) if applicable

    ### 6. Risk Assessment
    - Technical risks and proposed mitigations
    - Known constraints or trade-offs

    Load the following skills to guide your design decisions (`Skill`):
    - "architecture:system-design-architect" — for architectural styles, patterns, distributed systems and scalability decisions
    - "architecture:architecture-decision-records" — for ADR guidance
    - "python:python-design-patterns" — for idiomatic Python structuring of the design

    Write your architecture as a single structured markdown document.
```

Save the output to:

**Output file:** `.python-dev/architecture.md`

Run `$SESSION done 3` and `$SESSION step checkpoint-1`.

---

## PHASE CHECKPOINT 1 — Architecture Review

You MUST stop here. Present a concise summary and ask the user (`AskUserQuestion`):

```
Architecture design complete. Review .python-dev/architecture.md for full details.

Components: [list router/service/repository/model names from the design]
Data model: [summary of new models/tables and schema changes]
API: [list of new endpoints]
Security: [auth requirements summary]

1. Approve — proceed to implementation
2. Request changes — tell me what to adjust
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 4 until the user selects option 1.
If they select option 2, revise `.python-dev/architecture.md` and re-checkpoint.
If option 3, run `$SESSION pause` and stop.

---

## Phase 4: Python Implementation (Step 4)

### Step 4: Implement the Feature

Read `.python-dev/requirements.md`, `.python-dev/codebase-analysis.md`, and `.python-dev/architecture.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🐍 Python Developer`, `pane-name: 🐍 python`, `output-file: .python-dev/implementation.md`

Then launch the implementation agent:

```
Agent:
  subagent_type: "python:python-developer"
  description: "Implement Python feature: $FEATURE"
  prompt: |
    You are a senior Python backend engineer. Implement this feature based on the
    approved architecture and the existing codebase patterns.

    ## Feature Requirements
    (Read `.python-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Existing Codebase Patterns
    (Read `.python-dev/codebase-analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Approved Architecture
    (Read `.python-dev/architecture.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Implementation Instructions

    1. Implement exactly what is specified in the architecture — router/view,
       service, repository, model, schema, dependencies.
    2. Match ALL existing code patterns from the codebase analysis: package layout,
       naming conventions, sync vs. async style, error handling approach, dependency
       injection style.
    3. Use type hints everywhere. Prefer async/await consistently if the project is
       async-first; do not mix sync blocking calls into async request handlers.
    4. Apply input validation on all incoming request data using the project's
       existing validation library (Pydantic, DRF serializers, marshmallow).
    5. Implement proper error propagation — raise typed/custom exceptions and let the
       global exception handler catch them, unless the project uses a different convention.
    6. Add database migrations as specified in the architecture, following the
       existing migration tooling and naming conventions (Alembic, Django).
    7. Add docstrings/comments only where business logic is non-obvious.
    8. Do NOT introduce new dependencies unless clearly necessary and explicitly
       approved in the architecture or already present in `pyproject.toml`.

    9. Security checklist for every new endpoint/handler: authentication enforced
       server-side; authorization checks that the caller owns the resource or has the
       role (check ownership before read/update/delete, no IDOR); server-side schema
       validation (never trust client validation); responses built from an explicit
       schema (no password, token or internal fields); rate limiting on auth and
       expensive endpoints; security events (auth failures, permission denials,
       sensitive changes) logged without secrets.

    Load the following skills as needed (`Skill`):
    - "python:python-design-patterns" — for idiomatic structuring and design patterns
    - "python:python-type-safety" — for type hints and static typing decisions
    - "python:python-async-patterns" — for async/await, concurrency, and background task patterns
    - "python:python-error-handling" — for exception hierarchies and error responses
    - "python:python-project-structure" — for package/module layout conventions
    - "python:django-expert" — if the project uses Django

    Write all code files directly to the project directory.
    After implementation, report a complete summary as a markdown document listing:
    - Every file created or modified (with path and brief description of changes)
    - Key implementation decisions and patterns used
    - Any deviations from the architecture and why
    - Database migration files created
```

Save the agent's summary to:

**Output file:** `.python-dev/implementation.md`

```markdown
# Implementation Summary: $FEATURE

## Files Created

- `app/features/feature/router.py`: Route definitions and request validation.
- `app/features/feature/service.py`: Business logic.
- `app/features/feature/repository.py`: Data access layer.
- `app/features/feature/schemas.py`: Pydantic request/response schemas.
- `alembic/versions/xxxx_add_feature_table.py`: Database migration.

## Files Modified

- `app/main.py`: Registered new feature router.
- `app/models/__init__.py`: Exposed new model.

## Key Decisions

- [Decision 1 and rationale]
- [Decision 2 and rationale]

## Deviations from Architecture

- [Any deviations and why — or "None"]
```

Run `$SESSION done 4` and `$SESSION step checkpoint-2`.

---

## PHASE CHECKPOINT 2 — Implementation Review

You MUST stop here. Ask the user (`AskUserQuestion`):

```
Implementation complete. Review .python-dev/implementation.md for full details.

Files created: [count] | Files modified: [count]
Key changes: [2-3 bullet points of most important changes]
Migrations/schema updates: [list of files, or "None"]

1. Approve — proceed to testing and code review
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 5 until the user selects option 1.

---

## Phase 5: Quality — Testing & Review (Step 5)

### Step 5a + 5b: Tests and Code Review (parallel)

Read `.python-dev/requirements.md`, `.python-dev/architecture.md`, and `.python-dev/implementation.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🧪 Test Automator`, `pane-name: 🧪 tests`, `output-file: .python-dev/tests.md`
use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔎 Code Reviewer`, `pane-name: 🔎 reviewer`, `output-file: .python-dev/review.md`

Launch TWO agents in parallel in a single response:

**5a. Test Automator:**

```
Agent:
  subagent_type: "programming-skills:test-automator"
  description: "Create test suite for $FEATURE"
  prompt: |
    You are a Python test engineer. Write a focused test suite for this
    Python backend feature.

    ## Read first
    - The testing skill(s) listed below (their rules override any default habit)
    - `.python-dev/requirements.md`, `.python-dev/architecture.md`, `.python-dev/implementation.md` (supplied equivalents in workflow mode)
    - `.python-dev/codebase-analysis.md` (existing test infrastructure and patterns)

    ## Goal
    Write the SMALLEST test suite that would catch a real regression in this feature.
    Fewer, higher-value tests beat exhaustive ones. Coverage is NOT a goal.

    ## Before writing anything
    1. List existing tests, fixtures, factories, test containers and helpers. REUSE them;
       do not create parallel infrastructure.
    2. List existing tests that already cover the flows this feature touches. Extend them
       instead of adding new files.
    3. Classify each new/changed production unit: pure logic | orchestration | HTTP
       endpoint | persistence | trivial. Write only the test type assigned below.

    ## What to write
    - Pure logic (calculators, policies, validators, state machines): plain unit test.
      One test per business rule/boundary. Parameterized tests: at most 8 rows, each row a
      different rule or boundary, never an input enumeration.
    - Orchestration (services, handlers, workers): ONE integration test per flow against
      the real stack (real internal modules + real or containerized test database).
      Fake only the process boundary (external HTTP, broker, clock). Do NOT mock
      repositories or internal services, and do not end tests with call-count assertions
      on them.
    - Simple CRUD (no business logic): end-to-end integration tests ONLY (real HTTP +
      service + DB): main flow, one 404, one 401/403 if secured, one 400 for schema
      validation (not per field). No unit tests or mocks.
    - Endpoints: one test per distinct behavior (success, the main validation error,
      authorization when secured, not-found when applicable), not one per field.
    - Persistence: test only custom queries/constraints, on the real database.
    - The primary happy path is covered by the integration tests above; do not add a
      duplicate E2E.

    ## Do NOT write tests for
    Getters/setters, DTOs/schemas/models without logic, plain field mapping, serialization
    round trips of plain objects, config/wiring, private functions, framework behavior,
    test doubles.

    ## Budget
    - Trivial feature: a handful of tests total.
    - One test file per production unit; no *-failure / *-edge-cases sibling files.
    - Before finishing, name the real bug each test would catch; delete the ones you
      cannot justify and the ones duplicating another test's scenario.

    ## Run
    Run the tests you wrote and fix failures that come from the tests themselves. If a
    failure points to a bug in the implementation, do not change production code: report it.

    Load these skills (`Skill`):
    - "python:python-testing-patterns" — for pytest patterns, fixtures, mocking
    - "python:temporal-python-testing" — if the feature involves Temporal workflows

    Write all test files directly to the project directory.
    Report: test files created (each with its test count), what each covers, what you deliberately did NOT test and why, the test command and its result.
```

**5b. Code Reviewer:**

```
Agent:
  subagent_type: "programming-skills:code-reviewer"
  description: "Code review for $FEATURE"
  prompt: |
    You are a senior Python code reviewer. Perform a thorough review of this
    backend feature implementation.

    ## Requirements
    (Read `.python-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Approved Architecture (for conformance check)
    (Read `.python-dev/architecture.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Codebase Patterns (for consistency check)
    (Read `.python-dev/codebase-analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Implementation Summary
    (Read `.python-dev/implementation.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Review Dimensions

    Review ALL of the following dimensions. For each finding include severity
    (Critical, High, Medium, Low), the affected file:line if known, and a
    specific fix recommendation.

    1. **Correctness**: Logic errors, incorrect HTTP status codes, missing None
       checks, improper exception handling, blocking calls inside async functions.

    2. **Architecture conformance**: Does the implementation match the approved
       architecture? Check for layering violations (e.g., DB query in a view/router),
       missing components, or unapproved deviations.

    3. **Python patterns**: Missing type hints, mutable default arguments, improper
       use of `async`/`await`, unclosed resources (files, connections, sessions),
       overly broad `except` clauses.

    4. **Code consistency**: Does the code match the patterns documented in the
       codebase analysis? (naming, package layout, error handling, dependency style)

    5. **Security**: Missing input validation, SQL injection risks (raw queries),
       sensitive data exposed in responses, improper auth checks, missing rate
       limiting where required, insecure deserialization. Apply the per-endpoint
       checklist: auth enforced server-side; ownership/role checked before read,
       update and delete (IDOR); schema validation on the server; explicit response
       schema; rate limit on auth and expensive endpoints; security events logged.

    6. **Performance**: N+1 query patterns (ORM lazy loading), missing pagination,
       synchronous blocking I/O in async paths, unnecessary data fetched from DB,
       missing indexes implied by query patterns.

    7. **Maintainability**: Overly complex functions, magic values that should be
       constants or settings, unclear variable names, duplicated logic.

    Format findings as a structured markdown list:
    ```
    - **Severity**: High
      **File**: `app/features/feature/service.py:54`
      **Finding**: Blocking DB call inside an async endpoint handler — no `await`,
        will block the event loop.
      **Fix**: Use the async session/engine and `await` the query, or run in a
        thread pool executor if the driver is sync-only.
    ```

    Load these skills (`Skill`):
    - "python:python-anti-patterns" — for common Python pitfalls and anti-patterns
    - "python:python-error-handling" — for exception design review
    - "python:python-performance-optimization" — for profiling and optimization checks

    Provide an overall assessment: Approved / Approved with minor fixes / Requires changes.
```

After both finish, save their results to `.python-dev/tests.md` and `.python-dev/review.md` (separate files: the two agents run concurrently).

### Step 5c: Verification (after 5a and 5b finish)

Run the gates yourself on the current tree with the verify script; do not delegate and do not infer results:

```bash
$VERIFY --stack python --out .python-dev/verification.md
```

It detects what the project configures (`uv run` / `poetry run` when the project uses them; `ruff check` and `ruff format --check`, `mypy` or `pyright`, `pytest` (with `--cov` when pytest-cov is a dependency), `pip-audit` or `bandit`), runs each gate, and writes a table with the command, the result (PASS, FAIL, NOT CONFIGURED, NOT INSTALLED, FINDINGS), the exit code, and the test counts and coverage read from the report files, plus the tail of every failing log. Exit code 1 means a blocking gate failed. Coverage and security findings are informational, not gates; never auto-upgrade dependencies.

If the project has a gate the script does not run (a Makefile target, a custom `check` or `verify` script), run it yourself and append a row with its command and real result.

### Consolidate

Write `.python-dev/quality.md` from the three files:

```markdown
# Quality Report: $FEATURE

## Test Suite            (from 5a: files, coverage areas, what was deliberately not tested)
## Verification Results  (from 5c: build/type-check, lint, tests passed/failed/total, coverage %, security audit)
## Code Review           (from 5b: findings by severity, overall assessment)
## Action Items          (Critical and High findings and failed gates that MUST be fixed before delivery)
```

### Fix loop (bounded)

If there are Critical or High review findings, or failed gates (build, type-check, lint, tests; coverage is informational, not a gate):
1. Run `$SESSION fix-round` first. Exit code 3 means both rounds were already used: do not start another one.
2. Fix them (directly, or with a focused `python:python-developer` agent).
3. Update `.python-dev/implementation.md` with any additional files changed.
4. Re-run verification (5c) and re-review only the changed files.

Do at most **2 fix rounds**. If problems remain after that, stop and present them at the checkpoint (or in the final report, in workflow mode) instead of looping.

Run `$SESSION done 5` and `$SESSION step checkpoint-3`.

---

## PHASE CHECKPOINT 3 — Quality Review

You MUST stop here. Ask the user (`AskUserQuestion`):

```
Testing and code review complete. Review .python-dev/quality.md for full details.

Build/type-check: [PASS/FAIL/not configured] | Lint: [PASS/FAIL/not configured]
Tests: [passed]/[total] | Coverage (new code): [%]
Security audit: [N findings]
Code review: [count Critical] Critical | [count High] High | [count Medium] Medium findings
Overall assessment: [Approved / Approved with minor fixes / Requires changes]
Fix rounds used: [0-2]  Unresolved items: [list, or "None"]

1. Approve — proceed to final delivery
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 6 until the user selects option 1.

---

## Phase 6: Delivery (Step 6)

### Step 6: Summary, Review, and Commit

#### 6a. Generate Final Summary

Read all `.python-dev/*.md` files and write:

**Output file:** `.python-dev/summary.md`

```markdown
# Feature Delivery Summary: $FEATURE

## What Was Built

[2-4 sentence description of the feature and its business purpose]

## Files Created

[Complete list from implementation.md + quality.md test files]

## Files Modified

[Complete list of modified files]

## Database / Schema Changes

[List of migration files and what they do — or "None"]

## API Surface

[List of new endpoints: METHOD /path — brief description]

## Quality Assurance

- Tests: [list of test files and what they cover]
- Code review assessment: [overall assessment]
- Issues resolved: [list of Critical/High findings addressed, or "None found"]

## Points of Attention

[List any Medium/Low review findings NOT fixed — explain why deferred and recommended follow-up]
[Any known limitations, TODO comments, or tech debt introduced]
[Any deviations from requirements and why]

## Impact Map

[Which modules and parts of the application were touched and how they interact]

## How to Test Manually

1. [Step 1 — e.g., "Install dependencies: uv sync"]
2. [Step 2 — e.g., "Run migrations: alembic upgrade head"]
3. [Step 3 — e.g., "Start server: uvicorn app.main:app --reload"]
4. [Step 4 — e.g., "Call the endpoint: curl -X POST /api/features ..."]
5. [Step 5 — edge cases to verify manually]
```

Present the summary to the user and ask the user (`AskUserQuestion`):

```
Feature implementation is complete. Here's what was built:

[Paste "What Was Built", "API Surface", and "Points of Attention" sections inline]

Please:
1. Review the code in the files listed above
2. Run the test suite: [insert the project's test command, e.g., `pytest`]
3. Perform manual verification using the steps in .python-dev/summary.md

When you're ready:
1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard all changes
```

Wait for user response. If they request changes, implement them and return to this checkpoint.

#### 6b. Commit

Once the user approves:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage all implementation and test files explicitly (do NOT use `git add .`).
3. Check recent `git log` to match the project's commit message convention. Then commit:

```
feat(<module>): [brief description of the feature]

- [Key change 1]
- [Key change 2]
- [Key change 3]
- Add migration: [migration file name if applicable]

Co-Authored-By: <name of the AI assistant running this skill>
```

4. Confirm the commit succeeded with `git status`.

Then ask the user (`AskUserQuestion`):

```
Changes committed successfully.

Branch: [current branch name]
Commit: [commit hash and message]

Would you like to open a Pull Request?

1. Yes — create a PR now
2. No — I'll open the PR manually later
```

#### 6c. Pull Request (if requested)

If the user says yes, create the PR using `gh pr create`:

- **Title**: `feat(<module>): [feature name]` (short, under 70 characters)
- **Body**: Include What Was Built, API Surface, files changed, how to test manually, and Points of Attention from `.python-dev/summary.md`

Return the PR URL to the user.

---

## Completion

Run `$SESSION finish`. It marks the session complete, moves every `.python-dev/*.md` file and `state.json` to `.specs/features/<date>-<slug>/artifacts/python/` (date and slug fixed at `init`), removes `.python-dev/` and prints the destination as `dest=`. Call that path `$DEST`.

Present the final message:

```
Python backend feature development complete: $FEATURE

Artifacts saved to $DEST/:
- requirements.md      — Requirements
- codebase-analysis.md — Codebase exploration
- architecture.md      — Backend architecture design
- implementation.md    — Implementation summary
- quality.md           — Tests & code review
- tests.md, review.md, verification.md — Quality detail
- summary.md           — Final delivery summary

Next steps (if any):
[List any deferred items from points of attention]
```
