---
name: anti-duplication
description: >
  Before writing new endpoints, components, services, models or utilities, search the codebase for an existing implementation or pattern to reuse, extend or follow.
  Use when the user asks to create, implement, add or build new functionality, and during the implementation phase before the first line of new code.
  For cleaning up duplication that already exists, use refactoring-patterns; for the DRY principle itself see pragmatic-programmer.
metadata:
  scope: review
  version: "2.0.0"
---

# Anti-Duplication

Search first, then write. Before creating new code, look for an existing implementation (or an established pattern) and either reuse it, extend it, follow it, or justify why the new code must differ. The search takes seconds; duplicated logic costs every later bug fix twice. Related: `refactoring-patterns` (removing duplication that already exists), `pragmatic-programmer` (DRY and orthogonality principles).

## Workflow

1. **Extract keywords** from the request: artifact type (endpoint, component, service, model, utility), domain nouns, and the operation (fetch, update, validate, send).
2. **Search in parallel**:
   - Semantic search first if available (for example `mgrep`: "endpoints that update user data", "services that send emails"), since it finds similar code even when naming differs.
   - Then literal search (Grep/Glob) on domain terms, naming conventions (`*user*`, `*Service`), route/decorator patterns and file locations. Fall back to literal search when the semantic one returns nothing or you need an exact symbol.
   - Per-artifact and per-stack query lists are in `references/search-strategies.md`.
3. **Classify what was found**: exact match, close match (same domain, different operation), pattern match (same operation, different domain), or anti-patterns that must not be copied.
4. **Decide** (below), state the result briefly to the user ("Found 4 existing user endpoints with a common structure; I will follow it"), then implement using the existing code as the template.

## Decision rules

| Found | Action |
|-------|--------|
| Exact match | Reuse it directly. |
| Close match that can take the change | Extend it (new parameter, option or method) without breaking current callers. |
| Pattern match (~50-79% similar) | Extract the shared logic into a helper only if there are 3 or more similar pieces (Rule of Three); with 2, follow the pattern and leave a note. |
| Weak match (~30-49% similar) | Copy naming and structure conventions only; no extraction. |
| Pattern match, abstraction would be more complex than the duplication | Follow the established structure (auth, validation, error handling, naming) without abstracting. |
| Existing code is an anti-pattern | Do not copy it. Implement the better approach, record why, and flag the old code for refactoring. |
| Nothing similar (<30%) | Implement new; consider whether the absence signals a missing abstraction. |

Before writing new code, be able to answer: why can existing code not be reused, what is actually different, and does this create duplication? Understand the code you reuse; do not copy complexity you do not need.

## When to skip

- The user explicitly asks for a fresh or different approach.
- Modifying existing code (bug fix, adding validation to an existing controller), explaining or reviewing code, running commands.
- Config, dependency or migration files (but do search for an existing similar migration or model when creating a model).

## Reference files

- `references/search-strategies.md`: queries by artifact type (endpoints, components, services, models, GraphQL), domain-driven and cross-domain searches, stack-specific patterns. Load when the first searches return nothing useful.
- `references/reuse-patterns.md`: how to reuse, extend and extract (adapter, composition, shared hook/service, generic component) with code. Load when choosing how to extend or extract.
- `references/api-endpointe-reuse-example.md`: a full before/after worked example of endpoint reuse.
