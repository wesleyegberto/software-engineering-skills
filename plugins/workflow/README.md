# Workflow Plugin

Skills to orchestrate the software development lifecycle — from a raw idea, a Jira issue or a file to implementation — compatible with any methodology (Scrum, Kanban, Shape Up, etc.) and applicable at any granularity: feature, story, or fix.

---

## Recommended Flow

```
 Raw idea | Jira issue | file | pasted content | small fix
                         │
         ┌───────────────┴────────────────┐
         │  Size triage (XS/S, M, L/XL)   │  in explore-idea and specify
         └───────┬───────────────┬────────┘
                 │ XS/S          │ M, L/XL
                 ▼               ▼
        ┌────────────────┐  ┌──────────────────┐
        │ /workflow-     │  │ /workflow-       │  product interview (gaps only)
        │ quick-fix      │  │ explore-idea     │  → prd.md: journeys, rules,
        └────────────────┘  └────────┬─────────┘    validation criteria
          reproduce, test,           ▼
          fix, run tests    ┌──────────────────┐
                            │ /workflow-       │  codebase analysis + technical gaps
                            │ specify          │  → spec.md: use cases, Given/When/Then
                            └────────┬─────────┘    scenarios, contracts, NFRs
                                     │              (+ architecture.md for L/XL)
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  enablers + stories, each with the
                            │ plan             │  scenarios it delivers → plan.md
                            └────────┬─────────┘
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  specialized agents
                            │ implement        │  per stack and story
                            └──────────────────┘
                               or, on Claude Code:
                            ┌──────────────────┐
                            │ /workflow-       │  unattended: worktree, tests,
                            │ factory-run      │  review and commit per unit,
                            └──────────────────┘  integration and pull request
                            (can also start from prd.md or spec.md and write
                             the spec and the plan itself, with approval gates)
```

- `/workflow-intake` is called by explore-idea and quick-fix when the work starts from a Jira issue, a file or pasted content.
- Each skill ends with a user confirmation step before the next one.
- No automatic transitions — the user controls when to advance.
- Handoff: each skill prints the next command with the feature folder, e.g.
- `/workflow-plan 2026-10-27-export-orders` (exact name, unique fragment or Jira key). With the folder, the next skill skips the search and the question.


Shortcuts:

- New project?              → /workflow-setup (once)
- Small fix or adjustment?  → /workflow-quick-fix
- Have a ready PRD?         → skip to /workflow-specify
- Have a ready spec?        → skip to /workflow-plan
- Have an approved plan?    → go straight to /workflow-implement (or /workflow-factory on Claude Code)
- Following a factory run?  → wfactory dashboard --open (in a terminal)


### Size triage

XS/S → `/workflow-quick-fix`; M → lean PRD and spec, no `architecture.md`; L/XL → full flow with `architecture.md`. The rubric is in `workflow-intake/references/size-triage.md`; the skills only suggest a path, the user decides.

---

### Documents, ids and traceability

Each step writes one document with one owner, and links to the previous one by id instead of copying it:

| Document | Answers | Ids |
|----------|---------|-----|
| `prd.md` | **What and why** (product): problem, users, goals, high-level journeys, business rules, validation criteria | `J-n`, `BR-n`, `VC-n` |
| `spec.md` | **How the system behaves**: use cases, Given/When/Then test scenarios tagged `[unit]`, `[integration]`, `[e2e]` or `[manual]`, API, data, integrations, NFRs | `UC-n`, `SC-n`, `API-n`, `DATA-n`, `INT-n`, `NFR-n` |
| `architecture.md` (L/XL) | **Architecture only**: modules, components, impacts, decisions, risks | `AD-n` |
| `plan.md` | **Order and slicing**: enablers and stories, each listing the scenarios and spec items it delivers | `E<n>`, `S<n>` |

Coverage is checked at each step: the spec covers every journey, rule and validation criterion of the PRD; the plan assigns every scenario and spec item to a unit; each scenario becomes a test named with its id (or a manual check), and the reviewers check the scenarios by id. Implementation agents read the spec, not the PRD.

### Shared references

`workflow-intake/references/` holds what several skills share, so it is written once: `conventions.md` (documents and their owners, ids, test-level tags, `status` values, folder argument, legacy folders; read by every skill), plus files read only at the step that needs them: `size-triage.md` (size rubric), `coverage-check.md` (the `wfactory check` gate) and `prd-template.md` (template and PRD maturity checklist). The Definition of Done is in `workflow-implement/references/quality.md`. `workflow-specify/references/` holds `spec-template.md`, `architecture-template.md` and the stack-specific exploration checklists (`stacks/`, one file per technology, read only for the detected stack).

