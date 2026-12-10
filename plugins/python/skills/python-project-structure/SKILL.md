---
name: python-project-structure
description: Python project and module organization — src layout, flat vs layered vs domain-based directories, one concept per module, public APIs with __all__, package __init__ exports, absolute imports, test file placement. Use when starting a Python project, reorganizing packages, deciding where code and tests live, defining a library's public interface, or fixing circular imports. For packaging/pyproject publishing use python:python-packaging.
metadata:
  scope: architecture
  version: "2.0.0"
---

# Python Project Structure & Module Architecture

Cohesive modules, shallow hierarchy, explicit public interfaces. Layout diagrams and `__all__` examples are in `references/layouts.md`.

## References

| Load | When |
|------|------|
| `references/layouts.md` | Choosing or scaffolding a directory layout (src, layered, by domain), writing a package `__init__` with `__all__`, or deciding test placement |

## Decisions

| Question | Rule |
|----------|------|
| Existing project? | Keep its layout and conventions; restructure only when asked. |
| New project layout | `src/<pkg>/` + `tests/` + `pyproject.toml`. The src layout prevents accidentally importing the working tree instead of the installed package. |
| Layered or by-domain? | Small service or one bounded concern: layered (`api/services/repositories/models`). Several business domains with their own rules: by domain, layers inside each. Do not mix both at the same level. |
| Flat or nested? | Flat. Add a sub-package only for a real sub-domain that needs isolation, never for a single file. |
| When to split a file? | Unrelated reasons to change, or several roles in one file (service + repo + models). 300-500 lines is a prompt to look, not a rule. |
| What is public? | In libraries, what `__init__.py` re-exports and lists in `__all__`. In applications, `__all__` is optional; naming (`_private`) is enough. |
| Where do tests go? | Mirror tree under `tests/` by default; same convention everywhere in the project. |
| Where does shared code go? | Rule of three first; then `shared/` or `common/` with no imports from feature modules. |

## Conventions

- `snake_case` module names that match their main class (`UserService` in `user_service.py`); no abbreviations.
- Absolute imports only (`from myproject.services import UserService`); relative imports break when modules move.
- Dependencies point one way. A cycle means a concept belongs in a third module or the dependency should be inverted (inject, or import inside the function as a last resort).
- No logic in `__init__.py` beyond re-exports and `__version__`; heavy imports there slow every import.
- Avoid `utils.py`/`helpers.py` catch-alls; name the module for what it does (`validation.py`, `retry.py`).
- Entry points (`__main__.py`, console scripts in `pyproject.toml`) stay thin and call library code.
- Document the layout in the README when it is not obvious.

## Gotchas

- Name collisions with stdlib (`logging.py`, `types.py`, `queue.py`) shadow the stdlib module when the directory is on `sys.path`.
- Circular imports often appear when `__init__.py` re-exports eagerly; import from the defining module internally, re-export only at the package edge.
- Namespace packages (no `__init__.py`) work but break some tools and `__all__` re-exports; add `__init__.py` unless intentional.
- Tests colocated with source get packaged unless excluded.
- Moving a public name is a breaking change; keep a re-export with a deprecation warning for a release.

## Checklist

- [ ] Layout matches the project's existing convention (or src layout for new projects)
- [ ] Each module has one purpose and a descriptive name
- [ ] Public API explicit (`__all__` / `__init__` exports) for libraries
- [ ] Absolute imports; no cycles
- [ ] Tests mirror the source tree consistently
- [ ] No `utils.py` dumping ground; no deep nesting without a sub-domain reason
