# Delivery

### Step 5: Summary, Review, and Commit

#### 5a. Generate Final Summary

Read all `.nextjs-dev/*.md` files and write:

**Output file:** `.nextjs-dev/summary.md`

Skeleton: `references/templates.md` → *Delivery summary*.

Present the summary to the user and then ask the user (`AskUserQuestion`):

```
Feature implementation is complete. Here's what was built:

[Paste the "What Was Built" and "Points of Attention" sections inline]

Please:
1. Review the code in the files listed above
2. Run the test suite: [insert the project's test command, e.g., `npm test`]
3. Perform manual verification using the steps in .nextjs-dev/summary.md

When you're ready:
1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard all changes
```

Wait for user response. If they request changes, implement them and return to this checkpoint.

#### 5b. Commit

Once the user approves, perform the commit:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage all implementation and test files (be explicit — do NOT use `git add .`).
3. Create a commit with a descriptive message following the project's commit convention (check recent `git log` to match the style):

```
feat(nextjs): [brief description of the feature]

- [Key change 1]
- [Key change 2]
- [Key change 3]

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

#### 5c. Pull Request (if requested)

If the user says yes, create the PR using `gh pr create`:

- **Title**: `feat: [feature name]` (short, under 70 characters)
- **Body**: Include What Was Built, files changed, how to test manually, and the points of attention from `.nextjs-dev/summary.md`

Return the PR URL to the user.

---

## Final message

```
Next.js feature development complete: $FEATURE

Artifacts saved to $DEST/:
- requirements.md    — Requirements
- analysis.md        — Codebase & UX analysis
- implementation.md  — Implementation summary
- quality.md         — Tests & code review
- tests.md, review.md, verification.md — Quality detail
- summary.md         — Final delivery summary

Next steps (if any):
[List any deferred items from points of attention]
```
