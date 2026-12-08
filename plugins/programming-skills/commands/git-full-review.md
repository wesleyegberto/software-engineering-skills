---
description: Multi-dimension code review orchestrator — six parallel reviewers (correctness, architecture, security, performance, tests/docs, best practices/operations) over a change, a path or a module, consolidated into one prioritized report in .full-review/.
argument-hint: "[path | git range | description] [--security-focus] [--performance-critical] [--strict-mode] [--framework <name>]"
---

# Comprehensive Code Review Orchestrator

## Rules

1. Follow the steps in order. Do not enter plan mode: this command is the plan.
2. Every reviewer writes its findings to a file in `.full-review/`; pass file **paths** to agents, never paste file contents into prompts, and do not read the reviewers' files yourself — the synthesis agent does.
3. Stop at the scope checkpoint (step 1) and wait for the user.
4. If an agent fails or a file is missing, stop, show the error and ask the user how to proceed.
5. Agents are `general-purpose` only.

## Step 0: Resume or start

If `.full-review/00-scope.md` exists, tell the user which step files already exist (`00-scope.md`, `1-*.md`, `05-final-report.md`) and ask: **resume** (skip the steps whose files exist) or **start fresh** (move `.full-review/` to `.full-review-<timestamp>/`).

## Step 1: Scope (checkpoint)

Parse `$ARGUMENTS`: the target, and the flags `--security-focus`, `--performance-critical`, `--strict-mode`, `--framework <name>`.

Resolve the target into a file list:

- Empty or "recent changes": `git diff --stat --merge-base origin/HEAD` (fallback: the default branch) plus untracked files from `git status --porcelain`.
- A branch or git range: `git diff --stat <range>`.
- A path: the files under it (skip generated, vendored and lock files).
- A description ("authentication module"): find the files with Glob/Grep.

Detect the stacks from build files (`pom.xml`/`build.gradle*` → Java, `pyproject.toml`/`requirements*.txt` → Python, `package.json` → Node/frontend) unless `--framework` says otherwise.

Write `.full-review/00-scope.md`:

```markdown
# Review Scope
- Target: <description> — diff command: <git diff ... | none (whole files)>
- Stacks: <java | python | node | ...>
- Flags: security-focus <yes/no>, performance-critical <yes/no>, strict-mode <yes/no>
## Files
- path/one
- path/two
```

Show the file count and the list (or its top-level folders when > 30 files) and ask the user to **confirm**, **narrow** or **cancel**. Do not continue without confirmation.

## Step 2: Parallel review

Spawn the six reviewers in a single response as parallel subagents (`Agent`, `subagent_type: general-purpose`), each with this prompt, filling `<dimension>`, `<file>` and `<focus>` from the table:

```
You are reviewing one dimension of a code change: <dimension>.

Read .full-review/00-scope.md for the target, the diff command, the stacks and the flags.
Review only the files listed there; when there is a diff command, report defects only on
changed lines. Read other files only to confirm or refute a suspected issue.

Criteria: load the `programming-skills:code-review-expert` skill for its criteria only (it points
to references/criteria.md). For Java files also use `java:java-code-review`, and for Python files
`python:python-code-review`, the same way (criteria only).
Focus: <focus>

Report only real defects or gaps you verified, no praise and no generic advice. Write them to
.full-review/<file> in this format, sorted by severity:

  # <dimension>
  ### [CRITICAL|HIGH|MEDIUM|LOW] path/to/file:line — one-sentence summary
  Why it is a problem and its impact.
  Fix: the change (a minimal snippet only when not obvious).

or "No findings." with one line on what was checked. Do not edit any other file.
Your final answer: only the count per severity, e.g. "CRITICAL 0, HIGH 2, MEDIUM 3, LOW 1".
```

| Dimension | File | Focus |
|---|---|---|
| Correctness & code quality | `1-correctness.md` | the criteria's Correctness, Error handling and Design sections: logic bugs, edge cases, error handling, complexity and duplication that hide bugs |
| Architecture & design | `1-architecture.md` | component boundaries, dependency direction and cycles, API and error contracts, data model and access patterns, consistency with the project's established patterns; flag over-engineering too |
| Security | `1-security.md` | the criteria's Security and Concurrency sections, plus configuration (debug mode, verbose errors, CORS, headers). With `--security-focus`: also run the dependency audit the project configures (`npm audit`, `pip-audit`, OWASP dependency-check) and give CWE ids |
| Performance | `1-performance.md` | the criteria's Performance and resources and Concurrency sections, plus rendering and network for frontends. With `--performance-critical`: rate hot-path issues one level higher |
| Tests & documentation | `1-tests-docs.md` | critical paths without tests, tests that assert implementation instead of behavior or cannot fail, missing edge/error/authorization cases, redundant or over-mocked tests; public APIs or behavior changes without docs, outdated docs |
| Best practices & operations | `1-practices-ops.md` | idioms of the language/framework version in use, deprecated APIs, unnecessary or outdated dependencies; CI gates, secrets and config per environment, logging/metrics/alerting for the new code, migration and rollback safety |

## Step 3: Synthesis

Spawn one `general-purpose` agent:

```
Read .full-review/00-scope.md and every .full-review/1-*.md. Write .full-review/05-final-report.md:

# Comprehensive Code Review Report
## Review Target — from 00-scope.md
## Executive Summary — 2-3 sentences on overall health and the key concerns
## Findings by Priority
### Critical (fix immediately) / ### High (fix before release) / ### Medium (next sprint) / ### Low (backlog)
  Each finding once: merge duplicates reported by several dimensions (keep the highest severity,
  list the dimensions), keep file:line, the summary and the fix.
## Findings by Category — count per dimension and severity
## Recommended Action Plan — ordered steps, related fixes grouped, effort small/medium/large
<if strict-mode: state that any High or Critical finding blocks the merge>

Your final answer: the totals per severity and the three most important findings, one line each.
```

## Step 4: Completion

Show the synthesis agent's answer and the output files:

```
Comprehensive code review complete for: <target>
- Scope: .full-review/00-scope.md
- Per dimension: .full-review/1-*.md
- Final report: .full-review/05-final-report.md
Critical: X | High: Y | Medium: Z | Low: W
```

Then ask whether the user wants to start fixing (Critical first) or stop here. Do not fix anything without that answer.
