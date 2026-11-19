# workflow-factory

Deterministic orchestrator for the `workflow` plugin. It takes a feature from a PRD (or from a technical spec, or from an approved plan) to a pull request, keeps all state in `factory.json`, and drives headless Claude Code agents through the Claude Agent SDK. The agents run on the local `claude` binary, so the logged-in subscription is used.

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
    - [8. Isolation modes: worktrees, in place or none](#8-isolation-modes-worktrees-in-place-or-none)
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
      - [B. Spec (agent)](#b-spec-agent)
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

The factory operates on a feature folder under `.specs/features/<folder>/`. It detects what is in the folder and begins execution from the latest available input: `plan.md`, `spec.md`, or `prd.md` (or `source.md`).

The documents are versioned with the code: on the project's default branch, `init` creates and checks out `feature/<folder>`, commits the documents there, and the pull request carries them with the code. See [Branches and documents](#branches-and-documents).

---

### Option 1: Generating inputs with `workflow-*` skills

If you are using Claude Code with the `workflow` plugin installed:

1. **PRD:** Run `/workflow-explore-idea` to turn a raw idea — or a Jira issue, file or pasted notes, imported through `/workflow-intake` — into `prd.md`: journeys, business rules and validation criteria.
2. **Spec:** Run `/workflow-specify` to analyze the codebase and write `spec.md` (use cases, Given/When/Then test scenarios tagged by test level, contracts, NFRs) and, for large features, `architecture.md`.
3. **Plan:** Run `/workflow-plan` to create `plan.md` with enablers, stories, dependencies and the spec scenarios each unit delivers.

You can stop after any of these steps and let the factory write the rest.
4. **Run with the factory:**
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
   - **`prd.md` (product: what and why):** problem, users, high-level journeys, business rules and validation criteria (template: `skills/workflow-intake/references/prd-template.md`). A `source.md` with the raw request works too.
     > The factory starts at stage **A. Readiness**, assesses the PRD (asks questions if immature), writes `spec.md` (and `architecture.md` for large features), creates `plan.md`, and then implements.
   - **`spec.md` (technical: how the system behaves):** use cases, Given/When/Then test scenarios `SC-n` with a test-level tag, contracts and NFRs (template: `skills/workflow-specify/references/spec-template.md`).
     > The factory skips readiness and spec, writes `plan.md`, and then implements. The factory recognizes the spec by its scenarios (`- **SC-n — <title>**`): a `spec.md` without them (the product document of earlier versions, or a hand-written one) is treated as a product document, so the factory starts at readiness and the spec stage writes the technical spec.
   - **`plan.md` (Direct execution):** Contains structured units using headings:
     ```markdown
     ## Enabler 1: Database Migration
     **Blocks:** Story 1
     ### Acceptance Criteria
     - [ ] **E1-AC1 — Migration applies cleanly** `[integration]`

     ## Story 1: Export Orders to CSV
     **Depends on:** Enabler 1
     ### Acceptance Criteria
     - [ ] **SC-1** `[integration]` — Downloads the orders as CSV
     - [ ] **SC-2** `[unit]` — Rejects an inverted date range
     ```
     A criterion is the id of a scenario of `spec.md` (its Given/When/Then live there), or, for an enabler with no scenario, its own one-line criterion with an id and a test-level tag (`[unit]`, `[integration]`, `[e2e]`, `[manual]`). The implementer writes a test per `[unit]`/`[integration]` scenario with its id; the reviewer checks each id against its test. Without a `spec.md`, write the criteria inline (`S1-AC1` with Given/When/Then) or as plain `- [ ] <criterion>` bullets: older plans still work.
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

- **What you can see:** Swimlanes per feature, cards for each stage and unit, live agent terminal traces, test logs, cost metrics, and an integrated Markdown reader for all feature docs (`prd.md`, `spec.md`, `architecture.md`, `plan.md`, `implementation-status.md`, unit artifacts).
- **What you can do:** One-click approvals (*Approve spec/plan/PR*), answering agent questions directly in the browser form (*✍ Answer*), and resuming runs (*▶ Resume run*) without switching back to the CLI.
- **Try it with sample data:** Run `uv run python scripts/demo_dashboard.py --dir /tmp/wf-demo --live`, then open `WFACTORY_STATE_DIR=/tmp/wf-demo/state uv run wfactory dashboard --open`.

---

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

    PRD --> A
    SPEC --> C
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
| `blocked` | The work exists but did not pass: unmet criteria, suite still failing, review not approved, immature PRD |
| `failed` | The run itself broke: agent error, timeout, turn limit, missing document, git error, interruption |

`run` retries `blocked` and `failed` items on its own until `max_attempts` is reached, passing the failure to the agent. Before a unit is retried, whatever its last attempt left in the worktree is saved to `refs/factory-attempts/<folder>/<unit>/<n>` (`git show --stat <ref>`), and the retry builds on top of it.

**Usage limits: pause and resume.** A long run can reach the subscription's 5-hour or weekly usage limit. The factory pauses safely:

- It detects the limit from the Claude Code stream (rejected status, limit type and reset time).
- The stage or unit goes back to the state it had before the attempt, and the attempt is not counted. The cost already spent and the worktree are kept.
- `run` stops with `rate_limit` (exit code 5) and the reset time, e.g. `account usage limit reached (five_hour); resets at 04:50`. Retrying before that time would only fail again.

How it resumes depends on how the run was started:

| Started with | Resumes |
|--------------|---------|
| `/workflow-factory-run` in Claude Code | On its own. Claude Code waits for the same limit (*continuing automatically at …*) and, once it resets, continues the session; the skill then runs `wfactory run` again, which picks up at the paused unit. The session must stay open and the machine awake: a machine that sleeps resumes when it wakes up |
| `wfactory run` in a terminal | When you run `wfactory run` again after the reset time. Nothing is lost in between |

The gates and each step, with what it takes in and leaves behind, are detailed in [Flow in detail](#flow-in-detail).

## Usage modes and scenarios

Detailed walkthrough of each execution mode:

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

### 2. From an approved plan (Execution & Delivery)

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

### 8. Isolation modes: worktrees, in place or none

By default every unit runs in its own git worktree. Two `init` options change that:

```bash
wfactory init <folder> --in-place     # no worktrees: units run in the checkout, committed one by one on the feature branch
wfactory init <folder> --no-worktree  # no worktrees, no branches, no commits (also works outside git)
```

| Aspect | Worktrees (default) | `--in-place` | `--no-worktree` |
|---|---|---|---|
| Where a unit runs | `.claude/worktrees/factory-<folder>-<slug>` | The project checkout | The project checkout |
| Feature branch | `feature/<folder>` created on the base branch (else the current branch) | Same as the default | None: the current branch, untouched |
| Documents commits (after `init` and each stage) | Yes | Yes, on the feature branch | No |
| Unit branch | `factory/<folder>/<unit>` | None | None |
| Unit commit | `feat(<folder>): <id> <title>` on the unit branch (declared files only) | `feat(<folder>): <id> <title>` on the feature branch (every change outside the feature folder and `.claude/`) | None |
| Before a unit starts | Worktree created from the integration branch | The checkout must be clean outside the feature folder (else `attention`, no attempt spent); a retry or an answer resumes on what the unit left | Nothing |
| What the reviewer sees | Only the unit's uncommitted work | Only the unit's uncommitted work (clean checkout + commit per unit) | Every unit done so far, plus any change you had before |
| Saved attempt before a retry | `refs/factory-attempts/...` | `refs/factory-attempts/...` | No |
| `--parallel` | Honoured | Ignored (one unit at a time; retries first) | Ignored |
| Unit test suite | In the worktree | In the checkout | In the checkout |
| Incremental integration | Merge into `factory/<folder>/integration` and suite after each batch | Not needed: the units are already in sequence on the branch | No |
| Final suite and `--e2e-command` | On the integration branch | On the feature branch, in the checkout | Not run |
| Final documents commit | On the integration branch | On the feature branch | No |
| Pull request | From `factory/<folder>/integration` | From the feature branch | Not opened |
| `wfactory clean` | Removes the worktrees and factory branches | Nothing to remove | Nothing to remove |
| Your checkout during the run | Free to use (stay on the feature branch) | Owned by the factory: do not edit it | Owned by the factory: do not edit it |
| Needs git with a commit | Yes | Yes | No |

Use `--in-place` when worktrees get in the way (heavy dependency installs per worktree, tools tied to the project path, local services) and you want every unit on the branch you are on. You lose parallelism and the isolation of your checkout; you keep a commit, a test run and an independent review per unit, the final suite and the pull request.

## Command reference

| Command | Purpose |
|---------|---------|
| `wfactory init <folder>` | Create `factory.json` from what the folder has |
| `wfactory run <folder>` | Take the feature as far as possible (`--parallel N` overrides the policy) |
| `wfactory status <folder>` | Show stages, units, gates and integration |
| `wfactory approve <folder> <gate>` | Approve `readiness` (the PRD the factory wrote), `spec`, `plan` or `pr`; on a readiness waiting for answers, `readiness` vouches for the PRD |
| `wfactory check <folder>` | Check by id that `spec.md` covers `prd.md` and `plan.md` covers `spec.md`; exit 1 on gaps (no `factory.json` needed; the skills call it too) |
| `wfactory answer <folder> <id> "<text>"` | Answer a unit or stage in `needs_human` and resume it (`--file <path>` reads the answers from a file; `--then-run` then takes the feature forward as `run` does) |
| `wfactory reset <folder> <id>` | Return a unit or stage to `pending` |
| `wfactory next <folder>` | List the units that are ready, need attention or are waiting |
| `wfactory run-unit <folder> <id>` | Run a single unit |
| `wfactory clean <folder>` | Show which worktrees and local branches of the feature can be removed; `--yes` removes them |
| `wfactory stacks [stack]` | Show stack profile: persona, delivery, team, test rules, gates and review focus |
| `wfactory dashboard` | Serve a local kanban board of every registered feature, with answers, approvals, runs and the feature documents (see [Visual Monitoring: Web Dashboard](#visual-monitoring-web-dashboard) and [Dashboard options](#dashboard-options)) |

`<id>` is a unit (`E<n>` for enablers, `S<n>` for stories) or a stage (`readiness`, `spec`, `plan`). Before workflow 2.0 the spec stage was called `prd`; the old name still works.

`init` options:

| Option | Effect |
|--------|--------|
| `--autonomy full\|gated\|supervised` | Which gates apply (default `gated`) |
| `--parallel <n>` | Units running at the same time (default 1) |
| `--implementer skill\|internal` | `skill` (default): uses stack's `*-feature-development` skill; `internal`: uses built-in stack profiles (`profiles.py`) |
| `--no-pr` | Do not publish the branch or open the pull request |
| `--model <role>=<model>` | Model for a role (`analyst`, `planner`, `implementer`, `reviewer` or `all`); repeatable |
| `--test-command "<cmd>"` | Use this command for every stack instead of the detected one |
| `--no-tests` | Turn the test step off |
| `--e2e-command "<cmd>"` | End-to-end suite, run once on the final integration (the spec's `[e2e]` scenarios); default: not run |
| `--in-place` | Run units one by one in the project checkout, each committed on the feature branch; the final suite and the PR run from that branch (see [Isolation modes](#8-isolation-modes-worktrees-in-place-or-none)) |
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
| `parallel` | 1 | Units running at the same time; needs worktrees (ignored with `in_place`) |
| `open_pr` | true | Publish the integration branch and open the pull request |
| `commit_docs` | true | Commit the feature documents: on the feature branch after `init` and each stage, and the final ones on the integration branch |
| `incremental_integration` | true | Merge each unit into the integration branch as soon as it is done and run the suite there; later units start from it |
| `delete_unit_branches` | true | After the integration, remove the worktree, branch and saved attempts of every unit it contains (a worktree with uncommitted changes to tracked files is kept) |
| `max_attempts` | 2 | Runs per unit or stage before `reset` is required |
| `max_turns_per_unit` | 80 | Turn limit **per agent run**, not per unit: a unit with fix rounds and a review makes several runs |
| `timeout_s_per_unit` | 3600 | Time limit **per agent run**, in seconds (the same applies to the stages) |
| `max_budget_usd_per_unit` | none | Nominal cost limit **per agent run**; a unit with two fix rounds and a review can spend up to four times it |
| `test_commands` | detected | Test command per stack (`"*"` applies to every stack); empty turns the test step off |
| `e2e_command` | none | End-to-end suite, run on the final integration after the test commands; without it, the integration warns about the spec's `[e2e]` scenarios |
| `max_test_fix_rounds` | 2 | Fix rounds after a failing suite |
| `test_timeout_s` | 900 | Time limit per suite run, in seconds |
| `max_review_rounds` | 2 | Fix rounds after a review that requests changes; `0` turns the review off |
| `implementer` | `skill` | `skill`: follows stack's `*-feature-development` skill; `internal`: uses built-in stack profiles (`profiles.py`) |
| `worktree` | true | One git worktree per unit |
| `in_place` | false | With `worktree` false: units run one by one in the checkout, committed on the feature branch (`init --in-place`) |
| `context` | `lean` | Which plugins the agents load |
| `models` | see below | Model per role; overrides the defaults. `"inherit"` uses the user's Claude Code default |

### Implementer mode (`skill` vs `internal`)

- **`skill` (default):** The implementer agent loads the stack's process skill (such as `java:java-feature-development` or `python:python-feature-development`).
- **`internal`:** The orchestrator embeds the stack's profile directly into the agent prompt from `profiles.py` (persona, delivery structure, developer rules, test rules, security checklist and verification gates). This keeps the prompt compact, avoids loading the full external skill, and ensures strict adherence to stack standards. Run `wfactory stacks [stack]` to view the exact profile for any stack.

Default model per role (Claude Code aliases):

| Role | Runs | Default |
|------|------|---------|
| `analyst` | Readiness check of the PRD | `sonnet` |
| `planner` | Spec and plan | `opus` |
| `implementer` | Each unit, and its fix rounds | `sonnet` |
| `reviewer` | Review of each unit | `sonnet` |

The spec and the plan run once per feature and decide everything that follows, so they get the deeper model. Units are small and run many times. Change one with `wfactory init --model reviewer=haiku`, all with `--model all=opus`, or edit `policy.models`.

The agents load no MCP servers and see only the tools their role needs. Both keep the prompt small and its cache stable; with the account's connectors loaded, every request carried their tool definitions and the cache was rewritten at the start of each run.

The cost shown by `wfactory status` is the nominal API price reported by Claude Code. On a subscription it is not billed, but it shows how much of the usage limit a run consumes.

## Files the factory writes

```
.specs/features/<folder>/
├── factory.json                      state of stages, units, integration and the policy
├── .factory.lock                     lock file for factory.json
├── .factory.run                      heartbeat of the running `wfactory` process (dashboard)
├── implementation-status.md          tracker of units, tests, review and integration
├── prd.md, spec.md, architecture.md, written by the stages when they were not there
│   codebase-analysis.md, plan.md
└── artifacts/
    ├── _stages/<stage>-trace.jsonl  messages of the readiness, spec and plan agents
    ├── <stack>/<slug>/
    │   ├── trace.jsonl              implementer messages
    │   ├── review-trace.jsonl       reviewer messages
    │   ├── test-output.log          full output of every suite run
    │   └── implementation.md ... phase documents of the stack's skill
    ├── integration/test-output.log  suite runs on the integration branch
    └── dashboard-run.log            output of runs started from the dashboard

.claude/worktrees/factory-<folder>-<slug>/         working directory of a unit
.claude/worktrees/factory-<folder>-integration/    working directory of the integration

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
| `feature/<folder>` (or the branch you were on) | `prd.md`, `spec.md`, `architecture.md`, `plan.md`, `codebase-analysis.md` | `init` |
| `factory/<folder>/<unit>` | One unit's commit, on top of the integration branch as it was when the unit started (or of the feature branch, for the first units). Removed once the integration contains it | Each unit |
| `factory/<folder>/integration` | The feature branch, every unit (merged as each is done) and a final docs commit (`implementation-status.md` and the units' phase documents) | The first unit done |

- **Init:** on the repo's default branch (or the one given with `--base`), `init` creates `feature/<folder>` and checks it out; the feature folder goes along, as with `git switch`. On any other branch, that branch is the feature branch. Uncommitted changes elsewhere also go along and are listed as a warning; the factory never commits them.
- **Documents commits:** after `init` and after each stage (readiness, spec, plan), the documents are committed on the feature branch (`docs(<folder>): …`), and only them. Every unit worktree therefore has the spec and the plan.
- **Run state stays out of git:** `factory.json`, `.factory.*`, traces, logs, answers and `implementation-status.md` (rewritten on every change) go to the local `.git/info/exclude`, as do the factory worktrees. The rule holds on every branch, so switching back to the default branch and pulling the merged pull request never collides with local files.
- **Pull request:** from the integration branch into the default branch (or `--base`).
- **During the run**, keep the checkout on the feature branch: `run` stops and asks you to switch back otherwise. After the integration you can switch freely.
- `--in-place` keeps the feature branch and the documents commits, but creates no unit or integration branches: each unit is committed straight on the feature branch, and the PR goes from it.
- `--no-worktree` creates no branches and no commits; `"commit_docs": false` in the policy turns the documents commits off.

### Gates and autonomy

A gate is a point where `run` stops and waits for a person.

| Gate | Stops | Approve with |
|------|-------|--------------|
| `readiness` | Only when the readiness stage wrote `prd.md` itself (from `source.md` or a legacy product `spec.md`), before the spec | `wfactory approve <folder> readiness` |
| `spec` | After the factory wrote `spec.md` (and `architecture.md`), before planning | `wfactory approve <folder> spec` |
| `plan` | After the factory wrote `plan.md`, before any code | `wfactory approve <folder> plan` |
| `unit` | After each unit (or each parallel batch) | Running `wfactory run` again |
| `pr` | After integration, before anything leaves the machine | `wfactory approve <folder> pr` |

The gates apply only to documents the factory wrote. A `prd.md`, `spec.md` or `plan.md` that was already in the folder at `init` is treated as approved.

`--autonomy` picks the set of gates:

| Autonomy | Gates |
|----------|-------|
| `full` | none |
| `gated` (default) | `readiness`, `spec`, `plan`, `pr` |
| `supervised` | `readiness`, `spec`, `plan`, `unit`, `pr` |

For another combination, set `policy.gates` in `factory.json` (for example `["plan", "pr"]`); it overrides the preset.

### Steps: input and output

#### Init (`wfactory init`)

| | |
|---|---|
| **Input** | The feature folder and the project root |
| **Does** | Picks the starting point from what the folder has: `plan.md` → units; `spec.md` with test scenarios (written by `/workflow-specify`), or the old pair `prd.md` + product `spec.md` → plan stage; `prd.md`, `source.md` or a `spec.md` without scenarios (legacy, hand-written or draft) → readiness. Imports the units when there is a plan. Detects the stack and the test command. Sets the base of the pull request (the default branch, or `--base`) and the feature branch, creating and checking out `feature/<folder>` when on the base. Excludes the run state in `.git/info/exclude` and commits the documents on the feature branch. |
| **Output** | `factory.json` (and `implementation-status.md` initialized with pending units if `plan.md` was provided); the feature branch with a `docs(<folder>): add the feature documents` commit |

#### A. Readiness (agent)

| | |
|---|---|
| **Input** | `prd.md` (or `source.md`, or a legacy product `spec.md`, from which the agent first writes `prd.md`); the project code |
| **Does** | Checks the PRD against the workflow's maturity checklist, read from `skills/workflow-intake/references/conventions.md` (its single source): problem, users, goals and metrics, solution and alternatives, journeys, business rules, validation criteria, constraints, risks, scope. An item is missing only when writing the spec or the plan would force a guess of a product decision that belongs to the user; technical items are left to the next stage. Can read the project and write in the feature folder; cannot run commands. |
| **Output** | `ready`, the covered and missing items, and one question per missing decision. Ready → next stage (or the `readiness` gate, when the agent wrote `prd.md`). Not ready → `needs_human` with the questions. |

`wfactory answer <folder> readiness "<answers>"` makes the agent record the answers in `prd.md` and assess again. `wfactory approve <folder> readiness` skips the assessment: the user vouches for the PRD (refused when there is no `prd.md` nor a legacy `spec.md`). `wfactory reset <folder> readiness` also forgets that the agent wrote the PRD, so a PRD written by hand afterwards needs no gate.

#### B. Spec (agent)

| | |
|---|---|
| **Input** | `prd.md`, the project code, the `workflow-specify` skill |
| **Does** | Follows the skill without its interview and confirmations: analyses the codebase, writes the use cases, the Given/When/Then test scenarios with their test-level tags, the contracts and NFRs, and the PRD coverage; decides the architecture (in the spec for S/M, in `architecture.md` for L/XL). A technical decision with no basis to choose becomes a question (`needs_human`). |
| **Output** | `codebase-analysis.md`, `spec.md` and, for L/XL, `architecture.md` in the feature folder, committed on the feature branch. Then the `spec` gate. |

The factory then checks the spec by id: it must have test scenarios (`- **SC-n — ...**`), and every `J-n`, `BR-n` and `VC-n` of `prd.md` must appear in it (covered, or `not covered: <reason>` in the "PRD Coverage" table). A spec that fails the check fails the stage, and the retry receives the gaps. The planner runs with the `architecture` plugin too, for the architecture decisions of L/XL features.

#### C. Plan (agent)

| | |
|---|---|
| **Input** | `spec.md`, `architecture.md` (L/XL), `codebase-analysis.md`, the `workflow-plan` skill |
| **Does** | Follows the skill without its approval gate and writes the plan in the format the importer reads: each unit lists the spec scenarios it delivers, and every spec item is assigned to a unit. |
| **Output** | `plan.md`, committed on the feature branch; the units imported into `factory.json`; and `implementation-status.md` initialized with pending units. Then the `plan` gate. |

The factory parses the plan right away. A plan it cannot read (no `## Enabler N:` / `## Story N:` headings, unknown dependency, cycle) fails the stage, and the retry receives the parse error. It then checks the coverage by id: every `SC-n` of the spec in the acceptance criteria of exactly one unit, no unit citing a scenario the spec does not have, and every `API-n`, `DATA-n`, `INT-n`, `NFR-n` mentioned in the plan. A gap fails the stage the same way. Legacy specs (no `SC-n`) are not checked. A plan already in the folder at `init` gets the same check, as warnings (`warning: coverage: ...`); `wfactory check <folder>` runs it at any time. Ids on a `(dropped: <reason>)` line and plan rows marked `not planned: <reason>` are not gaps; ids in the frontmatter (`source: jira:BR-12`), code blocks and comments are ignored.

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
| **Input** | The unit's block from `plan.md`, followed by the scenarios it delivers, copied from `spec.md` (with their use case heading; an id the spec lacks is flagged); paths to the feature documents; the stack's `*-feature-development` skill; the test command; on a retry, the previous error, failing output and open review findings |
| **Does** | Implements the unit in the worktree. May edit files and run shell commands. May not commit, publish, call `gh` or use `sudo`. |
| **Output** | Changed files; the skill's phase documents; a handoff; every message in `trace.jsonl` |

The handoff is the agent's final answer, in a fixed format:

| Field | Content |
|-------|---------|
| `status` | `done`, `blocked` or `needs_human` |
| `files` | Source files created, modified or deleted (only these are committed) |
| `criteria_verified` / `criteria_unmet` | The acceptance criteria ids (`SC-3`, `E1-AC1`); the id or text of the inline criteria of older plans. The status and the board show unmet scenarios with their title from the spec |
| `scenario_tests` | One entry per criterion with a test, `SC-3: <test file>::<test name>`; the reviewer starts from it |
| `questions` | Questions for the user, when `needs_human` |
| `notes` | What was done and anything the user should know |

##### 4. Handoff check

| | |
|---|---|
| **Input** | The implementer's final answer |
| **Does** | Validates it against the handoff schema (one repair request if invalid). `needs_human` and `blocked` end the unit with that state. `done` with any `criteria_unmet` becomes `blocked`. Then each `[unit]`/`[integration]` scenario of the unit must be named (its `SC-n` id) in a changed file or in a `scenario_tests` file; the missing ones go back to the implementer, up to `max_test_fix_rounds` times, then the unit is `blocked`. |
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
| **Input** | The unit's block and scenarios, the declared files, the implementer's scenario-to-test map, the uncommitted changes, the stack's review skill |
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
| **Does** | After every batch of units, merges the ones just done into `factory/<feature>/integration` (created from the feature branch in its own worktree), together with the feature branch so documents committed later reach it too, and runs each test command there. The units that start later branch from it. When every unit is done, it runs the suite again only if the integration changed since the last green run (or the test commands changed), followed by the end-to-end suite when `e2e_command` is set (only here: partial integrations rarely make a whole journey; without it, a warning lists the spec's `[e2e]` scenarios to check by hand, and the pull request body repeats it), copies the final documents into it (`implementation-status.md` and the units' phase documents) and commits them, then removes the unit worktrees and branches it contains. No agent is involved. |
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

## Limits

- Claude Code only.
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
| `coverage.py` | Ids of the PRD, spec and plan: the scenarios of a unit, and the coverage checks of the spec and plan stages |
| `prompts.py` | Agent prompts and the pull request body |
| `worktree.py` | Git worktrees, merges, commits, publishing |
| `tester.py` | Test command detection and suite run |
| `runner.py` | Agent SDK layer: permission profiles, trace, output repair, timeout |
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
