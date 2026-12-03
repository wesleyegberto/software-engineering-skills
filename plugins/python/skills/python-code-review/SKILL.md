---
name: python-code-review
description: Code review for Python changes — security, error handling, async misuse, ORM/data, concurrency, typing and tests, with severity levels, a fixed report format and approval criteria. Works with FastAPI, Django and Flask. Use when the user says "review code", "check this PR", "code review" on Python code, or before merging Python changes. Single source of Python review criteria, also used by the workflow verification.
metadata:
  scope: review
  version: "1.0.0"
---

# Python Code Review

> **Called by another skill or a headless run for its criteria only** (e.g. `workflow:workflow-verify`): read `references/criteria.md` and apply it to the diff the caller gives, in the caller's output format. Stop reading this file here.

Report findings only — do not refactor or rewrite the code under review.

## Process

1. **Scope.** Review the change, not the whole file: `git diff HEAD -- '*.py'` plus untracked `.py` files (or the PR/branch diff). Start with `--stat`. Skip generated code and migrations' boilerplate.
2. **Baseline.** Read `pyproject.toml` (or `setup.cfg`/`requirements*.txt`) for the Python version, the framework, and the tools the project configures.
3. **Static signal.** Run only the tools the project configures, only on the changed files, through its runner (`uv run`, `poetry run` or the venv): `ruff check`, `mypy`/`pyright`, `bandit -q`. Include their errors as findings (formatting output is not a finding). Skip a tool that is not configured; do not install anything.
4. **Check the change against the criteria** (`references/criteria.md`), top severity first.
5. **Report** in the format below.

If you are not confident about a finding, say so in it rather than inflating its severity.

## Severity and approval

| Severity | Criteria |
|----------|----------|
| **Critical** | Security vulnerability, data loss risk, production crash |
| **High** | Bug likely, significant performance issue, broken API contract |
| **Medium** | Robustness or maintainability issue with a limited effect |
| **Low** | Minor clarity improvement |

- **Approved:** no Critical or High findings.
- **Approved with minor fixes:** Medium or Low findings only.
- **Requires changes:** any Critical or High finding.

## Report format

```markdown
## Code Review: <feature or PR>

**Assessment:** Approved | Approved with minor fixes | Requires changes
**Static analysis:** ruff ✓ | mypy 2 errors | bandit not configured

### Findings
- **Severity:** High
  **File:** `app/services/orders.py:87`
  **Finding:** Two writes without a transaction: a failure in the second leaves an order without items.
  **Fix:** Wrap both calls in `async with session.begin():`.
```

With no findings: the assessment, the static analysis line, and one line on what was not covered.
