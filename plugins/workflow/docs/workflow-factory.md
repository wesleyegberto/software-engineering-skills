# `/workflow-factory`: how it works

Summary and the one command to start are in the [plugin README](../README.md#workflow-factory). This page has the steps, the configuration of what the agents load, the branches and the dashboard. The tool itself is documented in [`factory/README.md`](../factory/README.md).

## Claude Code only

The other `workflow-*` skills run on every supported host (Claude Code, Cursor, Codex, Antigravity). The factory does not. Its agents run through the Claude Agent SDK on the local `claude` binary. The skill relies on Claude Code features: background commands, questions to the user, and resuming the session after a usage limit.

On another host, implement with `/workflow-implement`. The feature documents are host-neutral, so a feature specified and planned elsewhere can still run in the factory on a machine with Claude Code.

## What the tool does

The tool, not the conversation, orchestrates.

1. It checks that the PRD is mature and asks when it is not.
2. It writes the spec and the plan, checking by id that the spec covers the PRD and the plan covers the spec.
3. For each enabler and story it creates a git worktree and a branch, runs a headless implementing agent, runs the test suite itself, has a separate read-only agent review the work (with bounded fix rounds), and commits the approved unit.
4. At the end it merges the unit branches into an integration branch, runs the suite on it (and the end-to-end suite, when configured) and opens the pull request.

It stops at approval gates chosen by the autonomy level:

- `gated`: the PRD when the tool wrote it, the spec, the plan and the pull request.
- `supervised`: also each unit.
- `full`: no gates.

The skill starts the tool, waits, relays questions and gates to you, and reports the result.

| Step | Action |
|------|--------|
| 0 — Locate the feature | Finds the folder (argument or list); imports a Jira issue or file with `/workflow-intake` |
| 1 — Preflight | Checks `uv`, `claude`, the factory folder and the git repository |
| 2 — Create or resume | Asks autonomy, pull request, isolation, whether the plan continues the spec's session and the test suites; `wfactory init`, or resumes an existing `factory.json` |
| 3 — Run | `wfactory run` in the background, repeated until it completes; gates wait for your approval or your requested changes (`wfactory revise`), questions go to you, failures wait for a decision |
| 4 — Report | Pull request or integration branch, units, warnings |

## Configuring what the agents load

This is optional. The defaults work. The same skill also handles `wfactory resolve` and `wfactory stacks` (its `references/resolve.md`) before the first run. They set the plugins, skills and MCP servers per stack and per type of task (`architecture`, `planning`, `implement`, `test`, `review`, `security`, `devops`, `sql`, `nosql`, `ai`, `big-data`, `mobile`, `ux`, `api`, `messaging`, `observability`, `cloud`, `e2e`, or kinds of the project's own). In a monorepo they also set each project's validation group (lint, types, build).

| Step | Action |
|------|--------|
| R1 — See where the project stands | `wfactory resolve show`: config file or defaults, stacks and projects found, skills per kind, MCP servers available |
| R2 — Ask | Just look, create the editable `.wfactory/resolution.toml`, map your skills with a model, map them by words, or turn the resolution off |
| R3 — Classify | `suggest --classify` prints a table (skill, origin, stacks, tasks, why) and writes nothing; you review it, then `--apply` |
| R4 — Monorepo | Review the `[projects."<folder>"]` groups: `test_command` and `validate` per project |
| R5 — Kinds and tags | Change which `plan.md` task tags load which kind, or add a kind of the project's own |

`--classify` sends only the name and description of each skill (and the name, transport and command or host of each MCP server) to a cheap model, with no tools. See [`factory/docs/configuration.md`](../factory/docs/configuration.md#skills-plugins-and-mcp-servers-by-stack-and-task-wfactory-resolve).

## Branches

The documents are versioned with the code. On the default branch, `wfactory init` creates and checks out `feature/<folder>` and commits the PRD, the spec and the plan there. The units start from it, and the pull request carries documents and code into the default branch. The run state (`factory.json` and `artifacts/`: the units' phase documents, traces, logs) stays out of git through `.git/info/exclude`. The dashboard reads it locally.

## Usage limits

When the subscription's 5-hour or weekly limit is reached, the factory pauses without losing work or spending an attempt. With `wfactory run --wait-on-limit`, which the skill and the dashboard use, it waits for the reset by itself and goes on (up to `--max-wait`, 6 hours by default). Details in [`operating.md`](../factory/docs/operating.md#usage-limits-pause-and-resume).

## Agent CLIs

The factory drives the agents through adapters (`factory/agents/`). Claude Code is the one available today. The orchestrator itself (permissions as intents, the no-commit guard, skills by path, the trace) is CLI-neutral. See [`internals.md`](../factory/docs/internals.md#agent-clis).

## Output

`spec.md` (and `architecture.md`) and `plan.md` when they were missing, `implementation-status.md`, one commit per unit on `factory/<feature>/<unit>` branches, the `factory/<feature>/integration` branch, the pull request, and `factory.json` and `artifacts/` in the feature folder.

## `/workflow-implement` or `/workflow-factory`

| | `/workflow-implement` | `/workflow-factory` |
|---|---|---|
| Starts from | An approved `plan.md` | `prd.md`, `spec.md` or `plan.md` |
| Who orchestrates | The conversation, with subagents | The `wfactory` tool |
| Isolation | One optional worktree for the feature | One worktree and one branch per unit |
| Tests | At the end | After every unit, and again on the merged result |
| Review | Inside the implementing agent | Separate read-only agent |
| Result | Changes in the working tree | Commits per unit, integration branch, pull request |
| Works in | Any supported CLI | Claude Code only |

The two share only the stdlib `wfcore` library. State and prompts differ.

## The factory in a terminal

The skill runs the copy of the factory shipped with the plugin (`uv run --project`), so it needs no install. To also use `wfactory` in a terminal (to follow a run, to run one without the skill, or to work across projects), install the command once from the root of this repository:

```bash
./install_factory.sh   # checks the requirements and puts wfactory on the PATH
```

## One terminal with the `factory-conductor` agent

To explore an idea, specify and run the factory from one terminal, for several projects, start the conductor:

```bash
wfc                  # or: wfactory chat
```

It saves your idea in `source.md` (`wfc idea`), opens the discovery in a tmux pane running a real `claude` session in the project (`wfc pane`), then runs `wfactory`, relays the gates and tells you what waits for you (`wfactory inbox`). It never approves for you. `wfc` needs `tmux` and `claude`; `./install_factory.sh` installs it next to `wfactory`. Details: the plugin's `README.md` and `agents/factory-conductor.agent.md`.

## Following a run on the dashboard

While `/workflow-factory` (or `wfactory run`) works, open the dashboard in another terminal:

```bash
wfactory dashboard --open              # http://localhost:8765
wfactory dashboard --scan ~/projects   # once: register features created before the dashboard
```

<img src="../factory/img/dashboard-example.png" alt="wfactory dashboard" width="1000px" />

To see this board without spending agent time, run the dashboard with simulated data: [Try it without agents](../factory/README.md#try-it-without-agents). For the columns, the actions and the live trace, see [Watching a run](../factory/README.md#watching-a-run).

It is a local kanban board of every feature the factory knows about, across all projects on this machine, with one swimlane per feature. Every `wfactory init`, `run` and `answer` registers the feature, so there is nothing to set up per project.

- **Columns:** backlog, ready, running, waiting for you, blocked, failed and done. The stages (readiness, spec, plan) and the integration and pull request are cards too.
- **Live state:** each lane shows whether a process is running, waiting at a gate, needs attention or crashed (`process dead`), with progress, cost (hover it for the breakdown of the whole development) and the pull request link.
- **Detail panel:** click a card for its questions, unmet criteria, review findings, the last test log and the live trace of the implementer and reviewer agents.
- **Documents:** a popup renders the feature's Markdown (`prd.md`, `spec.md`, `architecture.md`, `plan.md`, `implementation-status.md` and the units' phase documents).
- **Actions:** answer questions (*✍ Answer*), approve gates (*Approve spec / plan / PR*) and resume the run (*▶ Resume run*) from the browser.

> [!NOTE]
> The skill also relays questions and gates in the chat. Act in one place: if you answer or approve on the board, tell the skill instead of answering it again. To only watch, start the board with `wfactory dashboard --read-only`.

Options, security and sample data in [`factory/README.md`](../factory/README.md#watching-a-run).
