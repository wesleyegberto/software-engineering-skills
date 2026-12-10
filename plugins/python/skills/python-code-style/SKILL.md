---
name: python-code-style
description: Python style tooling and conventions — ruff and mypy/pyright configuration, naming, import ordering, docstring format (Google style), line breaking, README/CHANGELOG templates. Use when setting up or tuning linting/formatting/type-check config, writing or reviewing docstrings and names, or settling a style disagreement. For structure/abstraction decisions use python:python-design-patterns; for mistakes to avoid use python:python-anti-patterns; for typing depth use python:python-type-safety.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Code Style & Documentation

Style is whatever the tools enforce; humans only decide what tools cannot (names, docstrings). Config blocks and templates are in `references/config-and-docs.md`.

## References

| Load | When |
|------|------|
| `references/config-and-docs.md` | Creating or changing the `pyproject.toml` ruff/mypy/pyright sections, or you need the docstring, README or CHANGELOG template |

## Rules

**Follow the project first.** Read `pyproject.toml`, `ruff.toml`, `.pre-commit-config.yaml` and nearby files; match their line length, quotes and rule set. Apply the defaults below only when the project has no convention (new project).

**Defaults for a new project**
- `ruff` for lint + format (replaces flake8, isort, black); rule groups `E W F I B C4 UP SIM`; line length 120; `target-version` equal to the minimum supported Python.
- `mypy --strict` (or pyright strict) for application code; relax `disallow_untyped_defs` only for `tests.*`.
- Run in CI as check-only; locally via pre-commit. Do not hand-format.

**Naming**
- Modules `snake_case`, descriptive, no abbreviations (`user_repository.py`, not `usr_repo.py`).
- Classes `PascalCase`, acronyms stay upper (`HTTPClient`); functions/variables `snake_case`; constants `SCREAMING_SNAKE_CASE`.
- Booleans read as predicates (`is_active`, `has_access`); functions are verbs, classes are nouns.
- Private by single underscore; reserve `__all__` for package public APIs (see `python:python-project-structure`).

**Imports**: stdlib, third party, local, each group separated (ruff `I` enforces). Absolute imports only; ban relative imports with ruff `TID252`.

**Docstrings**: Google style. Required on public modules, classes and functions; one line for trivial ones. Add `Args`/`Returns`/`Raises` only when they add information beyond the signature. Do not repeat types that annotations carry. Comments explain why, never what.

**Types**: annotate all public signatures; `X | None` not `Optional[X]`; builtin generics (`list[str]`). Deeper typing questions go to `python:python-type-safety`.

## Gotchas

- Do not turn on `E501` together with the formatter; the formatter cannot break long strings and the rule only produces noise.
- `ruff format` and `ruff check --fix` can both change files; run `check --fix` first, then `format`.
- Adding `strict` mypy to an existing codebase: enable per-module via `[[tool.mypy.overrides]]` and ratchet, do not suppress with blanket `# type: ignore`; keep `warn_unused_ignores`.
- Do not mix black/isort with ruff format in one project; pick ruff and delete the others from config and pre-commit.
- Reformatting unrelated files in a feature PR hides the real diff; format in a separate commit.

## Checklist

- [ ] Lint, format and type-check pass with the project's own configuration
- [ ] Names describe intent; no abbreviations or single-letter names outside tiny scopes
- [ ] Public API has docstrings that add information, in the project's style
- [ ] Absolute imports, grouped and sorted by the tool
- [ ] No new `# noqa` / `# type: ignore` without a reason in the comment
