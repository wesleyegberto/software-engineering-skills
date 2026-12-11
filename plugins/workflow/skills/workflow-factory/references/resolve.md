
# Factory: skills, plugins, MCP servers and projects (`wfactory resolve`)

Used by `workflow-factory` when the user wants to configure or inspect what the factory loads (not to run a feature). You drive the `resolve` and `stacks` commands of `wfactory` and talk to the user. The tool reads the plugins of this repository, the plugins installed in Claude Code, the user's skills (`~/.claude/skills`), the project's skills (`.claude/skills`) and the MCP servers (`~/.claude.json`, `.mcp.json`), and keeps the mapping in `.wfactory/resolution.toml`. You show what it found, ask before anything is written, and relay the result.

Do not run a feature while doing this, and do not edit anything outside `.wfactory/resolution.toml`. The folder is `.wfactory` unless the project uses another (`--wfactory-dir`, `$WFACTORY_DIR`; pass the same to every `resolve` command, and to `init`). The factory reads that file at `wfactory init`: a run that already started keeps the policy it was created with, so configure **before** the first `init` of a feature.

## What the mapping is

- **Stacks:** `java`, `node`, `nextjs`, `react`, `angular`, `python`, `ruby`, `php`, `go`, `rust`, `dotnet`, found by their files (`pom.xml`, `go.mod`, `angular.json`...). A monorepo has one project per folder.
- **Kinds of task** (`[kinds.<name>]`): each has `roles` (the agents that always load it: planner, analyst, implementer, reviewer), `tags` (task tags in `plan.md`, like `**[Security]**` or `**[Infra]**`, that make the implementer load it), `words` and a `description`. Domain kinds (`ai`, `big-data`, `mobile`, `ux`, `api`, `messaging`, `observability`, `cloud`, `e2e`, `sql`, `nosql`, `devops`, `data`) have no roles: they load only for tagged units.
- **Tables:** `[common]` (every stack), `[stacks.<key>]` and, in a monorepo, `[projects."<folder>"]` list the skills of each kind, `mcp` servers and extra `plugins`.
- **Without the file** the defaults apply and the user's skills that match a stack are discovered on every run; **with it** the mapping is exactly what it says. `enabled = false` turns the resolution off (only the plugins of the stack load); `restrict_skills = true` also hides every skill not listed.
- **MCP servers** are never enabled by the run without a file: they run commands, so they need an explicit `init --classify` or `suggest --classify --apply`.

## Preflight

Use the `<factory>` path and the checks of Step 1 of `SKILL.md` (`uv run --project <factory> wfactory <command> ...`, from the project root). `--classify` also needs `claude --version`.

## R1 — See where the project stands

```bash
uv run --project <factory> wfactory resolve show
```

Summarize it for the user: whether there is a config file or the defaults plus discovery are in use, which stacks and projects were found, the skills per kind, and the MCP servers available. In a monorepo, say how many projects and which stacks. If a project the user expects is missing, check that it has its own build file (see the stack list above) and tell them; a project can also be declared in the feature's `codebase-analysis.md` (`## Projects` table).

`wfactory stacks [stack]` prints the profile of a stack (team, structure, gates) when the user asks how a stack is handled.

## R2 — Ask what to do

One `AskUserQuestion`:

- **Just look** — Step 1 was enough.
- **Create the editable file** — `resolve init` (defaults; in a monorepo, also a group per project).
- **Map my skills and MCP servers with a model** (recommended when the user has skills of their own) — `--classify`, R3.
- **Map them by words, no model** — `resolve suggest` (free, less precise; the user can add words under `[keywords]`).
- **Turn the resolution off** — set `enabled = false` in the file, or leave it for one factory with `wfactory init --no-resolution`.

## R3 — Classify with a model

Before running, tell the user exactly what happens: a cheap model (default `claude-haiku-5-5`; `--model` changes it) receives the **name and description** of each skill of theirs and of the installed plugins, and, for MCP servers, only the name, the transport and the command or host (never `env`, headers, URL query strings or argument values). It uses no tools and costs a few cents. Ask for the go-ahead.

```bash
uv run --project <factory> wfactory resolve suggest --classify
```

This prints a table (skill, origin, stacks, tasks, why) and writes nothing. Origins: `plugin`, `company` (skills sharing a name prefix), `yours`, `mcp`. Show it, then review it with the user:

- point out the doubtful rows (a skill whose tasks do not match what its description says, or a broad one marked with many kinds) and offer to drop them;
- in a monorepo, check the `projects` the model chose (a skill is scoped to the folders it serves);
- skills with stack `any` are not tied to a stack: they go to `[common]` and load for the kinds listed.

Ask which to keep. All of them: run the same command with `--apply` (it also adds the monorepo project groups). Some of them: run `--apply`, then remove the dropped names from `.wfactory/resolution.toml` with Edit and show the final `resolve show`. Never `--apply` without the user's answer. MCP servers need the same explicit answer; recommend keeping them scoped to a kind (`[kinds.<name>].mcp`), which loads them only with that kind.

## R4 — Monorepo: validation group per project

`resolve init` (or `suggest --apply`) writes one group per project: `[projects."apps/api"]` with its `stack`, its `test_command` and `validate`, the lint, type and build checks the project already configures. The factory runs a project's `validate` after its tests; a failure sends the unit back to the implementer. Show the groups (`resolve show`) and ask:

- keep each `validate` check, or remove the slow or already-failing ones (a lint that fails on the untouched code would block every unit). `validate = []` turns a group's checks off;
- confirm each `test_command` (it runs from the repository root: `cd apps/api && ...`);
- skills or MCP servers that should load only for one project go under that project's table.

A unit that marks several projects (`**Project:** apps/web, apps/api` in `plan.md`) is tested and validated project by project.

## R5 — Kinds and tags (only when asked)

To change which task tags load which kind, or to add one of the project's own, edit `[kinds.<name>]` in `.wfactory/resolution.toml`: for example `[kinds.compliance]` with `roles = ["reviewer"]`, `tags = ["compliance"]`, a `description`, and skills under `compliance` in `[common]` or `[stacks.<key>]`. The `description` is what `--classify` reads, so write it for a model. Then run `resolve show` to confirm. Tell the user the tags go in the plan's tasks (`**[Compliance]**`); `/workflow-plan` writes them.

## R6 — Report

Show the final `resolve show` and say:

- where the file is (`.wfactory/resolution.toml`) and that it can be committed; `.wfactory/.generated/` holds the links to the user's skills and is git-ignored;
- what is fixed now (a file freezes the mapping; new skills of the user appear in `resolve suggest`, not on their own) and how to turn it off;
- the next step: run the feature (Steps 0 to 4 of `SKILL.md`): its `init` reads this file and records the projects.

## Rules

- Write nothing without the user's answer. `init --force` on the config file and `suggest --apply` change the mapping; say which.
- Never put secrets in the file. MCP servers are referenced by name; their definitions stay in `~/.claude.json` or `.mcp.json`.
- Do not guess skill names: use the ones the tool printed. A name it cannot find is reported as `skill ... not found` when a run resolves it.
- The tool, not you, decides the mapping; you present, ask and relay.
