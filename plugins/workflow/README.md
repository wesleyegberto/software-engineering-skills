# Workflow Plugin

Skills to orchestrate the software development lifecycle — from a raw idea, a Jira issue or a file to implementation — compatible with any methodology (Scrum, Kanban, Shape Up, etc.) and applicable at any granularity: feature, story, or fix.

---

## Recommended Flow

```
 Raw idea | Jira issue | file | pasted content | small fix
                         │
         ┌───────────────┴────────────────┐
         │  Size triage (XS/S, M, L/XL)   │  in explore-idea and create-prd
         └───────┬───────────────┬────────┘
                 │ XS/S          │ M, L/XL
                 ▼               ▼
        ┌────────────────┐  ┌──────────────────┐
        │ /workflow-     │  │ /workflow-       │  gap-driven interview
        │ quick-fix      │  │ explore-idea     │  → spec.md
        └────────────────┘  └────────┬─────────┘
          reproduce, test,           │
          fix, run tests             ▼
                            ┌──────────────────┐
                            │ /workflow-       │  codebase analysis +
                            │ create-prd       │  spec completion → prd.md
                            └────────┬─────────┘
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  enablers + stories
                            │ prd-to-plan      │  → plan.md
                            └────────┬─────────┘
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  specialized agents
                            │ implement        │  per stack and story
                            └──────────────────┘
                               or, on Claude Code:
                            ┌──────────────────┐
                            │ /workflow-       │  unattended: worktree, tests,
                            │ factory-run       │  review and commit per unit,
                            └──────────────────┘  integration and pull request
                            (can also start from spec.md or prd.md and write
                             the PRD and the plan itself, with approval gates)
```

- `/workflow-intake` is called by explore-idea, create-prd and quick-fix when the work starts from a Jira issue, a file or pasted content.
- Each skill ends with a user confirmation step before the next one.
- No automatic transitions — the user controls when to advance.
- Handoff: each skill prints the next command with the feature folder, e.g.
- `/workflow-prd-to-plan 2026-10-27-export-orders` (exact name, unique fragment or Jira key). With the folder, the next skill skips the search and the question.


Shortcuts:

- New project?              → /workflow-setup (once)
- Small fix or adjustment?  → /workflow-quick-fix
- Have a clear idea?        → skip to /workflow-create-prd
- Have a ready PRD?         → skip to /workflow-prd-to-plan
- Have an approved plan?    → go straight to /workflow-implement (or /workflow-factory-run on Claude Code)
- Following a factory run?  → wfactory dashboard --open (in a terminal)


### Size triage

| Size | Signal | Path |
|------|--------|------|
| XS/S | bug or small adjustment, up to about 3 files, no contract/schema change | `/workflow-quick-fix` |
| M | small feature, one layer, no new contract | lean interview, lean PRD, one approval gate in the plan, no `architecture.md` |
| L/XL | several layers, new contracts, migrations, integrations | full flow, separate approval gates, `architecture.md` |

The skills only suggest a path; the user decides.

---

### Shared references

`workflow-intake/references/` holds what several skills share, so it is written once: `spec-template.md` (the `spec.md` template), `conventions.md` (size rubric, `status` values, folder argument). Stack-specific exploration checklists live in `workflow-create-prd/references/stacks/`, one file per technology, read only for the detected stack.

Frontmatter `status` is always lowercase: `spec.md` `explored` → `specified`; `prd.md` `draft` → `approved`; `plan.md` `draft` → `implementing` → `done`.

## Principles to save tokens and time

- **Each fact lives in one file.** Other documents summarize in 1 to 3 lines and link.
- **Gap-driven interviews.** Skills pre-fill what they already know (message, source, code) and ask only about what is open. Independent questions are grouped.
- **Analyze the code once.** `codebase-analysis.md` is created before the interview and reused by planning and implementation. Agents receive file paths, not pasted documents.
- **Architecture by size.** `architecture.md` exists only for L/XL; for S/M the decisions live in `plan.md`.

