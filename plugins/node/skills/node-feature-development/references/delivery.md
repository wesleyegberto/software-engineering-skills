# Delivery

### Step 6: Summary, Review, and Commit

#### 6a. Generate Final Summary

Read all `.node-dev/*.md` files and write:

**Output file:** `.node-dev/summary.md`

Skeleton: `references/templates.md` → *Delivery summary*.

Present the summary to the user and ask the user (`AskUserQuestion`):

```
Feature implementation is complete. Here's what was built:

[Paste "What Was Built", "API Surface", and "Points of Attention" sections inline]

Please:
1. Review the code in the files listed above
2. Run the test suite: [insert the project's test command, e.g., `npm test`]
3. Perform manual verification using the steps in .node-dev/summary.md

When you're ready:
1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard all changes
```

Wait for user response. If they request changes, implement them and return to this checkpoint.

#### 6b. Commit

Once the user approves:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage all implementation and test files explicitly (do NOT use `git add .`).
3. Check recent `git log` to match the project's commit message convention. Then commit:

```
feat(<module>): [brief description of the feature]

- [Key change 1]
- [Key change 2]
- [Key change 3]
- Add schema/migration: [migration file name if applicable]

Co-Authored-By: <name of the AI assistant running this skill>
```

4. Confirm the commit succeeded with `git status`.

Then ask the user (`AskUserQuestion`):

```
Changes committed successfully.

Branch: [current branch name]
Commit: [commit hash and message]

Would you like to open a Pull Request?

1. Yes — create a PR now
2. No — I'll open the PR manually later
```

#### 6c. Pull Request (if requested)

If the user says yes, create the PR using `gh pr create`:

- **Title**: `feat(<module>): [feature name]` (short, under 70 characters)
- **Body**: Include What Was Built, API Surface, files changed, how to test manually, and Points of Attention from `.node-dev/summary.md`

Return the PR URL to the user.

---

## Final message

```
Node.js backend feature development complete: $FEATURE

Artifacts saved to $DEST/:
- requirements.md      — Requirements
- codebase-analysis.md — Codebase exploration
- architecture.md      — Backend architecture design
- implementation.md    — Implementation summary
- quality.md           — Tests & code review
- tests.md, review.md, verification.md — Quality detail
- summary.md           — Final delivery summary

Next steps (if any):
[List any deferred items from points of attention]
```
