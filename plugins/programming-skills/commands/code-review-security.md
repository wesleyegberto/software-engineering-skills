---
description: Security review of code changes, files or pasted code — injection, authN/authZ, secrets, crypto, concurrency and data safety. Reports only verified vulnerabilities with file:line and a fix.
argument-hint: "[path | git range | pasted code] (empty: current changes)"
---

# Security Code Review

## Target

$ARGUMENTS

- Empty: the current changes — `git diff HEAD` plus the untracked files (`git status --porcelain`; open them with Read).
- A file or directory: those files. A branch or git range: `git diff <range>`. Pasted code: that code.

Start with `git diff --stat` (for diffs) and read only the files you need.

## Criteria

Load the `programming-skills:code-review-expert` skill for its criteria only (it points you to `references/criteria.md`) and apply its **Security** and **Concurrency** sections, plus:

- Sensitive data unencrypted in transit or at rest; secrets readable by the client.
- Debug mode, verbose errors or stack traces enabled in production config.
- Overly broad file permissions or resources not scoped to the tenant/user.

Report only vulnerabilities you can trace in the code: name the input that reaches the sink and the impact. No generic hardening advice.

## Output

Findings sorted by severity (CRITICAL, HIGH, MEDIUM, LOW), one per issue, repeated occurrences grouped:

```markdown
### [HIGH] path/to/file.ts:42 — One-sentence summary
Attack scenario and impact (CWE id when obvious).
Fix: the change, with a minimal snippet only when it is not obvious.
```

With no findings: `No security issues found.` plus one line on what was checked and what was out of scope.
