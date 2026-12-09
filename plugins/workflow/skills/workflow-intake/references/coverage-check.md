# Coverage check

Part of the workflow conventions (`conventions.md`, same folder; ids and the coverage chain are defined there). Find this file with the file pattern `**/workflow-intake/references/coverage-check.md`.

Run by `/workflow-specify` (after saving the spec), `/workflow-plan` (after saving the plan), `/workflow-implement` (before starting) and the factory (on the documents it writes). Check by tool, not from memory:

```bash
uv run --project <factory> wfactory check <folder>
```

`<factory>` is the `factory/` folder of the workflow plugin, `../../factory` from any `workflow-*` skill's base directory (it holds `pyproject.toml`). Exit code 1 means gaps, listed one per line:

- **spec:** PRD ids (`J-n`, `BR-n`, `VC-n`) absent from `spec.md`; duplicated scenario ids; scenarios without exactly one test-level tag; open questions; for L/XL, a missing `architecture.md`.
- **plan:** each `SC-n` in no unit's acceptance criteria or in more than one; ids the plan cites that the spec lacks; `API/DATA/INT/NFR` ids in no unit's block; units without `### Acceptance Criteria`.

Not gaps: ids on a `(dropped: <reason>)` line, PRD items under the spec's "Not Covered" (`- <id> — not covered: <reason>`), and spec items in the plan's "Not planned" list (`- <id> — not planned: <reason>`). Legacy folders (a spec without scenario ids) are reported as not checked.

Without `uv`, check by hand: search for the ids of the earlier document in its body (not its frontmatter) — `\b(J|BR|VC)-[0-9]+` in `prd.md` for the spec, `\b(SC|API|DATA|INT|NFR)-[0-9]+` in `spec.md` for the plan — and confirm each one in the later document.
