# `/workflow-quick-fix`: how it works

Summary and outputs are in the [plugin README](../README.md#workflow-quick-fix). This page has the step by step.

There is no PRD, spec, plan or subagent. The agent works in the current context, with a test, and does not interview you about the problem space.

| Step | Action |
|------|--------|
| 0 — Source and size | Reads a Jira issue, file or pasted text through `/workflow-intake` in fix mode (no feature folder is created). Checks the change against `size-triage.md`. If it is not small, it says why and offers `/workflow-explore-idea`; you can insist on staying |
| 1 — Reproduce and locate | Restates expected vs actual behavior in two lines, reproduces the problem (asks one question if it cannot), glances at `.specs/fixes/` for a similar past fix and reads only the code involved |
| 2 — Failing test | Writes the smallest test that fails for the right reason, following the project's test conventions, and confirms it fails. Without a test setup for that area, it describes a manual check |
| 3 — Fix | Smallest change that passes the test. No refactoring, cleanup or new dependency. After 2 failed attempts it stops and reports what it learned |
| 4 — Verify | Runs the new test, then the module's tests (or the full suite when it is fast). Reports cause, files changed, test added and results |
| 5 — Mini-spec | Optional. Writes `.specs/fixes/<YYYY-MM-DD>-<name>.md` (about 15 lines) when that folder exists or when you ask |

## When it is not a quick fix

The work leaves this path when it touches more than about 3 files or more than one layer, changes an API, schema or event contract, needs a design decision between valid approaches, or has unclear scope. The rubric is in [`size-triage.md`](../skills/workflow-intake/references/size-triage.md).

## Mini-spec format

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

Nothing is committed or pushed unless you ask.
