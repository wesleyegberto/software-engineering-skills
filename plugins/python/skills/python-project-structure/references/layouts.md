# Project Layouts and Public API Examples

## src layout (applications and libraries)

```
myproject/
├── src/myproject/
│   ├── __init__.py
│   ├── api/
│   ├── services/
│   └── models/
├── tests/
├── pyproject.toml
└── README.md
```

## Layered (small/medium services)

```
myapp/
├── api/            # handlers, middleware
├── services/       # business logic
├── repositories/   # data access
├── models/         # domain entities
├── schemas/        # API schemas (Pydantic)
└── config/
```
Dependencies flow api -> services -> repositories only.

## By domain (larger apps)

```
ecommerce/
├── users/     {models.py, services.py, repository.py, api.py}
├── orders/    {models.py, services.py, repository.py, api.py}
└── shared/    {database.py, exceptions.py}
```
Domains import each other only through a module's public API; `shared/` must stay small and never import from domains.

## Public API with `__all__`

```python
# mypackage/__init__.py
"""MyPackage - one-line purpose."""
from .core import MainClass
from .exceptions import PackageError
from .config import Settings

__all__ = ["MainClass", "PackageError", "Settings"]
__version__ = "1.0.0"      # or read from importlib.metadata
```
Consumers write `from mypackage import MainClass`. Names not in `__all__` (and underscore-prefixed names) are internal and can change without a breaking release.

## Tests placement

- Parallel `tests/` tree mirroring `src/` (default; keeps tests out of the wheel, needed for `conftest.py` layering).
- Colocated `test_*.py` only for tiny single-package projects or when the repo already does it; exclude them from the build.
- Split `tests/unit`, `tests/integration` when integration needs services (DB, broker) so CI can run them separately.

## File splitting signs

A file changes for unrelated reasons, mixes service + repository + models, or needs section comments to navigate. Line count (300-500) is only a prompt to look.
