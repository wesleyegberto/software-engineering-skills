# Reference Documentation (exhaustive, lookup-oriented)

Reference docs answer "what exactly does X do?" in seconds. They are not tutorials: no narrative, complete and consistent.

## Process
1. Inventory every public interface (API methods, config keys, env vars, CLI flags, schema fields).
2. Extract facts from the code, not from memory: signature, type, default, constraints, errors.
3. Enrich with one example per feature and edge cases (limits, empty/null, ordering, concurrency).
4. Cross-link related items and group logically (or alphabetically for large sets); add an index/TOC.
5. Validate against the implementation; list anything undocumented or ambiguous as a gap.

## Entry template
```
### name
**Type**: signature or data type   **Default**: value   **Required**: yes/no
**Since**: version   **Deprecated**: version + replacement

Description of behavior (not implementation).

**Parameters**: `param` (type): meaning [constraints]
**Returns**: type and meaning
**Throws / Errors**: `ErrorType`: when
**Example**: minimal, then advanced
**See also**: related entries
```

## Layout
Overview -> Quick reference (cheat sheet) -> Detailed reference -> Advanced topics -> Appendices (glossary, error codes, deprecations).

## Rules
- Configuration references: default, valid range, environment-specific values, dependencies between settings, migration path for deprecated options.
- Schema references: types, constraints, validation rules, relations, indexes, versioning.
- Mark Warning / Note / Deprecated / Security callouts consistently.
- Include search keywords and aliases (old names) in each entry.
- Provide machine-readable output (JSON Schema, OpenAPI) when the reference is consumed by tools.
