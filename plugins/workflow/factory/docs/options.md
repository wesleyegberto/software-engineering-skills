# Options

Every choice is made once, at `wfactory init`, and stored in `factory.json` (all but `--base` in its `policy` object). This page explains them by topic; [`init` options](#init-options) lists the flags and [Policy](#policy-factoryjson) every field.

- [Autonomy and gates](#autonomy-and-gates)
- [Isolation: worktrees, the current branch or no commits](#isolation-worktrees-the-current-branch-or-no-commits)
- [Test commands](#test-commands)
- [Models and implementer](#models-and-implementer)
- [Pull request and base branch](#pull-request-and-base-branch)
- [`init` options](#init-options)
- [Policy (`factory.json`)](#policy-factoryjson)

## Autonomy and gates

A gate is a point where `run` stops and waits for a person.

| Gate | Stops | Approve with |
|------|-------|--------------|
| `readiness` | Only when the readiness stage wrote `prd.md` itself (from `source.md` or a legacy product `spec.md`), before the spec | `wfactory approve <folder> readiness` |
| `spec` | After the factory wrote `spec.md` (and `architecture.md`), before planning | `wfactory approve <folder> spec` |
| `plan` | After the factory wrote `plan.md`, before any code | `wfactory approve <folder> plan` |
| `unit` | After each unit (or each parallel batch) | Running `wfactory run` again |
| `verify` | After the integration, once the whole feature was verified against the PRD and the spec (report only; the plan is `verifying` meanwhile). Read the report, ask for the fixes (`wfactory fix`) or conclude | `wfactory approve <folder> verify` |
| `pr` | After integration and verification, before anything leaves the machine | `wfactory approve <folder> pr` |

The gates apply only to documents the factory wrote. A `prd.md`, `spec.md` or `plan.md` that was already in the folder at `init` is treated as approved.

`--autonomy` picks the set of gates:

| Autonomy | Gates |
|----------|-------|
| `full` | none |
| `gated` (default) | `readiness`, `spec`, `plan`, `verify`, `pr` |
| `supervised` | `readiness`, `spec`, `plan`, `unit`, `verify`, `pr` |

For another combination, set `policy.gates` in `factory.json` (for example `["plan", "pr"]`); it overrides the preset.

## Isolation: worktrees, the current branch or no commits

By default every unit runs in its own git worktree and the factory commits. Two `init` options change that, along two separate questions: *where* the units run and *whether the factory commits*:

```bash
wfactory init <folder> --no-worktree  # the current branch: units run in the checkout, committed one by one on the feature branch (`--in-place` is the same)
wfactory init <folder> --no-commit    # no commits: units run in the checkout and everything stays pending (also works outside git)
wfactory init <folder> --git-init     # the project has no git repository: create it (with an empty initial commit), then the default
```

Without a git repository that has a commit, the default cannot run: `init` warns and behaves as `--no-commit`. It never creates a repository on its own; `--git-init` does, and `--no-worktree` without git stops with that hint.

| Aspect | Worktrees (default) | `--no-worktree` | `--no-commit` |
|---|---|---|---|
| Where a unit runs | `.wfactory/worktrees/factory-<folder>-<slug>` | The project checkout | The project checkout |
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
| Feature verification (`verify` gate) | Yes: the commits of the integration branch | Yes: the commits of the feature branch | Yes: the changed files of the checkout against the branch it sits on (`git diff <branch>`), or, without git, the files the units declared |
| `wfactory fix` | Commits on the integration branch | Commits on the feature branch | Edits the files and commits nothing |
| Pull request | From `factory/<folder>/integration` | From the feature branch | Not opened |
| `wfactory clean` | Removes the worktrees and factory branches | Nothing to remove | Nothing to remove |
| Your checkout during the run | Free to use (stay on the feature branch) | Owned by the factory: do not edit it | Owned by the factory: do not edit it |
| Needs git with a commit | Yes (else it runs as `--no-commit`) | Yes (`--git-init` creates it) | No |

Use `--no-worktree` when worktrees get in the way (heavy dependency installs per worktree, tools tied to the project path, local services) and you want every unit on the branch you are on. You lose parallelism and the isolation of your checkout; you keep a commit, a test run and an independent review per unit, the final suite and the pull request. Use `--no-commit` when you want the factory to leave the git history to you, or the project has no git.

How the branches carry the documents is in [Branches and documents](internals.md#branches-and-documents).

## Test commands

The orchestrator runs the tests itself, after every unit and again on the integrated result; the agents' own claims are not trusted.

- **Unit suite:** `init` detects one command per stack. `--test-command "<cmd>"` replaces it for every stack; `--no-tests` turns the step off (then only the handoff check and the review check a unit). Per stack: `policy.test_commands`, e.g. `{"python": "uv run pytest -q", "node": "npm test"}` (`"*"` applies to every stack).
- **End-to-end suite:** `--e2e-command "<cmd>"` runs once, on the final integration, for the spec's `[e2e]` scenarios. Without it they stay manual checks, listed as a warning and in the pull request body.
- **Nothing is discovered automatically.** The default test command is the unit suite only. Integration suites the runner skips by default (for example Maven `*IT` classes, which need `-Dtest='*IT'` or `verify`), smoke suites and end-to-end suites run only if their commands are in `--test-command`/`policy.test_commands` (every unit) or `--e2e-command` (final integration). The `/workflow-factory` skill inspects the project and proposes them at `init`; chain several commands with `&&` or a script. Changing them after units are done needs `init --force`, which discards progress.
- **Fix rounds:** a failing suite goes back to the implementer up to `max_test_fix_rounds` times; each suite run has `test_timeout_s`.

Detected test commands: `./mvnw test`, `mvn test`, `./gradlew test` or `gradle test` (Java); `npm test`, `pnpm test` or `yarn test` when `package.json` has a `test` script (Node.js, Next.js, React); `uv run pytest` or `python -m pytest` (Python).

## Models and implementer

The implementer follows one of two process guides (`--implementer`):

- **`skill` (default):** The implementer agent loads the stack's process skill (such as `java:java-feature-development` or `python:python-feature-development`).
- **`internal`:** The orchestrator embeds the stack's profile directly into the agent prompt from `profiles.py` (persona, delivery structure, developer rules, test rules, security checklist and verification gates). This keeps the prompt compact, avoids loading the full external skill, and ensures strict adherence to stack standards. Run `wfactory stacks [stack]` to view the exact profile for any stack.

`--context lean` (default) loads only the plugins a role needs; `--context full` loads every plugin you have installed.

Default model per role (Claude model IDs):

| Role | Runs | Default |
|------|------|---------|
| `analyst` | Readiness check of the PRD | `claude-sonnet-5-5` |
| `planner` | Spec and plan | `claude-opus-5-5` |
| `implementer` | Each unit, and its fix rounds | `claude-sonnet-5-5` |
| `reviewer` | Review of each unit | `claude-sonnet-5-5` |

The spec and the plan run once per feature and decide everything that follows, so they get the deeper model. Units are small and run many times. Change one with `wfactory init --model reviewer=claude-haiku-5-5`, all with `--model all=claude-opus-5-5`, or edit `policy.models`.

The agents load no MCP servers and see only the tools their role needs. Both keep the prompt small and its cache stable; with the account's connectors loaded, every request carried their tool definitions and the cache was rewritten at the start of each run.

The cost shown by `wfactory status` is the nominal API price reported by Claude Code. On a subscription it is not billed, but it shows how much of the usage limit a run consumes.

## Pull request and base branch

- **Base:** the pull request goes to the repository's default branch, or to `--base <branch>`. When `init` runs on the base, it creates and checks out `feature/<folder>`; on any other branch, that branch is the feature branch.
- **Publishing:** after the integration (and the `pr` gate), the branch is pushed to `origin` and the PR opened with `gh`. `--no-pr` (`open_pr: false`) stops at the branch. Without an `origin` remote the run also ends at the branch. With `--no-worktree` the PR goes from the feature branch; with `--no-commit` nothing is committed, so there is no PR.

## `init` options

| Group | Option | Effect | Policy field |
|---|---|---|---|
| Gates | `--autonomy full\|gated\|supervised` | Which gates apply (default `gated`); see [Autonomy and gates](#autonomy-and-gates) | `autonomy` |
| Isolation | `--no-worktree` (`--in-place`) | No worktrees: units run one by one in the project checkout, each committed on the feature branch; the final suite and the PR run from that branch | `worktree: false`, `in_place: true` |
| Isolation | `--no-commit` | Units run in the project root and nothing is committed: no branches, no integration and no PR; the verification reads the changed files | `worktree: false` |
| Isolation | `--git-init` | The project has no git repository: create it, with an empty initial commit | — |
| Isolation | `--parallel <n>` | Units running at the same time (default 1; worktrees only) | `parallel` |
| Tests | `--test-command "<cmd>"` | Use this command for every stack instead of the detected one | `test_commands: {"*": "<cmd>"}` |
| Tests | `--no-tests` | Turn the test step off | `test_commands: {}` |
| Tests | `--e2e-command "<cmd>"` | End-to-end suite, run once on the final integration (the spec's `[e2e]` scenarios); default: not run | `e2e_command` |
| Agents | `--model <role>=<model>` | Model for a role (`analyst`, `planner`, `implementer`, `reviewer` or `all`); repeatable | `models` |
| Agents | `--agent <cli>` | Agent CLI that runs the roles (default `claude`; see [Agent CLIs](internals.md#agent-clis)). `init` warns when its binary is missing | `agent`, `agents` |
| Agents | `--implementer skill\|internal` | `skill` (default): the stack's `*-feature-development` skill; `internal`: the built-in stack profiles (`profiles.py`) | `implementer` |
| Agents | `--context lean\|full` | `lean` (default) loads only the plugins a role needs; `full` loads everything the user has installed | `context` |
| Agents | `--stage-context fresh\|chain` | `fresh` (default): every stage starts an empty session and the documents are the only hand-over. `chain`: the plan continues the session that wrote the spec, only while that session is younger than the prompt-cache TTL (otherwise it starts fresh) | `stage_context` |
| Agents | `--cache-ttl default\|5m\|1h` | Prompt-cache TTL asked of the Claude CLI for the agents: `1h` sets `ENABLE_PROMPT_CACHING_1H` (a 1-hour cache write costs twice a 5-minute one), `5m` sets `FORCE_PROMPT_CACHING_5M`, `default` leaves the CLI's own rule. Whether the CLI honours it for headless runs depends on its version and plan | `cache_ttl` |
| Agents | `--no-resolution` | Do not pick plugins, skills and MCP servers by stack, task and project from `resolution.toml` (see [Configure the factory](configuration.md#skills-plugins-and-mcp-servers-by-stack-and-task-wfactory-resolve)); only the plugins of the stack load | `resolution: false` |
| Delivery | `--no-pr` | Do not publish the branch or open the pull request | `open_pr: false` |
| Delivery | `--base <branch>` | Branch the pull request goes to (default: the repo's default branch). When `init` runs on it, it creates and checks out `feature/<folder>` | `base_branch` (top level) |
| Setup | `--wfactory-dir <dir>` | The factory's folder in the project: `resolution.toml`, the links to your skills and the worktrees. Default `$WFACTORY_DIR`, else `.wfactory`; relative to the project (no `..`) or absolute | `wfactory_dir`, `worktrees_dir` |
| Setup | `--no-gitignore` | Do not add the factory's block to the project's `.gitignore` (the paths stay excluded locally) | `update_gitignore: false` |
| Setup | `--repo <path>` | Project root; the default is the git root of the folder | — |
| Setup | `--force` | Recreate an existing `factory.json` (recorded progress is lost) | — |

## Policy (`factory.json`)

`init` writes the `policy` object of `factory.json` from its options. To change one later, edit the file while no `wfactory` process is running for the feature (the dashboard shows a live run); the next command reads it. `init --force` also changes it, but recreates the whole file and loses the recorded progress.

```json
{
  "policy": {
    "autonomy": "gated",
    "parallel": 2,
    "test_commands": {"python": "uv run pytest -q"},
    "e2e_command": "npx playwright test",
    "models": {"reviewer": "claude-opus-5-5"},
    "max_attempts": 3
  }
}
```

### Gate fields

| Field | Default | Meaning | `init` flag |
|-------|---------|---------|-------------|
| `autonomy` | `gated` | Preset of gates (see [Autonomy and gates](#autonomy-and-gates)) | `--autonomy` |
| `gates` | none | Explicit list of gates; overrides `autonomy` | — |

### Isolation and git fields

| Field | Default | Meaning | `init` flag |
|-------|---------|---------|-------------|
| `worktree` | true | One git worktree per unit | `--no-worktree`, `--no-commit` |
| `in_place` | false | With `worktree` false: units run one by one in the checkout, committed on the feature branch (false too: `--no-commit`, nothing committed) | `--no-worktree` |
| `worktrees_dir` | `.wfactory/worktrees` | Where the worktrees go, relative to the project root (factories created before this setting keep `.claude/worktrees`) | — |
| `wfactory_dir` | `.wfactory` | The factory's folder in the project: `resolution.toml`, the links to your skills (`.generated/`) and, by default, the worktrees (`<wfactory_dir>/worktrees`). Set it at `init` with `--wfactory-dir DIR`, else `$WFACTORY_DIR`, else `.wfactory`; relative to the project root (no `..`) or absolute. `wfactory resolve` takes the same `--wfactory-dir` and `$WFACTORY_DIR`. Moving it later means moving the files and re-running `init`. | `--wfactory-dir` |
| `update_gitignore` | true | Add a marked block to the project's `.gitignore` with what the factory generates: the whole `wfactory_dir` folder (worktrees, links to your skills, `resolution.toml`) and the run state of every feature and commit that file on the feature branch; needs `commit_docs`; a `.gitignore` with uncommitted changes is left alone | `--no-gitignore` |
| `parallel` | 1 | Units running at the same time; needs worktrees (ignored with `in_place`) | `--parallel` |
| `commit_undeclared` | false | Also commit what a unit left in its worktree that its handoff did not declare (outside the feature folder and `.claude/`; git-ignored files stay out). Off, only the declared files are committed and the rest is reported as `left out of the commit`. Turn it on for large refactors, where the implementer forgets files and the integration then fails to compile | `--commit-undeclared` |
| `commit_docs` | true | Commit the feature documents: on the feature branch after `init` and each stage, and the final ones on the integration branch (in place: the feature branch) | — |
| `incremental_integration` | true | Merge each unit into the integration branch as soon as it is done and run the suite there; later units start from it | — |
| `delete_unit_branches` | true | After the integration, remove the worktree, branch and saved attempts of every unit it contains (a worktree with uncommitted changes to tracked files is kept) | — |
| `open_pr` | true | Publish the integration branch (in place: the feature branch) and open the pull request | `--no-pr` |

### Test and review fields

| Field | Default | Meaning | `init` flag |
|-------|---------|---------|-------------|
| `test_commands` | detected | Test command per stack (`"*"` applies to every stack); empty turns the test step off | `--test-command`, `--no-tests` |
| `e2e_command` | none | End-to-end suite, run on the final integration after the test commands; without it, the integration warns about the spec's `[e2e]` scenarios | `--e2e-command` |
| `max_test_fix_rounds` | 2 | Fix rounds after a failing suite | — |
| `test_timeout_s` | 900 | Time limit per suite run, in seconds | — |
| `max_verify_fix_rounds` | 2 | Rounds of `wfactory fix` at the verify gate; `0` turns them off | — |
| `max_review_rounds` | 2 | Fix rounds after a review that requests changes; `0` turns the review off | — |
| `verify` | `true` | Verify the integrated feature against the PRD and the spec (skill `workflow-verify`, mode `feature`), report only | `--no-verify` |

### Agent and limit fields

| Field | Default | Meaning | `init` flag |
|-------|---------|---------|-------------|
| `implementer` | `skill` | `skill`: follows stack's `*-feature-development` skill; `internal`: uses built-in stack profiles (`profiles.py`) | `--implementer` |
| `context` | `lean` | Which plugins the agents load | `--context` |
| `stage_context` | `fresh` | `chain`: the plan continues the spec's session while it is within the cache TTL | `--stage-context` |
| `cache_ttl` | `default` | Prompt-cache TTL asked of the Claude CLI (`default`, `5m`, `1h`); also the age limit of `stage_context: chain` (5 minutes unless `1h`) | `--cache-ttl` |
| `resolution` | `true` | In `lean` context, pick plugins, skills and MCP servers by stack, task and project from `<wfactory_dir>/resolution.toml` | `--no-resolution` |
| `validations` | `{}` | Project folder → checks run after that project's tests (lint, types, build); filled at `init` from `projects.<folder>.validate` of `resolution.toml` | none |
| `agent` | `claude` | Agent CLI that runs the roles | `--agent` |
| `agents` | none | Agent CLI per role, overriding `agent` (e.g. `{"reviewer": "claude"}`) | none |
| `models` | see [Models and implementer](#models-and-implementer) | Model per role; overrides the defaults. `"inherit"` uses the user's Claude Code default | `--model` |
| `max_attempts` | 2 | Runs per unit or stage before `reset` is required | — |
| `max_turns_per_unit` | 80 | Turn limit **per agent run**, not per unit: a unit with fix rounds and a review makes several runs | — |
| `timeout_s_per_unit` | 3600 | Time limit **per agent run**, in seconds (the same applies to the stages) | — |
| `max_budget_usd_per_unit` | none | Nominal cost limit **per agent run**; a unit with two fix rounds and a review can spend up to four times it | — |