## Principles to save tokens and time

- **Each fact lives in one file.** Later documents link to ids; they do not copy.
- **Gap-driven interviews.** Skills pre-fill what they already know (message, source, code) and ask only about what is open: product questions in explore-idea, technical ones in specify. Independent questions are grouped.
- **Analyze the code once.** `codebase-analysis.md` is created by specify and reused by planning and implementation. Agents receive file paths, not pasted documents.
- **Architecture by size.** `architecture.md` exists only for L/XL; for S/M the decisions are a short section of `spec.md`.

---

## Skills

### `/workflow-setup`

One-time, idempotent project setup. Creates `.specs/features/`, `.specs/fixes/`, `docs/project/` and `docs/business/` (the last two with an `index.md`), and writes a short block between `<!-- workflow:start -->` and `<!-- workflow:end -->` in `CLAUDE.md` (optionally `AGENTS.md` / `GEMINI.md`) pointing agents to them. You choose the folders and files in one question. Running it again updates only its own block. The other skills read `docs/project/index.md`, `docs/business/index.md` and `.specs/fixes/` when they exist, and work the same when they do not.

### `/workflow-intake` (helper)

Ingests an external source: **Jira** (via the Atlassian MCP), **file** or **pasted content**. The source can be given in the request or chosen in a question. Writes `source.md` when needed (Jira, pasted content, or files outside the repo; a re-import writes a new dated snapshot and shows the diff), pre-fills `prd.md` — acceptance criteria of the source become validation criteria with their original wording — and reports which PRD maturity items are covered, partial or missing. Optional Jira write-back only on explicit request.

### `/workflow-quick-fix`

Fast path for small fixes: reproduce, locate the cause, failing test, minimal fix, run tests. No PRD, spec or plan, no subagents. Writes the mini-spec at `.specs/fixes/<date>-<name>.md` when that folder exists (after `/workflow-setup`) or on request. Escalates to the full flow if the change is not small.

### `/workflow-explore-idea`

**Goal:** turn a raw idea (or an imported Jira issue, file or pasted content) into a mature `prd.md` through a gap-driven Socratic interview.

- Triggered by: "explore idea", "I have an idea", "write a PRD", "new feature".
- Step 0: folder, source (intake), size triage. Step 1: look at the docs and the product before asking. Step 2: interview only about open checklist items. Step 3: save `prd.md`. Step 4: confirm.

PRD maturity checklist: problem, target users, goals and success metrics, solution and alternatives, user journeys, business rules, validation criteria, non-negotiables and constraints, dependencies and risks, scope and out of scope. Technical detail is recorded under "Technical Notes" for the spec.

**Output:** `.specs/features/<YYYY-MM-DD>-<feature-name>/prd.md`

### `/workflow-specify`

**Goal:** turn the PRD into the system's behavior and its test scenarios, grounded in the real codebase.

| Step | Action |
|------|--------|
| 0 — Context | Finds the PRD (migrates a legacy product `spec.md`), clears its open questions, approves it, reads the size |
| 1 — Codebase analysis | Saves `codebase-analysis.md` (stack checklist, reuse, testing patterns, E2E setup, impact map); subagents only for L/XL or 2+ layers |
| 2 — Technical interview | Only open technical decisions that apply: API, data, integrations, NFRs, UI, design trade-offs |
| 3 — Use cases and contracts | `UC-n` per journey; `API-n`, `DATA-n`, `INT-n`, UI states, measurable `NFR-n` |
| 4 — Test scenarios | `SC-n` in Given/When/Then, one behavior each, concrete data, Examples tables, at least one failure path per use case, one test-level tag each |
| 5 — Architecture | S/M: short section in the spec. L/XL: `architecture.md` (modules, components, impacts, decisions, risks) by an architecture agent |
| 6 — PRD coverage | Every `J-n`, `BR-n`, `VC-n` covered |
| 7 — Review | S/M: one gate. L/XL: architecture, then spec |
| 8 — Handoff | Waits for the user |

**Output:** `codebase-analysis.md`, `spec.md` (and `architecture.md` for L/XL)

### `/workflow-plan`

**Goal:** turn the spec into enablers and vertical-slice stories with per-layer tasks.