---

## Skills

### `/workflow-setup`

One-time, idempotent project setup. Creates `.specs/features/`, `.specs/fixes/`, `docs/project/` and `docs/business/` (the last two with an `index.md`), and writes a short block between `<!-- workflow:start -->` and `<!-- workflow:end -->` in `CLAUDE.md` (optionally `AGENTS.md` / `GEMINI.md`) pointing agents to them. You choose the folders and files in one question. Running it again updates only its own block. The other skills read `docs/project/index.md`, `docs/business/index.md` and `.specs/fixes/` when they exist, and work the same when they do not.

### `/workflow-intake` (helper)

Ingests an external source: **Jira** (via the Atlassian MCP), **file** or **pasted content**. The source can be given in the request or chosen in a question. Writes `source.md` when needed (Jira, pasted content, or files outside the repo), pre-fills `spec.md` and reports which maturity items are covered, partial or missing. Optional Jira write-back only on explicit request.

### `/workflow-quick-fix`

Fast path for small fixes: reproduce, locate the cause, failing test, minimal fix, run tests. No PRD, no plan, no subagents. Writes the mini-spec at `.specs/fixes/<date>-<name>.md` when that folder exists (after `/workflow-setup`) or on request. Escalates to the full flow if the change is not small.

### `/workflow-explore-idea`

**Goal:** turn a raw idea into a mature `spec.md` through a gap-driven Socratic interview.

- Triggered by: "explore idea", "I have an idea", "let's explore".
- Step 0: source (intake), size triage, folder. Step 1: look at the code before asking. Step 2: interview only about open checklist items. Step 3: save `spec.md`. Step 4: confirm.

Maturity checklist: problem, target users, solution, alternatives, non-negotiable requirements, main use cases, dependencies and risks, success criteria, scope and out of scope.

**Output:** `.specs/features/<YYYY-MM-DD>-<feature-name>/spec.md`

### `/workflow-create-prd`

**Goal:** produce the PRD, grounded in the real codebase.

| Step | Action |
|------|--------|
| 0 — Context | Finds existing spec (legacy `exploration.md` and `01-requirements.md` are accepted), source via intake, size triage |
| 1 — Codebase analysis | Before the interview; saves `codebase-analysis.md` |
| 2 — Complete the spec | Asks only open sections that apply to the delivery type (API, data, integrations, NFRs, UI, acceptance criteria) |
| 3 — Module design | Deep modules; which modules get tests |
| 4 — PRD | `prd.md` with summaries and links to `spec.md` |

**Output:** `spec.md` (updated), `codebase-analysis.md`, `prd.md`

### `/workflow-prd-to-plan`

**Goal:** turn the PRD into enablers and vertical-slice stories with per-layer tasks.

| Step | Action |
|------|--------|
| 0 — Context | Locates the PRD and related documents; reads the size |
| 1 — Codebase analysis | Reuses `codebase-analysis.md`; explores only the gaps; subagents only when worth it |
| 2 — Architectural decisions | S/M: written into `plan.md`. L/XL: `architecture.md` by an architecture agent |
| 3 — Technical enablers | Infrastructure prerequisites |
| 4 — User stories | INVEST, P0/P1/P2, Fibonacci estimate |
| 5 — Review | S/M: one gate. L/XL: gates for analysis, architecture and breakdown |
| 6 — Save | `plan.md` |
| 7 — Handoff | Waits for the user |

**Output:** `plan.md` (and `architecture.md` for L/XL)

### `/workflow-implement`

**Goal:** execute the approved plan with specialized agents per stack.

