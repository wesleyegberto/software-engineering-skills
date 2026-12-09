# Worktree mode (`--worktree`)

Used by `workflow-implement` Step 0.5 and the final report.

The session never changes directory. `scripts/worktree.sh` (in this skill's `scripts/` folder; resolve it from the skill's base directory, like `verify.sh`) creates the worktree and prints its path, and every later step works on that path explicitly. Below, `<script>` is `bash <workflow-implement base dir>/scripts/worktree.sh --tool-dir <tool dir>` and `<spec>` is `.specs/features/<date>-<feature-name>`. `<tool dir>` is the project folder of the AI tool you run in: `.claude` (Claude Code), `.codex` (Codex), `.cursor` (Cursor), or your tool's own folder (`.gemini`, `.agents`, ...). Use the same value in every command of the feature.

## Setup

1. From the project root, run `<script> create --spec <spec>`. It creates the branch `feature/<date>-<feature-name>` from the **current HEAD** (the code the plan was written against) in `<tool dir>/worktrees/`, copies the spec folder into it when that folder is untracked or modified, and on a resumed run reuses the existing worktree. Exit 2 or 4: stop and report the error.
2. Set `WORKTREE_ROOT` to the printed `path`. From now on:
   - run every shell command as `cd "<WORKTREE_ROOT>" && <command>`, and run `verify.sh` from there;
   - read and write files by their path under `<WORKTREE_ROOT>`, including the spec folder `<WORKTREE_ROOT>/<spec>/`, which is the source of truth for status and artifacts;
   - add the "Working directory" section of `references/agent-prompt.md` to every unit prompt.
3. Record the path and the branch for the final report, and tell the user:
   > "Worktree created: branch `<branch>` at `<path>`. All implementation changes are isolated to this branch."

   With `spec_copied=yes`, add that the worktree copy of the spec folder is now the source of truth.

## Finalization

Ask the user (`AskUserQuestion`):

> "All changes are isolated on branch `<branch>`. What would you like to do?
> 1. Merge into the branch I started from (fast-forward, no PR)
> 2. Create a Pull Request (push the branch and open a PR via `gh pr create`)
> 3. Keep the branch for later"

Then, from the original project root, run `<script> finish <merge|pr|keep> --spec <spec> -m "<message>"`. The message follows the project's commit convention (check `git log`), e.g. `feat(<scope>): <Feature Name>`. Every action first commits the worktree's changes.

- **merge:** fast-forwards the original branch, then removes the worktree and the branch. Exit 3: the original branch moved on, nothing was removed; tell the user and offer option 2 or 3. With `spec_stash=…` in the output, tell the user that the main checkout's previous copy of the spec folder was kept in that stash.
- **pr:** pushes the branch and opens the PR with `implementation-status.md` as the body; report the `pr_url`. Pushing is visible to others: choosing this option is the user's confirmation. Exit 4: report the error (the branch may already be pushed).
- **keep:** tell the user the branch and the worktree path.
