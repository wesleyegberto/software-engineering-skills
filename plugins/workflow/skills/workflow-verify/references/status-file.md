# Status file and re-review (`feature` mode, `/workflow-implement` only)

Only when the caller gives them. The factory gives neither.

## Status file

After the report is final, fill the **Review** cell of each unit row (enablers and stories) of the given `implementation-status.md` from the findings owned by that unit, with the values of the "Verdict" table of `SKILL.md`. Write nothing else in that file: no status, no tests, no other section. A `cross-unit` finding goes in the summary and changes no cell.

## Re-review

The caller gives the files changed since the previous report and the path of that report. Re-verify only what those files touch, keep the other rows of the matrix, and update only the Review cells of the units owning them.
