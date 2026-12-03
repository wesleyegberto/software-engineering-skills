---
description: Performance review of code changes, files or pasted code — complexity, database and I/O, memory, caching, concurrency, and rendering/network for frontends. Reports only real bottlenecks with file:line, impact and a fix.
argument-hint: "[path | git range | pasted code] (empty: current changes)"
---

# Performance Code Review

## Target

$ARGUMENTS

- Empty: the current changes — `git diff HEAD` plus the untracked files (`git status --porcelain`; open them with Read).
- A file or directory: those files. A branch or git range: `git diff <range>`. Pasted code: that code.

Start with `git diff --stat` (for diffs) and read only the files you need.

## Criteria

Load the `programming-skills:code-review-expert` skill for its criteria only (it points you to `references/criteria.md`) and apply its **Performance and resources** and **Concurrency** sections, plus:

- Time or space complexity worse than needed for the expected data size (nested loops over collections, repeated work inside loops).
- Connections or clients created per request instead of pooled/reused.
- Frontend only: unnecessary re-renders, missing memoization of expensive computations, long lists without virtualization, missing lazy loading or code splitting.
- Network only: chatty calls that could be batched, missing HTTP caching or compression on large responses.

Skip the bullets that do not apply to the code. Do not flag micro-optimizations or code that is not on a hot path; do not trade clarity for speculative gains.

## Output

Findings sorted by severity (CRITICAL, HIGH, MEDIUM, LOW), one per issue, repeated occurrences grouped:

```markdown
### [HIGH] path/to/file.ts:42 — One-sentence summary
Why it is slow and the expected impact (e.g. one query per item: O(n) round trips).
Fix: the change, with a minimal snippet only when it is not obvious.
```

With no findings: `No performance issues found.` plus one line on what was checked.
