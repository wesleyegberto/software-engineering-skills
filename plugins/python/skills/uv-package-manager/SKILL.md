---
name: uv-package-manager
description: Use the uv package manager for Python projects - uv init/add/sync/lock/run, uv.lock, dependency groups, Python version management, workspaces, inline-script dependencies, uvx tools, CI and Docker setups, and migration from pip, pip-tools or Poetry. Use when setting up or maintaining a Python project with uv, managing dependencies or virtual environments, writing CI or Dockerfiles for uv projects, or migrating to uv.
metadata:
  scope: implementation
  version: "2.0.0"
---

# uv Package Manager

uv replaces pip, venv, pip-tools, pyenv and pipx. Prefer the project interface (`uv add/sync/run`) over the `uv pip` compatibility layer.

## When to load which reference

| Need | Load |
|------|------|
| `pyproject.toml` for uv, dependency groups, sources, migration from pip/Poetry, workspaces, inline script deps, uvx, pre-commit | `references/project-workflows.md` |
| GitHub Actions, Dockerfile (multi-stage, cache mounts), cache/offline, private index | `references/ci-and-docker.md` |

## Core commands

```bash
uv init [--package|--lib] name     # new project (pyproject, .python-version)
uv add requests "pydantic>=2"      # add dep, update pyproject + uv.lock + venv
uv add --dev pytest                # dev dependency group
uv remove requests
uv sync                            # make .venv match uv.lock (includes dev group)
uv sync --locked | --frozen        # CI: fail if lock stale | trust lock as is
uv lock --upgrade-package foo      # bump one package; `uv lock --upgrade` for all
uv run pytest                      # run in the project env, no activation needed
uv python install 3.12 / uv python pin 3.12
uv tree                            # dependency tree (find who pulls what)
uvx ruff check .                   # one-off tool in an isolated env
```

## Conventions

- Commit `uv.lock` and `.python-version`; never commit `.venv`.
- Applications: pinned lock, `uv sync --locked` in CI and Docker. Libraries: loose ranges in `pyproject.toml`; the lock is for development only.
- Dev-only tooling goes in `[dependency-groups]` (`--dev`/`--group`), not in `optional-dependencies`.
- Use `uv run <cmd>` in scripts, Makefiles and CI instead of activating the venv.
- Do not mix `pip install` into a uv-managed `.venv`: it desynchronizes the lock. Need a one-off dependency: `uv run --with <pkg> ...`.
- Pin the uv version in CI and Docker (`setup-uv` `version`, `ghcr.io/astral-sh/uv:<version>`), not `latest`.

## Gotchas

- uv does not read `[tool.poetry]`: Poetry projects must be converted to `[project]` before `uv lock`.
- `uv sync` removes packages not in the lock (exact sync); `uv pip install` does not.
- `--locked` fails when the lock is out of date; `--frozen` silently uses a stale lock. Use `--locked` in CI.
- `requires-python` determines the lock's resolution range: a too-wide range may force old versions of dependencies.
- A copied venv in Docker only works if build and runtime images share the same Python and paths.
- `extra-index-url`-style behaviour is unsafe; use `[[tool.uv.index]]` with `explicit = true` for private packages.
- Troubleshooting: `uv cache clean` for corrupt cache; `uv lock --refresh` when metadata is stale; `uv pip check`/`uv tree --invert --package X` for conflicts; wrong interpreter -> `uv python pin`.

## Checklist

- [ ] `uv.lock` and `.python-version` committed; CI uses `uv sync --locked`
- [ ] Dev dependencies in dependency groups
- [ ] `requires-python` set deliberately
- [ ] Docker layers: deps (lock only) before source; pinned uv image
- [ ] Private packages pinned to an explicit index
