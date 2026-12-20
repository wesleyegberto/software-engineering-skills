# Configure the factory

Optional settings for a project. The defaults work for a first run. The [README](../README.md) links here.

## Skills, plugins and MCP servers by stack and task (`wfactory resolve`)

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

## Where the factory keeps its global state

The registry, the `inbox/` files (interactive sessions that report through hooks) and the `panes/` records (the discovery pane and Claude session of each feature, used by `wfc pane --reopen`) live in `$WFACTORY_STATE_DIR`, or `${XDG_STATE_HOME:-~/.local/state}/wfactory` when it is not set. Nothing there is versioned; deleting it only makes the dashboard and `wfactory inbox` forget the features until they are used again (`wfactory dashboard --scan`).

## What `init` keeps out of git, and where

`init` adds a marked block to the project's `.gitignore` (`# >>> wfactory (generated: not versioned)`): the **whole factory folder** (`/.wfactory/`, or your `wfactory_dir`: worktrees, links to your skills, `resolution.toml`), the worktrees when `worktrees_dir` is elsewhere in the project, and, for every feature, `factory.json`, `.factory.*`, `*.tmp`, `implementation-status.md`, `artifacts/` and the conductor's notes (`memory.md`, `memory-archive.md`). The feature documents stay versioned. It commits that file alone on the feature branch, rewrites only its own block, leaves the file alone when it has uncommitted changes of yours, and is turned off with `--no-gitignore` (the paths stay excluded locally in `.git/info/exclude`). Because the folder is ignored as a whole, `resolution.toml` is local to each clone; to share it, ignore `/.wfactory/*` and un-ignore the file (`!/.wfactory/resolution.toml`). `/workflow-setup` adds the folder to the `.gitignore` before the first run.

The folder is `.wfactory` unless you set `--wfactory-dir <dir>` or `$WFACTORY_DIR` (also honored by `wfactory resolve`).
