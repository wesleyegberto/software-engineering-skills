<p align="center"><img src="src/workflow_factory/logo.svg" alt="wfactory logo" width="72" height="72"></p>

# workflow-factory

<p align="center">
  <img src="img/banner.svg" alt="The factory starts from a PRD, a spec or a plan; plain code runs the spec, the plan, the units in their own worktrees, the verification and the pull request, and stops at approval gates; you follow the run in the dashboard or with the wfc conductor" width="100%">
</p>

The unattended orchestrator of the `workflow` plugin. It takes a feature from a PRD, a technical spec or an approved plan to a pull request. Headless agents write the missing documents, implement each unit, test it and review it. You approve a few gates on the way. To also do the discovery from the same terminal, start the conductor agent with `wfc` (see the [plugin README](../README.md#agent-factory-conductor-and-the-wfc-launcher)).

The order of the work, the retries, the tests, the merges and the approvals are plain code. Models are called only to write documents, implement units and review them. All state lives in `factory.json`.

> **Claude Code is the only agent CLI available today.** The factory runs on the local `claude` binary through the Claude Agent SDK, so your logged-in subscription is used. The `/workflow-factory` skill is specific to Claude Code. The orchestrator itself is CLI-neutral, and other CLIs plug in as adapters ([Agent CLIs](docs/internals.md#agent-clis)). On Codex, Cursor, Antigravity or another host, use `/workflow-implement`. The documents are the same, so the factory can pick them up later from a machine with Claude Code.

## Quick start

**Before you start.** You need:
- [uv](https://docs.astral.sh/uv/) (it provides Python 3.11+ when the system has none);
- Claude Code, installed and logged in (`claude`);
- a git repository with at least one commit (without one, the factory runs with `--no-commit`: no branches, commits or pull request);
- the GitHub CLI (`gh`), logged in, for the pull request.

The `workflow` plugin must be installed ([plugin README](../README.md#install-and-requirements)). The `/workflow-factory` skill needs nothing else: it runs the copy of the factory shipped with the plugin.

**Run a feature.**

1. Write the documents with the plugin's skills. You can stop after any step and let the factory write the rest.

   ```
   /workflow-explore-idea  Let users export their orders as CSV     → prd.md
   /workflow-specify       2026-10-27-export-orders                 → spec.md
   /workflow-plan          2026-10-27-export-orders                 → plan.md
   ```

2. Start the factory on the feature folder:

   ```
   /workflow-factory 2026-10-27-export-orders
   ```

3. The skill asks how to run (autonomy, pull request, isolation, test suites), starts the factory in the background and relays questions and gates to you in the chat. Review each document it asks about, approve it and the run goes on. At the end it reports the pull request.

A gate is a pause where the factory waits for you. The gate reads the `status` in the frontmatter of the document (`draft`, then `approved`): `wfactory approve` writes it, and so does a hand edit. To ask for changes instead, use `wfactory revise` (or *Request changes* in the dashboard): the stage edits the document and comes back to the gate. With the default autonomy (`gated`) it stops for the PRD (when the tool wrote it), the spec, the plan, the final verification and the pull request.

**Following a run.** Open the [dashboard](#watching-a-run) in another terminal. To try it before you run anything, use [sample data](#try-it-without-agents).

**From a terminal, without the skill.** Install the command once, from the root of this repository, then use `wfactory` in any project:

```bash
./install_factory.sh   # checks the requirements, then puts wfactory on the PATH
wfactory init .specs/features/2026-10-27-export-orders
wfactory run  .specs/features/2026-10-27-export-orders
```

The script runs `uv tool install --editable`, so `wfactory` lands on the PATH (`~/.local/bin`) and changes to this folder apply without reinstalling. If `~/.local/bin` is not on the PATH, it tells you to run `uv tool update-shell`. Uninstall with `uv tool uninstall workflow-factory`. To work on the factory itself, run `uv sync` in this folder and use `uv run wfactory ...`. The full list of commands for each run is in [Terminal examples](docs/terminal-examples.md).

## Documentation

| Document | Read it to |
|---|---|
| This README | Start a feature, follow a run and pick the options you need most |
| [Terminal examples](docs/terminal-examples.md) | Copy-and-paste examples to run every kind of run from the terminal, with `wfactory` only |
| [Write the input by hand](docs/inputs.md) | Start from a `prd.md`, `spec.md` or `plan.md` you wrote yourself |
| [Configure the factory](docs/configuration.md) | Choose the skills, plugins and MCP servers the agents load, and see what `init` keeps out of git |
| [Options](docs/options.md) | Choose autonomy, isolation (worktrees, in place or none), tests, models and the pull request; every `init` flag and `policy` field |
| [Operating a run](docs/operating.md) | Handle states, retries, usage limits, `attention`, single units and cleanup; command reference and dashboard options |
| [Internals](docs/internals.md) | See how branches and documents are kept, the files written and what each step takes in and leaves behind; code layout and tests |

## Choose your starting point

The factory works on a feature folder under `.specs/features/<folder>/`. It starts from the latest document it finds.

| The folder has | The factory starts at | It writes |
|---|---|---|
| `prd.md` or `source.md` | the readiness check of the PRD (it asks if the PRD is immature) | `spec.md`, `plan.md`, then the code |
| `spec.md` | the plan | `plan.md`, then the code |
| `plan.md` | the units | the code |

You can write these files with the `workflow-*` skills (the quick start above) or by hand: see [Write the input by hand](docs/inputs.md).

## What it changes in your repository

- **Branches.** On the default branch, `init` creates and checks out `feature/<folder>` and commits the documents there. Each unit runs in its own git worktree and branch (`factory/<feature>/<unit>`). The units are merged into an integration branch, and the pull request carries documents and code into the default branch. See [Branches and documents](docs/internals.md#branches-and-documents).
- **`.gitignore`.** `init` adds a marked block that keeps the factory folder (`.wfactory/`) and the run state out of git. The feature documents stay versioned. Details in [Configure the factory](docs/configuration.md#what-init-keeps-out-of-git-and-where).
- **Your checkout.** With worktrees (the default) your checkout stays untouched. With `--no-worktree` and `--no-commit` the agents work in it, so leave it alone during the run.
- **No sandbox.** The implementer runs shell commands with your permissions. It is told to stay in its workspace, and commit, publish, `gh` and `sudo` are denied.

## Try it without agents

To see the board and a simulated run without spending any agent time, generate sample features and open the dashboard on them (from this folder):

```bash
uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live
WFACTORY_STATE_DIR=/tmp/wf-demo/state uv run wfactory dashboard --open
```

It writes only inside `--dir`, including its own registry, so your real one is never touched. With `--live` it keeps one unit running and appends to its trace every 2 seconds, as an agent would. Ctrl+C stops it. The unit then stays `running` with no live process, and the board shows `process dead`, as after a crash.

## How a run works

These terms appear in the diagram and in the rest of the docs:

| Term | Meaning |
|---|---|
| Feature | What you want to develop. One folder in `.specs/features/` |
| Unit | One part of the plan: an enabler (a technical prerequisite) or a story (a slice of user-facing behavior). One agent builds one unit |
| Stage | A step that writes a document: readiness check, spec, plan |
| Gate | A pause where the factory waits for your approval |
| Worktree | A second checkout of the repository on its own branch, so a unit's work stays isolated |
| Integration branch | The branch where the approved units are merged before the pull request |

<p align="center">
  <img src="img/how-a-run-works.svg" alt="How a run works. Phase 1, prepare the documents you do not have: check the PRD, write the spec, approve the spec, write the plan, approve the plan. Phase 2, build each unit in dependency order: implement, run the tests, review, commit, going back to implement when the tests fail or the review asks for changes. Phase 3, deliver: merge the units and run the full suite, verify against the PRD and the spec, approve the verification, approve the pull request, then publish and open the pull request." width="100%">
</p>

Questions from the readiness check, the spec and the plan stop the run until you answer. With `--autonomy supervised` there is one more gate after each unit, and with `full` there are none.

`wfactory init` looks at the feature folder and decides where to start. `wfactory run` then takes the feature as far as it can and stops with one of these results (the exit code is the same for every command that runs the pipeline):

| Result | Exit code | Meaning | What to do next |
|--------|-----------|---------|-----------------|
| `complete` | 0 | Everything the policy allows is done | Review the pull request or the integration branch |
| `gate` | 4 | A gate is waiting for approval | Review, then `wfactory approve` (or `wfactory revise` to ask for changes, or `wfactory review` to pick interactively), then `wfactory run` again |
| `attention` | 1 | A stage or unit needs a person | `wfactory answer`, fix the cause, or `wfactory reset`; then `wfactory run` again |
| `rate_limit` | 5 | The account's 5-hour or weekly usage limit was reached | With `/workflow-factory`, nothing: it resumes after the reset. In a terminal, `wfactory run` again after the time in the message (see [Usage limits](docs/operating.md#usage-limits-pause-and-resume)) |
| — | 2 | Usage or precondition error (bad option, missing file, unit not runnable, ...) | Read the `error:` line, fix it, run again |
| — | 130 | Interrupted (Ctrl+C) | What was running is marked `failed`; `wfactory run` again |

`wfactory run` is always safe to repeat: it resumes from `factory.json` and never redoes a finished stage or unit. Only one scheduler runs a feature at a time: `run`, `run-unit` and `answer --then-run` refuse to start while another live `wfactory` process runs it (the dashboard's *Resume run* checks the same). Answering a single unit is allowed while a run goes on.

How a stage or unit ends, the retries and the usage limits are in [Operating a run](docs/operating.md#operating-a-run); each step, with what it takes in and leaves behind, in [Internals](docs/internals.md).

## Watching a run

You can follow running agents live, inspect generated Markdown documents, approve gates, and send answers from a browser:

```bash
wfactory dashboard --open              # opens http://localhost:8765
wfactory dashboard --scan ~/projects   # registers all features across projects
```

<img src="img/dashboard-example.png" alt="wfactory dashboard" width="1000px" />

To see this board without spending agent time, run the dashboard with simulated data: [Try it without agents](#try-it-without-agents). For the options, the registry and the security rules, see [Dashboard options](docs/operating.md#dashboard-options).

- **What you can see:** Swimlanes per feature, cards for each stage and unit, live agent terminal traces (*▤ Live trace* on a running card, or *⤢ Full screen* in the drawer, opens the whole trace almost full screen like a terminal: it follows the output until you scroll up, with one tab per agent), test logs, cost metrics (hover a card's cost for where it went; hover the lane's total for the whole development: by kind of run across every unit and stage, and the feature verification), and an integrated Markdown reader for all feature docs (`prd.md`, `spec.md`, `architecture.md`, `plan.md`, `implementation-status.md`, unit artifacts).
- **What you can do:** One-click approvals (*Approve spec/plan/PR*), answering agent questions in a pop-up with one field per question (*✍ Answer*; the text stays in the browser until you send it), asking for changes at a gate (*✎ Request changes*) and resuming runs (*▶ Resume run*) without switching back to the CLI.
- **Answering and reviewing at the discovery gates (PRD, spec, plan):** the pop-up of *✍ Answer* and of *✎ Request changes* opens with the stage document beside the form, with the tree of the feature's documents to click through, so you read and answer together. Hover a line of the document and click the **+** to comment on it, as in a pull request review (paragraphs, headings, list items, table rows, code blocks). The line comments stay in your browser until you send; they go to the agent quoted with their line (`spec.md, line 12: > the line / your comment`), together with the answers or the general text. You can also comment while you read the document in *Docs*; the button there says what sending does:

  | Button in *Docs* | When | What it does |
  |---|---|---|
  | *✎ Request changes (n)* | The stage waits at its gate, and the factory wrote the document | Sends the review; the stage edits the document |
  | *✍ Answer (n)* | The stage waits for your answers | Opens the answers with your line comments attached |
  | *📋 Copy review (n)* | The document is still `draft` and none of the above applies, for example a PRD you wrote yourself | Copies the review to the clipboard, to paste in the session where you work on the document |

- **Try it with sample data:** Run `uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live`, then open `WFACTORY_STATE_DIR=/tmp/wf-demo/state uv run wfactory dashboard --open` (see [Try it without agents](#try-it-without-agents)).

### Board columns

Each swimlane is one feature. Its cards appear in this order: the stages (*PRD readiness*, *Spec*, *Plan*), then the plan's units (enablers and stories), then *Integration and pull request*. The column shows each card's state:

| Column | Meaning | When a card lands here |
|---|---|---|
| **Backlog** | Dependencies not done yet | A pending unit with an unfinished dependency in `depends_on`, a stage whose previous stage is still open, or the PR card while a unit is not done. |
| **Ready** | The next run can start it | A pending card whose dependencies are all done. |
| **Running** | In progress | The card's status is `running`. If no process is running, the card gets the `stale` flag (probably a crash) and suggests `wfactory reset <id>`. |
| **Waiting for you** | A question or an approval gate | The agent asked questions (`wfactory answer <id> "<answers>"`), or a gate is pending: spec or plan is ready, or the branch is ready for the PR (`wfactory approve <spec\|plan\|pr>`). |
| **Blocked** | The criteria, test suite or review did not pass | An acceptance criterion is unmet, the test suite fails, or the review has blocking findings. |
| **Failed** | Agent error, timeout or git failure | A technical failure, not a quality one. |
| **Done** | Finished | The card's status is `done`. A stage whose document you provided up front lands here with the `provided` flag. |

On **Blocked** and **Failed** cards, a flag says what to do next. `retry` means attempts are left and the next `wfactory run` tries again. `exhausted` means `max_attempts` was reached and the card needs `wfactory reset <id>`.

## Options at a glance

Every choice is made when the run is created (`wfactory init`, which the skill runs after asking you) and stored in `factory.json`. With `/workflow-factory`, say it in the request ("run it unattended, without the pull request") or answer the questions it asks. The most common ones:

| I want to... | The skill passes |
|---|---|
| Stop to review the spec, the plan and before the PR (default) | `--autonomy gated` |
| Run unattended all the way to the pull request | `--autonomy full` |
| Also stop after every unit | `--autonomy supervised` |
| Stop at the branch, without publishing or opening a PR | `--no-pr` |
| Implement several independent units at the same time | `--parallel <n>` (worktrees only) |
| Run on my local branch, without worktrees | `--no-worktree` |
| Leave the git history to me (nothing is committed) | `--no-commit` |
| The project has no git repository | `--git-init` (or nothing: it runs as `--no-commit`) |
| Let the plan continue the spec's agent session (when I approve the spec quickly) | `--stage-context chain` |
| Ask the Claude CLI for a 1-hour prompt cache for the agents | `--cache-ttl 1h` |
| Use a test command other than the detected one | `--test-command "<cmd>"` |
| Run the end-to-end suite at the end | `--e2e-command "<cmd>"` |

Everything else (`--no-tests`, `--model`, `--base`, `--wfactory-dir`, `--no-gitignore`, and editing `policy` after `init`) is in [Options](docs/options.md). To choose the skills, plugins and MCP servers the agents load, see [Configure the factory](docs/configuration.md).

## Usage scenarios

Each scenario shows what you ask `/workflow-factory` and the flags it passes to `wfactory init`. Say the choice in the request or answer the questions the skill asks. To type the commands yourself, see [Terminal examples](docs/terminal-examples.md).

| Scenario | You ask | Flags |
|---|---|---|
| **1. Full lifecycle, from a PRD** | `/workflow-factory <folder>` on a folder with `prd.md` (or `source.md`) | default (`--autonomy gated`). It stops for you at the gates readiness (from `source.md`), spec, plan, verify and pr, and you approve each in the chat |
| **2. From an approved plan** | `/workflow-factory <folder>` on a folder with `plan.md`, "two units at a time" | `--parallel 2`. It skips the earlier stages and starts at the units |
| **3. Unattended** | "run it with no stops" | `--autonomy full`; add `--no-pr` to stop at the integration branch |
| **4. Supervised** | "stop after each unit" | `--autonomy supervised`. After each unit (or parallel batch) you inspect its commit and branch, then continue |
| **5. On my branch, no worktrees** | "run it on my current branch" | `--no-worktree` (`--in-place` is the same). Check out the branch first and commit or stash your changes. One commit per unit on that branch, and the PR goes from it. A unit starts only on a clean checkout, otherwise the run stops with `attention` ([Isolation](docs/options.md#isolation-worktrees-the-current-branch-or-no-commits)) |
| **6. A monorepo** | `/workflow-factory <folder>` | see below |

### A monorepo, one project per folder

The factory finds the **projects** of the repository (the root and, when the root has no build file of its own or only groups workspaces, every folder below it, up to 3 levels) and runs each unit in its own project:

| Where | What is recorded |
|---|---|
| `codebase-analysis.md`, `## Projects` table (written by `/workflow-specify`) | `Folder`, `Stack`, `Test command`, `Touched` of every project; what it declares wins over the detection of the same folder |
| `plan.md`, `**Project:** apps/api` on each unit (`/workflow-plan`; the Breakdown table gets a `Project` column) | the project the unit works in; `**Stack:**` is optional |
| `factory.json` after `init` | `projects` (folder, stack, test command), each unit's `stack` and `project`, and `policy.test_commands` per project |

- **Stacks** are found by their files: `java` (`pom.xml`, `build.gradle*`), `node`, `nextjs`, `react`, `angular` (`angular.json`), `python`, `ruby` (`Gemfile`), `php` (`composer.json`), `go` (`go.mod`), `rust` (`Cargo.toml`) and `dotnet` (`*.csproj`, `*.sln`). The folder names are yours (`backend`, `apps/api`, `services/billing`): the stack comes from the build file, not from the name.
- **Tests** of a project run from its folder (`cd apps/api && ./mvnw test`); the declared test command of the `## Projects` table wins over the detected one.
- **A unit may mark several projects** (`**Project:** apps/web, apps/api`, main first): the agent and the skills come from the main one, and the orchestrator tests and validates each listed project separately. By default a slice that crosses projects is split into one story per project. `init` warns when a unit's tasks name a project it does not declare.
- **Validation group per project:** `validate = [...]` under `[projects."apps/api"]` in `resolution.toml` lists extra checks (lint, types, build) run after the project's tests; a failure sends the unit back to the implementer like a failing test. They are read at `init`: without the file only the tests run.
- **The final verification** reviews by project (`apps/api (java)`, `apps/web (react)`), so two projects of the same stack are reviewed apart, and the dashboard's total cost covers every unit, stage and that verification (hover the lane's cost).
- Angular, Ruby, PHP, Go, Rust and .NET have no `*-feature-development` skill of their own: their units follow `programming-skills:feature-development`, the generic one (orient in the codebase, plan, implement, test, verify, hand off), plus the skills the resolution maps to them (Angular gets `frontend:angular-expert`).

## Limits

- One agent adapter for now: Claude Code (see [Agent CLIs](docs/internals.md#agent-clis)).
- No sandbox: the implementer runs shell commands with the user's permissions. It is told to stay in its workspace, and commit, publish, `gh` and `sudo` are denied. With `--no-worktree` and `--no-commit` that workspace is your checkout: leave it alone during the run.
- The integration step has no agent: a merge conflict or a failing suite on the integrated branch is reported for a person to fix.
- Parallel units need worktrees and share the subscription's usage limit and may be slowed by rate limits.
- The agents have no MCP servers unless the resolution lists them ([Configure the factory](docs/configuration.md)), so by default they cannot reach Jira or other connectors; import the issue with `/workflow-intake` first.
- With worktrees, unit worktrees and branches are removed after the integration; the integration's stay until `wfactory clean` is run.
