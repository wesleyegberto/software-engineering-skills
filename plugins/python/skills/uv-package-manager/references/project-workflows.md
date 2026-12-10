# uv project workflows: pyproject, migration, workspaces, scripts

## pyproject.toml with uv

```toml
[project]
name = "my-project"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["requests>=2.31", "pydantic>=2"]

[project.optional-dependencies]      # published extras
docs = ["sphinx>=7"]

[dependency-groups]                  # not published; `uv sync` includes `dev` by default
dev = ["pytest>=8", "ruff", "mypy"]
test = ["pytest-cov"]

[build-system]                       # omit for non-packaged applications
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.uv]
default-groups = ["dev"]
# package = false                    # application, not installable

[tool.uv.sources]
internal-lib = { git = "https://github.com/org/lib.git", tag = "v1.2.0" }
local-lib = { path = "../local-lib", editable = true }
shared = { workspace = true }
```

`uv add --dev pytest` writes to `[dependency-groups].dev`. `uv add --group docs sphinx`, `uv add --optional yaml pyyaml`.

## Migration

| From | Do |
|------|----|
| requirements.txt | `uv init` then `uv add -r requirements.txt` (or `uv pip install -r` to stay in pip mode) |
| pip-tools | `uv pip compile requirements.in -o requirements.txt` is a drop-in; better: move to `uv add` + `uv.lock` |
| Poetry | uv does NOT read `[tool.poetry]`: convert dependencies to `[project]` (e.g. with `migrate-to-uv`), then `uv lock` |
| Export for other tools | `uv export --format requirements-txt --no-hashes -o requirements.txt` |

## Workspaces (monorepo)

```toml
# root pyproject.toml
[tool.uv.workspace]
members = ["packages/*"]
```

One shared `uv.lock` at the root. Members depend on each other with `{ workspace = true }` in `[tool.uv.sources]`. `uv sync --package package-a` / `uv run --package package-a pytest`; `--all-packages` to sync everything.

## Scripts and tools

```bash
uv run script.py                      # script with inline metadata (PEP 723):
#   # /// script
#   # dependencies = ["requests"]
#   # ///
uv add --script script.py requests
uvx ruff check .                      # run a tool in an ephemeral env (uv tool run)
uv tool install ruff                  # persistent CLI tool
uv run --with httpx python -c "..."   # one-off extra dependency
```

## Pre-commit and editor

```yaml
repos:
  - repo: https://github.com/astral-sh/uv-pre-commit
    rev: <pin>
    hooks: [{ id: uv-lock }]            # keeps uv.lock in sync
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: <pin>
    hooks: [{ id: ruff, args: [--fix] }, { id: ruff-format }]
```

VS Code: set `python.defaultInterpreterPath` to `${workspaceFolder}/.venv/bin/python`.
