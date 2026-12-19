---
name: workflow-setup
description: One-time, idempotent setup of a project for the workflow plugin. Asks what to set up - the workspace structure (.specs/features/, .specs/fixes/, docs/project/, docs/business/ and a block in CLAUDE.md, AGENTS.md or GEMINI.md), the stacks and agents (detects each project's stack and the agent that runs it), the factory for autonomous mode (what the headless agents load, validation groups per project, .wfactory/resolution.toml) and an environment check (python3, git, uv, claude, tmux, gh). Use when the user says "setup workflow", "configure the workflow", "configure the workflow folders", "map my skills to stacks", "point CLAUDE.md to the specs", or when starting to use /workflow-* skills in a project.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.2.0"
---

# Workflow: Setup

You prepare a project for the workflow skills. It has four parts, and the user picks which ones to run:

1. **Workspace structure:** the documentation folders and the instruction block, so agents find the history and the living docs without searching.
2. **Stacks and agents:** which stack each project has and which agent runs its units.
3. **Factory (autonomous mode):** what the headless agents load, and the validation group of each project.
4. **Environment check:** the tools the workflow modes need.

It is safe to run again: it only updates its own blocks and files, and never overwrites existing content. It writes nothing outside the parts the user chose.

## Folders managed (workspace part)

| Folder | Purpose |
|--------|---------|
| `.specs/features/` | One folder per feature (`<date>-<name>/`) with the history: PRD, codebase analysis, spec, architecture, plan and implementation |
| `.specs/fixes/` | Bug fixes already made (mini-specs), to check before fixing something similar |
| `docs/project/` | Living project documentation: overview, system architecture, tech stack, data architecture, API strategy, deployment, development workflow. Entry point: `index.md` |
| `docs/business/` | Living product documentation: business rules, processes, modules. Entry point: `index.md` |
| the factory folder (`.wfactory/` by default; the `wfactory_dir` the project configures) | Local state of the workflow factory: its worktrees, the links to the user's skills and `resolution.toml`. Not versioned: the whole folder goes to `.gitignore` (Step 2) |

## Step 0 — Inspect the project

At the repository root, check:
- which instruction files exist: `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`;
- whether a block between `<!-- workflow:start -->` and `<!-- workflow:end -->` already exists in them;
- which folder the factory uses: `$WFACTORY_DIR` if set, else the `wfactory_dir` of an existing `.specs/features/*/factory.json` (its `policy`), else `.wfactory`; and whether `.gitignore` already ignores it (`git check-ignore -q <folder>/x`);
- which of the four folders already exist, and whether `docs/project/` already has files (the convention uses names like `overview.md`, `tech-stack.md`, `system-architecture.md`, `data-architecture.md`, `api-strategy.md`, `deployment-strategy.md`, `development-workflow.md`).

If a block already exists, tell the user this is an update and which parts will change.

## Step 1 — Ask

**What to set up.** Ask one question (`AskUserQuestion`, multi-select, all pre-selected except where the project already has it done): *Workspace structure*, *Stacks and agents*, *Factory (autonomous mode)*, *Environment check*. Say in one line what each does (the list above). Skip the question when the request already names the parts ("map my skills to stacks" means Factory; "point CLAUDE.md to the specs" means Workspace).

**Workspace questions.** Only when *Workspace structure* is chosen, ask up to 3 questions in a single prompt; pre-select the recommended answers:

1. **Folders to enable** (multi-select): the four above. Recommended: all.
2. **Instruction files to write**: `CLAUDE.md` (recommended), `AGENTS.md`, `GEMINI.md`. Multi-select; only offer files that make sense for the project, and mention that a missing file will be created.
3. **Version `docs/business/` in git?** Only if business docs are enabled. If the user answers no, add `docs/business/` to `.gitignore`.

Skip a question when the user already answered it in the request. The questions of the other parts are asked in their own steps, only when chosen.

## Step 2 — Workspace: create the folders

Run Steps 2 and 3 only when *Workspace structure* is chosen.

For each enabled folder that does not exist, create it:
- `.specs/features/` and `.specs/fixes/`: add an empty `.gitkeep`.
- `docs/project/index.md` and `docs/business/index.md`: create the file from the templates below. Do **not** create empty stub documents for every topic; documents appear when someone writes them.

**Factory folder in `.gitignore` (no question, when Workspace or Factory is chosen).** Add the whole factory folder (`/.wfactory/`, or the configured one, with a leading `/` and a trailing `/`) to the project's `.gitignore`, inside its own marked block, creating the file when it does not exist; if the user says they use another folder, use that one and name it in the report:

```gitignore
# >>> workflow (generated: not versioned)
/.wfactory/
# <<< workflow (generated: not versioned)
```

Skip it when `.gitignore` already ignores the folder, replace only the content of this block when it is already there (never duplicate it, never touch the rest of the file), and do not commit. Tell the user that `resolution.toml` lives in that folder and so stays local: to share it with the team, keep a copy elsewhere or add `!/.wfactory/resolution.toml` after an ignore of the folder's contents (`/.wfactory/*`) instead of the whole folder.

Never overwrite or delete an existing file. If `docs/project/index.md` does not exist but the folder already has documents, build the index from those files (name + one-line description taken from each file's first heading or paragraph).

`docs/project/index.md`:

```markdown
# Project documentation

Living documentation of the code and the system. Read this index before exploring the code, then open only the documents you need. Each document should show a "Last updated" line; trust it accordingly.

| Document | Description | Last updated |
|----------|-------------|--------------|
```

`docs/business/index.md`:

```markdown
# Business documentation

Business rules, processes and modules of the product. Read this index when a requirement involves a business rule, then open only the documents you need.

| Document | Description | Last updated |
|----------|-------------|--------------|
```

## Step 3 — Workspace: write the instruction block

For each chosen file, insert or update the block below between the markers. Include only the lines of the enabled folders. If the file already has the markers, replace only what is between them; otherwise append the block at the end (create the file if needed). Never touch anything outside the markers.

```markdown
<!-- workflow:start -->
## Workflow documentation

- `.specs/features/` — one folder per feature (`<date>-<name>/`) with its history: PRD, codebase analysis, spec, architecture, plan and implementation status. Read the folder of the feature you are changing before changing it.
- `.specs/fixes/` — bug fixes already made (mini-specs). Check it before fixing something similar.
- `docs/project/` — living project documentation. Read `docs/project/index.md` before exploring the code, then only the documents you need. Trust a document only as far as its "Last updated" date.
- `docs/business/` — business rules, processes and modules of the product. Read `docs/business/index.md` when a requirement involves a business rule.

The `/workflow-*` skills read these folders on their own. Update a document only when your change makes it wrong, and keep it short.
<!-- workflow:end -->
```

## Step 4 — Stacks and agents

Run when *Stacks and agents* is chosen.

1. **Detect.** From this skill's base directory, run `python3 ../workflow-implement/scripts/detect_stack.py <project root>` (standard library only; it prints JSON). Show a table: project folder, stack, agent, test command. An empty list means no stack was recognized: say so, name the files each stack needs (`pom.xml`, `package.json`, `pyproject.toml`, `go.mod`...) and go on.
2. **Check the agents are installed.** For each detected agent (`<plugin>:<agent>`), check that its plugin is installed (`claude plugin list`, when the command exists). Name each missing plugin and the install command (`claude plugin install <plugin>@software-engineering-skills`). Do not install anything.
3. **Explain what each mode does with it**, in three lines:
   - *Interactive mode* follows the harness of the session: the agent of the stack starts with the plugins, skills and MCP servers installed in the session.
   - *Autonomous mode* uses the stack mapped from the language. Customizing that mapping is the *Factory* part.
   - To fix the stack or the test command of one project for one feature, edit the `## Projects` table of that feature's `codebase-analysis.md`. It wins over detection. This skill does not write it.
4. **Monorepo.** Ask the user to confirm the projects found (a project missing from the list needs its own build file). Do not guess.

## Step 5 — Factory (autonomous mode)

Run when *Factory (autonomous mode)* is chosen.

1. **Preflight.** The factory lives in `../../factory` from this skill's base directory (resolve it to an absolute path: `<factory>`). Check `uv --version`, `claude --version`, `<factory>/pyproject.toml` and that the project is a git repository with a commit. Say plainly that the factory needs Claude Code; if `uv` or `claude` is missing, report it and skip the rest of this step.
2. **Configure what the agents load.** Read `../workflow-factory/references/resolve.md` and follow it from R1 (see where the project stands) to R6 (report), including its questions and its rule of writing nothing without the user's answer. That flow owns `.wfactory/resolution.toml`, the validation group per project in a monorepo and the kinds and tags. Do not repeat its commands here.
3. **Make sure the factory folder is ignored** (the `.gitignore` block of Step 2).
4. **Per-run choices stay out of setup.** Autonomy, pull request and isolation are asked per feature when the user runs `/workflow-factory`. Tell the user so.
5. **Optional terminal command.** To use `wfactory` in a terminal (the dashboard, following a run), run `./install_factory.sh` from the root of the `software-engineering-skills` repository. Offer it; do not run it unless the user asks.

## Step 6 — Environment check

Run when *Environment check* is chosen. Check with `--version` or the tool's own status command and show one table: tool, status, needed for.

| Tool | Needed for |
|------|-----------|
| `python3` | the scripts of `/workflow-implement` (interactive mode) |
| `git`, with at least one commit | worktrees, branches and the factory |
| `tmux` | `/workflow-implement --monitor` (a live pane per unit) |
| `uv` | the factory (`/workflow-factory`) |
| `claude` | the factory (its agents run on the local `claude` binary) |
| `gh`, logged in (`gh auth status`) | the factory's pull request |

Mark each tool as required or optional for the modes the user plans to use. Install nothing: for a missing tool, say what it unlocks and let the user decide.

## Step 7 — Report

List, per part that ran, what was created, what was updated (including the `.gitignore` block and which factory folder it names, the stacks found, the files of the factory configuration) and what was left untouched. Show the final instruction block when Workspace ran, and the missing tools when the environment check found any. Suggest the next step: `/workflow-explore-idea` for a new idea, `/workflow-quick-fix` for a fix. Do not commit anything unless the user asks.

See also `project-verification` (programming-skills): offer it after setup to give the project a scripted way to drive the real app.
