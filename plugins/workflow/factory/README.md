# workflow-factory

Deterministic orchestrator for the `workflow` plugin. It takes a feature from a specification (or from a PRD, or from an approved plan) to a pull request, keeps all state in `factory.json`, and drives headless Claude Code agents through the Claude Agent SDK. The agents run on the local `claude` binary, so the logged-in subscription is used.

The order of the work, the retries, the tests, the merges and the approvals are plain code. Models are called only to write documents, implement units and review them.

## Table of contents

- [workflow-factory](#workflow-factory)
  - [Table of contents](#table-of-contents)
  - [Getting started](#getting-started)
    - [Requirements \& Install](#requirements--install)
    - [Option 1: Generating inputs with `workflow-*` skills](#option-1-generating-inputs-with-workflow--skills)
    - [Option 2: Starting from manually generated files (any AI)](#option-2-starting-from-manually-generated-files-any-ai)
    - [Visual Monitoring: Web Dashboard](#visual-monitoring-web-dashboard)
  - [Flow overview](#flow-overview)
  - [Usage modes and scenarios](#usage-modes-and-scenarios)
    - [1. Full lifecycle from specification to pull request](#1-full-lifecycle-from-specification-to-pull-request)
    - [2. From an approved plan (Execution \& Delivery)](#2-from-an-approved-plan-execution--delivery)
    - [3. Unattended execution (`--autonomy full`)](#3-unattended-execution---autonomy-full)
    - [4. Supervised execution (`--autonomy supervised`)](#4-supervised-execution---autonomy-supervised)
    - [5. When the run stops with `attention`](#5-when-the-run-stops-with-attention)
    - [6. Running a single unit by hand](#6-running-a-single-unit-by-hand)
    - [7. Cleaning up worktrees and branches](#7-cleaning-up-worktrees-and-branches)
  - [Command reference](#command-reference)
    - [Dashboard options](#dashboard-options)
      - [Registry, heartbeat and security](#registry-heartbeat-and-security)
  - [Policy (`factory.json`)](#policy-factoryjson)
    - [Implementer mode (`skill` vs `internal`)](#implementer-mode-skill-vs-internal)
  - [Files the factory writes](#files-the-factory-writes)
  - [Flow in detail](#flow-in-detail)
    - [Branches and documents](#branches-and-documents)
    - [Gates and autonomy](#gates-and-autonomy)
    - [Steps: input and output](#steps-input-and-output)
      - [Init (`wfactory init`)](#init-wfactory-init)
      - [A. Readiness (agent)](#a-readiness-agent)
      - [B. PRD (agent)](#b-prd-agent)
      - [C. Plan (agent)](#c-plan-agent)
      - [D. Units](#d-units)
        - [1. Preconditions](#1-preconditions)
        - [2. Worktree](#2-worktree)
        - [3. Implementer (agent)](#3-implementer-agent)
        - [4. Handoff check](#4-handoff-check)
        - [5. Test suite](#5-test-suite)
        - [6. Review (agent)](#6-review-agent)
        - [7. Commit](#7-commit)
      - [E. Integration](#e-integration)
      - [F. Pull request](#f-pull-request)
  - [Agent CLIs](#agent-clis)
  - [Limits](#limits)
  - [Code layout](#code-layout)
  - [Tests](#tests)

## Getting started

### Requirements & Install

- **Requirements:** [uv](https://docs.astral.sh/uv/) (it provides Python 3.11+ when the system has none), Claude Code installed and authenticated (`claude`), git repository with at least one commit. GitHub CLI (`gh`) if opening PRs.
- **Install:** from the root of this repository,
  ```bash
  ./install_factory.sh
  ```
  It checks the requirements, then runs `uv tool install --editable` so `wfactory` lands on the PATH (`~/.local/bin`) and works from any project root, in any shell. The install is editable: changes to this folder apply without reinstalling; run the script again after a dependency change. If `~/.local/bin` is not on the PATH, it tells you to run `uv tool update-shell`. Uninstall with `uv tool uninstall workflow-factory`.

  To work on the factory itself, `uv sync` in this folder and run `uv run wfactory ...`. The `/workflow-factory-run` skill does not need either: it runs the copy of the factory shipped with the plugin through `uv run --project`.

The factory operates on a feature folder under `.specs/features/<folder>/`. It detects what is in the folder and begins execution from the earliest available input: `spec.md`, `prd.md`, or `plan.md`.

The documents are versioned with the code: on the project's default branch, `init` creates and checks out `feature/<folder>`, commits the documents there, and the pull request carries them with the code. See [Branches and documents](#branches-and-documents).

---

### Option 1: Generating inputs with `workflow-*` skills

If you are using Claude Code with the `workflow` plugin installed:

1. **Intake or explore:**
   - **From Jira, file, or pasted notes:** Run `/workflow-intake` to create the feature directory and write `spec.md`.
   - **From a raw concept:** Run `/workflow-explore-idea` to refine requirements through a structured Socratic interview into `spec.md`.
2. **Product synthesis and planning:**
   - Run `/workflow-create-prd` to analyze the codebase and write `prd.md`.
   - Run `/workflow-prd-to-plan` to create `plan.md` with structured enablers, stories, acceptance criteria, and dependencies.
3. **Run with the factory:**
   - **In Claude Code:** Run `/workflow-factory-run <folder>` — it calls `wfactory` in the background, relays questions and gates to you in the chat, and reports results.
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
   - **`spec.md` (Lightest):** Contains problem statement, user roles, requirements, and acceptance criteria.
     > The factory starts at stage **A. Readiness**, assesses completeness (asks questions if immature), generates `prd.md`, creates `plan.md`, and then implements.
   - **`prd.md` (Product specs):** Contains capabilities, implementation scope, and testing decisions.
     > The factory skips readiness/PRD, writes `plan.md`, and then implements.
   - **`plan.md` (Direct execution):** Contains structured units using headings:
     ```markdown
     ## Enabler 1: Database Migration
     **Blocks:** Story 1
     ### Acceptance Criteria
     - [ ] Migration applies cleanly

     ## Story 1: Export Orders to CSV
     **Depends on:** Enabler 1
     ### Acceptance Criteria
     - [ ] CSV download returns HTTP 200 with formatted orders
     ```
     > The factory starts directly at stage **D. Units**, spawns worktrees, and implements immediately.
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

<img src="img/dashboard-exemple.png" alt="wfactory dashboard" width="1000px" />

- **What you can see:** Swimlanes per feature, cards for each stage and unit, live agent terminal traces, test logs, cost metrics, and an integrated Markdown reader for all feature docs (`spec.md`, `prd.md`, `plan.md`, `implementation-status.md`, unit artifacts).
- **What you can do:** One-click approvals (*Approve PRD/Plan/PR*), answering agent questions directly in the browser form (*✍ Answer*), and resuming runs (*▶ Resume run*) without switching back to the CLI.
- **Try it with sample data:** Run `uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live`, then open `WFACTORY_STATE_DIR=/tmp/wf-demo/state uv run wfactory dashboard --open`.

---

## Flow overview

```mermaid
flowchart TD
    subgraph Inputs["Starting points"]
        SPEC["spec.md\nor\nsource.md)"]
        PRD["prd.md"]
        PLAN["plan.md"]
    end

    subgraph Stages["Specification & Planning"]
        A["A. Readiness\nCheck"] -->|questions| ANS["wfactory answer"]
        ANS --> A
        A --> B["B. PRD Stage"]
        B --> G_PRD{"[gate prd]"}
        G_PRD --> C["C. Plan Stage"]
        C --> G_PLAN{"[gate plan]"}
    end

    subgraph Units["D. Unit Execution (in parallel / dependency order)"]
        D1["1. Preconditions\n&\nWorktree"] --> D2["2. Implementer\nAgent"]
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

    SPEC --> A
    PRD --> C
    PLAN --> D1
    G_PLAN --> D1
    D6 --> G_UNIT
    G_UNIT --> E
    E --> G_PR
    G_PR --> F
```

`wfactory init` looks at the feature folder and decides where to start. `wfactory run` then takes the feature as far as it can and stops in one of three situations:

| Result | Exit code | Meaning | What to do next |
|--------|-----------|---------|-----------------|
| `complete` | 0 | Everything the policy allows is done | Review the pull request or the integration branch |
| `gate` | 4 | A gate is waiting for approval | Review, `wfactory approve`, then `wfactory run` again |
| `attention` | 1 | A stage or unit needs a person | `wfactory answer`, fix the cause, or `wfactory reset`; then `wfactory run` again |
| `rate_limit` | 5 | The account's 5-hour or weekly usage limit was reached | With `/workflow-factory-run`, nothing: it resumes after the reset. In a terminal, `wfactory run` again after the time in the message |

`wfactory run` is always safe to repeat: it resumes from `factory.json` and never redoes a finished stage or unit. Only one scheduler runs a feature at a time: `run`, `run-unit` and `answer --then-run` refuse to start while another live `wfactory` process runs it (the dashboard's *Resume run* checks the same). Answering a single unit is allowed while a run goes on.

A stage or unit ends in one of four states:

| State | Meaning |
|-------|---------|
| `done` | Finished and verified |
| `needs_human` | The agent needs a decision it must not guess |
| `blocked` | The work exists but did not pass: unmet criteria, suite still failing, review not approved, immature spec |
| `failed` | The run itself broke: agent error, timeout, turn limit, missing document, git error, interruption |

`run` retries `blocked` and `failed` items on its own until `max_attempts` is reached, passing the failure to the agent. Before a unit is retried, whatever its last attempt left in the worktree is saved to `refs/factory-attempts/<folder>/<unit>/<n>` (`git show --stat <ref>`), and the retry builds on top of it.

**Usage limits: pause and resume.** A long run can reach the subscription's 5-hour or weekly usage limit. The factory pauses safely:

- It detects the limit from the Claude Code stream (rejected status, limit type and reset time).
- The stage or unit goes back to the state it had before the attempt, and the attempt is not counted. The cost already spent and the worktree are kept.
- `run` stops with `rate_limit` (exit code 5) and the reset time, e.g. `account usage limit reached (five_hour); resets at 04:50`. Retrying before that time would only fail again.

How it resumes:

| Started with | Resumes |
|--------------|---------|
| `wfactory run --wait-on-limit` (also `answer --then-run --wait-on-limit`) | On its own, with any agent CLI. The process waits until the reset time the CLI reported, plus a minute (in 15-minute steps when it reported none), and goes on from the paused unit. It waits at most `--max-wait` hours in total (default 6, enough for the 5-hour limit; a weekly limit usually exceeds it and the run stops with `rate_limit`). The heartbeat keeps running, so the dashboard shows the run as alive. The dashboard's *Resume run* and *Send answers* use it |
| `/workflow-factory-run` in Claude Code | On its own: the skill starts `wfactory run --wait-on-limit` |
| `wfactory run` in a terminal, without the option | When you run `wfactory run` again after the reset time. Nothing is lost in between |

The machine must stay awake while waiting: a machine that sleeps resumes when it wakes up.

The gates and each step, with what it takes in and leaves behind, are detailed in [Flow in detail](#flow-in-detail).

## Usage modes and scenarios

Detailed walkthrough of each execution mode:

### 1. Full lifecycle from specification to pull request

When starting from `spec.md` (or `source.md`), the factory takes the feature through readiness check, PRD drafting, planning, unit implementations, integration, and pull request creation:

```bash
F=.specs/features/2026-10-27-export-orders      # contains spec.md

wfactory init $F                 # default autonomy: gated
wfactory run $F                  # readiness check, then PRD stage -> stops at gate prd
wfactory approve $F prd          # after reviewing prd.md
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

### 2. From an approved plan (Execution & Delivery)

When the folder already has an approved `plan.md` (generated via `/workflow-prd-to-plan` or manually created with an AI), the factory skips earlier stages and begins directly at the units:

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

Stops for human review after each unit (or each parallel batch of units) in addition to `prd`, `plan`, and `pr` gates:

```bash
wfactory init $F --autonomy supervised
wfactory run $F
# After inspecting the unit's commit/branch, run again to continue:
wfactory run $F
```

### 5. When the run stops with `attention`

When an agent needs human decision or tests/reviews require attention, `run` exits with code 1:

```bash
wfactory status $F                                   # displays detailed reasons under the table
wfactory answer $F readiness "Only CSV, no XLSX"     # answer a stage that asked a question
wfactory answer $F S1 --file answers.md              # answer a unit that asked a question
wfactory answer $F S1 --file answers.md --then-run   # answer and automatically continue the run
wfactory reset  $F S1                                # reset attempts or clear a killed process
wfactory run    $F                                   # continue
```

The status output lists errors, questions, unmet criteria, failing test commands with log paths, blocking review findings, uncommitted files, and denied permissions.

### 6. Running a single unit by hand

You can check readiness and execute specific units individually:

```bash
wfactory next     $F        # lists ready, waiting, and blocked units
wfactory run-unit $F S1     # executes only unit S1
```

### 7. Cleaning up worktrees and branches

Preview and safely delete local branches and worktrees that have already been integrated or published:

```bash
wfactory clean $F          # preview what would be removed, kept and why
wfactory clean $F --yes    # apply removal
```

Unit worktrees and branches are already removed when the integration finishes (policy `delete_unit_branches`); `clean` removes the rest. Only work safely preserved elsewhere is removed:

| Item | Removed when |
|------|--------------|
| A unit's worktree and branch | The integration is done and contains the unit's branch |
| The integration worktree and branch | The branch was published to the remote, or is contained in the base branch |

Removing a worktree discards uncommitted files (caches, lockfiles and anything undeclared in the handoff). Local branches and the saved attempts of the removed units are deleted; nothing is deleted on the remote. `--force` also removes work marked as kept (unmerged/unpushed work is lost). `clean` refuses to run while a unit or integration is actively running.

## Command reference

| Command | Purpose |
|---------|---------|
| `wfactory init <folder>` | Create `factory.json` from what the folder has |
| `wfactory run <folder>` | Take the feature as far as possible (`--parallel N` overrides the policy; `--wait-on-limit` waits through usage limits, up to `--max-wait` hours) |
| `wfactory status <folder>` | Show stages, units, gates and integration |
| `wfactory approve <folder> <gate>` | Approve `prd`, `plan` or `pr`; `readiness` vouches for the spec |
| `wfactory answer <folder> <id> "<text>"` | Answer a unit or stage in `needs_human` and resume it (`--file <path>` reads the answers from a file; `--then-run` then takes the feature forward as `run` does) |
| `wfactory reset <folder> <id>` | Return a unit or stage to `pending` |
| `wfactory next <folder>` | List the units that are ready, need attention or are waiting |
| `wfactory run-unit <folder> <id>` | Run a single unit |
| `wfactory clean <folder>` | Show which worktrees and local branches of the feature can be removed; `--yes` removes them |
| `wfactory stacks [stack]` | Show stack profile: persona, delivery, team, test rules, gates and review focus |
| `wfactory dashboard` | Serve a local kanban board of every registered feature, with answers, approvals, runs and the feature documents (see [Visual Monitoring: Web Dashboard](#visual-monitoring-web-dashboard) and [Dashboard options](#dashboard-options)) |

`<id>` is a unit (`E<n>` for enablers, `S<n>` for stories) or a stage (`readiness`, `prd`, `plan`).

`init` options:

| Option | Effect |
|--------|--------|
| `--autonomy full\|gated\|supervised` | Which gates apply (default `gated`) |
| `--parallel <n>` | Units running at the same time (default 1) |
| `--implementer skill\|internal` | `skill` (default): uses stack's `*-feature-development` skill; `internal`: uses built-in stack profiles (`profiles.py`) |
| `--agent <cli>` | Agent CLI that runs the roles (default `claude`; see [Agent CLIs](#agent-clis)). `init` warns when its binary is missing |
| `--no-pr` | Do not publish the branch or open the pull request |
| `--model <role>=<model>` | Model for a role (`analyst`, `planner`, `implementer`, `reviewer` or `all`); repeatable |
| `--test-command "<cmd>"` | Use this command for every stack instead of the detected one |
| `--no-tests` | Turn the test step off |
| `--no-worktree` | Run units in the project root, with no branches, no commits and no integration |
| `--context lean\|full` | `lean` (default) loads only the plugins a role needs; `full` loads everything the user has installed |
| `--base <branch>` | Branch the pull request goes to (default: the repo's default branch). When `init` runs on it, it creates and checks out `feature/<folder>` |
| `--repo <path>` | Project root; the default is the git root of the folder |
| `--force` | Recreate an existing `factory.json` (recorded progress is lost) |

Exit codes of `run`: `0` complete, `4` stopped at a gate, `5` usage limit reached, `1` needs attention, `2` usage or precondition error, `130` interrupted. `run-unit` and `answer` return `0` only when the unit or stage is done; `answer --then-run` returns the exit code of `run`. `next` returns `0` when units are ready, `3` when every unit is done and `1` otherwise.

Detected test commands: `./mvnw test`, `mvn test`, `./gradlew test` or `gradle test` (Java); `npm test`, `pnpm test` or `yarn test` when `package.json` has a `test` script (Node.js, Next.js, React); `uv run pytest` or `python -m pytest` (Python).

### Dashboard options

`wfactory dashboard` serves the local kanban board across all registered projects.

| Option | Effect |
|--------|--------|
| `--port <n>` | Port (default `8765`) |
| `--host <addr>` | Address (default `127.0.0.1`). Anything else exposes paths, errors and agent traces to the network, and a warning is printed |
| `--open` | Open the browser automatically |
| `--scan <dir>` | Find `.specs/features/*/factory.json` below `<dir>` and register them; repeatable |
| `--prune` | Remove registered features whose `factory.json` is gone (the board shows them as orphans) |
| `--list` | List the registered features and exit |
| `--read-only` | Hide the answer, approve and resume buttons and refuse the actions on the server |
| `--no-serve` | Apply `--scan` / `--prune` and exit without starting the server |

#### Registry, heartbeat and security

- **Registry:** `init`, `run`, `run-unit` and `answer` record the feature folder in a global registry, `~/.local/state/wfactory/registry.json` (`$XDG_STATE_HOME/wfactory`, or `$WFACTORY_STATE_DIR` when set). The registry only points to the folders; the state stays in each `factory.json`. A failure to write the registry prints a warning and never stops the command.
- **Heartbeat:** `run`, `run-unit` and `answer` also keep a heartbeat in `.factory.run` (pid, host, command, timestamps), refreshed every 10 seconds and removed on exit. This is how the board tells a live run from one that crashed: after a `kill -9` a unit stays `running` in `factory.json`, but its process is gone and the heartbeat is old (`process dead`).
- **Security:** The server uses only the standard library:
  - It rejects requests whose `Host` header is not local (DNS rebinding) and addresses features by an opaque id, never by a path taken from the URL.
  - Documents are served only from the list it builds itself (Markdown files of the feature folder and of `artifacts/`, no symlinks), so no other file can be read through it.
  - Mutating actions (approve, answer, resume run) are `POST` requests that require a random per-session token embedded in the page (`X-WFactory-Token`) and a local `Origin`.

## Policy (`factory.json`)

Edit the `policy` object in `factory.json` to change these.

| Field | Default | Meaning |
|-------|---------|---------|
| `autonomy` | `gated` | Preset of gates (see [Gates and autonomy](#gates-and-autonomy)) |
| `gates` | none | Explicit list of gates; overrides `autonomy` |
| `parallel` | 1 | Units running at the same time; needs worktrees |
| `open_pr` | true | Publish the integration branch and open the pull request |
| `commit_docs` | true | Commit the feature documents: on the feature branch after `init` and each stage, and the final ones on the integration branch |
| `incremental_integration` | true | Merge each unit into the integration branch as soon as it is done and run the suite there; later units start from it |
| `delete_unit_branches` | true | After the integration, remove the worktree, branch and saved attempts of every unit it contains (a worktree with uncommitted changes to tracked files is kept) |
| `max_attempts` | 2 | Runs per unit or stage before `reset` is required |
| `max_turns_per_unit` | 80 | Turn limit **per agent run**, not per unit: a unit with fix rounds and a review makes several runs |
| `timeout_s_per_unit` | 3600 | Time limit **per agent run**, in seconds (the same applies to the stages) |
| `max_budget_usd_per_unit` | none | Nominal cost limit **per agent run**; a unit with two fix rounds and a review can spend up to four times it |
| `test_commands` | detected | Test command per stack (`"*"` applies to every stack); empty turns the test step off |
| `max_test_fix_rounds` | 2 | Fix rounds after a failing suite |
| `test_timeout_s` | 900 | Time limit per suite run, in seconds |
| `max_review_rounds` | 2 | Fix rounds after a review that requests changes; `0` turns the review off |
| `implementer` | `skill` | `skill`: follows stack's `*-feature-development` skill; `internal`: uses built-in stack profiles (`profiles.py`) |
| `worktree` | true | One git worktree per unit |
| `context` | `lean` | Which plugins the agents load |
| `agent` | `claude` | Agent CLI that runs the roles |
| `agents` | none | Agent CLI per role, overriding `agent` (e.g. `{"reviewer": "claude"}`) |
| `worktrees_dir` | `.wfactory/worktrees` | Where the worktrees go, relative to the project root (factories created before this setting keep `.claude/worktrees`) |
| `models` | see below | Model per role; overrides the defaults. `"inherit"` uses the user's Claude Code default |

### Implementer mode (`skill` vs `internal`)

- **`skill` (default):** The implementer agent loads the stack's process skill (such as `java:java-feature-development` or `python:python-feature-development`).
- **`internal`:** The orchestrator embeds the stack's profile directly into the agent prompt from `profiles.py` (persona, delivery structure, developer rules, test rules, security checklist and verification gates). This keeps the prompt compact, avoids loading the full external skill, and ensures strict adherence to stack standards. Run `wfactory stacks [stack]` to view the exact profile for any stack.

Default model per role (Claude Code aliases):

| Role | Runs | Default |
|------|------|---------|
| `analyst` | Readiness check of the spec | `sonnet` |
| `planner` | PRD and plan | `opus` |
| `implementer` | Each unit, and its fix rounds | `sonnet` |
| `reviewer` | Review of each unit | `sonnet` |

The PRD and the plan run once per feature and decide everything that follows, so they get the deeper model. Units are small and run many times. Change one with `wfactory init --model reviewer=haiku`, all with `--model all=opus`, or edit `policy.models`.

The agents load no MCP servers and see only the tools their role needs. Both keep the prompt small and its cache stable; with the account's connectors loaded, every request carried their tool definitions and the cache was rewritten at the start of each run.

The cost shown by `wfactory status` is the nominal API price reported by Claude Code. On a subscription it is not billed, but it shows how much of the usage limit a run consumes.

## Files the factory writes

```
.specs/features/<folder>/
├── factory.json                      state of stages, units, integration and the policy
├── .factory.lock                     lock file for factory.json
├── .factory.run                      heartbeat of the running `wfactory` process (dashboard)
├── implementation-status.md          tracker of units, tests, review and integration
├── spec.md, codebase-analysis.md,   written by the stages when they were not there
│   prd.md, plan.md
└── artifacts/
    ├── _stages/<stage>-trace.jsonl  messages of the readiness, prd and plan agents
    ├── <stack>/<slug>/
    │   ├── trace.jsonl              implementer messages
    │   ├── review-trace.jsonl       reviewer messages
    │   ├── test-output.log          full output of every suite run
    │   └── implementation.md ... phase documents of the stack's skill
    ├── integration/test-output.log  suite runs on the integration branch
    └── dashboard-run.log            output of runs started from the dashboard

.wfactory/worktrees/factory-<folder>-<slug>/       working directory of a unit
.wfactory/worktrees/factory-<folder>-integration/  working directory of the integration

~/.local/state/wfactory/registry.json             features known to the dashboard
.git/info/exclude                                  run state and factory worktrees, kept out of git
refs/factory-attempts/<folder>/<slug>/<n>          a unit's earlier attempt, saved before a retry
```

The Markdown documents are committed (see [Branches and documents](#branches-and-documents)); everything else in the feature folder is run state, local to the machine.

`<slug>` is the unit id plus its title in kebab-case, e.g. `s1-export-orders`. Branches follow the same names: `factory/<folder>/<slug>` and `factory/<folder>/integration`.

## Flow in detail

The [flow overview](#flow-overview) shows the path; this section details where the documents live, the gates that stop it and what each step takes in, does and leaves behind.

### Branches and documents

The feature's documents are versioned with the code, as GitHub Spec Kit and Kiro do: they live on a feature branch, the units start from it, and the pull request carries both. Your default branch is never committed to.

| Branch | Holds | Created by |
|--------|-------|------------|
| `feature/<folder>` (or the branch you were on) | `spec.md`, `prd.md`, `plan.md`, `codebase-analysis.md`, `architecture.md` | `init` |
| `factory/<folder>/<unit>` | One unit's commit, on top of the integration branch as it was when the unit started (or of the feature branch, for the first units). Removed once the integration contains it | Each unit |
| `factory/<folder>/integration` | The feature branch, every unit (merged as each is done) and a final docs commit (`implementation-status.md` and the units' phase documents) | The first unit done |

- **Init:** on the repo's default branch (or the one given with `--base`), `init` creates `feature/<folder>` and checks it out; the feature folder goes along, as with `git switch`. On any other branch, that branch is the feature branch. Uncommitted changes elsewhere also go along and are listed as a warning; the factory never commits them.
- **Documents commits:** after `init` and after each stage (readiness, PRD, plan), the documents are committed on the feature branch (`docs(<folder>): …`), and only them. Every unit worktree therefore has the spec and the plan.
- **Run state stays out of git:** `factory.json`, `.factory.*`, traces, logs, answers and `implementation-status.md` (rewritten on every change) go to the local `.git/info/exclude`, as do the factory worktrees. The rule holds on every branch, so switching back to the default branch and pulling the merged pull request never collides with local files.
- **Pull request:** from the integration branch into the default branch (or `--base`).
- **During the run**, keep the checkout on the feature branch: `run` stops and asks you to switch back otherwise. After the integration you can switch freely.
- `--no-worktree` creates no branches and no commits; `"commit_docs": false` in the policy turns the documents commits off.

### Gates and autonomy

A gate is a point where `run` stops and waits for a person.

| Gate | Stops | Approve with |
|------|-------|--------------|
| `prd` | After the factory wrote `prd.md`, before planning | `wfactory approve <folder> prd` |
| `plan` | After the factory wrote `plan.md`, before any code | `wfactory approve <folder> plan` |
| `unit` | After each unit (or each parallel batch) | Running `wfactory run` again |
| `pr` | After integration, before anything leaves the machine | `wfactory approve <folder> pr` |

The `prd` and `plan` gates apply only to documents the factory wrote. A `prd.md` or `plan.md` that was already in the folder at `init` is treated as approved.

`--autonomy` picks the set of gates:

| Autonomy | Gates |
|----------|-------|
| `full` | none |
| `gated` (default) | `prd`, `plan`, `pr` |
| `supervised` | `prd`, `plan`, `unit`, `pr` |

For another combination, set `policy.gates` in `factory.json` (for example `["plan", "pr"]`); it overrides the preset.

### Steps: input and output

#### Init (`wfactory init`)

| | |
|---|---|
| **Input** | The feature folder and the project root |
| **Does** | Picks the starting point from what the folder has: `plan.md` → units; `prd.md` → plan stage; `spec.md` or `source.md` → readiness. Imports the units when there is a plan. Detects the stack and the test command. Sets the base of the pull request (the default branch, or `--base`) and the feature branch, creating and checking out `feature/<folder>` when on the base. Excludes the run state in `.git/info/exclude` and commits the documents on the feature branch. |
| **Output** | `factory.json` (and `implementation-status.md` initialized with pending units if `plan.md` was provided); the feature branch with a `docs(<folder>): add the feature documents` commit |

#### A. Readiness (agent)

| | |
|---|---|
| **Input** | `spec.md` (or `source.md`, from which the agent first writes `spec.md`); the project code |
| **Does** | Checks the specification against the workflow's maturity checklist: problem, users, solution, alternatives, requirements, use cases, acceptance criteria, risks, success criteria, scope. An item is missing only when writing the PRD or the plan would force a guess that belongs to the user. Can read the project and write in the feature folder; cannot run commands. |
| **Output** | `ready`, the covered and missing items, and one question per missing decision. Ready → next stage. Not ready → `needs_human` with the questions. |

`wfactory answer <folder> readiness "<answers>"` makes the agent record the answers in `spec.md` and assess again. `wfactory approve <folder> readiness` skips the assessment: the user vouches for the spec.

#### B. PRD (agent)

| | |
|---|---|
| **Input** | `spec.md`, the project code, the `workflow-create-prd` skill |
| **Does** | Follows the skill without its interview and confirmations: analyses the codebase, completes the spec with what the documents and the code answer, chooses the modules. |
| **Output** | `codebase-analysis.md` and `prd.md` in the feature folder, committed on the feature branch. Then the `prd` gate. |

#### C. Plan (agent)

| | |
|---|---|
| **Input** | `prd.md`, `spec.md`, `codebase-analysis.md`, the `workflow-prd-to-plan` skill |
| **Does** | Follows the skill without its approval gates and writes the plan in the format the importer reads. |
| **Output** | `plan.md` (and `architecture.md` for large features), committed on the feature branch; the units imported into `factory.json`; and `implementation-status.md` initialized with pending units. Then the `plan` gate. |

The factory parses the plan right away. A plan it cannot read (no `## Enabler N:` / `## Story N:` headings, unknown dependency, cycle) fails the stage, and the retry receives the parse error.

Stages B and C may only write in the feature folder. A file changed elsewhere in the project is reported as a warning in `wfactory status`.

#### D. Units

`run` picks every unit whose dependencies are done and runs up to `parallel` of them at the same time, each in its own worktree. Each unit goes through seven steps.

##### 1. Preconditions

| | |
|---|---|
| **Input** | `factory.json`, the unit id |
| **Does** | Under a file lock, checks that the unit is not done or running, has every dependency done and has attempts left. Marks it `running`. |
| **Output** | Unit `running`; or a refusal with the reason and no state change |

##### 2. Worktree

| | |
|---|---|
| **Input** | The project repository, the integration branch (or the feature branch), the branches of the unit's dependencies |
| **Does** | Creates the branch `factory/<feature>/<slug>` from the integration branch, which already holds every unit done so far, or from the feature branch when there is none yet (both carry the documents). Checks it out in `.claude/worktrees/factory-<feature>-<slug>` and merges the dependency branches into it, which is a no-op when they are already in. A retry reuses the worktree, after saving the last attempt to a ref. |
| **Output** | An isolated working directory that already contains the dependencies' work |

##### 3. Implementer (agent)

| | |
|---|---|
| **Input** | The unit's block from `plan.md`; paths to the feature documents; the stack's `*-feature-development` skill; the test command; on a retry, the previous error, failing output and open review findings |
| **Does** | Implements the unit in the worktree. May edit files and run shell commands. May not commit, publish, call `gh` or use `sudo`. |
| **Output** | Changed files; the skill's phase documents; a handoff; every message in `trace.jsonl` |

The handoff is the agent's final answer, in a fixed format:

| Field | Content |
|-------|---------|
| `status` | `done`, `blocked` or `needs_human` |
| `files` | Source files created, modified or deleted (only these are committed) |
| `criteria_verified` / `criteria_unmet` | The acceptance criteria, verbatim |
| `questions` | Questions for the user, when `needs_human` |
| `notes` | What was done and anything the user should know |

##### 4. Handoff check

| | |
|---|---|
| **Input** | The implementer's final answer |
| **Does** | Validates it against the handoff schema (one repair request if invalid). `needs_human` and `blocked` end the unit with that state. `done` with any `criteria_unmet` becomes `blocked`. |
| **Output** | A valid handoff in `factory.json`; the unit continues only on a clean `done` |

##### 5. Test suite

| | |
|---|---|
| **Input** | The worktree, the test command for the unit's stack |
| **Does** | The orchestrator runs the command itself, with `CI=true` and a time limit, in its own process group. Any non-zero exit code is a failure: the last lines of the output go back to the implementer in its own session, up to `max_test_fix_rounds` times. When the command ends, whatever it left running (dev servers, watchers) is stopped; on timeout, the whole group is killed. |
| **Output** | One test record per run; full output in `test-output.log` (rotated to `test-output.log.1` past 5 MB); the unit continues when the suite passes, or is `blocked` |

The whole suite runs, so a failure that already existed before the unit also blocks it.

##### 6. Review (agent)

| | |
|---|---|
| **Input** | The unit's block, the declared files, the uncommitted changes, the stack's review skill |
| **Does** | A separate, read-only agent checks that each acceptance criterion is really implemented, then correctness, scope, tests, security and project patterns. |
| **Output** | A verdict, a summary and findings (severity, file, line, description, suggestion); messages in `review-trace.jsonl` |

Critical and high findings block the approval, even under an `approved` verdict. The implementer fixes them in its own session, the suite runs again, and the work is reviewed again, up to `max_review_rounds` times.

##### 7. Commit

| | |
|---|---|
| **Input** | The worktree, the files declared in the handoff |
| **Does** | Commits the declared files on the unit's branch as `feat(<feature>): <id> <title>`. Generated files (caches, lockfiles) stay out. |
| **Output** | One commit on `factory/<feature>/<slug>`; unit `done`; a warning listing whatever was left uncommitted |

#### E. Integration

Incremental: it starts with the first unit done, not at the end.

| | |
|---|---|
| **Input** | The branches of the units done; the test commands of the policy |
| **Does** | After every batch of units, merges the ones just done into `factory/<feature>/integration` (created from the feature branch in its own worktree), together with the feature branch so documents committed later reach it too, and runs each test command there. The units that start later branch from it. When every unit is done, it runs the suite again only if the integration changed since the last green run (or the test commands changed), copies the final documents into it (`implementation-status.md` and the units' phase documents) and commits them, then removes the unit worktrees and branches it contains. No agent is involved. |
| **Output** | The integration branch with the whole feature and its documents; test records and `artifacts/integration/test-output.log`; `implementation-status.md` updated with integration test status |

Before any unit starts, `run` also checks the integration branch (the suite runs again only if it changed, or failed last time), so no agent starts on top of a broken integration. A merge conflict or a failing suite stops the run with `attention` right after the unit that caused it, before the next ones build on top: units running at the same time (`parallel`) are the ones that can conflict. Resolve the conflict, or fix the suite, in the integration worktree (the message gives the path and the command), commit there, and run again: merges that are already in are skipped, and the suite runs again because the integration changed.

Turn it off with `"incremental_integration": false`: then the integration runs once, after every unit, and units start from the feature branch.

#### F. Pull request

Runs after integration, when the policy allows it (`open_pr`), the project has an `origin` remote and the `pr` gate is approved.

| | |
|---|---|
| **Input** | The integration branch, the base of the pull request set at `init` (the default branch, or `--base`), the state of the units |
| **Does** | Publishes the integration branch to `origin` (never forced) and opens the pull request with the GitHub CLI. The body lists the units with their test and review results and the implementers' notes. |
| **Output** | The pull request URL in `factory.json` and recorded in `implementation-status.md` |

Without an `origin` remote, or with `--no-pr`, the run ends at the integration branch.

## Agent CLIs

The orchestrator does not depend on a particular agent CLI: it builds a neutral request (role, working directory, output schema, session to resume) and an adapter in `agents/` runs it.

| What | How it stays CLI-neutral |
|------|--------------------------|
| Permissions | Each role has an access intent (`edit_and_shell`, `read_only`, `docs_only`, `docs_and_git_read`); the adapter maps it to its CLI's tools, sandbox or rules |
| "The agent does not commit" | Enforced by the orchestrator, whatever the CLI allows: after every agent run, commits it made on the unit (or on the feature branch, for a stage) are undone with `git reset` and their changes kept for the orchestrator's own commit, with a warning. Files the agent staged are unstaged before the commit, so only the declared files go in |
| Skills | Prompts say "load the skill `x` with your Skill tool, otherwise read `<path>/SKILL.md`", so a CLI without skills still follows them. Delegation to subagents is optional |
| Trace | Every adapter writes the same JSON lines (`agents/trace.py`); the dashboard reads them without knowing the CLI |
| Usage limits | Adapters report the limit and its reset time; `--wait-on-limit` waits in the factory itself |

Available adapters:

| Adapter | CLI | Notes |
|---------|-----|-------|
| `claude` | Claude Code, through the Claude Agent SDK | Native JSON-schema output, session resume, cost in USD, usage-limit events with the reset time; lean context (`context: lean`) loads only the role's plugins |

Choose it with `wfactory init --agent <name>`, or per role with `policy.agents`.

## Limits

- One agent adapter for now: Claude Code (see [Agent CLIs](#agent-clis)).
- No sandbox: the implementer runs shell commands with the user's permissions. It is told to stay in its worktree, and commit, publish, `gh` and `sudo` are denied.
- The integration step has no agent: a merge conflict or a failing suite on the integrated branch is reported for a person to fix.
- Parallel units share the subscription's usage limit and may be slowed by rate limits.
- The agents have no MCP servers, so they cannot reach Jira or other connectors; import the issue with `/workflow-intake` first.
- Unit worktrees and branches are removed after the integration; the integration's stay until `wfactory clean` is run.

## Code layout

| Module | Role |
|--------|------|
| `models.py` | `Factory`, `Stage`, `Node`, `Integration`, `Policy` and the agent output schemas |
| `state.py` | `factory.json` read/write, lock, graph queries, status rendering |
| `plan.py` | `plan.md` importer |
| `stacks.py` | Stack detection and plugin lookup |
| `prompts.py` | Agent prompts and the pull request body |
| `worktree.py` | Git worktrees, merges, commits, publishing |
| `tester.py` | Test command detection and suite run |
| `agents/base.py` | What every CLI shares: `AgentRequest`, `AgentResult`, `AgentError`, access intents per role |
| `agents/claude.py` | Claude Code adapter: tools per access intent, options, trace, output repair, usage limits, timeout |
| `agents/trace.py` | Normalized trace lines |
| `agents/__init__.py` | Adapter registry and `run(prompt, request)` |
| `runner.py` | Compatibility re-exports of the agent layer |
| `engine.py` | Lifecycle of one unit, with the test and review loops |
| `pipeline.py` | Stages, scheduler, gates, integration and pull request |
| `registry.py` | Global registry of feature folders, `--scan` and `--prune` |
| `heartbeat.py` | `.factory.run` heartbeat of a running process and its liveness check |
| `board.py` | Kanban model: columns, cards, swimlanes, feature documents and trace summaries |
| `dashboard.py`, `dashboard.html` | HTTP server (board, documents, traces, approve and run actions) and the single-page board with its Markdown renderer |
| `cli.py` | `wfactory` command |

## Tests

```bash
uv run pytest
```

The suite uses simulated agents, real git repositories (including a local bare remote) and real shell commands in temporary folders. It makes no model calls and never calls `gh`.

`tests/conftest.py` points `WFACTORY_STATE_DIR` at a temporary folder, so no test writes to the real dashboard registry. For a manual check of the board, see the sample data in [Visual Monitoring: Web Dashboard](#visual-monitoring-web-dashboard).
