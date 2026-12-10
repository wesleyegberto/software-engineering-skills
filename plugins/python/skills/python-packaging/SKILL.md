---
name: python-packaging
description: Deep-dive on packaging and publishing Python libraries and CLIs - pyproject.toml, src layout, build backends, dependency groups, versioning, entry points, wheels, namespace packages, PyPI trusted publishing and private indexes. Use when creating or restructuring a distributable Python package, writing pyproject.toml, building or publishing to PyPI, or adding a CLI entry point. For general Python project work see python-expert; for uv commands see uv-package-manager.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Packaging

Conventions for distributable Python packages. Use `pyproject.toml` only; `setup.py` is needed solely for custom C-extension builds.

## When to load which reference

| Need | Load |
|------|------|
| Layout, full `pyproject.toml`, build backend choice, versioning, package data, namespace packages, install testing | `references/pyproject-and-layout.md` |
| CLI entry points, build, TestPyPI/PyPI, trusted publishing workflow, binary wheels, private index, release checklist | `references/cli-and-publishing.md` |

## Decisions

| Question | Default |
|----------|---------|
| Layout | `src/` layout for anything published |
| Build backend | hatchling; setuptools for C extensions/legacy; maturin for Rust |
| Dev dependencies | `[dependency-groups]` (PEP 735), not extras |
| User-facing optional features | `[project.optional-dependencies]` |
| Dependency bounds | Library: loose ranges. Application: lockfile (`uv.lock`) |
| Version | Single source (dynamic via hatch/`setuptools-scm`), SemVer |
| Publishing auth | PyPI Trusted Publishing (OIDC), not long-lived tokens |
| CLI | `[project.scripts]` pointing to `module:main`; thin wrapper over library code |
| Typed library | Ship empty `py.typed`, include in wheel |

## Gotchas

- Version declared twice (pyproject and `__init__`) drifts: make it dynamic.
- Tests that import from the working tree pass while the wheel is broken (missing package data, wrong `packages` config). Test the built wheel in a clean venv before release.
- Package data: read with `importlib.resources`, and make sure the build backend includes it.
- Namespace packages must not have `__init__.py` in the shared namespace directory.
- A published version can never be replaced; yank, do not delete. Always dry-run on TestPyPI.
- Upper-bounding every dependency in a library causes resolver conflicts for users.
- `extra-index-url` enables dependency-confusion attacks: pin private packages to a specific index.

## Checklist

- [ ] `requires-python` matches the CI matrix and classifiers
- [ ] Single-sourced version; CHANGELOG and tag updated
- [ ] `uv build` produces sdist + wheel; `twine check` passes
- [ ] Wheel installed in a clean venv: imports and CLI work
- [ ] `py.typed` and package data present in the wheel
- [ ] Trusted publishing configured; no secrets in the repo
