# Mode `unit`

Verifies one enabler or story, before it is accepted. Review only the diff given. Check, in this order:

1. **Acceptance criteria.** Every criterion of the unit (by id, e.g. `SC-3`; its Given/When/Then come from the spec) is really implemented, not just claimed: the code produces the outcome of its Then/And steps for the data of its Given. The spec items the unit "Delivers" (`API-n`, `DATA-n`, `INT-n`, `NFR-n`) match `spec.md`. A criterion not met is a **high** finding.
2. **Scope.** Nothing outside this unit was implemented or changed.
3. **Tests.** Every `[unit]` and `[integration]` scenario has a test at that level, identifiable by the scenario id, that asserts its Then/And steps through the public interface. A scenario with no test, or a test that does not assert its outcome, is a **high** finding. `[e2e]` and `[manual]` scenarios need no test here. Also look in the diff for a **weakened check**: a test deleted, skipped (`@Disabled`, `xfail`, `.skip`) or given a looser assertion or a longer timeout; a lint, type or coverage setting relaxed; a suppression added (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); a gate narrowed or turned off. When the expected behavior did not change, it is a **high** finding (**critical** when it hides a failing security or data-integrity check).
4. **Code review.** Apply the code review skill (see "Code review step" in `SKILL.md`) to the same diff: bugs and unhandled edge cases, broken existing behavior, security, concurrency, the project's patterns.
