# Tooling Config and Documentation Templates

## ruff + mypy in `pyproject.toml`

```toml
[tool.ruff]
line-length = 120
target-version = "py312"        # match the project's minimum Python

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "C4", "UP", "SIM"]
ignore = ["E501"]               # line length is the formatter's job

[tool.ruff.format]
quote-style = "double"
indent-style = "space"

[tool.mypy]
python_version = "3.12"
strict = true
warn_return_any = true
warn_unused_ignores = true

[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false
```

pyright alternative: `[tool.pyright] pythonVersion = "3.12"` and `typeCheckingMode = "strict"`.

Commands: `ruff check --fix .` and `ruff format .`. Run both in CI as check-only (`ruff check .`, `ruff format --check .`).

Useful extra rule sets when the project wants them: `S` (bandit security), `PT` (pytest style), `RUF`, `ASYNC`, `TID` (ban relative imports via `ban-relative-imports = "all"`).

## Google-style docstring (complex function)

```python
def process_batch(items: list[Item], max_workers: int = 4) -> BatchResult:
    """Process items concurrently using a worker pool.

    Args:
        items: Items to process. Must not be empty.
        max_workers: Maximum concurrent workers.

    Returns:
        BatchResult with succeeded items and failures with their exceptions.

    Raises:
        ValueError: If items is empty.
    """
```

One-line docstring for trivial public functions. Do not repeat types in `Args:` when annotations exist. Document raised exceptions and non-obvious behavior (units, ownership, side effects), not what the code says.

## Class docstring

Describe purpose and invariants; put constructor parameters in the class docstring (or `__init__`, not both). `Attributes:` only for public attributes that are not obvious from annotations.

## Line breaking

```python
result = (
    db.query(User)
    .filter(User.active.is_(True))
    .order_by(User.created_at.desc())
    .limit(10)
    .all()
)

error_message = (
    f"Failed to process user {user_id}: "
    f"status {response.status_code}"
)
```

## README skeleton

Name and one-line purpose; Installation; Quick start (smallest working snippet); Configuration (every env var); Development (install dev extras, run tests, run linters).

## CHANGELOG (Keep a Changelog)

`## [Unreleased]` with `### Added`, `### Changed`, `### Fixed`, `### Removed`; one section per release with date.