| Step | Action |
|------|--------|
| 0 — Context | Locates the spec, clears its open questions, approves it, reads the size |
| 1 — Codebase analysis | Reuses `codebase-analysis.md`; explores only what planning needs |
| 2 — Technical enablers | Infrastructure prerequisites (including an E2E setup when the spec needs one) |
| 3 — User stories | INVEST, P0/P1/P2, Fibonacci estimate; acceptance criteria are the ids of the spec scenarios the story delivers (no copied steps); each scenario in exactly one unit |
| 4 — Spec coverage | Every `SC-n`, `API-n`, `DATA-n`, `INT-n`, `NFR-n` assigned to a unit; cross-cutting requirements get an explicit owner |
| 5 — Review | One gate: breakdown, coverage, scenarios per tag, delivery risks |
| 6 — Save | `plan.md` (the Definition of Done is global, in `workflow-implement/references/quality.md`) |
| 7 — Handoff | Waits for the user |

**Output:** `plan.md`

### `/workflow-verify`

**Goal:** independent, read-only check of a delivery against the PRD and the spec, always judged in a clean context. Invoked from a working session (`/workflow-implement`, or by hand), it coordinates: it spawns one clean subagent, or, for a large feature (big diff, L/XL, fullstack), one subagent per review lens in parallel (one conformance lens with the acceptance matrix, one code-review lens per stack), and merges their findings into one verdict. In a clean headless session (the factory, `context: clean`) it runs the checks itself, splitting into lenses only above the same threshold. Not run by hand in the usual flow: the other skills call it.

| Mode | Called by | Checks |
|------|-----------|--------|
| `unit` | the factory, after each unit | the unit's acceptance criteria, scope, tests that name their scenario, plus a code review with the stack's review skill |
| `feature` | `/workflow-implement` (Step 5, loaded directly in its session) and the factory (after the integration, plan `verifying`) | every scenario, validation criterion, business rule and contract of the PRD and the spec, the contracts between units, what no unit delivered; produces findings, an acceptance matrix and an assessment |

### `/workflow-implement`

**Goal:** execute the approved plan with specialized agents per stack.

| Step | Action |
|------|--------|
| 0 — Load plan | Loads `plan.md`; resumes progress; single-story plans run inline without unit subagents (they still go through Step 5) |
| 0.5 — Flags | Optional `--worktree` (`references/worktree.md`) and `--monitor` (`references/monitor.md`) |
| 1 — Stack | Detects the stack and picks the stack developer agent (single table: agent, temp dir, artifacts folder, test command) |
| 2 — Tracker | `implementation-status.md`, with Tests and Review columns per unit |
| 3 — Enablers | Sequential, in dependency order; a failing or Partial enabler stops the run |
| 4 — Stories | Parallel by dependency tier; a story is Done only if its tests pass, its gates did not fail and no Critical/High finding is open |
| 5 — Feature QA | Full test suite per stack, feature-level gates (build/type-check, lint, audit), feature review (`review.md`) with an acceptance matrix per scenario id; at most 2 auto-fix rounds in total |
| 6–7 — Artifacts, report | Consolidates artifacts under `artifacts/<stack>/<slug>/`; cleanup and final report |

The agent prompt template lives in `references/agent-prompt.md`; testing rules, gates and the feature reviewer prompt in `references/quality.md`. Agents get file paths and a "Pre-supplied context (workflow mode)" block: the stack agents start the `*-feature-development` skills, which skip their own interview, analysis and architecture phases and start at implementation. Each unit agent still runs its own quality phase (focused tests, verification, review, at most 2 fix rounds), but unattended: no questions to the user, no commit and no PR. The orchestrator reads the unit's `Quality result` and owns approval and delivery.

