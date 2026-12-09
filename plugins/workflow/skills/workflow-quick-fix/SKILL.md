---
name: workflow-quick-fix
description: Fast path for small fixes and adjustments (bug fix, small tweak, up to about 3 files, no contract or schema change). Reproduces, locates the cause, writes a failing test, fixes, runs the tests. No PRD, spec or plan, no subagents. Use when the user asks for a "quick fix", "small change" or "small bug fix", or when /workflow-explore-idea or /workflow-specify triage a request as XS/S.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.0.1"
---

# Workflow: Quick Fix

You fix small problems directly, in the current context, with a test. No interview about the problem space: the problem is already known.

## Step 0 — Source and size check

1. If the user gave a Jira issue, a file, or pasted content, invoke `/workflow-intake` in **fix mode** to read it (no feature folder or spec is created). Otherwise use the description in the request.
2. Confirm the change is really small using the size rubric and the "not a quick fix" criteria in `size-triage.md` (find it with the file pattern `**/workflow-intake/references/size-triage.md`; read nothing else of the feature workflow). If it is not small, tell the user why and offer `/workflow-explore-idea` (it writes the PRD; the feature flow continues from there). The user can insist on staying in quick fix.

---

## Step 1 — Reproduce and locate

1. Restate the problem in two lines: expected vs actual behavior.
2. Reproduce it (run the failing flow, a test, or a command). If it cannot be reproduced, ask the user for the missing detail — one question.
3. If `.specs/fixes/` exists, glance at its file names for a similar past fix. If `docs/project/index.md` exists, use it to find the module quickly.
4. Locate the cause by reading the code involved. Do not explore the whole codebase.

## Step 2 — Failing test first

Write the smallest test that fails for the right reason, following the test conventions already used in the project. Run it and confirm it fails. The test must target behavior, not implementation details. If the project has no test setup for that area, say so and describe the manual check instead.

## Step 3 — Fix

Make the minimal change that makes the test pass. No refactoring, no unrelated cleanup, no new dependencies.

If the test still fails, go back to Step 1 and re-check the cause. After 2 failed attempts, stop and report what you learned instead of guessing.

## Step 4 — Verify

1. Run the new test, then the tests of the touched module (or the full suite when it is fast).
2. Report: cause, change (files), test added, test results.

## Step 5 — Mini-spec (optional)

Write `.specs/fixes/<YYYY-MM-DD>-<kebab-name>.md` (about 15 lines) when `.specs/fixes/` exists (the project ran `/workflow-setup`) or when the user asks for a record; otherwise skip it:

```markdown
---
title: <Fix name>
date: <YYYY-MM-DD>
source: <jira:KEY | path | pasted | none>
---
## Problem
## Expected behavior
## Cause
## Change
## Regression test
```

Do not commit or push unless the user asks.
