# Operating a run

What happens while a feature runs, how to react when it stops, and the command reference.

## Unit and stage states

A stage or unit is in one of these states once an attempt ends:

| State | Meaning |
|-------|---------|
| `done` | Finished and verified |
| `needs_human` | The agent needs a decision it must not guess |
| `blocked` | The work exists but did not pass: unmet criteria, suite still failing, review not approved, immature PRD |
| `failed` | The run itself broke: agent error, timeout, turn limit, missing document, git error, interruption |

`run` retries `blocked` and `failed` items on its own until `max_attempts` is reached, passing the failure to the agent. Before a unit is retried, whatever its last attempt left in its workspace (the worktree, or the checkout in place) is saved to `refs/factory-attempts/<folder>/<unit>/<n>` (`git show --stat <ref>`), and the retry builds on top of it.

## Usage limits: pause and resume

A long run can reach the subscription's 5-hour or weekly usage limit. The factory pauses safely:

- It detects the limit from the Claude Code stream (rejected status, limit type and reset time).
- The stage or unit goes back to the state it had before the attempt, and the attempt is not counted. The cost already spent and the workspace are kept.
- `run` stops with `rate_limit` (exit code 5) and the reset time, e.g. `account usage limit reached (five_hour); resets at 04:50`. Retrying before that time would only fail again.

How it resumes:

| Started with | Resumes |
|--------------|---------|
| `wfactory run --wait-on-limit` (also `answer --then-run --wait-on-limit`) | On its own, with any agent CLI. The process waits until the reset time the CLI reported, plus a minute (in 15-minute steps when it reported none), and goes on from the paused unit. It waits at most `--max-wait` hours in total (default 6, enough for the 5-hour limit; a weekly limit usually exceeds it and the run stops with `rate_limit`). The heartbeat keeps running, so the dashboard shows the run as alive. The dashboard's *Resume run* and *Send answers* use it |
| `/workflow-factory` in Claude Code | On its own: the skill starts `wfactory run --wait-on-limit` |
| `wfactory run` in a terminal, without the option | When you run `wfactory run` again after the reset time. Nothing is lost in between |

The machine must stay awake while waiting: a machine that sleeps resumes when it wakes up.

## When the run stops with `attention`

When an agent needs human decision or tests/reviews require attention, `run` exits with code 1:

```bash
wfactory status $F                                   # displays detailed reasons under the table
wfactory answer $F readiness "Only CSV, no XLSX"     # answer a stage that asked a question
wfactory answer $F S1 --file answers.md              # answer a unit that asked a question
wfactory answer $F S1 --file answers.md --then-run   # answer and automatically continue the run
wfactory review $F                                   # at a gate: read it, then approve, ask for changes or leave
wfactory revise $F spec "Include cancelled orders"   # ask for changes: the stage edits the document, back to the gate
wfactory act $F spec                                 # list the suggestions the stage offered; `act $F spec s1` takes one
wfactory reset  $F S1                                # reset attempts or clear a killed process
wfactory run    $F                                   # continue
```

The status output lists errors, questions, unmet criteria, failing test commands with log paths, blocking review findings, uncommitted files, and denied permissions.

## Running a single unit by hand

You can check readiness and execute specific units individually:

```bash
wfactory next     $F        # lists ready, waiting, and blocked units
wfactory run-unit $F S1     # executes only unit S1
```

## Cleaning up worktrees and branches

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

With `--no-worktree` or `--no-commit` the factory creates no worktrees or factory branches, so `clean` has nothing to remove.

## Command reference