| Step | Action |
|------|--------|
| 0 — Load plan | Loads `plan.md`; resumes progress; single-story plans run inline without unit subagents (they still go through Step 5) |
| 0.5 — Flags | Optional `--worktree` (`references/worktree.md`) and `--monitor` (`references/monitor.md`) |
| 1 — Stack | Detects the stack and picks the `*-feature-development` agent (single table: agent, temp dir, artifacts folder, test command) |
| 2 — Tracker | `implementation-status.md`, with Tests and Review columns per unit |
| 3 — Enablers | Sequential, in dependency order; a failing or Partial enabler stops the run |
| 4 — Stories | Parallel by dependency tier; a story is Done only if its tests pass, its gates did not fail and no Critical/High finding is open |
| 5 — Feature QA | Full test suite per stack, feature-level gates (build/type-check, lint, audit), feature review (`review.md`) with an acceptance-criteria matrix; at most 2 auto-fix rounds in total |
| 6–7 — Artifacts, report | Consolidates artifacts under `artifacts/<stack>/<slug>/`; cleanup and final report |

The agent prompt template lives in `references/agent-prompt.md`; testing rules, gates and the feature reviewer prompt in `references/quality.md`. Agents get file paths and a "Pre-supplied context (workflow mode)" block: the `*-feature-development` skills skip their own interview, analysis and architecture phases and start at implementation. Each unit agent still runs its own quality phase (focused tests, verification, review, at most 2 fix rounds), but unattended: no questions to the user, no commit and no PR. The orchestrator reads the unit's `Quality result` and owns approval and delivery.

| Detected stack | Skill used |
|----------------|------------|
| Java / Spring Boot | `java:java-feature-development` |
| NestJS, Node.js | `node:node-feature-development` |
| Next.js | `frontend:nextjs-feature-development` |
| React (SPA) | `frontend:react-feature-development` |
| Python | `python:python-feature-development` |
| Fullstack | Backend + Frontend; `[Backend]` and `[Frontend]` stories run in parallel |

> **Parallelism note:** agents sharing the same temp directory (e.g. two Java agents writing to `.java-dev/`) run **sequentially**. Agents on different layers (e.g. Java + React) can run in parallel.

---

### `/workflow-factory-run`

**Goal:** take a feature to a pull request unattended, through the workflow factory (`factory/`, the `wfactory` command line tool). It starts from an approved plan, from a PRD or from a spec: the missing PRD and plan are written by headless agents. Alternative to `/workflow-implement`; use one or the other for a feature. Claude Code only; needs `uv` and a git repository.

The tool, not the conversation, orchestrates. It checks that the spec is mature (and asks when it is not), writes the PRD and the plan, then for each enabler and story creates a git worktree and a branch, runs a headless implementing agent, runs the test suite itself, has the work reviewed by a separate read-only agent (with bounded fix rounds) and commits the approved unit. At the end it merges the unit branches into an integration branch, runs the suite on it and opens the pull request. It stops at approval gates chosen by the autonomy level: `gated` (PRD, plan, pull request), `supervised` (also each unit) or `full` (none). The skill starts the tool, waits, relays questions and gates to the user and reports the result.

| Step | Action |
|------|--------|
| 0 — Locate the feature | Finds the folder (argument or list); imports a Jira issue or file with `/workflow-intake` |
| 1 — Preflight | Checks `uv`, `claude`, the factory folder and the git repository |
| 2 — Create or resume | Asks autonomy, pull request and parallelism; `wfactory init`, or resumes an existing `factory.json` |
| 3 — Run | `wfactory run` in the background, repeated until it completes; gates wait for the user's approval, questions go to the user, failures wait for a decision |
| 4 — Report | Pull request or integration branch, units, warnings |

**Branches:** the documents are versioned with the code. On the default branch, `wfactory init` creates and checks out `feature/<folder>` and commits the spec, the PRD and the plan there; the units start from it, and the pull request carries documents and code into the default branch. The run state (`factory.json`, traces, logs) stays out of git through `.git/info/exclude`.

