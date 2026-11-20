# Worktree mode (`--worktree`)

Used by `workflow-implement` Step 0.5 and the final report.

## Setup

1. Branch name: `feature/<date>-<feature-slug>` (same slug as the spec folder).
2. Create the worktree **from the current HEAD**, not from `origin/<default>` (the default of `EnterWorktree` with `name`), so the branch starts from the code the plan was written against:
   ```bash
   git worktree add -b feature/<date>-<feature-slug> .claude/worktrees/feature-<date>-<feature-slug> HEAD
   ```
3. Call `EnterWorktree` with `path: ".claude/worktrees/feature-<date>-<feature-slug>"`.
4. **Spec folder check.** A worktree only has committed files. If `.specs/features/<folder>/` is untracked or has uncommitted changes (`git status --porcelain .specs/features/<folder>`), copy it into the worktree (`cp -R <original-root>/.specs/features/<folder> .specs/features/`) and tell the user that the worktree copy is now the source of truth for status and artifacts.
5. Record the worktree path and branch for the final report. Subagents inherit this working directory.
6. Tell the user:
   > "Worktree created: branch `feature/<date>-<feature-slug>` at `.claude/worktrees/feature-<date>-<feature-slug>/`. All implementation changes are isolated to this branch."

## Finalization

Ask:

> "All changes are isolated on branch `feature/<date>-<feature-slug>`. What would you like to do?
> 1. Merge into the branch I started from (fast-forward, no PR)
> 2. Create a Pull Request (push the branch and open a PR via `gh pr create`)
> 3. Keep the branch for later"

- **Option 1:** `ExitWorktree action: "keep"`, then `git merge --ff-only feature/<date>-<feature-slug>` on the original branch, then `git branch -d feature/<date>-<feature-slug>`. If the fast-forward is not possible, stop and tell the user.
- **Option 2:** `git push -u origin feature/<date>-<feature-slug>`, then `gh pr create` with `implementation-status.md` as the body (unit tables, verification, review summary and final report). `ExitWorktree action: "keep"`. Pushing is visible to others: this option is the user's confirmation.
- **Option 3:** `ExitWorktree action: "keep"`; tell the user the branch and the worktree path.
