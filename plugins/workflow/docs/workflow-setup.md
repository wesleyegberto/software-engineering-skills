# `/workflow-setup`: how it works

Summary and outputs are in the [plugin README](../README.md#workflow-setup). This page has the step by step.

The skill is idempotent. It only updates its own blocks and files, never overwrites existing content, and writes nothing outside the parts you choose. It commits nothing.

| Step | Action |
|------|--------|
| 0 — Inspect | Looks for `CLAUDE.md` and `AGENTS.md`, an existing instruction block (between the `workflow:start` and `workflow:end` markers), the factory folder (`$WFACTORY_DIR`, the `wfactory_dir` of a `factory.json` policy, or `.wfactory`) and the folders that already exist. If a block exists, it says this is an update |
| 1 — Ask | One multi-select question for the parts (workspace structure, stacks and agents, factory, environment check). It skips the question when the request already names the parts. Workspace questions (folders, instruction files, version `docs/business/` or not) are asked only when that part is chosen |
| 2 — Folders | Creates the missing folders: `.gitkeep` in `.specs/features/` and `.specs/fixes/`, and an empty `index.md` table in `docs/project/` and `docs/business/`. It adds the factory folder to `.gitignore`, inside its own marked block |
| 3 — Instruction block | Writes or replaces only what is between the `workflow:start` and `workflow:end` markers (HTML comments) in each chosen file |
| 4 — Stacks and agents | Runs `detect_stack.py`, shows project, stack, agent and test command, and names each missing plugin with its install command. It installs nothing |
| 5 — Factory | Checks `uv`, `claude` and `git`, then follows `workflow-factory/references/resolve.md` to write `.wfactory/resolution.toml` and the validation group of each project. Autonomy, pull request and isolation are asked per run, not here |
| 6 — Environment check | One table with `python3`, `git`, `tmux`, `uv`, `claude` and `gh`, and what each one unlocks. It installs nothing |
| 7 — Report | Lists what was created, updated and left untouched, and suggests `/workflow-explore-idea` or `/workflow-quick-fix` |

## Folders it manages

| Folder | Purpose |
|--------|---------|
| `.specs/features/` | One folder per feature (`<date>-<name>/`) with the PRD, analysis, spec, plan and implementation history |
| `.specs/fixes/` | Mini-specs of the fixes already made |
| `docs/project/` | Living project documentation. Entry point: `index.md` |
| `docs/business/` | Living product documentation. Entry point: `index.md` |
| `.wfactory/` | Local state of the factory (worktrees, skill links, `resolution.toml`). Ignored by git |

## Things to know

- The other workflow skills work without setup. They read `docs/project/index.md`, `docs/business/index.md` and `.specs/fixes/` when they exist.
- No stub documents are created for each topic. Documents appear when someone writes them. When `docs/project/` already has files, the index is built from them.
- `resolution.toml` stays local because the whole factory folder is ignored. To share it, keep a copy elsewhere or ignore only the folder's contents (`/.wfactory/*`) and add `!/.wfactory/resolution.toml`.
- To fix the stack or the test command of one project for one feature, edit the `## Projects` table of that feature's `codebase-analysis.md`. It wins over detection.
