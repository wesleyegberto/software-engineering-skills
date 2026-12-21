---
name: workflow-factory
description: Runs and configures the workflow factory (`wfactory`), an orchestrator that takes a feature from a PRD, a spec or an approved plan to a pull request with headless agents - writes the missing spec and plan, implements each enabler and story in its own git worktree, runs the tests and each project's validation group, has every unit reviewed independently, merges and opens the pull request at approval gates; also resumes, inspects and cleans a run. It also configures what the agents load (plugins, skills, MCP servers per stack, task type and monorepo project; the user's own skills mapped by words or by a model with `--classify`; `.wfactory/resolution.toml`). Use when the user says "run the factory", "implement with the factory", "take this PRD or plan to a PR", "resume the factory run", "factory status", "which skills does the factory load", "map my skills to stacks", "wfactory resolve", "validation group per project", "turn off skill resolution". Claude Code only; needs uv and git.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "4.0.0"
---

# Workflow: Factory

You drive the `wfactory` command line tool and talk to the user. The tool does the work: it writes the missing documents, picks the order of the units, creates the worktrees, runs the agents, the tests and the reviews, commits, merges and opens the pull request. You start it, wait, relay its questions and gates, and report the result.

Do not write the PRD, the spec or the plan, implement, fix or review code yourself in this skill, and do not edit the worktrees. If something cannot pass, report it and let the user decide.

## Factory run or `/workflow-implement`

To drive the discovery, the factory and several projects from one terminal, the user can start the `factory-conductor` agent (`wfc` or `wfactory chat`). This skill is what that agent follows for the factory commands.

