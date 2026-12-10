# Checker configuration

## mypy

```toml
[tool.mypy]
python_version = "3.12"
strict = true                  # includes disallow_untyped_defs, no_implicit_optional, warn_return_any, ...
warn_unused_ignores = true
warn_unreachable = true
show_error_codes = true
plugins = ["pydantic.mypy"]    # if using Pydantic

[[tool.mypy.overrides]]
module = ["legacy.*"]
ignore_errors = true           # ratchet: shrink this list over time

[[tool.mypy.overrides]]
module = ["some_untyped_lib.*"]
ignore_missing_imports = true

# mypy cannot set `strict` per module: enable the individual flags instead
[[tool.mypy.overrides]]
module = ["app.billing.*"]
disallow_untyped_defs = true
disallow_incomplete_defs = true
warn_return_any = true
```

Per-file inline: `# mypy: disallow-untyped-defs` (flags only; `# mypy: strict` is not valid).

## pyright

```toml
[tool.pyright]
typeCheckingMode = "strict"
pythonVersion = "3.12"
include = ["src"]
reportMissingTypeStubs = false
```

Per-file: `# pyright: strict` at the top. Pyright is faster and stricter on inference; mypy has a richer plugin ecosystem. Pick one for CI and keep editors aligned to it.

## Incremental adoption of an untyped codebase

1. Run the checker in default mode, fix or baseline current errors (`ignore_errors` per module, or a baseline tool: basedmypy or mypy-baseline; plain mypy has no baseline option).
2. Turn on `disallow_untyped_defs` for new/changed packages via overrides.
3. Add the per-module flag overrides (mypy) or `# pyright: strict` (pyright) to files as they are touched; never allow the strict set to shrink.
4. Finally flip global `strict = true` and delete the override list.

## Handling ignores

- Always `# type: ignore[error-code]  # reason`.
- `warn_unused_ignores = true` removes stale ones automatically.
- Repeated ignores for one library: write a small typed wrapper or a stub (`stubs/` dir with `mypy_path`) instead.

## Quality gates

- Run the type checker in pre-commit or CI on the whole package (partial runs miss cross-file breakage).
- Pair with `ruff` rules `ANN` (annotations) and `UP` (modern syntax) to enforce style automatically.
