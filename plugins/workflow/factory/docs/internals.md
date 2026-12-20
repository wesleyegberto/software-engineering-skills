# Internals

The [flow overview](../README.md#how-a-run-works) shows the path; this page details where the documents live and what each step takes in, does and leaves behind.

- [Branches and documents](#branches-and-documents)
- [Files the factory writes](#files-the-factory-writes)
- [Steps: input and output](#steps-input-and-output)
- [Code layout](#code-layout)
- [Tests](#tests)

## Branches and documents

The feature's documents are versioned with the code, as GitHub Spec Kit and Kiro do: they live on a feature branch, the units start from it, and the pull request carries both. Your default branch is never committed to.

| Branch | Holds | Created by |
|--------|-------|------------|
| `feature/<folder>` (or the branch you were on) | `prd.md`, `spec.md`, `architecture.md`, `plan.md`, `codebase-analysis.md` | `init` |
| `factory/<folder>/<unit>` (worktrees only) | One unit's commit, on top of the integration branch as it was when the unit started (or of the feature branch, for the first units). Removed once the integration contains it | Each unit |
| `factory/<folder>/integration` (worktrees only) | The feature branch, every unit (merged as each is done) and a final docs commit (`implementation-status.md`) | The first unit done |

- **Init:** on the repo's default branch (or the one given with `--base`), `init` creates `feature/<folder>` and checks it out; the feature folder goes along, as with `git switch`. On any other branch, that branch is the feature branch. Uncommitted changes elsewhere also go along and are listed as a warning; the factory never commits them (in place, they keep the first unit from starting until you commit or stash them).
- **Documents commits:** after `init` and after each stage (readiness, spec, plan), the documents are committed on the feature branch (`docs(<folder>): …`), and only them. Every unit worktree therefore has the spec and the plan.
- **The documents decide the stage gates:** `readiness`, `spec` and `plan` are satisfied when `prd.md`, `spec.md` (and `architecture.md`) or `plan.md` has `status: approved` (the plan also when `implementing`, `verifying` or `done`); `factory.approvals` is a cache kept in line with the files at each `run`, and it decides only for documents without a status (older runs). `approve` and `revise` (which returns the document to `draft`) write the field. See `artifacts.py`.
- **Run state stays out of git:** `factory.json`, `.factory.*`, the whole `artifacts/` folder (the units' phase documents, traces, logs, answers), `memory.md` (the conductor's notes) and `implementation-status.md` (rewritten on every change; committed once, at the end) go to the local `.git/info/exclude`, as do the factory worktrees. The rule holds on every branch, so switching back to the default branch and pulling the merged pull request never collides with local files.
- **Pull request:** from the integration branch (in place: the feature branch) into the default branch (or `--base`).
- **During the run**, keep the checkout on the feature branch: `run` stops and asks you to switch back otherwise. After the integration you can switch freely.
- **Other isolation modes:** `--no-worktree` (`--in-place`) keeps the feature branch and the documents commits but creates no `factory/...` branches: each unit is committed straight on the feature branch, and the PR goes from it. `--no-commit` creates no branches and no commits. Without a git repository with a commit, the factory runs as `--no-commit` (`--git-init` creates the repository). See [Isolation](options.md#isolation-worktrees-the-current-branch-or-no-commits).
- `"commit_docs": false` in the policy turns the documents commits off.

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
    ├── integration/test-output.log  suite runs of the integration
    └── dashboard-run.log            output of runs started from the dashboard

.wfactory/worktrees/factory-<folder>-<slug>/         working directory of a unit (worktrees only)
.wfactory/worktrees/factory-<folder>-integration/    working directory of the integration (worktrees only)

~/.local/state/wfactory/registry.json             features known to the dashboard
~/.local/state/wfactory/inbox/<session>.json      one interactive session that reports through hooks (`wfc pane`)
~/.local/state/wfactory/panes/<hash>.json          the discovery pane and Claude session of a feature folder
.git/info/exclude                                  run state and factory worktrees, kept out of git
refs/factory-attempts/<folder>/<slug>/<n>          a unit's earlier attempt, saved before a retry
```

The Markdown documents are committed (see [Branches and documents](#branches-and-documents)); everything else in the feature folder is run state, local to the machine.

`<slug>` is the unit id plus its title in kebab-case, e.g. `s1-export-orders`. With worktrees, branches follow the same names: `factory/<folder>/<slug>` and `factory/<folder>/integration`. `--in-place` and `--no-worktree` create neither.

## Steps: input and output

### Init (`wfactory init`)

| | |
|---|---|
| **Input** | The feature folder and the project root |
| **Does** | Picks the starting point from what the folder has: `plan.md` → units; `spec.md` with test scenarios (written by `/workflow-specify`) → plan stage; `prd.md`, `source.md` or a `spec.md` without scenarios (legacy, alone or next to a `prd.md`, hand-written or draft) → readiness, and the spec stage migrates it with `/workflow-specify`'s legacy rule. Imports the units when there is a plan. Detects the stack and the test command. Sets the base of the pull request (the default branch, or `--base`) and the feature branch, creating and checking out `feature/<folder>` when on the base. Excludes the run state in `.git/info/exclude` and commits the documents on the feature branch. |
| **Output** | `factory.json` (and `implementation-status.md` initialized with pending units if `plan.md` was provided); the feature branch with a `docs(<folder>): add the feature documents` commit |

### A. Readiness (agent)

| | |
|---|---|
| **Input** | `prd.md` (or `source.md`, or a legacy product `spec.md`, from which the agent first writes `prd.md`); the project code |
| **Does** | Checks the PRD against the workflow's maturity checklist, read from `skills/workflow-intake/references/prd-template.md` (its single source): problem, users, goals and metrics, solution and alternatives, journeys, business rules, validation criteria, constraints, risks, scope. An item is missing only when writing the spec or the plan would force a guess of a product decision that belongs to the user; technical items are left to the next stage. Can read the project and write in the feature folder; cannot run commands. |
| **Output** | `ready`, the covered and missing items, and one question per missing decision. Ready → next stage (or the `readiness` gate, when the agent wrote `prd.md`). Not ready → `needs_human` with the questions. |

`wfactory answer <folder> readiness "<answers>"` makes the agent record the answers in `prd.md` and assess again. `wfactory approve <folder> readiness` skips the assessment: the user vouches for the PRD (refused when there is no `prd.md` nor a legacy `spec.md`). `wfactory reset <folder> readiness` also forgets that the agent wrote the PRD, so a PRD written by hand afterwards needs no gate.

### B. Spec (agent)

| | |
|---|---|
| **Input** | `prd.md`, the project code, the `workflow-specify` skill |
| **Does** | Follows the skill without its interview and confirmations: analyses the codebase, writes the use cases, the Given/When/Then test scenarios with their test-level tags, the contracts and NFRs, and the PRD coverage; decides the architecture (in the spec for S/M, in `architecture.md` for L/XL). A technical decision with no basis to choose becomes a question (`needs_human`). |
| **Output** | `codebase-analysis.md`, `spec.md` and, for L/XL, `architecture.md` in the feature folder, committed on the feature branch. Then the `spec` gate. |

The factory then checks the spec by id: it must have test scenarios (`- **SC-n — ...**`), and every `J-n`, `BR-n` and `VC-n` of `prd.md` must appear in it (linked with `← <id>` from a use case or scenario, or `not covered: <reason>` under "Not Covered"). A spec that fails the check fails the stage, and the retry receives the gaps. The planner runs with the `architecture` plugin too, for the architecture decisions of L/XL features.

### C. Plan (agent)

| | |
|---|---|
| **Input** | `spec.md`, `architecture.md` (L/XL), `codebase-analysis.md`, the `workflow-plan` skill |
| **Does** | Follows the skill without its approval gate and writes the plan in the format the importer reads: each unit lists the spec scenarios it delivers, and every spec item is assigned to a unit. |
| **Output** | `plan.md`, committed on the feature branch; the units imported into `factory.json`; and `implementation-status.md` initialized with pending units. Then the `plan` gate. |

The factory parses the plan right away. A plan it cannot read (no `## Enabler N:` / `## Story N:` headings, unknown dependency, cycle) fails the stage, and the retry receives the parse error. It then checks the coverage by id: every `SC-n` of the spec in the acceptance criteria of exactly one unit, no unit citing a scenario the spec does not have, and every `API-n`, `DATA-n`, `INT-n`, `NFR-n` mentioned in the plan. A gap fails the stage the same way. Legacy specs (no `SC-n`) are not checked. A plan already in the folder at `init` gets the same check, as warnings (`warning: coverage: ...`); `wfactory check <folder>` runs it at any time. Ids on a `(dropped: <reason>)` line and plan rows marked `not planned: <reason>` are not gaps; ids in the frontmatter (`source: jira:BR-12`), code blocks and comments are ignored.

Stages B and C may only write in the feature folder. A file changed elsewhere in the project is reported as a warning in `wfactory status`.

### D. Units

`run` picks every unit whose dependencies are done and runs up to `parallel` of them at the same time, each in its own worktree. With `--no-worktree`, it runs one at a time in the project checkout, a retry before a new unit; with `--no-commit`, one at a time in the project root. Each unit goes through seven steps; the *workspace* below is the unit's worktree, or the checkout.

#### 1. Preconditions

| | |
|---|---|
| **Input** | `factory.json`, the unit id |
| **Does** | Under a file lock, checks that the unit is not done or running, has every dependency done and has attempts left. In place, the checkout must also be on the feature branch and clean outside the feature folder and `.claude/` (a retry or an answer resumes on what the unit left). Marks it `running`. |
| **Output** | Unit `running`; or a refusal with the reason and no state change |

#### 2. Workspace

| | |
|---|---|
| **Input** | The project repository, the integration branch (or the feature branch), the branches of the unit's dependencies |
| **Does** | Creates the branch `factory/<feature>/<slug>` from the integration branch, which already holds every unit done so far, or from the feature branch when there is none yet (both carry the documents). Checks it out in `.wfactory/worktrees/factory-<feature>-<slug>` and merges the dependency branches into it, which is a no-op when they are already in. A retry reuses the worktree, after saving the last attempt to a ref. |
| **Output** | An isolated working directory that already contains the dependencies' work |

With `--no-worktree`, the workspace is the checkout itself, which already holds every unit done so far; a retry first saves the last attempt to a ref. With `--no-commit`, it is the project root and nothing is saved.

#### 3. Implementer (agent)

| | |
|---|---|
| **Input** | The unit's block from `plan.md`, followed by the scenarios it delivers, copied from `spec.md` (with their use case heading; an id the spec lacks is flagged); paths to the feature documents; the stack's `*-feature-development` skill; the test command; on a retry, the previous error, failing output and open review findings |
| **Does** | Implements the unit in the workspace. May edit files and run shell commands. May not commit, publish, call `gh` or use `sudo`. |
| **Output** | Changed files; the skill's phase documents; a handoff; every message in `trace.jsonl` |

The handoff is the agent's final answer, in a fixed format:

| Field | Content |
|-------|---------|
| `status` | `done`, `blocked` or `needs_human` |
| `files` | Source files created, modified or deleted (only these are committed) |
| `criteria_verified` / `criteria_unmet` | The acceptance criteria ids (`SC-3`, `E1-AC1`); the id or text of the inline criteria of a plan without `spec.md`. The status and the board show unmet scenarios with their title from the spec |
| `scenario_tests` | One entry per criterion with a test, `SC-3: <test file>::<test name>`; the reviewer starts from it |
| `questions` | Questions for the user, when `needs_human` |
| `notes` | What was done and anything the user should know |

#### 4. Handoff check

| | |
|---|---|
| **Input** | The implementer's final answer |
| **Does** | Validates it against the handoff schema (one repair request if invalid). `needs_human` and `blocked` end the unit with that state. `done` with any `criteria_unmet` becomes `blocked`. Then each `[unit]`/`[integration]` scenario of the unit must be named (its `SC-n` id) in a changed file or in a `scenario_tests` file; the missing ones go back to the implementer, up to `max_test_fix_rounds` times, then the unit is `blocked`. |
| **Output** | A valid handoff in `factory.json`; the unit continues only on a clean `done` |

#### 5. Test suite

| | |
|---|---|
| **Input** | The workspace, the test command for the unit's stack |
| **Does** | The orchestrator runs the command itself, with `CI=true` and a time limit, in its own process group. Any non-zero exit code is a failure: the last lines of the output go back to the implementer in its own session, up to `max_test_fix_rounds` times. When the command ends, whatever it left running (dev servers, watchers) is stopped; on timeout, the whole group is killed. |
| **Output** | One test record per run; full output in `test-output.log` (rotated to `test-output.log.1` past 5 MB); the unit continues when the suite passes, or is `blocked` |

The whole suite runs, so a failure that already existed before the unit also blocks it.

#### 6. Review (agent)

| | |
|---|---|
| **Input** | The unit's block and scenarios, the declared files, the implementer's scenario-to-test map, the uncommitted changes, the stack's review skill |
| **Does** | A separate, read-only agent in a clean session loads the skill `workflow:workflow-verify` (mode `unit`): each acceptance criterion is really implemented, scope, tests that name their scenario; then it loads the stack's review skill for the code review (bugs, security, patterns). |
| **Output** | A verdict, a summary and findings (severity, file, line, description, suggestion); messages in `review-trace.jsonl` |

Critical and high findings block the approval, even under an `approved` verdict. The implementer fixes them in its own session, the suite runs again, and the work is reviewed again, up to `max_review_rounds` times.

#### 7. Commit

| | |
|---|---|
| **Input** | The worktree, the files declared in the handoff |
| **Does** | Commits the declared files on the unit's branch as `feat(<feature>): <id> <title>`. Generated files (caches, lockfiles) stay out. |
| **Output** | One commit on `factory/<feature>/<slug>`; unit `done`; a warning listing whatever was left uncommitted |

With `--no-worktree`, the commit goes on the feature branch and takes every change outside the feature folder and `.claude/`: the checkout was clean when the unit started, so that is exactly what the reviewer saw. With `--no-commit` nothing is committed.

### E. Integration

Incremental: it starts with the first unit done, not at the end.

| | |
|---|---|
| **Input** | The branches of the units done; the test commands of the policy |
| **Does** | After every batch of units, merges the ones just done into `factory/<feature>/integration` (created from the feature branch in its own worktree), together with the feature branch so documents committed later reach it too, and runs each test command there. The units that start later branch from it. When every unit is done, it runs the suite again only if the integration changed since the last green run (or the test commands changed), followed by the end-to-end suite when `e2e_command` is set (only here: partial integrations rarely make a whole journey; without it, a warning lists the spec's `[e2e]` scenarios to check by hand, and the pull request body repeats it), copies the final documents into it (the feature documents and `implementation-status.md`; `artifacts/` stays local) and commits them, then removes the unit worktrees and branches it contains. No agent is involved. |
| **Output** | The integration branch with the whole feature and its documents; test records and `artifacts/integration/test-output.log`; `implementation-status.md` updated with integration test status |

Before any unit starts, `run` also checks the integration branch (the suite runs again only if it changed, or failed last time), so no agent starts on top of a broken integration. A merge conflict or a failing suite stops the run with `attention` right after the unit that caused it, before the next ones build on top: units running at the same time (`parallel`) are the ones that can conflict. Resolve the conflict, or fix the suite, in the integration worktree (the message gives the path and the command), commit there, and run again: merges that are already in are skipped, and the suite runs again because the integration changed.

Turn it off with `"incremental_integration": false`: then the integration runs once, after every unit, and units start from the feature branch.

In place there is nothing to merge: the units are already in sequence on the feature branch. When every unit is done, the suite and the end-to-end suite run in the checkout (again only if something changed since the last green run), and the final documents are committed on the feature branch. A failure names the checkout: fix it there, commit, and run again. With `--no-commit` the integration is a no-op: nothing is merged and no final suite runs.

### E2. Verification

Runs once the integration is done and its suite is green, unless `verify` is off (`--no-verify`).

| | |
|---|---|
| **Input** | The integration branch (in place: the feature branch), the feature documents (PRD, spec, plan, architecture) |
| **Does** | Sets the plan to `verifying`, then a separate, read-only agent in a clean session (profile `verifier`: the reviewer's tools plus subagents) loads the skill `workflow:workflow-verify` (mode `feature`, `context: clean`) and checks the whole change; above the skill's fan-out threshold (large diff, L/XL, fullstack) it splits the work into review lenses (one conformance lens, one code-review lens per stack) run as parallel read-only subagents and merges their findings. It checks `git diff <feature branch>...<integration head>` (`--no-worktree`: from the base branch; `--no-commit`: `git diff <branch the work sits on>`, that is the uncommitted work, and the new files are read directly; without git, the files the units declared in their handoffs), against the PRD and the spec: every scenario, validation criterion, business rule and contract, the contracts between units and anything the units dropped. |
| **Output** | A verdict, findings, an acceptance matrix and the scenarios left for a person; the report in `artifacts/_verify/verify.md` and messages in `artifacts/_verify/trace.jsonl` |

The verification itself is report only. With the `verify` gate (the default), `run` stops with the assessment; read the report, then ask for final adjustments with `wfactory fix <folder> ["what else to change"] [--finding F1]` (the dashboard's **Apply fixes**) or conclude. `fix` runs one implementer in the integration worktree on the critical and high findings (or the ones you name) and on your comments, runs the suite (with the usual fix rounds), commits on the integration branch, drops the result and the approval, and counts a round (`max_verify_fix_rounds`, 2 by default); the next `run` verifies the new commit. It refuses once the branch was published or the verification concluded. You can still reset a unit or commit a fix by hand. Conclude with `wfactory approve <folder> verify`. Without the gate (`--autonomy full`) the run goes on to the pull request and the result stays in `wfactory status`. The plan stays `verifying` until whoever concludes the run sets it to `done`. `wfactory reset <folder> verify` discards the result and verifies again.

### F. Pull request

Runs after integration, when the policy allows it (`open_pr`), the project has an `origin` remote and the `pr` gate is approved.

| | |
|---|---|
| **Input** | The integration branch (in place: the feature branch), the base of the pull request set at `init` (the default branch, or `--base`), the state of the units |
| **Does** | Publishes the integration branch to `origin` (never forced) and opens the pull request with the GitHub CLI. The body lists the units with their test and review results and the implementers' notes. |
| **Output** | The pull request URL in `factory.json` and recorded in `implementation-status.md` |

Without an `origin` remote, or with `--no-pr`, the run ends at the integration branch (in place: the feature branch). With `--no-commit` no pull request is opened.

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

## Code layout

| Module | Role |
|--------|------|
| `models.py` | `Factory`, `Stage`, `Node`, `Integration`, `Policy` and the agent output schemas |
| `state.py` | `factory.json` read/write, lock, graph queries, status rendering |
| `wfcore/` | Standard-library code shared with `/workflow-implement` (see below): plan parsing, stack and project detection, coverage ids, the text helpers of a unit prompt |
| `plan.py` | `plan.md` importer: builds the `Node`s from `wfcore.plan.parse_plan` |
| `stacks.py` | Stack detection and plugin lookup (re-exports `wfcore.stacks`) |
| `coverage.py` | Ids of the PRD, spec and plan: the scenarios of a unit, and the coverage checks of the spec and plan stages (re-exports `wfcore.coverage`) |
| `prompts.py` | Agent prompts and the pull request body; the unit's scenario, reference and project-note text comes from `wfcore.unit` |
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
| `artifacts.py` | The documents as gate state: `status` in the frontmatter of `prd.md`, `spec.md` and `plan.md` |
| `inbox.py` | What waits for you (gates, questions, failures, sessions that report through hooks); `summary` |
| `wf.py` | The `wfc` command: `idea` (source.md), `pane` (tmux pane with a real `claude` session), and the launcher of the `factory-conductor` agent |
| `cli.py` | `wfactory` command (`wfactory chat` starts the same launcher as `wfc`) |

### Shared with `/workflow-implement`

`wfcore/` is a generated copy: the canonical source is `scripts/shared/wfcore/` at the repository root and `scripts/sync-shared.sh` copies it into the factory and into `skills/workflow-implement/scripts/wfcore/` (`--check` fails when a copy drifts). It is standard library only, so the skill's scripts run with plain `python3`, without the factory or `uv`. Edit the canonical files, never the copies.

Only this library is shared. `/workflow-implement` has its own scripts (`plan_units.py`, `extract_unit.py`, `detect_stack.py`, `impl_status.py`, `quality_result.py`, `unit_check.py`), its own state (`implementation-status.md`, not `factory.json`) and its own checks (`verify.sh`, not `tester.py`). Both write under `artifacts/<stack>/<slug>/`. `wfactory units` and `wfactory unit-prompt` no longer exist: the skill's scripts replaced them.

## Tests

```bash
uv run pytest
```

The suite uses simulated agents, real git repositories (including a local bare remote) and real shell commands in temporary folders. It makes no model calls and never calls `gh`.

`tests/conftest.py` points `WFACTORY_STATE_DIR` at a temporary folder, so no test writes to the real dashboard registry. For a manual check of the board, see the sample data in [Watching a run](../README.md#watching-a-run).