Alternative to `/workflow-implement` (comparison in the plugin's `README.md`). Use one or the other for a feature, not both.

## What the user wants

- **Run, resume or inspect a feature** (a folder, a PRD, a spec, a plan; "status"; "resume"; "clean"): Steps 0 to 4 below.
- **Configure what the agents load** (skills, plugins and MCP servers per stack and task, the user's own skills, the projects of a monorepo and their validation groups, tags, turning the resolution off): read `references/resolve.md` and follow it. It only needs Step 1 (preflight) of this file. The mapping is read at `wfactory init`, so for a new feature offer it **before** Step 2.
- **Both** (the usual first run of a monorepo or of a project with skills of its own): configure first, then run.

---

## Step 0 — Locate the feature

1. **Folder.** Locate it as in `conventions.md` ("Folder argument"; find it with the file pattern `**/workflow-intake/references/conventions.md`).
2. **External source.** If the user starts from a Jira issue, a file or pasted content, invoke `/workflow-intake` first: it creates the folder and `prd.md`. The factory does not read Jira.
3. The folder needs at least one of `prd.md`, `source.md`, `spec.md`, `plan.md`. If it has none, offer `/workflow-explore-idea` and stop.

Tell the user where the run will start: at the units (there is a `plan.md`), at the plan (there is a `spec.md` written by `/workflow-specify`), or at the readiness check of the PRD (there is a `prd.md`, a `source.md`, or a legacy `spec.md` with `status: explored`/`specified`).

## Step 1 — Preflight

The tool lives in the `factory` folder of the workflow plugin: from this skill's base directory, `../../factory` (it contains `pyproject.toml`). Resolve it to an absolute path and use it in every command below as `<factory>`:

```bash
uv run --project <factory> wfactory <command> ...
```

Run every command from the project root. When the project has skills of its own, plugins beyond this repository's, MCP servers it wants the agents to use, or is a monorepo, offer the configuration in `references/resolve.md` before the first `init` (the mapping is read at `init`; without `.wfactory/resolution.toml` the defaults apply and the user's matching skills are discovered on each run). Check, and stop with a clear message if one fails:

- `uv --version` and `claude --version` work.
- `<factory>/pyproject.toml` exists.
- The project is a git repository with at least one commit (`git rev-parse --verify HEAD`). If it is not, tell the user the units will run in the project root with no branches, no commits and no pull request (`--no-commit`; the feature is still verified, over the files the units declare), and ask: create the repository (`--git-init`, with an empty initial commit; never create it without a yes) or go on without commits.

## Step 2 — Create or resume the run

**No `factory.json` in the folder.** Ask, in one `AskUserQuestion`:

- **Autonomy:** `gated` (recommended: stops for approval of the PRD when the tool wrote it, of the spec, of the plan and before the pull request), `supervised` (also stops after each unit) or `full` (no stops).
- **Pull request:** open one at the end, or stop at the branch with the work (`--no-pr`). Opening it publishes a branch to `origin`; it needs the GitHub CLI logged in. Irrelevant with *No git* (no branch, no pull request).
- **Isolation:** where and how the units run (one question; parallelism is part of it, since only worktrees run units at the same time):
  - *Worktrees, one unit at a time* (default, recommended): each unit in its own git worktree and branch, merged into an integration branch that goes to the pull request.
  - *Worktrees in parallel* (`--parallel <n>`): the same, several independent units at a time. Faster, and consumes the usage limit faster; ask for `n` afterwards (2 or 3 is typical).
  - *On the local branch* (`--no-worktree`, same as `--in-place`): no worktrees; the units run one at a time in the project checkout and are committed one by one on the feature branch, which goes to the pull request. The checkout must be clean and stay untouched during the run.
  - *No commits* (`--no-commit`; also what happens without git): the units run in the project root with no branches, no commits, no final suite and no pull request; the work stays uncommitted for the user to review. The feature is still verified, over the changed files (`wfactory fix` edits them without committing).
- **Agent context** (only when the feature starts before the plan, that is, the factory writes the spec and the plan): how the stage agents hand over what they know.
  - *Fresh sessions* (default): every stage starts an empty session and reads the documents of the folder. The documents are the only hand-over, so each one has to stand on its own.
  - *Plan continues the spec's session* (`--stage-context chain`): the plan agent resumes the session that wrote the spec and keeps its knowledge of the code. It only pays off when you approve the spec quickly, within the prompt-cache time (5 minutes, or 1 hour with `--cache-ttl 1h`, which costs twice to write the cache); after that the plan starts fresh by itself. Offer it only for `full` autonomy or when the user says they will approve right away; otherwise keep the default. Do not ask when the folder already has a `spec.md` or a `plan.md` from the skills.
- **Test suites (always discover, then confirm):** the default test command only runs the unit suite; integration, smoke and end-to-end suites are skipped unless you pass their commands. Before asking, inspect the project and list every suite it has, with the command that runs it:
  - *Unit:* the detected `Tests:` command.
  - *Integration:* classes the default runner skips (Maven: `*IT` via failsafe or `-Dtest='*IT'`; Gradle `integrationTest`; pytest markers; Testcontainers). Fold it into `--test-command` (or `policy.test_commands`), chained with `&&` or a small script, so it runs after every unit.
  - *Smoke:* `smoke` scripts or configs (`playwright.smoke.config.*`, `test:smoke`). They usually need a deployed target: ask before including.
  - *End-to-end:* `playwright.config.*`, `cypress.config.*`, `e2e/`, a `test:e2e` script. Pass it as `--e2e-command "<cmd>"` (runs once on the final integration, for the spec's `[e2e]` scenarios). Prefer the project's own script (`npm run test:e2e`) and check that it starts its own server and mocks, or ask what it needs.
  - *Lint, type-check, build:* include them in the test command when the project has them (`npm run lint && npm test`).

  Propose the full set in the question with the commands already filled in (recommended: all that run without external services), and let the user remove or change entries. Skip a kind only when the project has none, and say which kinds were skipped and why. Not run with *No git*.

Then run `wfactory init <folder> --autonomy <choice>` with the matching options (`--no-pr`, `--parallel <n>`, `--no-worktree`, `--no-commit`, `--git-init`, `--e2e-command`, `--stage-context chain`, `--cache-ttl 1h`) and show its output. Confirm the `Isolation:` line. Confirm the detected stack and test command (the `Tests:` line) and that every suite chosen above appears in it or in `--e2e-command`. If a suite the project has is missing, re-run `init --force` with it before starting, never after units are done: `--force` discards progress. When the folder already had a `plan.md`, relay any `warning: coverage:` line (a spec scenario or item no unit delivers): ask whether to fix the plan first (then `init --force`) or run it as it is. If the user gives another command, re-run `init` with `--force --test-command "<cmd>"` and the same options.

`init` versions the feature documents with the code. On the project's default branch it creates and checks out `feature/<folder>` and commits the documents there (its output says so); on another branch, it uses that branch. Tell the user which branch holds the documents and that the checkout must stay on it while the factory runs: the pull request goes from the integration branch (in place: from that feature branch) into the default branch. In place, also tell them not to edit the checkout until the run ends: the units work and commit there. With *No git*, `init` creates no branch and the work stays in the project root. If `init` refuses because `feature/<folder>` already exists, ask whether to switch to it (`git switch feature/<folder>`) and run `init` again. If `run` later stops because the checkout left the feature branch, ask before switching back.

**`factory.json` exists.** If it says `"discovery": true` (written by `wfc idea` while the PRD, spec and plan are still being made), the factory has not started: treat it as the case above, and `wfactory init <folder>` replaces it without `--force`. Otherwise run `wfactory status <folder>`, summarize it and ask: resume, or start over. Start over is `wfactory init <folder> --force` and discards the recorded progress; say so before doing it.

The gates follow the `status` in the frontmatter of the documents (`conventions.md`): `approve` writes `approved` into `prd.md`, `spec.md` (and `architecture.md`) or `plan.md`, and so does a hand edit; when the file and `factory.json` disagree, the file wins. The factory itself sets the plan to `implementing` when the units start.

`init` also adds a marked block to the project's `.gitignore` (the whole factory folder, with the worktrees, the links to the user's skills and `resolution.toml`, plus the run state of every feature) and commits that file alone on the feature branch, so the pull request carries it; tell the user. If `init` prints that `.gitignore` has uncommitted changes, relay it: the block was not added, and the user can commit their changes and re-run `init --force` (never before units are done) or add the paths themselves. `--no-gitignore` skips it.

Policy changes the user asks for (a model per role, round limits, timeouts, a custom list of gates) are edits to the `policy` object of `<folder>/factory.json`; the fields are listed in `<factory>/docs/options.md` ("Policy"). Change nothing else in that file.

## Step 3 — Run

Run `wfactory run <folder> --wait-on-limit` **in the background** (Bash `run_in_background: true`). It can take from minutes to hours; with `--wait-on-limit` it also waits through the 5-hour usage limit by itself and goes on. Do not poll and do not sleep: you are notified when it ends. Never run two `wfactory` commands for the same folder at once.

When it ends, read its output. It ends with the status table, the details of anything that needs attention, and a line `result: <complete|gate|attention> — <reason>`. Act on the exit code, then run it again when the table below says so:

| Exit code | Result | Do |
|---|---|---|
| 0 | complete | Go to Step 4 |
| 4 | gate | Handle the gate (below), then run again |
| 1 | attention | Handle what needs attention (below), then run again |
| 5 | rate_limit | The usage limit resets later than the run is willing to wait (`--max-wait`, 6 hours by default), usually the weekly limit. Tell the user the reset time from the message and end the turn: nothing was lost and no attempt was counted. Do not retry before that time. When the session continues after the limit resets (Claude Code resumes it on its own, saying the usage limit has reset), run `wfactory run <folder> --wait-on-limit` again in the background without asking: it picks up where it stopped |
| 2 | error | Report the message and stop |

### Gates (exit code 4)

The reason names the gate. Never approve on the user's behalf.

- **`gate readiness`**: the tool wrote `prd.md` itself (from `source.md` or a legacy product `spec.md`) and found it mature. Give the path and a summary of at most ten lines (journeys, validation criteria, scope). Ask: approve, request changes, or stop. On approve: `wfactory approve <folder> readiness`. On changes: `wfactory revise <folder> readiness --file <file>` as described for the spec, then ask again.
- **`gate spec`** / **`gate plan`**: the tool wrote `spec.md` (and `architecture.md` for L/XL) / `plan.md`. Give the path and a summary of at most ten lines (for the spec: use cases, scenarios per tag and any PRD item not covered; for the plan: the table of units with their dependencies and any spec item not planned). Ask: approve, request changes, or stop. If the stage offered suggestions (`wfactory act <folder> <stage>` lists them), show them as options. On approve: `wfactory approve <folder> <gate>`. On changes: write what the user asked into a file and run `wfactory revise <folder> <gate> --file <file>` in the background; the stage agent edits the document in place (ids kept), runs the coverage check and the run comes back to the same gate, then ask again. Add `--resume` only if the user asks to continue the stage's own session. `revise` is refused once units have started; to change a plan that was already imported, offer `wfactory reset` on the units, or `wfactory init <folder> --force`, which restarts at the units with the edited plan treated as approved, and do it only on confirmation.
- **`gate unit`**: one unit (or one parallel batch) finished. Report it in two lines (tests, review, warnings) and ask whether to continue. Continuing is just running again.
- **`gate verify`**: everything is implemented and integrated, and the independent verification of the whole feature against the PRD and the spec finished (the plan is `verifying`). The reason has the assessment and the counts; the report is in `artifacts/_verify/verify.md`. Read it and give the user a summary of at most ten lines: the assessment, the critical and high findings, the scenarios not fully met and those left for a person (`[manual]`, `[e2e]`). Ask: conclude (`wfactory approve <folder> verify`), or fix the findings first. To fix them, run `wfactory fix <folder> "<what the user asked>"` (add `--finding F1` to pick findings; by default it takes the critical and high ones): an agent of the factory fixes them on the integration branch, then `wfactory run` verifies the new commit again. At most `max_verify_fix_rounds` rounds (2). The user can still reset a unit (`wfactory reset <folder> <id>`) or fix by hand. Do not fix anything yourself outside `wfactory fix`. Never conclude on the user's behalf.
- **`gate pr`**: everything is implemented and on the branch named in the reason (the integration branch; in place, the feature branch). Report the units and the branch, then ask: publish the branch and open the pull request, or stop here. Publishing is visible to others. On approve: `wfactory approve <folder> pr`.

### Attention (exit code 1)

The details under the table say what happened.

- **A stage or unit in `needs_human`**: its questions are the lines with `?`. Ask them with `AskUserQuestion`, write the answers to a temporary file (question and answer pairs) and run `wfactory answer <folder> <id> --file <file>` in the background (`<id>` is the unit, or `readiness`, `spec`, `plan`). For `readiness`, the user may instead choose to go on with the PRD as it is: `wfactory approve <folder> readiness`.
- **`blocked` or `failed` with the attempts used up**: show the reason exactly as printed (error, unmet criteria, failing test command and its log path, review findings). Ask what to do: try again (`wfactory reset <folder> <id>`, then run), or stop. Do not reset on your own.
- **Integration failed**: a merge conflict or a failing suite on the integration branch (in place: a failing suite on the feature branch). Show the message, which names the directory (the integration worktree, or the project checkout in place) and the command. This needs a person: offer to help resolve the conflict or the failure there only if the user asks.
- **In place, the checkout has uncommitted changes** (`runs in place and the checkout has uncommitted changes`): a unit only starts on a clean checkout. Show the files. Ask the user to commit or stash them (or to finish the unit that left them); do not do it yourself. Then run again.
- **Publishing failed**: show the message (no `gh`, not logged in, rejected by the remote). After the user fixes it, run again.
- **Something `running` although nothing is running** (an earlier session was interrupted): tell the user and, on confirmation, `wfactory reset <folder> <id>`.

If the user stops, go to Step 4 with what is done.

## Step 4 — Report

1. Run `wfactory status <folder>` and show the table.
2. If every unit is done and the verification (when it ran) was concluded by the user or has no critical or high finding, set `status: done` in the `plan.md` frontmatter. If the verification is waiting for the user, or its findings were left open, leave `verifying`; if a unit is not done, leave `implementing`.
3. Report:
   - the pull request URL, or the branch with the work when no pull request was opened (the integration branch; in place, the feature branch) and why (`--no-pr`, no `origin` remote, gate not approved); with *No git*, that the work is uncommitted in the project root;
   - units done out of the total, and what is not done with its reason;
   - warnings the tool printed (files left out of a commit, files changed outside the feature folder, denied permissions);
   - which test suites ran on the final result (unit, integration, smoke, end-to-end, lint/build) and which did not, with the `[e2e]`/`[manual]` scenarios left for the user to check by hand. A `warning: ... [e2e] scenario(s) not run` line means a suite was missed in Step 2: say so plainly and offer to run that suite now (the command from Step 2, run by you in the checkout or the integration worktree) instead of only listing it;
   - where the details are: `<folder>/factory.json`, `<folder>/implementation-status.md` and `<folder>/artifacts/`.
4. Only with worktrees (skip this item on the local branch or with *No commits*: there is nothing to clean). The tool leaves the worktrees and the `factory/...` branches in place. Run `wfactory clean <folder>` (a preview: it removes nothing) and show what it would remove, what it would keep and why, including the uncommitted files it would discard. Ask whether to clean up; on yes, run `wfactory clean <folder> --yes`. It only removes work that is kept somewhere else (a unit contained in the integration branch; an integration branch that was published or merged into the base). Never add `--force` unless the user asks for it after being told that the work marked as kept would be lost.

> **IMPORTANT:** Do not invoke other workflow skills automatically, except `/workflow-intake` in Step 0.
