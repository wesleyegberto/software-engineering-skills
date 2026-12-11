# workflow-factory

Deterministic orchestrator for the `workflow` plugin. It takes a feature from a PRD (or from a technical spec, or from an approved plan) to a pull request, keeps all state in `factory.json`, and drives headless agents through an adapter per agent CLI (see [Agent CLIs](docs/internals.md#agent-clis)). Claude Code is the adapter available today: it runs on the local `claude` binary, through the Claude Agent SDK, so the logged-in subscription is used.

The order of the work, the retries, the tests, the merges and the approvals are plain code. Models are called only to write documents, implement units and review them.

> **Claude Code is the only agent CLI available today.** The factory needs Claude Code installed and logged in (`claude`), whatever tool you use to write the documents; the `/workflow-factory` skill is specific to Claude Code. The orchestrator itself is CLI-neutral and other CLIs plug in as adapters. On Codex, Cursor, Antigravity or another host, use `/workflow-implement`, which runs on any supported CLI. The PRD, spec and plan written there are the same documents, so the factory can pick them up later from a machine with Claude Code.

## Documentation

| Document | Read it to |
|---|---|
| This README | Install the factory, start a feature and run the common cases |
| [Options](docs/options.md) | Choose autonomy, isolation (worktrees, in place or none), tests, models and the pull request; every `init` flag and `policy` field |
| [Operating a run](docs/operating.md) | Handle states, retries, usage limits, `attention`, single units and cleanup; command reference and dashboard options |
| [Internals](docs/internals.md) | See how branches and documents are kept, the files written and what each step takes in and leaves behind; code layout and tests |

## Getting started

### Requirements & Install

- **Requirements:** [uv](https://docs.astral.sh/uv/) (it provides Python 3.11+ when the system has none), Claude Code installed and authenticated (`claude`), a git repository with at least one commit (except with `--no-worktree`, which also runs outside git). GitHub CLI (`gh`) if opening PRs.
- **Install:** from the root of this repository,
  ```bash
  ./install_factory.sh
  ```
  It checks the requirements, then runs `uv tool install --editable` so `wfactory` lands on the PATH (`~/.local/bin`) and works from any project root, in any shell. The install is editable: changes to this folder apply without reinstalling; run the script again after a dependency change. If `~/.local/bin` is not on the PATH, it tells you to run `uv tool update-shell`. Uninstall with `uv tool uninstall workflow-factory`.

  To work on the factory itself, `uv sync` in this folder and run `uv run wfactory ...`. The `/workflow-factory` skill does not need either: it runs the copy of the factory shipped with the plugin through `uv run --project`.

The factory operates on a feature folder under `.specs/features/<folder>/`. It detects what is in the folder and begins execution from the latest available input: `plan.md`, `spec.md`, or `prd.md` (or `source.md`).

The documents are versioned with the code: on the project's default branch, `init` creates and checks out `feature/<folder>`, commits the documents there, and the pull request carries them with the code. See [Branches and documents](docs/internals.md#branches-and-documents).

---

### Option 1: Generating inputs with `workflow-*` skills

If you are using Claude Code with the `workflow` plugin installed:

1. **PRD:** Run `/workflow-explore-idea` to turn a raw idea — or a Jira issue, file or pasted notes, imported through `/workflow-intake` — into `prd.md`: journeys, business rules and validation criteria.
2. **Spec:** Run `/workflow-specify` to analyze the codebase and write `spec.md` (use cases, Given/When/Then test scenarios tagged by test level, contracts, NFRs) and, for large features, `architecture.md`.
3. **Plan:** Run `/workflow-plan` to create `plan.md` with enablers, stories, dependencies and the spec scenarios each unit delivers.

   You can stop after any of these steps and let the factory write the rest.
4. **Run with the factory:**
   - **In Claude Code:** Run `/workflow-factory <folder>` — it calls `wfactory` in the background, relays questions and gates to you in the chat, and reports results.
   - **In your terminal:**
     ```bash
     wfactory init .specs/features/2026-10-27-export-orders
     wfactory run .specs/features/2026-10-27-export-orders
     ```

---

### Option 2: Starting from manually generated files (any AI)

You can use the factory without the `workflow-*` skills by creating the feature folder and writing an input file with any AI (ChatGPT, Claude, Gemini, DeepSeek) or by hand:

1. **Create the feature folder:**
   ```bash
   mkdir -p .specs/features/2026-10-27-export-orders
   ```
2. **Add any ONE of the following files:**
   - **`prd.md` (product: what and why):** problem, users, high-level journeys, business rules and validation criteria (template: `skills/workflow-intake/references/prd-template.md`). A `source.md` with the raw request works too.
     > The factory starts at stage **A. Readiness**, assesses the PRD (asks questions if immature), writes `spec.md` (and `architecture.md` for large features), creates `plan.md`, and then implements.
   - **`spec.md` (technical: how the system behaves):** use cases, Given/When/Then test scenarios `SC-n` with a test-level tag, contracts and NFRs (template: `skills/workflow-specify/references/spec-template.md`).
     > The factory skips readiness and spec, writes `plan.md`, and then implements. The factory recognizes the spec by its scenarios (`- **SC-n — <title>**`): a `spec.md` without them (the product document of earlier versions, or a hand-written one) is treated as a product document, so the factory starts at readiness and the spec stage writes the technical spec.
   - **`plan.md` (Direct execution):** Contains structured units using headings:
     ```markdown
     ## Enabler 1: Database Migration
     ### Acceptance Criteria
     - [ ] **E1-AC1 — Migration applies cleanly** `[integration]`

     ## Story 1: Export Orders to CSV
     **Depends on:** Enabler 1
     ### Acceptance Criteria
     - [ ] **SC-1**
     - [ ] **SC-2**
     ```
     A criterion is the id of a scenario of `spec.md` (its title, tag and Given/When/Then live there), or, for an enabler with no scenario, its own one-line criterion with an id and a test-level tag (`[unit]`, `[integration]`, `[e2e]`, `[manual]`). The implementer writes a test per `[unit]`/`[integration]` scenario with its id; the reviewer checks each id against its test. Without a `spec.md`, write the criteria inline (`S1-AC1` with Given/When/Then) or as plain `- [ ] <criterion>` bullets: older plans still work.
     > The factory starts directly at stage **D. Units** and implements immediately.
3. **Initialize and run:**
   ```bash
   wfactory init .specs/features/2026-10-27-export-orders
   wfactory run .specs/features/2026-10-27-export-orders
   ```

---

### Visual Monitoring: Web Dashboard

You can follow running agents live, inspect generated Markdown documents, approve gates, and send answers from a browser:

```bash
wfactory dashboard --open              # opens http://localhost:8765
wfactory dashboard --scan ~/projects   # registers all features across projects
```

<img src="img/dashboard-example.png" alt="wfactory dashboard" width="1000px" />

- **What you can see:** Swimlanes per feature, cards for each stage and unit, live agent terminal traces, test logs, cost metrics (hover a card's cost for where it went; hover the lane's total for the whole development: by kind of run across every unit and stage, and the feature verification), and an integrated Markdown reader for all feature docs (`prd.md`, `spec.md`, `architecture.md`, `plan.md`, `implementation-status.md`, unit artifacts).
- **What you can do:** One-click approvals (*Approve spec/plan/PR*), answering agent questions directly in the browser form (*✍ Answer*), and resuming runs (*▶ Resume run*) without switching back to the CLI.
- **Try it with sample data:** Run `uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live`, then open `WFACTORY_STATE_DIR=/tmp/wf-demo/state uv run wfactory dashboard --open`.

#### Board columns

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

## Flow overview

```mermaid
flowchart TD
    subgraph Inputs["Starting points"]
        PRD["prd.md\nor\nsource.md"]
        SPEC["spec.md"]
        PLAN["plan.md"]
    end

    subgraph Stages["Specification & Planning"]
        A["A. Readiness\nCheck"] -->|questions| ANS["wfactory answer"]
        ANS --> A
        A --> B["B. Spec Stage"]
        B --> G_SPEC{"[gate spec]"}
        G_SPEC --> C["C. Plan Stage"]
        C --> G_PLAN{"[gate plan]"}
    end

    subgraph Units["D. Unit Execution (in parallel / dependency order)"]
        D1["1. Preconditions\n&\nWorkspace"] --> D2["2. Implementer\nAgent"]
        D2 --> D3["3. Handoff\nCheck"]
        D3 --> D4["4. Test Suite"]
        D4 -->|fails| D2
        D4 -->|passes| D5["5. Reviewer\nAgent"]
        D5 -->|changes\nrequested| D2
        D5 -->|approved| D6["6. Commit"]
    end

    subgraph Delivery["Integration & Delivery"]
        G_UNIT{"[gate unit]"}
        E["E. Integration\nBranch &\nFull Suite"]
        G_PR{"[gate pr]"}
        F["F. Publish &\nOpen PR"]
    end

    PRD --> A
    SPEC --> C
    PLAN --> D1
    G_PLAN --> D1
    D6 --> G_UNIT
    G_UNIT --> E
    E --> G_PR
    G_PR --> F
```

`wfactory init` looks at the feature folder and decides where to start. `wfactory run` then takes the feature as far as it can and stops with one of these results (the exit code is the same for every command that runs the pipeline):

| Result | Exit code | Meaning | What to do next |
|--------|-----------|---------|-----------------|
| `complete` | 0 | Everything the policy allows is done | Review the pull request or the integration branch |
| `gate` | 4 | A gate is waiting for approval | Review, `wfactory approve`, then `wfactory run` again |
| `attention` | 1 | A stage or unit needs a person | `wfactory answer`, fix the cause, or `wfactory reset`; then `wfactory run` again |
| `rate_limit` | 5 | The account's 5-hour or weekly usage limit was reached | With `/workflow-factory`, nothing: it resumes after the reset. In a terminal, `wfactory run` again after the time in the message (see [Usage limits](docs/operating.md#usage-limits-pause-and-resume)) |
| — | 2 | Usage or precondition error (bad option, missing file, unit not runnable, ...) | Read the `error:` line, fix it, run again |
| — | 130 | Interrupted (Ctrl+C) | What was running is marked `failed`; `wfactory run` again |

`wfactory run` is always safe to repeat: it resumes from `factory.json` and never redoes a finished stage or unit. Only one scheduler runs a feature at a time: `run`, `run-unit` and `answer --then-run` refuse to start while another live `wfactory` process runs it (the dashboard's *Resume run* checks the same). Answering a single unit is allowed while a run goes on.

How a stage or unit ends, the retries and the usage limits are in [Operating a run](docs/operating.md#operating-a-run); each step, with what it takes in and leaves behind, in [Internals](docs/internals.md).

## Options at a glance

Every choice is made once, at `wfactory init`, and stored in `factory.json`. The most common ones:

| I want to... | Use |
|---|---|
| Stop to review the spec, the plan and before the PR (default) | `--autonomy gated` |
| Run unattended all the way to the pull request | `--autonomy full` |
| Also stop after every unit | `--autonomy supervised` |
| Stop at the branch, without publishing or opening a PR | `--no-pr` |
| Implement several independent units at the same time | `--parallel <n>` (worktrees only) |
| Run on my local branch, without worktrees | `--in-place` |
| Run without git branches or commits (or outside git) | `--no-worktree` |
| Use a test command other than the detected one | `--test-command "<cmd>"` |
| Run the end-to-end suite at the end | `--e2e-command "<cmd>"` |
| Skip the test step | `--no-tests` |
| Use another model for a role | `--model <role>=<model>` |
| Open the PR against a branch other than the default | `--base <branch>` |
| Configure what the agents load, by stack, task and project | `wfactory resolve show\|init\|suggest` (see [scenario 7](#7-skills-plugins-and-mcp-servers-by-stack-and-task-wfactory-resolve)) |
| Turn that resolution off | `--no-resolution` (or `enabled = false` in `resolution.toml`) |
| Move the factory's folder (`.wfactory`) | `--wfactory-dir <dir>` or `$WFACTORY_DIR` |
| Keep the factory's folders out of the project's `.gitignore` | `--no-gitignore` |
| Change an option after `init` | Edit `policy` in `factory.json` (see [Policy](docs/options.md#policy-factoryjson)) |

Each option in detail, with every `init` flag and `policy` field: [Options](docs/options.md).

## Usage scenarios

Typical runs, from the starting document to the pull request. `F` is the feature folder.

### 1. Full lifecycle from PRD to pull request

When starting from `prd.md` (or `source.md`), the factory takes the feature through the readiness check of the PRD, the spec, planning, unit implementations, integration, and pull request creation:

```bash
F=.specs/features/2026-10-27-export-orders      # contains prd.md

wfactory init $F                 # default autonomy: gated
wfactory run $F                  # readiness check, then spec stage -> stops at gate spec
                                 # (from source.md: stops first at gate readiness, to review prd.md)
wfactory approve $F spec         # after reviewing spec.md (and architecture.md)
wfactory run $F                  # plan stage                      -> stops at gate plan
wfactory approve $F plan         # after reviewing plan.md
wfactory run $F                  # unit execution, then integration -> stops at gate pr
wfactory approve $F pr
wfactory run $F                  # publishes branch and opens pull request
```

Each `run` prints the status table and a concluding line, for example:

```
result: gate — gate plan: review plan.md and approve it with `wfactory approve <folder> plan`
```

### 2. From an approved plan

When the folder already has an approved `plan.md` (generated via `/workflow-plan` or manually created with an AI), the factory skips earlier stages and begins directly at the units:

```bash
wfactory init $F --parallel 2
wfactory run $F
wfactory approve $F pr && wfactory run $F
```

### 3. Unattended execution (`--autonomy full`)

Runs without stopping at any gates through to the pull request (or stops at the integration branch when combined with `--no-pr`):

```bash
wfactory init $F --autonomy full          # runs unattended to the pull request
wfactory init $F --autonomy full --no-pr  # stops at the integration branch
```

### 4. Supervised execution (`--autonomy supervised`)

Stops for human review after each unit (or each parallel batch of units) in addition to `spec`, `plan`, and `pr` gates:

```bash
wfactory init $F --autonomy supervised
wfactory run $F
# After inspecting the unit's commit/branch, run again to continue:
wfactory run $F
```

### 5. On the local branch, without worktrees (`--in-place`)

Check out the branch you want the work on (or stay on the default branch: `init` then creates `feature/<folder>`), commit or stash your changes, and leave the checkout alone while it runs:

```bash
git switch my-feature-branch
wfactory init $F --in-place
wfactory run $F                  # one commit per unit on my-feature-branch; the PR goes from it
```

A unit only starts on a clean checkout; otherwise `run` stops with `attention` and lists the files. See [Isolation](docs/options.md#isolation-worktrees-in-place-or-none).

### 6. A monorepo, one project per folder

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

### 7. Skills, plugins and MCP servers by stack and task (`wfactory resolve`)

In the default `--context lean`, each agent loads only what its stack, task and project need, picked from `<wfactory_dir>/resolution.toml`. The `/workflow-factory` skill walks through it (its `references/resolve.md`); from a terminal:

```bash
wfactory resolve show [stack]                       # the effective mapping
wfactory resolve suggest [--classify] [--apply]     # skills and MCP servers of yours that fit a stack, as a table
wfactory resolve init [--with-suggestions|--classify]   # write the file to edit
```

- **Kinds of task**, `[kinds.<name>]` in the file (change them or add your own, like `[kinds.compliance]` with `tags = ["compliance"]`):

  | Kind | Loaded for |
  |---|---|
  | `architecture`, `planning`, `document` | the planner (and the analyst, for `document`) |
  | `implement`, `test` | the implementer |
  | `review`, `security`, `performance` | the reviewer and the final verification |
  | `data`, `sql`, `nosql`, `devops`, `ai`, `big-data`, `mobile`, `ux`, `api`, `messaging`, `observability`, `cloud`, `e2e` | only the units whose tasks carry the tag (`**[SQL]**`, `**[MongoDB]**`, `**[Infra]**`, `**[AI]**`...) |

  Each kind has `roles` (agents that always load it), `tags` (task tags in `plan.md` that make the implementer load it), `words` (to match skills in `suggest`) and a `description` (what `--classify` reads). `[common]`, `[stacks.<key>]` and `[projects."<folder>"]` list the skills of each kind, `mcp` servers and extra `plugins`.
- **Without the file**, nothing is fixed: the defaults (the stack profile, plus common `programming-skills`, `architecture` and `docs` skills) are extended on every run with the skills of yours (`~/.claude/skills`, `.claude/skills`) and the installed plugins' whose descriptions match a stack. A skill of yours that fits a tag-gated kind is added to it with no stack needed. **With the file** the mapping is exactly what it says (entries you leave out keep their default).
- **`--classify`** replaces the word matching: a cheap model (default `claude-haiku-5-5`, `--model` to change), with no tools, reads the name and description of each skill (and the name, transport and command or host of each MCP server, never `env`, headers or argument values) and returns the stacks, kinds and, in a monorepo, projects it fits. It costs a few cents and writes nothing until `init --classify` or `suggest --classify --apply`. `[keywords]` in the file adds words, in any language, for the matching without a model.
- **MCP servers** (`mcp = ["name"]`, from `~/.claude.json` or `.mcp.json`) are off unless listed, and are never enabled by the run without a file: they run commands. One mapped to a kind loads only with that kind.
- **`enabled = false`** turns the resolution off (`--no-resolution` does it for one factory); `restrict_skills = true` also hides every skill not listed.
- **Installed plugins** (`~/.claude/plugins/installed_plugins.json`) are part of the catalog as `plugin:skill`; one with the name of a plugin of this repository is ignored.

### 8. What `init` keeps out of git, and where

`init` adds a marked block to the project's `.gitignore` (`# >>> wfactory (generated: not versioned)`): the **whole factory folder** (`/.wfactory/`, or your `wfactory_dir`: worktrees, links to your skills, `resolution.toml`), the worktrees when `worktrees_dir` is elsewhere in the project, and, for every feature, `factory.json`, `.factory.*`, `*.tmp`, `implementation-status.md` and `artifacts/`. The feature documents stay versioned. It commits that file alone on the feature branch, rewrites only its own block, leaves the file alone when it has uncommitted changes of yours, and is turned off with `--no-gitignore` (the paths stay excluded locally in `.git/info/exclude`). Because the folder is ignored as a whole, `resolution.toml` is local to each clone; to share it, ignore `/.wfactory/*` and un-ignore the file (`!/.wfactory/resolution.toml`). `/workflow-setup` adds the folder to the `.gitignore` before the first run.

The folder is `.wfactory` unless you set `--wfactory-dir <dir>` or `$WFACTORY_DIR` (also honored by `wfactory resolve`).

## Limits

- One agent adapter for now: Claude Code (see [Agent CLIs](docs/internals.md#agent-clis)).
- No sandbox: the implementer runs shell commands with the user's permissions. It is told to stay in its workspace, and commit, publish, `gh` and `sudo` are denied. In place and with `--no-worktree` that workspace is your checkout: leave it alone during the run.
- The integration step has no agent: a merge conflict or a failing suite on the integrated branch is reported for a person to fix.
- Parallel units need worktrees and share the subscription's usage limit and may be slowed by rate limits.
- The agents have no MCP servers unless the resolution lists them (scenario 7), so by default they cannot reach Jira or other connectors; import the issue with `/workflow-intake` first.
- With worktrees, unit worktrees and branches are removed after the integration; the integration's stay until `wfactory clean` is run.
