# Delivery

### 6a. Final summary

Read all `.java-dev/*.md` files and write `.java-dev/summary.md` (skeleton in `references/templates.md`).

Present the summary and ask the user (`AskUserQuestion`):

```
Feature implementation is complete. Here's what was built:

[Paste "What Was Built", "API Surface" and "Points of Attention" inline]

Please review the code, and manually verify using the steps in .java-dev/summary.md.

1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard the changes made for this feature
```

- If they request changes, implement them and return to this checkpoint.
- **Abort is destructive.** Before touching anything, list the files that would be removed (created files) or restored (modified files), based on `implementation.md` and `tests.md`, and ask for explicit confirmation. Discard only those files. Never discard anything else.

### 6b. Commit

Once the user approves:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage the implementation and test files explicitly (do NOT use `git add .`).
3. Check recent `git log` to match the project's commit message convention, then commit:

```
feat(<domain>): <brief description of the feature>

- <key change 1>
- <key change 2>
- Add database migration: <migration file name>
```

Append the attribution trailer your environment specifies for commits, if any.

4. Confirm the commit succeeded with `git status`.

Then ask the user (`AskUserQuestion`):

```
Changes committed.

Branch: [current branch]
Commit: [hash and message]

Would you like to open a Pull Request?

1. Yes — create a PR now
2. No — I'll open the PR manually later
```

### 6c. Pull Request (if requested)

Create the PR with `gh pr create`:

- **Title**: `feat(<domain>): <feature name>` (under 70 characters)
- **Body**: What Was Built, API Surface, files changed, how to test manually, and Points of Attention from `summary.md`. Append the attribution your environment specifies for PRs, if any.

Return the PR URL.

---

## Final message

```
Java Spring Boot feature development complete: $FEATURE

Artifacts saved to $DEST/:
- requirements.md, codebase-analysis.md, architecture.md
- implementation.md
- tests.md, review.md, verification.md, quality.md
- summary.md

Next steps (if any):
[Deferred items from "Points of Attention"]
```
