# Files and ids

Reference for what the workflow plugin writes, and who writes it. The [plugin README](../README.md#what-gets-created) has the short version.

"Interactive" is the discovery skills plus `/workflow-implement`. "Factory" is `/workflow-factory`. Each document has one owner and links to the previous one by id instead of copying it. The owner of each file and who approves it are in `workflow-intake/references/conventions.md` ("Flow and documents").

## Folder layout

```
.specs/
├── features/<YYYY-MM-DD>-<feature-name>/
│   ├── source.md                 optional: Jira / pasted content / external file
│   ├── prd.md                    what and why
│   ├── codebase-analysis.md      stack, projects, reuse, testing patterns
│   ├── spec.md                   how the system behaves
│   ├── architecture.md           L/XL only
│   ├── plan.md                   enablers and stories
│   ├── implementation-status.md  progress per unit
│   ├── verification.md, review.md           feature-level checks (interactive)
│   ├── factory.json, .factory.lock, .factory.run   factory state (factory)
│   └── artifacts/
│       ├── <stack>/<slug>/       one folder per unit
│       ├── _stages/, integration/, dashboard-run.log   (factory)
└── fixes/<YYYY-MM-DD>-<fix-name>.md    mini-spec from quick-fix
docs/project/index.md, docs/business/index.md           living docs (/workflow-setup)
.wfactory/                        factory worktrees and resolution (factory; kept out of git)
```

## Documents, ids and traceability

| File | Answers | Ids | Written by | Commit |
|------|---------|-----|-----------|--------|
| `source.md` | The imported source | none | `workflow-intake` | yes |
| `prd.md` | **What and why**: problem, users, goals, journeys, business rules, validation criteria | `J-n`, `BR-n`, `VC-n` | `workflow-explore-idea`; the factory when it starts from a source | yes |
| `codebase-analysis.md` | Stack, `## Projects` table, reuse, testing patterns | none | `workflow-specify`; the factory spec stage | yes |
| `spec.md` | **How it behaves**: use cases, Given/When/Then scenarios tagged `[unit]`, `[integration]`, `[e2e]` or `[manual]`, API, data, integrations, NFRs | `UC-n`, `SC-n`, `API-n`, `DATA-n`, `INT-n`, `NFR-n` | `workflow-specify`; the factory when missing | yes |
| `architecture.md` (L/XL) | **Architecture only**: modules, components, impacts, decisions, risks | `AD-n` | `workflow-specify`; the factory when missing | yes |
| `plan.md` | **Order and slicing**: enablers and stories, each with the scenarios and spec items it delivers | `E<n>`, `S<n>` | `workflow-plan`; the factory when missing | yes |
| `implementation-status.md` | Progress per unit (status, tests, review), feature verification, final report | none | **Both**: `impl_status.py` (interactive) or the factory (adds integration) | yes |
| `artifacts/<stack>/<slug>/implementation.md`, `quality.md` | Files changed and quality result of one unit | none | **Both**: the unit's agent | yes |
| `verification.md` | Feature-level tests and gates | none | Interactive only: `verify.sh` | optional |
| `review.md` | Feature review with the acceptance matrix per scenario | none | Interactive only: `workflow-verify` (mode `feature`) | optional |
| `artifacts/<stack>/<slug>/prompt.md`, `base.json` | The unit's prompt; the HEAD recorded before the agent ran | none | Interactive only: `extract_unit.py`, `unit_check.py` | no (scaffolding) |
| `factory.json`, `.factory.lock`, `.factory.run` | State of stages, units, integration and policy (or only `"discovery": true` before `wfactory init`); lock; heartbeat | none | Factory only | no (excluded via `.git/info/exclude`) |
| `artifacts/<stack>/<slug>/trace.jsonl`, `review-trace.jsonl`, `test-output.log`; `artifacts/_stages/`, `integration/`, `dashboard-run.log` | Agent traces and test output | none | Factory only | no |
| `.specs/fixes/<date>-<name>.md` | Mini-spec of a small fix | none | `workflow-quick-fix` | yes |

## Who commits

Interactive mode never commits. You decide what to version.

The factory commits on its own branches: one commit per approved unit on `factory/<feature>/<unit>`, then the integration branch and the pull request. It versions the Markdown documents with the code. The run state stays local ([details](../factory/docs/internals.md#files-the-factory-writes)). The factory keeps its verification results in `factory.json`, not in `verification.md` or `review.md`.

## Coverage

Coverage is checked at each step:

- The spec covers every journey, rule and validation criterion of the PRD.
- The plan assigns every scenario and spec item to a unit.
- Each scenario becomes a test named with its id, or a manual check.
- The reviewers check the scenarios by id.

Implementation agents read the spec, not the PRD. A requirement that must reach the code lives in the spec.

## Legacy folders

Folders from earlier versions are migrated by `/workflow-specify` only. The other skills offer the migration instead of reading them. The old shapes are a product `spec.md` with `status: explored` or `specified`, `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md` and `03-architecture.md`. See `conventions.md`, "Legacy folders".