| Command | Purpose |
|---------|---------|
| `wfactory init <folder>` | Create `factory.json` from what the folder has (see [`init` options](options.md#init-options)) |
| `wfactory run <folder>` | Take the feature as far as possible (`--parallel N` overrides the policy) |
| `wfactory status <folder>` | Show stages, units, gates and integration |
| `wfactory approve <folder> <gate>` | Approve `readiness` (the PRD the factory wrote), `spec`, `plan` or `pr`; on a readiness waiting for answers, `readiness` vouches for the PRD |
| `wfactory check <folder>` | Check by id that `spec.md` covers `prd.md` and `plan.md` covers `spec.md`; exit 1 on gaps (no `factory.json` needed; the skills call it too) |
| `wfactory answer <folder> <id> "<text>"` | Answer a unit or stage in `needs_human` and resume it (`--file <path>` reads the answers from a file; `--then-run` then takes the feature forward as `run` does) |
| `wfactory revise <folder> <gate> "<feedback>"` | At a gate of the document the factory wrote (`readiness`, `spec` or `plan`): the document goes back to `draft`, the stage edits it in place with your feedback (`--file <path>` reads it from a file), runs the coverage check and returns to the gate. By default it is a fresh pass that reads the document, what it is built from and the earlier rounds; `--resume` continues the stage's own session instead (it keeps what it knew, but the history is billed again once the prompt cache expired), with a fresh pass as the fallback. Each round is kept in `factory.json` (`stages[].revisions`). Refused once units have started |
| `wfactory fix <folder> ["<feedback>"] [--finding F1] [--file <path>]` | At the `verify` gate: an implementer fixes the critical and high findings (or the ones named) and what you ask on the integration branch, runs the suite and commits; the verification goes back to pending and `run` verifies the new commit. Limited by `max_verify_fix_rounds`; refused after the branch was published |
| `wfactory act <folder> <stage> [id]` | List the suggestions a stage offered at its gate, or take one: `revise` and `answer` suggestions run a revision with the suggestion as feedback, `run` resets the unit it points to |
| `wfactory review <folder>` | Interactive gate in the terminal: approve, ask for changes or take a suggestion |
| `wfactory inbox [--json]` | What waits for you across every registered feature: gates, questions, failures, plus the interactive sessions that report here through hooks (a Claude session started with the hook settings of `inbox.session_settings`). Reads `factory.json`, the document statuses and `<state dir>/inbox/<session>.json` |
| `wfactory summary <folder>` / `--all` [`--json`] | Where each feature stands: stage or gate, units done, last activity, what waits for you, and the last notes of its `memory.md` (local, never versioned) |
| `wfc idea <name> (--clipboard\|--file <path>\|--stdin)` | Create `.specs/features/<date>-<slug>/source.md` with the text byte for byte (a script, never the model), register the feature in `discovery` (a `factory.json` with `"discovery": true`; `wfactory init` replaces it, `run` refuses it) and print the folder |
| `wfc pane <folder> [--reopen\|--status]` | Open a tmux pane with a real `claude` session in the project for `/workflow-explore-idea` (hooks report to `wfactory inbox`; the session id is recorded so a dead pane reopens with `--resume`); `--status` says `none`, `exploring`, `prd-draft` (done) or `prd-approved` |
| `wfc dashboard [--port N] [--open]` | Open `wfactory dashboard` in a new tmux tab named `dashboard`, without switching to it; refuses to open a second one while that tab is alive |
| `wfc --dashboard [--port N] [--open]` | Start the conductor as `wfc` does, with the first tab named `conductor`, and open the dashboard in a second tab named `dashboard` (inside tmux, the current tab is renamed `conductor`; a failure to open the dashboard only prints a warning) |
| `wfc` | Start the `factory-conductor` agent in a tmux session `wfc` (or attach to it); inside tmux it starts in the current pane |
| `wfactory chat [idea\|pane\|dashboard ...]` | The same as `wfc`: one more way in, for those who already type `wfactory` (`wfactory chat idea ...` is `wfc idea ...`, `wfactory chat --dashboard` is `wfc --dashboard`) |
| `wfactory reset <folder> <id>` | Return a unit or stage to `pending` |
| `wfactory next <folder>` | List the units that are ready, need attention or are waiting |
| `wfactory run-unit <folder> <id>` | Run a single unit |
| `wfactory clean <folder>` | Show which worktrees and local branches of the feature can be removed; `--yes` removes them |
| `wfactory stacks [stack]` | Show stack profile: persona, delivery, team, test rules, gates and review focus (every stack: `java`, `node`, `nextjs`, `react`, `angular`, `python`, `ruby`, `php`, `go`, `rust`, `dotnet`) |
| `wfactory resolve show [stack]` | Show the effective mapping of plugins, skills and MCP servers per stack, kind of task and, in a monorepo, project; and the MCP servers available |
| `wfactory resolve init [--with-suggestions\|--classify]` | Write `<wfactory_dir>/resolution.toml` (defaults; in a monorepo also one group per project) |
| `wfactory resolve suggest [--classify] [--apply]` | List skills and MCP servers of yours that fit a stack, as a table; `--classify` has a cheap model map them (names and descriptions only); `--apply` writes them to the file |
| `wfactory dashboard` | Serve a local kanban board of every registered feature, with answers, approvals, runs and the feature documents (see [Watching a run](../README.md#watching-a-run) and [Dashboard options](#dashboard-options)) |

`resolve` also takes `--repo <path>` (project root) and `--wfactory-dir <dir>` (the same folder given to `init`); `--classify` takes `--model`. See [Configure the factory](configuration.md#skills-plugins-and-mcp-servers-by-stack-and-task-wfactory-resolve).

`<id>` is a unit (`E<n>` for enablers, `S<n>` for stories) or a stage (`readiness`, `spec`, `plan`). Before workflow 2.0 the spec stage was called `prd`; the old name still works.

### Exit codes

`run` returns the codes of the [results table](../README.md#how-a-run-works). `run-unit` and `answer` return `0` only when the unit or stage is done; `answer --then-run` returns the exit code of `run`. `next` returns `0` when units are ready, `3` when every unit is done and `1` otherwise.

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
| `--read-only` | Hide the answer, approve, request-changes, suggestion and resume buttons and refuse the actions on the server |
| `--no-serve` | Apply `--scan` / `--prune` and exit without starting the server |

#### Registry, heartbeat and security

- **Discovery:** `wfc idea` and `wfc pane` register the folder with a `factory.json` that only says `"discovery": true`. The dashboard shows it as a lane in `discovery` whose cards are the PRD, Spec and Plan, and the phase is read from their `status`: the first one that is missing or not `approved`. `wfactory init` replaces the file without `--force`; `run`, `run-unit` and `answer` refuse it.
- **Registry:** `init`, `run`, `run-unit` and `answer` record the feature folder in a global registry, `~/.local/state/wfactory/registry.json` (`$XDG_STATE_HOME/wfactory`, or `$WFACTORY_STATE_DIR` when set). The registry only points to the folders; the state stays in each `factory.json`. A failure to write the registry prints a warning and never stops the command.
- **Heartbeat:** `run`, `run-unit` and `answer` also keep a heartbeat in `.factory.run` (pid, host, command, timestamps), refreshed every 10 seconds and removed on exit. This is how the board tells a live run from one that crashed: after a `kill -9` a unit stays `running` in `factory.json`, but its process is gone and the heartbeat is old (`process dead`).
- **Security:** The server uses only the standard library:
  - It rejects requests whose `Host` header is not local (DNS rebinding) and addresses features by an opaque id, never by a path taken from the URL.
  - Documents are served only from the list it builds itself (Markdown files of the feature folder and of `artifacts/`, no symlinks), so no other file can be read through it.
  - Mutating actions (approve, answer, request changes, suggestions, resume run) are `POST` requests that require a random per-session token embedded in the page (`X-WFactory-Token`) and a local `Origin`.
