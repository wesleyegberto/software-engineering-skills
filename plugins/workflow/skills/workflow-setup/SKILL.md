---
name: workflow-setup
description: One-time, idempotent project setup for the workflow plugin. Creates the documentation folders (.specs/features/, .specs/fixes/, docs/project/, docs/business/) and writes a short block in CLAUDE.md (and optionally AGENTS.md / GEMINI.md) that points agents to them, so every session knows where the history and the living docs are. Use when the user says "setup workflow", "configure the workflow folders", "point CLAUDE.md to the specs", or when starting to use /workflow-* skills in a project.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.1.0"
---

# Workflow: Setup

You prepare a project so agents find the workflow history and the living documentation without searching. It is safe to run again: it only updates its own block and never overwrites existing content.

## Folders managed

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

## Step 1 — Ask (one call)

Ask the user up to 3 questions in a single prompt (`AskUserQuestion`); pre-select the recommended answers:

1. **Folders to enable** (multi-select): the four above. Recommended: all.
2. **Instruction files to write**: `CLAUDE.md` (recommended), `AGENTS.md`, `GEMINI.md`. Multi-select; only offer files that make sense for the project, and mention that a missing file will be created.
3. **Version `docs/business/` in git?** Only if business docs are enabled. If the user answers no, add `docs/business/` to `.gitignore`.

Skip a question when the user already answered it in the request.

## Step 2 — Create the folders

For each enabled folder that does not exist, create it:
- `.specs/features/` and `.specs/fixes/`: add an empty `.gitkeep`.
- `docs/project/index.md` and `docs/business/index.md`: create the file from the templates below. Do **not** create empty stub documents for every topic; documents appear when someone writes them.

**Factory folder in `.gitignore` (always, no question).** Add the whole factory folder (`/.wfactory/`, or the configured one, with a leading `/` and a trailing `/`) to the project's `.gitignore`, inside its own marked block, creating the file when it does not exist; if the user says they use another folder, use that one and name it in the report:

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

## Step 3 — Write the instruction block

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

## Step 4 — Report

List what was created, what was updated (including the `.gitignore` block and which factory folder it names) and what was left untouched, and show the final block. Suggest the next step: `/workflow-explore-idea` for a new idea, `/workflow-quick-fix` for a fix. Do not commit anything unless the user asks.

See also `project-verification` (programming-skills): offer it after setup to give the project a scripted way to drive the real app.
