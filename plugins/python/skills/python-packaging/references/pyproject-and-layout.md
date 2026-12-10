# pyproject.toml, layout, versioning, data files

## Layouts

- **src layout (default for libraries):** `src/my_package/`, `tests/`, `pyproject.toml`. Prevents importing the working tree by accident, so tests run against the installed package.
- **Flat layout:** fine for small scripts/apps that are never published.
- **Multi-package (monorepo):** one `pyproject.toml` per distributable, shared tooling config at the root (or use uv workspaces).

## Full pyproject.toml (hatchling backend)

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "my-package"
dynamic = ["version"]
description = "One-line summary"
readme = "README.md"
requires-python = ">=3.10"
license = "MIT"                      # SPDX expression (PEP 639)
authors = [{ name = "Name", email = "you@example.com" }]
classifiers = ["Programming Language :: Python :: 3", "Typing :: Typed"]
dependencies = ["requests>=2.28,<3", "pydantic>=2"]   # ranges, not pins, for libraries

[project.optional-dependencies]       # user-facing extras: pip install my-package[yaml]
yaml = ["pyyaml>=6"]

[dependency-groups]                   # PEP 735 dev-only groups (uv, pip>=25.1)
dev = ["pytest>=8", "pytest-cov", "ruff", "mypy"]
docs = ["sphinx"]

[project.urls]
Homepage = "https://github.com/org/my-package"
Changelog = "https://github.com/org/my-package/blob/main/CHANGELOG.md"

[project.scripts]
my-cli = "my_package.cli:main"

[project.entry-points."my_package.plugins"]
plugin1 = "my_package.plugins:plugin1"

[tool.hatch.version]
path = "src/my_package/__init__.py"   # or source = "vcs" with hatch-vcs

[tool.hatch.build.targets.wheel]
packages = ["src/my_package"]
```

Setuptools equivalent: `requires = ["setuptools>=77"]`, `build-backend = "setuptools.build_meta"`, `[tool.setuptools.packages.find] where = ["src"]`, `[tool.setuptools.package-data] my_package = ["py.typed", "data/*.json"]`; git versioning via `setuptools-scm` (`dynamic = ["version"]`, `[tool.setuptools_scm]`).

Backend choice: hatchling (default, simple), setuptools (legacy/C extensions), maturin (Rust), scikit-build-core (CMake), flit-core (pure, minimal), uv_build (uv-only projects).

## Gotchas

- Libraries: loose lower bounds, upper bounds only for known breakage. Applications: pin through a lockfile.
- Ship `py.typed` (empty file, included in the wheel) for typed libraries.
- Optional extras are public API; dev tooling belongs in `[dependency-groups]`, not extras.
- Single-source the version (dynamic version); never duplicate it in `__init__.py` and `pyproject.toml`.
- Read package data with `importlib.resources.files("my_package") / "data/x.json"`, not `__file__` paths.
- Namespace packages: no `__init__.py` in the shared namespace directory (`company/`); each distribution contributes its own subpackage (`company/core`, `company/api`) and sets `packages.find include = ["company.core*"]`.
- Versioning: SemVer; PEP 440 for pre-releases (`1.0.0rc1`).
- Include only what is needed in the sdist (`[tool.hatch.build.targets.sdist] include`/ MANIFEST.in for setuptools).

## Testing the install

```bash
uv build && uv run --with dist/*.whl --no-project python -c "import my_package"
python -m venv /tmp/t && /tmp/t/bin/pip install dist/*.whl && /tmp/t/bin/my-cli --help
pip install -e ".[yaml]"     # editable for development
```
