# CLI entry points, building, publishing, CI

## CLI entry points

`[project.scripts] my-cli = "my_package.cli:main"`; `main()` must return/exit with a status code. Keep CLI parsing thin and call library functions.

- Click: `@click.group()` + `@group.command()`, `@click.option`; test with `click.testing.CliRunner`.
- argparse: stdlib, no dependency; `parser.add_subparsers(dest="command")`.
- Typer for type-hint driven CLIs.

Support `python -m my_package` via `src/my_package/__main__.py`.

## Build and check

```bash
uv build            # or: python -m build
twine check dist/*  # validates metadata/README rendering
```

Produces an sdist (`.tar.gz`) and a wheel (`.whl`); publish both.

## Publish

1. Publish to TestPyPI first (`twine upload --repository testpypi dist/*`, or `uv publish --publish-url https://test.pypi.org/legacy/`) and install from it in a clean venv.
2. Publish to PyPI.

**Prefer Trusted Publishing (OIDC) over API tokens:**

```yaml
name: Publish
on: { release: { types: [published] } }
jobs:
  publish:
    runs-on: ubuntu-latest
    environment: pypi
    permissions: { id-token: write }     # required for OIDC
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv build
      - run: uv publish                   # uses trusted publishing, no secret
```

Configure the trusted publisher in the PyPI project settings. If tokens are unavoidable: username `__token__`, token in a repository secret, never in `.pypirc` committed.

## Binary wheels

C/Rust extensions: build with `cibuildwheel` across ubuntu/windows/macos matrix; for abi3 wheels use `py-limited-api`. Pure Python: one `py3-none-any` wheel.

## Private index

`uv publish --publish-url <url>` / `twine upload --repository-url <url> dist/*`; consume with `--index-url` (and `--extra-index-url` only with care: dependency-confusion risk; prefer uv `[[tool.uv.index]]` with `explicit = true`).

## Release checklist

- [ ] Version bumped, CHANGELOG updated, tag matches version
- [ ] `requires-python` and classifiers match the CI matrix
- [ ] README renders (`twine check`), license included
- [ ] `py.typed` shipped if typed
- [ ] Wheel installs in a clean venv and the CLI/imports work
- [ ] Tests pass on the built wheel, not just the source tree
- [ ] TestPyPI dry run done; trusted publishing configured
