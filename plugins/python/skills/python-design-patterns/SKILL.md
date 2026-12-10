---
name: python-design-patterns
description: Structure and abstraction decisions for Python code — KISS, single responsibility, layering (handler/service/repository), composition over inheritance, dependency injection, rule of three, function size. Use when designing a component or service, refactoring tangled code, deciding whether to add an abstraction/factory/base class, or choosing inheritance vs composition. For a "what to avoid" review checklist use python:python-anti-patterns; for lint/naming/docstrings use python:python-code-style.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Design Patterns

Decision guide for how to structure Python code. Principles: simplest thing that works, one reason to change per unit, depend downward only, compose instead of inherit. Code examples live in `references/structure-patterns.md`.

Related skills: `python:python-anti-patterns` (checklist of mistakes to spot in review), `python:python-code-style` (formatting, naming, docstrings), `python:python-project-structure` (directory/module layout), `python:python-expert` (general Python guidance).

## References

| Load | When |
|------|------|
| `references/structure-patterns.md` | You need a concrete layering split, Protocol-based injection, registry-vs-factory, or the rule-of-three example |

## Decisions

| Question | Rule |
|----------|------|
| Add a factory / registry / plugin system? | No. A dict of name to class or a plain function covers it until third parties must register entries. |
| Add a base class or interface? | Only with 2+ real implementations today, or a test seam. Prefer a `typing.Protocol` at the consumer over an ABC at the producer. |
| Inheritance or composition? | Composition by default. Inherit only for a true is-a with the same invariants and a stable base; never to reuse a few methods or to swap a dependency. |
| Extract a shared helper from two similar functions? | Not yet. Wait for the third case, and extract only if all share the same reason to change. Duplicated code with different futures is cheaper than a shared abstraction with flags. |
| Where does a rule go? | Pure business rule: plain function taking values (no I/O). Orchestration: service. SQL/HTTP/cache calls: repository or client. Request parsing/response mapping: handler. |
| Which exception does the service raise? | A domain error (`UserNotFoundError`); the handler maps it to HTTP. Services never import web framework types. |
| Split a function? | When it mixes concerns, nests 3+ levels, or needs "and" in its name. Length (20-50 lines) is only a smell. |
| Module-level singleton or injected dependency? | Inject through the constructor; build the object graph in one composition root. Module globals only for settings and loggers. |

## Conventions

- Handlers never return ORM models or protobufs; map to response schemas.
- Constructors take collaborators; they do not create clients, open connections, or read env vars.
- Dependencies point downward: api -> services -> repositories. A lower layer never imports a higher one.
- Fakes beat mocks for repositories and caches: keep an in-memory implementation next to the real one.
- Delete dead code before abstracting; the pattern you think you need is often the code you can remove.

## Gotchas

- A "service" that only forwards calls to a repository is a layer without behavior; drop it for small CRUD.
- Protocols defined next to the implementation get imported by it, recreating the coupling. Define them where they are consumed.
- Injecting a dozen dependencies signals the class has several responsibilities, not that you need a DI framework.
- `@classmethod` registries hold global mutable state that leaks between tests.

## Checklist

- [ ] The simplest version (function or dict) was considered before a class hierarchy
- [ ] Each class/function has one reason to change
- [ ] I/O is separated from business rules; rules testable without mocks
- [ ] Dependencies are injected and typed as Protocols or concrete types, not constructed inside
- [ ] No abstraction introduced for fewer than three uses
- [ ] Layers depend one way only
