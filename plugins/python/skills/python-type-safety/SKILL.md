---
name: python-type-safety
description: Static typing decisions in Python - generics (TypeVar, PEP 695), Protocols vs ABCs, TypedDict/dataclass/Pydantic at boundaries, narrowing, overloads, type aliases, and mypy/pyright strict configuration with incremental adoption. Use when adding or fixing type hints, designing generic classes or structural interfaces, silencing checker errors properly, or configuring mypy/pyright. For general Python guidance use python-expert.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Type Safety

Decision guide for typing. Assumes you know basic annotations; focuses on choices, config and traps. General Python guidance lives in `python-expert` (its `references/type-system.md` is the primer).

## References

| Load | When |
|------|------|
| `references/typing-patterns.md` | Writing generics, `Result`-style types, generic repositories, bounded TypeVars, Protocols, callable protocols, aliases, overloads |
| `references/checker-config.md` | Setting up mypy/pyright, strict mode, per-module overrides, incremental adoption, handling `# type: ignore` |

## Decisions

| Question | Answer |
|----------|--------|
| Interface between your own components | `Protocol` (structural) when implementers are many/unrelated or from third parties; ABC when you need shared behavior or explicit registration |
| Shape of external data (JSON, env, DB rows) | Validate at the boundary with Pydantic (or msgspec/attrs); keep `TypedDict` for dict-shaped data you do not convert; use `dataclass` for internal value objects |
| "Might not exist" | Return `T \| None` and narrow at the call site; do not return sentinels like `""` or `-1` |
| Several known return types by argument | `@overload` (or `Literal`) rather than `Union` returns that force callers to cast |
| Generic helper that preserves the input type | `TypeVar` (bound if you call methods on it); on 3.12+ use PEP 695 syntax `def f[T: Base](x: T) -> T` |
| Truly dynamic value | `object` or a Protocol first, `Any` only at untyped-library edges, and narrow immediately |
| Python version | `X \| Y` and builtin generics (`list[int]`) on 3.10+; `from __future__ import annotations` for 3.9 |

## Conventions

- Annotate every public function, method and class attribute; private helpers when non-obvious.
- Use `collections.abc` (`Sequence`, `Mapping`, `Iterable`) for parameters, concrete types for returns.
- No bare `list`/`dict`; always parameterize.
- Use `Self` for fluent/classmethod returns, `Literal` for closed string sets, `Final` for constants, `NewType` for IDs that must not be mixed.
- `# type: ignore[code]` must carry the error code and a reason; enable `warn_unused_ignores`.
- Prefer fixing the type (narrowing, `assert_never` in exhaustive matches) over `cast`; a `cast` is an unchecked claim.
- Type-check tests too, at least with a relaxed config.

## Gotchas

- `isinstance` with a `Protocol` needs `@runtime_checkable` and checks only method presence, not signatures.
- Mutable default values and `list[Item | None]` narrowing: a comprehension with `if x is not None` narrows; a plain loop assignment may not.
- `T | None` params with default `None` need explicit `| None`; implicit Optional is off by default since mypy 0.990 (and in pyright).
- `TypeVar` used once in a signature is useless; it must link two positions (argument and return, or two arguments).
- `dict.get` returns `V | None`; narrow before use.
- `Any` is contagious: one `Any` return silently untypes everything downstream. `warn_return_any` catches it.
- Third-party packages without stubs: install `types-*` or add a per-module `ignore_missing_imports` rather than a global one.

## Checklist

- [ ] CI runs the checker with the repo config (not just locally); failures block merge.
- [ ] Strict (or per-module strict ratchet) enabled for new code.
- [ ] Boundaries validated at runtime; internals trust types.
- [ ] No unexplained `Any`, `cast`, or code-less `type: ignore`.
- [ ] Protocols/ABCs used for injected dependencies so tests can pass fakes.
