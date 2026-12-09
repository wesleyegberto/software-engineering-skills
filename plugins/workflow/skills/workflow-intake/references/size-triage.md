# Size triage

Part of the workflow conventions (`conventions.md`, same folder). Find this file with the file pattern `**/workflow-intake/references/size-triage.md`.

Classify the work in one line and tell the user. The skills only suggest a path; the user decides.

| Size | Signal | Path |
|------|--------|------|
| XS/S | bug or small adjustment, up to about 3 files, one layer, no contract/schema change, no design decision | offer `/workflow-quick-fix` |
| M | small feature, one layer, no new contract or migration | lean PRD (half a page), lean spec (only the sections that apply, architectural decisions inside it), one approval gate per step, no `architecture.md` |
| L/XL | several layers, new contracts, migrations or integrations | full flow, `architecture.md`, separate approval gates |

A change is **not** a quick fix when it touches more than about 3 files or more than one layer, changes an API/schema/event contract, needs a design decision (several valid approaches with trade-offs), or has unclear scope.

The `size` frontmatter value in `prd.md`, `spec.md` and `plan.md` uses the same labels: `XS | S | M | L | XL`.