**Usage limits:** when the subscription's 5-hour or weekly limit is reached, the factory pauses without losing work or spending an attempt. With `wfactory run --wait-on-limit`, which the skill and the dashboard use, it waits for the reset by itself and goes on (up to `--max-wait`, 6 hours by default). Details in [`factory/README.md`](factory/README.md#flow-overview).

**Agent CLIs:** the factory drives the agents through adapters (`factory/agents/`); Claude Code is the one available today, and the orchestrator itself (permissions as intents, the no-commit guard, skills by path, the trace) is CLI-neutral. See [`factory/README.md`](factory/README.md#agent-clis).

**Output:** `prd.md` and `plan.md` when they were missing, `implementation-status.md`, one commit per unit on `factory/<feature>/<unit>` branches, the `factory/<feature>/integration` branch, the pull request, and `factory.json` and `artifacts/` in the feature folder. Details, flow and policy in [`factory/README.md`](factory/README.md).

| | `/workflow-implement` | `/workflow-factory-run` |
|---|---|---|
| Starts from | An approved `plan.md` | `spec.md`, `prd.md` or `plan.md` |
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

While `/workflow-factory-run` (or `wfactory run`) works, open the dashboard in another terminal:

```bash
wfactory dashboard --open              # http://localhost:8765
wfactory dashboard --scan ~/projects   # once: register features created before the dashboard
```

<img src="factory/img/dashboard-exemple.png" alt="wfactory dashboard" width="1000px" />

It is a local kanban board of every feature the factory knows about, across all projects on this machine, with one swimlane per feature. Every `wfactory init`, `run` and `answer` registers the feature, so there is nothing to set up per project.

- **Columns:** backlog, ready, running, waiting for you, blocked, failed and done. The stages (readiness, PRD, plan) and the integration and pull request are cards too.
- **Live state:** each lane shows whether a process is running, waiting at a gate, needs attention or crashed (`process dead`), with progress, cost and the pull request link.
- **Detail panel:** click a card for its questions, unmet criteria, review findings, the last test log and the live trace of the implementer and reviewer agents.
- **Documents:** a popup renders the feature's Markdown (`spec.md`, `prd.md`, `plan.md`, `implementation-status.md` and the units' phase documents).
- **Actions:** answer questions (*✍ Answer*), approve gates (*Approve PRD / plan / PR*) and resume the run (*▶ Resume run*) from the browser.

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
│       ├── spec.md                   requirements (single source of truth)
│       ├── codebase-analysis.md
│       ├── prd.md
│       ├── architecture.md           only for L/XL
│       ├── plan.md
│       ├── implementation-status.md  (workflow-implement / workflow-factory-run)
│       ├── factory.json               state of the factory run (workflow-factory-run)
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

| File | Owns | References |
|------|------|------------|
| `source.md` | Original text (immutable; agents do not read it) | — |
| `spec.md` | Problem, users, solution, scope, API, data, integrations, NFRs | `source.md` |
| `codebase-analysis.md` | Current code state, patterns, reuse, impact map | `spec.md` |
| `prd.md` | Product synthesis: capabilities, implementation and testing decisions | `spec.md`, `source.md` |
| `architecture.md` (L/XL) | Components, data model, contracts, security, risks | `prd.md`, `codebase-analysis.md` |
| `plan.md` | Enablers, stories, tasks; architectural decisions in S/M | `prd.md`, `spec.md`, `codebase-analysis.md`, `architecture.md` |

Legacy folders with `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md` and `03-architecture.md` are still read; new files are written with the new names.

---

## Compatibility

| Methodology | Suggested granularity | Notes |
|-------------|----------------------|-------|
| Scrum | Feature / Epic | One full cycle per sprint or epic; start from the Jira issue |
| Kanban | Story / Task | Enter at `/workflow-quick-fix`, `/workflow-create-prd` or `/workflow-prd-to-plan` |
| Shape Up | Shape / Pitch | Use `/workflow-explore-idea` as betting table prep |
| Solo dev | Feature / Task | Use the full flow, or just quick-fix and implement |
