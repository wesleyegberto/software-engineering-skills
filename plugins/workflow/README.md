# Workflow Plugin

Agents write code fast, but without a process the result varies from run to run. This plugin makes agentic development follow the software development lifecycle (SDLC): specification, implementation and verification. The goal is quality and consistency in what you deliver.

You can run the same lifecycle in two ways:

- **Interactive mode:** you stay in the loop. You answer interviews, approve each document and watch the agents work.
- **Autonomous mode (the factory):** headless agents run the lifecycle in the background and stop at approval gates.

It works with any methodology (Scrum, Kanban, Shape Up) and at any size: a feature, a story or a fix. The skills start from a raw idea, a Jira issue or a file.

## Why a harness

The plugin is a harness around the agent: it makes the output reliable and spends your attention only where it matters. The motivation and the mapping to the plugin are in [The workflow as a harness](../../docs/harness.md).

## Install and requirements

Install the plugin from the [repository README](../../README.md#install).

For the `wfactory` and `wfc` commands (factory mode), run `./install_factory.sh` from the root of this repository. It puts both on the PATH with `uv`.

- **Interactive mode:** Claude Code, Cursor, Codex or Antigravity. `python3` is enough. `tmux` is only needed for `--monitor`.
- **Factory mode:** Claude Code only, plus `uv` and `git`.

## Quick start

New project? Run `/workflow-setup` once. It asks what to prepare: the folders the skills use, the stack and agents of each project, the factory configuration and a check of the tools you need. The skills also work without it.

**A new feature.** Run the commands in order. Each one tells you the next command to run and waits for your approval.

```
/workflow-explore-idea  Let users export their orders as CSV
/workflow-specify       2026-10-27-export-orders
/workflow-plan          2026-10-27-export-orders
/workflow-implement     2026-10-27-export-orders
```

The first command asks questions about the idea and saves `prd.md`. The date-and-name folder is created for you and printed at the end of each step. You can also start from a Jira issue key, a file or pasted text.

**A small fix** (up to about 3 files, no contract change):

```
/workflow-quick-fix  The CSV export drops the last row
```

You do not need to decide the size. The skills suggest a path and you choose.

**One terminal for everything.** `wfc` starts the *conductor*, a Claude Code agent that runs inside a tmux session. You talk to it in plain words ("explore this idea in `~/projects/shop`", "run the export feature", "where did we stop?"). It saves your idea, opens the discovery interview in a second tmux pane (a normal Claude Code session in your project, where you answer the questions), and then runs the factory and tells you when something needs your approval. Needs `./install_factory.sh`, `tmux` and `claude`. Details in [the conductor section](#agent-factory-conductor-and-the-wfc-launcher).

## Choose a mode

Two words appear throughout this page:

- A **feature** is what you want to develop, such as "export orders as CSV". Each feature has its own folder in `.specs/features/` with its PRD, spec and plan.
- A **unit** is one part of the work that the plan splits the feature into. One agent builds one unit. A unit is either an *enabler* (a technical prerequisite) or a *story* (a slice of user-facing behavior).

The documents are the same in both modes (`prd.md`, `spec.md`, `plan.md`), so you can start in one and finish in the other.

| | **Interactive mode** (human in the loop) | **Factory mode** (autonomous, with approval gates) |
|---|---|---|
| Commands | `/workflow-explore-idea` → `/workflow-specify` → `/workflow-plan` → `/workflow-implement` | `/workflow-factory` |
| Runs | In your session, with one agent per unit | In the background, one git branch per unit |
| You | Answer interviews, approve each document, watch the agents | Approve a few gates (spec, plan, pull request), follow the dashboard |
| Ends with | Changes in your working tree. You commit. | A pull request |
| Needs | Any supported CLI | Claude Code, `uv`, `git` |

Start in interactive mode. Use the factory when you already have an approved PRD, spec or plan and want it built unattended.

> **Discovery and factory in one terminal:** start the conductor with `wfc`. It runs the discovery interview in a tmux pane, where you answer, and then the implementation in the factory.

## Recommended Flow

```
 Raw idea | Jira issue | file | pasted content | small fix
                         │
                  size: small or large?
                 ┌───────┴───────┐
                 │ small         │ large
                 ▼               ▼
        ┌────────────────┐  ┌──────────────────┐
        │ /workflow-     │  │ /workflow-       │  product interview (gaps only)
        │ quick-fix      │  │ explore-idea     │  → prd.md
        └────────────────┘  └────────┬─────────┘
          reproduce, test,           ▼
          fix, run tests    ┌──────────────────┐
                            │ /workflow-       │  codebase analysis + technical gaps
                            │ specify          │  → spec.md (+ architecture.md for L/XL)
                            └────────┬─────────┘
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  enablers + stories
                            │ plan             │  → plan.md
                            └────────┬─────────┘
                                     ▼
                            ┌──────────────────┐
                            │ /workflow-       │  one agent per unit, then
                            │ implement        │  tests, gates and a review
                            └──────────────────┘
                               or, on Claude Code, unattended:
                            /workflow-factory  → pull request
```

- Each skill ends by asking for your confirmation. Nothing advances on its own.
- Each skill prints the next command with the feature folder, for example `/workflow-plan 2026-10-27-export-orders`. You can give the exact folder name, a unique fragment of it or a Jira key. With the folder, the next skill skips the search.
- `/workflow-intake` runs inside explore-idea and quick-fix when the work starts from a Jira issue, a file or pasted text.

**Shortcuts**

| You have | Start at |
|---|---|
| A ready PRD | `/workflow-specify` |
| A ready spec | `/workflow-plan` |
| An approved plan | `/workflow-implement`, or `/workflow-factory` on Claude Code |
| A factory run to follow | `wfactory dashboard --open` in a terminal |

**Size.** The skills rate the work XS/S, M or L/XL. XS/S goes to `/workflow-quick-fix`. M gets a lean PRD and spec. L/XL gets the full flow with an `architecture.md`. The rubric is in [`size-triage.md`](skills/workflow-intake/references/size-triage.md).

## Supported stacks

The plugin detects the stack of each project (from files such as `pom.xml` or `package.json`) and runs every unit with the matching agent. You do not choose it.

| Stack | Detected by | Agent (interactive mode) | Process the unit follows |
|-------|-------------|--------------------------|--------------------------|
| Java / Spring Boot | `pom.xml`, `build.gradle*` | `java:java-developer` | `java:java-feature-development` |
| Node.js / NestJS | `package.json` (+ `nest-cli.json`) | `node:node-developer` | `node:node-feature-development` |
| Next.js | `package.json` + `next.config.*` | `frontend:frontend-developer` | `frontend:nextjs-feature-development` |
| React (SPA) | `package.json` + `src/App.tsx` | `frontend:frontend-developer` | `frontend:react-feature-development` |
| Python | `pyproject.toml`, `Pipfile`, `requirements.txt` | `python:python-developer` | `python:python-feature-development` |
| Angular | `angular.json` | `frontend:frontend-developer` (+ `frontend:angular-expert`) | |
| Ruby, PHP, Go, Rust, .NET | `Gemfile`, `composer.json`, `go.mod`, `Cargo.toml`, `*.csproj` | `programming-skills:software-engineer` | |
| Fullstack / monorepo | one stack per project | `[Backend]` and `[Frontend]` stories can run in parallel | |

**How each mode picks the skills**

- **Interactive mode** follows the harness of your session. The agent runs with the plugins, skills and MCP servers you have installed and enabled in Claude Code (or your CLI). The stack only decides which agent starts, as in the table above.
- **Autonomous mode** uses the stack mapped from the project's language. The headless agents load that stack's skills, plus the ones mapped for each type of task (test, review, security and so on).

**Customizing the autonomous mode.** Run `/workflow-setup` and choose *Factory*. It shows what it detected, lets you map your own plugins, skills and MCP servers to stacks and task types (by words or with a model), and sets the validation group of each project in a monorepo. The result is saved in `.wfactory/resolution.toml`. The same flow is available later through `/workflow-factory` ("map my skills to stacks"). Details in [`docs/workflow-factory.md`](docs/workflow-factory.md#configuring-what-the-agents-load).

A stack with no row in the table runs with `programming-skills:software-engineer`. To fix the stack or the test command of one project, edit the `## Projects` table in the feature's `codebase-analysis.md`. It wins over detection in both modes.

## What gets created

```
.specs/
├── features/<YYYY-MM-DD>-<feature-name>/
│   ├── prd.md                    what and why
│   ├── spec.md                   how the system behaves
│   ├── plan.md                   enablers and stories
│   ├── implementation-status.md  progress per unit
│   └── artifacts/<stack>/<slug>/ one folder per unit
└── fixes/<YYYY-MM-DD>-<fix-name>.md    mini-spec from quick-fix
```

Interactive mode never commits. You decide what to version. The factory commits on its own branches and opens a pull request.

The full list of files, their ids and owners is in [`docs/files.md`](docs/files.md).

## Agent `factory-conductor` and the `wfc` launcher

**Goal:** run and follow the factory for several projects from one terminal, started from any directory.

```bash
wfc                                  # tmux session with the conductor in the first pane
wfactory chat                        # the same, from the factory command
wfc --dashboard                      # the conductor (tab `conductor`) and the dashboard (tab `dashboard`)
wfc dashboard                        # open the dashboard in a tmux tab named `dashboard`
```

Say what you want ("explore this idea in `~/projects/shop`", "run the export feature", "where did we stop?"). The conductor finds the project and the feature folder (a path you give, or the factory registry), runs `wfactory` there, relays questions and gates, and never approves for you.

- **Discovery:** it saves your idea in `source.md` (`wfc idea`, byte for byte, from the clipboard, a file or stdin), registers the feature on the dashboard in `discovery` (PRD, Spec or Plan, from the documents) and opens a pane running a real `claude` session in the project (`wfc pane`) with `/workflow-explore-idea`. You answer the interview there. The first time in a new directory Claude Code asks whether to trust the folder; only you can answer. When `prd.md` shows up with `status: draft`, the conductor offers the next step: the factory, or the skills by hand in the same pane.
- **Dashboard:** `wfc --dashboard` starts the conductor and opens `wfactory dashboard` in a second tmux tab named `dashboard` without taking the focus (the first tab is named `conductor`); `wfc dashboard` opens it from inside tmux at any time. Both accept `--port <n>` (default 8765) and `--open` (open the browser). If the dashboard tab is still alive, it is not started twice. When the dashboard fails to start with `--dashboard`, the conductor starts anyway.
- **What waits for you:** `wfactory inbox` lists the gates, questions and failures of every registered feature and the discovery panes that wait (a permission, a question, the end of a turn). `wfactory summary --all` says where each feature stands.
- **Memory:** it keeps no state of its own. It reads the documents (`status` in the frontmatter), `factory.json` and the registry, plus a local, unversioned `memory.md` per feature, where it writes notes and decisions.
- **Requirements:** `./install_factory.sh` installs `wfc` next to `wfactory`; `wfc` needs `tmux` and `claude`. Without `wfc`, start the agent with `claude --plugin-dir <this plugin> --agent workflow:factory-conductor`.

The rules, the command list and the conventions are in [`agents/factory-conductor.agent.md`](agents/factory-conductor.agent.md).

## Skills

### `/workflow-setup`

**Goal:** prepare a project once, and again whenever you want to change it. It is idempotent: it only updates its own blocks and never overwrites your files.

**How it works:** it asks what to set up (all four are pre-selected), then runs only those parts.
- **Workspace structure:** creates `.specs/features/`, `.specs/fixes/`, `docs/project/` and `docs/business/`, and writes a short block between `<!-- workflow:start -->` and `<!-- workflow:end -->` in `CLAUDE.md` (optionally `AGENTS.md`) that points agents to them.
- **Stacks and agents:** detects the stack of each project, shows the agent that runs it and warns about a missing plugin.
- **Factory (autonomous mode):** checks `uv`, `claude` and `git`, then walks you through what the headless agents load: your own skills and MCP servers per stack and task, and the validation group of each project in a monorepo. The result is `.wfactory/resolution.toml`.
- **Environment check:** reports `python3`, `git`, `tmux`, `uv`, `claude` and `gh`, and what each one unlocks. It installs nothing.

The other skills work without it. They read `docs/project/index.md`, `docs/business/index.md` and `.specs/fixes/` when they exist.

Step by step: [`docs/workflow-setup.md`](docs/workflow-setup.md).

### `/workflow-quick-fix`

**Goal:** fix a small bug or adjustment (up to about 3 files, no contract or schema change) without the full flow.

**How it works:** no PRD, spec, plan or subagents. The agent reproduces the problem, finds the cause, writes a failing test that captures it, applies the smallest fix and runs the tests. It checks that the new test fails before the fix and the suite passes after it. It writes a mini-spec at `.specs/fixes/<date>-<name>.md` when that folder exists, or on request. It escalates to the full flow when the change is not small.

Step by step: [`docs/workflow-quick-fix.md`](docs/workflow-quick-fix.md).

### `/workflow-explore-idea`

**Goal:** turn a raw idea (or an imported Jira issue, file or pasted text) into a mature `prd.md` through an interview that asks only about what is still open.

**How it works:**
- It looks at your docs and the product first, then asks only about the open items of a PRD maturity checklist: problem, users, goals and metrics, solution, user journeys, business rules, validation criteria, constraints, risks and scope.
- Technical detail goes under "Technical Notes" for the spec.
- It saves `.specs/features/<YYYY-MM-DD>-<feature-name>/prd.md` and asks whether to continue.

Step by step: [`docs/workflow-explore-idea.md`](docs/workflow-explore-idea.md). When the idea comes from a Jira issue, a file or pasted text, the skill runs `/workflow-intake` first ([how it works](docs/workflow-intake.md)).

### `/workflow-specify`

**Goal:** turn the PRD into the system's behavior and its test scenarios, grounded in the real codebase.

**How it works:**
- It reads the code and writes `codebase-analysis.md`: stack, projects, reuse candidates and testing patterns.
- It asks only the technical decisions still open: API, data, integrations, NFRs, UI.
- It writes `spec.md`: a use case per journey, contracts, measurable NFRs, and the test scenarios in Given/When/Then. Each scenario has a test-level tag (`[unit]`, `[integration]`, `[e2e]` or `[manual]`). L/XL features also get `architecture.md`.
- It checks that every journey, business rule and validation criterion of the PRD is covered. It never changes code. It waits for your approval.

Step by step: [`docs/workflow-specify.md`](docs/workflow-specify.md).

### `/workflow-plan`

**Goal:** turn the spec into enablers and vertical-slice stories with tasks per layer.

**How it works:**
- It defines the **enablers** (infrastructure prerequisites) and the **stories** (user-facing slices), each with tasks detailed enough for another agent to run.
- Each unit lists the spec scenarios it delivers by id. In a monorepo it also names its project.
- It checks that every scenario, contract and NFR of the spec belongs to exactly one unit. Anything left out goes to a "Not planned" list with a reason.
- It saves `plan.md` as a draft before asking for approval, so you can read it outside the chat.

Step by step: [`docs/workflow-plan.md`](docs/workflow-plan.md).

### `/workflow-implement`

**Goal:** build the approved plan with a specialized agent per stack.

**How it works:**
- Python scripts (no `uv`, no factory) split `plan.md` into units, build each unit's prompt, track progress and check what each agent did.
- The model orchestrates. Enablers run one at a time in dependency order. Then stories run in parallel by dependency tier. Each unit runs its own tests and gates.
- Once all stories are done, one feature-level pass runs the full test suite, the gates and an independent review (`workflow-verify`). It fixes failures for at most 2 rounds. The steps are in [`docs/workflow-verify.md`](docs/workflow-verify.md).
- Optional flags: `--worktree` (an isolated git worktree) and `--monitor` (a live terminal pane per unit).

**Limits:**
- The agents' work is not deterministic. The scripts only check it: a skipped test, a suppressed check, a commit by the agent, or a scenario that no test names.
- It runs in your session. For unattended runs with a branch per unit, use `/workflow-factory`.
- The skill never commits.

Scripts and steps: [`docs/workflow-implement.md`](docs/workflow-implement.md).

#### Example: `--monitor`

`/workflow-implement --worktree --monitor` on a sample feature. The orchestrator is on the left. It opened the monitor pane for `S1` before it spawned the agent, and it relays the agent's progress there. The `python:python-developer` agent is on the right, working inside the worktree.

<img src="img/workflow-implement-monitor-example.png" alt="/workflow-implement --worktree --monitor: orchestrator on the left, the S1 agent on the right" width="1000px" />

To see it on your machine without running agents (needs `tmux` and `python3`; the agent panes are scripted):

```bash
python3 plugins/workflow/factory/scripts/demo_implement.py
```

### `/workflow-factory`

**Goal:** take a feature to a pull request unattended. It starts from an approved plan, a spec or a PRD, and writes the missing spec and plan itself.

**How it works:** the `wfactory` tool (in `factory/`) orchestrates, not the conversation.
- For each unit it makes a git worktree and a branch, runs a headless agent, runs the tests, has a separate agent review the work, and commits the approved unit.
- At the end it merges the branches, runs the suite again and opens the pull request.
- It pauses at gates for you to approve: the spec, the plan and the pull request (autonomy `gated`, the default). The skill relays questions and gates in the chat. At a gate you can also ask for changes in words: the stage edits the document and returns to the same gate (`wfactory revise`, or *Request changes* in the dashboard).
- The gates follow the `status` in the frontmatter of `prd.md`, `spec.md` and `plan.md`, so approving by hand in the file works too.
- It resumes after a failure or a usage limit without losing work.

**Requirements:** Claude Code, `uv` and a git repository. Start it with `/workflow-factory <feature folder>`.

**Follow a run:** open the dashboard in another terminal.

```bash
wfactory dashboard --open   # http://localhost:8765
```

<img src="factory/img/dashboard-example.png" alt="wfactory dashboard" width="1000px" />

The steps, the configuration of what the agents load, branches, usage limits, the dashboard and the comparison with `/workflow-implement` are in [`docs/workflow-factory.md`](docs/workflow-factory.md). The tool is in [`factory/README.md`](factory/README.md).

## More documentation

- [Files and ids](docs/files.md)
- Steps per skill: [`/workflow-setup`](docs/workflow-setup.md), [`/workflow-quick-fix`](docs/workflow-quick-fix.md), [`/workflow-explore-idea`](docs/workflow-explore-idea.md), [`/workflow-intake`](docs/workflow-intake.md), [`/workflow-specify`](docs/workflow-specify.md), [`/workflow-plan`](docs/workflow-plan.md), [`/workflow-implement`](docs/workflow-implement.md), [`/workflow-verify`](docs/workflow-verify.md), [`/workflow-factory`](docs/workflow-factory.md)
- The conductor: [`agents/factory-conductor.agent.md`](agents/factory-conductor.agent.md)
- The factory: [factory README](factory/README.md), [internals](factory/docs/internals.md), [operating guide](factory/docs/operating.md)
- [The workflow as a harness](../../docs/harness.md): how the plugin keeps agent output reliable and where your attention goes
- [Design notes for maintainers](docs/design.md)
