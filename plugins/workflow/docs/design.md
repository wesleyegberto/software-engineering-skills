# Design notes for maintainers

How the workflow skills are organized. You do not need this to use the plugin.

## Principles to save tokens and time

- **Each fact lives in one file.** Later documents link to ids. They do not copy.
- **Gap-driven interviews.** Skills pre-fill what they already know (message, source, code) and ask only about what is open: product questions in explore-idea, technical ones in specify. Independent questions are grouped.
- **Analyze the code once.** `codebase-analysis.md` is created by specify and reused by planning and implementation. Agents receive file paths, not pasted documents.
- **Architecture by size.** `architecture.md` exists only for L/XL. For S/M the decisions are a short section of `spec.md`.

## Shared references

`workflow-intake/references/` holds what several skills share, so it is written once:

- `conventions.md`: documents and their owners, ids, test-level tags, `status` values, the folder argument and legacy folders. Every skill reads it.
- `size-triage.md`: the size rubric.
- `coverage-check.md`: the `wfactory check` gate.
- `prd-template.md`: the template and the PRD maturity checklist.

The other skills read these files only at the step that needs them. The Definition of Done is in `workflow-implement/references/quality.md`. `workflow-specify/references/` holds `spec-template.md`, `architecture-template.md` and the stack-specific exploration checklists (`stacks/`, one file per technology, read only for the detected stack).
