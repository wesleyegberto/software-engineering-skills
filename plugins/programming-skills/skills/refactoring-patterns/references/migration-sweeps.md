# Migration sweeps

## Migrate callers, then delete the legacy API

When you introduce a new internal API while old callers still exist, migrate every caller and delete the old API in the same wave. Update tests to assert the new contract and delete tests that only protect pre-refactor implementation details.

Apply when no external users depend on backward compatibility, the project can absorb coordinated breaking changes, and the new API is part of a simplification. For public APIs use a deprecation path (see `breaking-change-detector`).

## Converge on the end state

For planned rewrites and migrations with explicit phase boundaries, optimize for the intended, verifiable end state instead of preserving every intermediate state. Compatibility shims kept "for the transition" become long-lived debt.

- Intermediate breakage is acceptable when planned, scoped and reversible.
- Declare where temporary breakage is acceptable.
- Keep high-signal checks on the areas you actively touch while migrating.
- Require full static and runtime verification at plan completion.

## Sweep in verifiable units

Each unit is a bracket: known-good state, one change, run the check, proceed. Run the per-unit check even when a tool does the edits. Deliver in the order that proves the work: failing test, then fix; subtraction before reshape; baseline before treatment. Prefer a codemod (see `build-the-lever`).
