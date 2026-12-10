# uv in CI and Docker

## GitHub Actions

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: astral-sh/setup-uv@v5
    with:
      enable-cache: true
      python-version: "3.12"
  - run: uv sync --locked              # fail if uv.lock is stale
  - run: uv run pytest
  - run: uv run ruff check . && uv run ruff format --check .
```

Matrix over versions: `uv run --python ${{ matrix.python }} pytest` or `python-version` input. Pin the uv version (`version:` input) for reproducible CI. The versions shown (`checkout@v4`, `setup-uv@v5`, `uv:0.5`) are examples: bump them to the current releases.

`--locked` = error if the lock needs updating; `--frozen` = use the lock as is without checking. Use `--locked` in CI, `--frozen` in Docker builds where only the lock is copied.

## Docker

```dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv   # pin a version, not :latest
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# 1) dependencies only: cached until the lock changes
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
# 2) project
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
USER 1000
CMD ["python", "-m", "app"]
```

- Builder and runtime must use the same Python minor version and path layout, since the venv is copied.
- Copy `pyproject.toml` + `uv.lock` first for layer caching.
- `UV_LINK_MODE=copy` avoids hardlink warnings with cache mounts.
- Add `.venv` to `.dockerignore`.

## Cache and offline

`uv cache dir`, `uv cache clean`, `uv cache prune --ci` (CI). `--offline` / `UV_OFFLINE=1` uses the cache only. `UV_CONCURRENT_DOWNLOADS`, `UV_CONCURRENT_INSTALLS` tune parallelism.

## Private indexes

```toml
[[tool.uv.index]]
name = "internal"
url = "https://pypi.internal/simple"
explicit = true                        # only used for packages pinned to it
[tool.uv.sources]
my-private = { index = "internal" }
```

Credentials via `UV_INDEX_INTERNAL_USERNAME` / `UV_INDEX_INTERNAL_PASSWORD`, never committed.