| Detected stack | Agent (runs the stack's feature-development skill) |
|----------------|------------|
| Java / Spring Boot | `java:java-developer` |
| NestJS, Node.js | `node:node-developer` |
| Next.js | `frontend:frontend-developer` |
| React (SPA) | `frontend:frontend-developer` |
| Python | `python:python-developer` |
| Fullstack | Backend + Frontend; `[Backend]` and `[Frontend]` stories run in parallel |

> **Parallelism note:** agents sharing the same temp directory (e.g. two Java agents writing to `.java-dev/`) run **sequentially**. Agents on different layers (e.g. Java + React) can run in parallel.

#### Example: `--monitor`

`/workflow-implement --worktree --monitor` on a sample feature. The orchestrator is on the left: it opened the monitor pane for `S1` before spawning the agent and relays the agent's progress into it. The `python:python-developer` agent is on the right, working inside the worktree.

<img src="img/workflow-implement-monitor-example.png" alt="/workflow-implement --worktree --monitor: orchestrator on the left, the S1 agent on the right" width="1000px" />

---

### `/workflow-factory`

**Goal:** take a feature to a pull request unattended, through the workflow factory (`factory/`, the `wfactory` command line tool). It starts from an approved plan, from a spec or from a PRD: the missing spec and plan are written by headless agents. Alternative to `/workflow-implement`; use one or the other for a feature. Claude Code only; needs `uv` and a git repository.

> **Claude Code only.** The other `workflow-*` skills run on every supported host (Claude Code, Cursor, Codex, Antigravity); the factory does not. Its agents run through the Claude Agent SDK on the local `claude` binary, and the skill relies on Claude Code features (background commands, questions to the user, resuming the session after a usage limit). On another host, implement with `/workflow-implement`. The feature documents are host-neutral, so a feature specified and planned elsewhere can still be run by the factory on a machine with Claude Code.

The tool, not the conversation, orchestrates. It checks that the PRD is mature (and asks when it is not), writes the spec and the plan (checking by id that the spec covers the PRD and the plan covers the spec), then for each enabler and story creates a git worktree and a branch, runs a headless implementing agent, runs the test suite itself, has the work reviewed by a separate read-only agent (with bounded fix rounds) and commits the approved unit. At the end it merges the unit branches into an integration branch, runs the suite on it (and the end-to-end suite, when configured) and opens the pull request. It stops at approval gates chosen by the autonomy level: `gated` (the PRD when the tool wrote it, spec, plan, pull request), `supervised` (also each unit) or `full` (none). The skill starts the tool, waits, relays questions and gates to the user and reports the result.

| Step | Action |
|------|--------|
| 0 — Locate the feature | Finds the folder (argument or list); imports a Jira issue or file with `/workflow-intake` |
| 1 — Preflight | Checks `uv`, `claude`, the factory folder and the git repository |
| 2 — Create or resume | Asks autonomy, pull request and parallelism; `wfactory init`, or resumes an existing `factory.json` |
| 3 — Run | `wfactory run` in the background, repeated until it completes; gates wait for the user's approval, questions go to the user, failures wait for a decision |
| 4 — Report | Pull request or integration branch, units, warnings |

**Configuring what the agents load.** The same skill also handles `wfactory resolve` and `wfactory stacks` (its `references/resolve.md`), before the first run: the plugins, skills and MCP servers per stack and per type of task (`architecture`, `planning`, `implement`, `test`, `review`, `security`, `devops`, `sql`, `nosql`, `ai`, `big-data`, `mobile`, `ux`, `api`, `messaging`, `observability`, `cloud`, `e2e`, or kinds of the project's own), and, in a monorepo, each project with its validation group (lint, types, build).

| Step | Action |
|------|--------|
| R1 — See where the project stands | `wfactory resolve show`: config file or defaults, stacks and projects found, skills per kind, MCP servers available |
| R2 — Ask | Just look, create the editable `.wfactory/resolution.toml`, map the user's skills with a model, map them by words, or turn the resolution off |
| R3 — Classify | `suggest --classify` prints a table (skill, origin, stacks, tasks, why) and writes nothing; the user reviews it, then `--apply` |
| R4 — Monorepo | Review the `[projects."<folder>"]` groups: `test_command` and `validate` per project |
| R5 — Kinds and tags | Change which `plan.md` task tags load which kind, or add a kind of the project's own |

`--classify` sends only the name and description of each skill (and the name, transport and command or host of each MCP server) to a cheap model, with no tools. See [`factory/README.md`](factory/README.md) ("Skills, plugins and MCP servers by stack and task").

**Branches:** the documents are versioned with the code. On the default branch, `wfactory init` creates and checks out `feature/<folder>` and commits the PRD, the spec and the plan there; the units start from it, and the pull request carries documents and code into the default branch. The run state (`factory.json` and `artifacts/`: the units' phase documents, traces, logs) stays out of git through `.git/info/exclude`; the dashboard reads it locally.

**Usage limits:** when the subscription's 5-hour or weekly limit is reached, the factory pauses without losing work or spending an attempt. With `wfactory run --wait-on-limit`, which the skill and the dashboard use, it waits for the reset by itself and goes on (up to `--max-wait`, 6 hours by default). Details in [`factory/README.md`](factory/docs/operating.md#usage-limits-pause-and-resume).

**Agent CLIs:** the factory drives the agents through adapters (`factory/agents/`); Claude Code is the one available today, and the orchestrator itself (permissions as intents, the no-commit guard, skills by path, the trace) is CLI-neutral. See [`factory/docs/internals.md`](factory/docs/internals.md#agent-clis).

**Output:** `spec.md` (and `architecture.md`) and `plan.md` when they were missing, `implementation-status.md`, one commit per unit on `factory/<feature>/<unit>` branches, the `factory/<feature>/integration` branch, the pull request, and `factory.json` and `artifacts/` in the feature folder. Details, flow and policy in [`factory/README.md`](factory/README.md).

| | `/workflow-implement` | `/workflow-factory` |
|---|---|---|
| Starts from | An approved `plan.md` | `prd.md`, `spec.md` or `plan.md` |
| Who orchestrates | The conversation, with subagents | The `wfactory` tool |
| Isolation | One optional worktree for the feature | One worktree and one branch per unit |
| Tests | At the end | After every unit, and again on the merged result |
| Review | Inside the implementing agent | Separate read-only agent |
| Result | Changes in the working tree | Commits per unit, integration branch, pull request |
| Works in | Any supported CLI | Claude Code only |

#### The factory in a terminal

The skill runs the copy of the factory shipped with the plugin (`uv run --project`), so it needs no install. To also use `wfactory` in a terminal (to follow a run, to run one without the skill, or to work across projects), install the command once from the root of this repository:

```bash
./install_factory.sh   # checks the requirements and puts wfactory on the PATH
```

#### Following a run on the dashboard

While `/workflow-factory` (or `wfactory run`) works, open the dashboard in another terminal:

```bash
wfactory dashboard --open              # http://localhost:8765
wfactory dashboard --scan ~/projects   # once: register features created before the dashboard
```

<img src="factory/img/dashboard-example.png" alt="wfactory dashboard" width="1000px" />

It is a local kanban board of every feature the factory knows about, across all projects on this machine, with one swimlane per feature. Every `wfactory init`, `run` and `answer` registers the feature, so there is nothing to set up per project.

- **Columns:** backlog, ready, running, waiting for you, blocked, failed and done. The stages (readiness, spec, plan) and the integration and pull request are cards too.
- **Live state:** each lane shows whether a process is running, waiting at a gate, needs attention or crashed (`process dead`), with progress, cost (hover it for the breakdown of the whole development) and the pull request link.
- **Detail panel:** click a card for its questions, unmet criteria, review findings, the last test log and the live trace of the implementer and reviewer agents.
- **Documents:** a popup renders the feature's Markdown (`prd.md`, `spec.md`, `architecture.md`, `plan.md`, `implementation-status.md` and the units' phase documents).
- **Actions:** answer questions (*✍ Answer*), approve gates (*Approve spec / plan / PR*) and resume the run (*▶ Resume run*) from the browser.

> [!NOTE]
> The skill also relays questions and gates in the chat. Act in one place: if you answer or approve on the board, tell the skill instead of answering it again. To only watch, start the board with `wfactory dashboard --read-only`.

Options, security and sample data in [`factory/README.md`](factory/README.md#visual-monitoring-web-dashboard).

---

## Directory Structure

```
.specs/
├── features/
│   └── <YYYY-MM-DD>-<feature-name>/
│       ├── source.md                 optional: Jira / pasted content / external file
│       ├── prd.md                    product: journeys, rules, validation criteria
│       ├── codebase-analysis.md
│       ├── spec.md                   behavior: use cases, scenarios, contracts, NFRs
│       ├── architecture.md           only for L/XL: modules, components, impacts
│       ├── plan.md                   enablers and stories, coverage
│       ├── implementation-status.md  (workflow-implement / workflow-factory)
│       ├── factory.json               state of the factory run (workflow-factory)
│       ├── review.md                 feature-level review (workflow-implement)
│       └── artifacts/
│           └── <stack>/<slug>/       java | node | react | nextjs | python
└── fixes/
    └── <YYYY-MM-DD>-<fix-name>.md    mini-spec from quick-fix
docs/
├── project/index.md                  living project documentation (/workflow-setup)
└── business/index.md                 business rules and processes (/workflow-setup)
```

### Who owns what

What each file owns, who writes and who approves it: `workflow-intake/references/conventions.md` ("Flow and documents").

A requirement that must reach the code lives in the spec: implementation agents do not read the PRD.

Folders from earlier versions (a product `spec.md` with `status: explored`/`specified`, `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md`, `03-architecture.md`) are migrated by `/workflow-specify` only; the other skills offer it instead of reading them (`conventions.md`, "Legacy folders").

---

## Compatibility

| Methodology | Suggested granularity | Notes |
|-------------|----------------------|-------|
| Scrum | Feature / Epic | One full cycle per sprint or epic; start from the Jira issue |
| Kanban | Story / Task | Enter at `/workflow-quick-fix`, `/workflow-specify` or `/workflow-plan` |
| Shape Up | Shape / Pitch | Use `/workflow-explore-idea` as betting table prep |
| Solo dev | Feature / Task | Use the full flow, or just quick-fix and implement |
