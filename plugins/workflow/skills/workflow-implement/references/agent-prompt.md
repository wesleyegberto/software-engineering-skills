# Agent prompt template

Used by `workflow-implement` Steps 4 and 5. Replace `<date>-<feature-name>`, `<Feature Name>`, `<stack>` and `<slug>` with real values before spawning. Pass paths, never paste documents, except the unit block and its scenarios (below).

## Table of contents

- Spawn call
- Unit block (enabler vs story)
- Unit scenarios
- Prompt body

## Spawn call

```
Agent:
  subagent_type: <agent from the stack table>
  name: <required when MONITOR_MODE is true, e.g. "E1-<slug>" or "S1-<slug>"; optional otherwise>
  description: "Enabler: <title>" | "Story: <title>"
  prompt: <prompt body below>
```

## Unit block

| Unit | Heading | Block to paste | Rules line |
|------|---------|----------------|------------|
| Enabler | `## Enabler to implement` | full enabler block from `plan.md` | "Stay within the enabler's scope; do not implement user stories." |
| Story | `## Story to implement` | full story block from `plan.md` | "Implement all tasks of this story, verify each acceptance criterion, do not implement other stories." |

## Unit scenarios

Copy from `spec.md`, verbatim, every scenario the unit lists under "Acceptance Criteria" (`SC-n`): the heading of its use case (`### UC-n: ...`), then the scenario bullet with all its Given/When/Then lines and Examples table. Paste them under `## Scenarios of this unit (copied from spec.md)`. This spares the agent the search in the whole spec and keeps it from implementing other units' scenarios; the spec stays in the reference files for the use cases and contracts.

- An id the spec does not have: do not spawn; fix the plan or the spec with the user first.
- Enabler criteria `E<n>-AC<m>` are already in the unit block; nothing to copy.
- Legacy plans (Given/When/Then inside the plan, `S2-AC1`): nothing to copy; omit the section.

## Prompt body

```
Implement this <enabler | user story> as part of the <Feature Name> feature.

<Unit block heading>
<unit block>

## Scenarios of this unit (copied from spec.md)
<the unit's SC-n scenarios, see "Unit scenarios"; omit the section when there are none>

## Reference files (read before implementing; paths only)
- Plan: .specs/features/<date>-<feature-name>/plan.md
- Spec: .specs/features/<date>-<feature-name>/spec.md (use cases, the Given/When/Then of every SC-n scenario,
  contracts, NFRs; legacy folders: 01-requirements.md or exploration.md)
- Codebase analysis: .specs/features/<date>-<feature-name>/codebase-analysis.md (legacy: 02-codebase-analysis.md)
- Architecture: .specs/features/<date>-<feature-name>/architecture.md (size L/XL only; legacy: 03-architecture.md;
  otherwise the decisions are in spec.md, section "Architectural Decisions", or in plan.md for older plans)

## Pre-supplied context (workflow mode)
This run was started by /workflow-implement. Requirements, codebase analysis and architecture are
already approved. Do not re-interview the user and do not redo your discovery, codebase-analysis or
architecture phases (nor their checkpoints): treat the files above as the outputs of those phases and
start at the implementation phase.

## Rules
- Follow the existing code patterns of this project.
- Tests: follow the project's testing strategy and the "Testing rules" of the workflow-implement
  `references/quality.md`: the smallest suite that catches a real regression, behavior through the public
  interface, no mocks of internal collaborators, no tests of trivial code (getters, DTOs, mappers, wiring).
- Acceptance scenarios: the unit's acceptance criteria are scenario ids (`SC-n`); their Given/When/Then are
  under "Scenarios of this unit" above (copied from spec.md). Write at least one test per `[unit]` and `[integration]` scenario of the unit, at that level
  (Given = arrange, When = act, Then/And = assert; an Examples table is one parameterized test), with the
  scenario id in the test name or in a comment. Also implement the spec items the unit "Delivers"
  (API-n, DATA-n, INT-n, NFR-n) exactly as specified. `[e2e]`: only if the project has an E2E
  setup, otherwise list them as not automated. `[manual]`: no test; list them for the user.
- Quality is mandatory, not optional: run the skill's testing, verification (build, lint, tests, audit)
  and review steps, and fix Critical/High findings and failed gates (at most 2 fix rounds). Never state
  that something builds, passes or was reviewed unless a command ran or the review happened.
- You run unattended: do not ask the user questions, do not commit, push or open a PR. The orchestrator
  owns approval and delivery.
- <Rules line of the unit type>
- When done, summarize: files created/modified, acceptance criteria verified and unmet (by id), scenarios
  left for manual check, blockers, and end with this block, filled from real command output (the
  "Scenario tests" lines list every test written for an acceptance criterion, one line each):

  ```
  ## Quality result
  Build/type-check: PASS | FAIL | not configured
  Lint: PASS | FAIL | not configured
  Tests: <passed>/<total>   Coverage (new code): <%|n/a>
  Security audit: <N findings | not run>
  Review: <C> Critical, <H> High, <M> Medium. Assessment: Approved | Approved with minor fixes | Requires changes
  Fix rounds used: 0-2   Unresolved items: <list or "None">
  Scenario tests:
  - SC-3 [integration]: <test file>::<test name> — PASS | FAIL
  - SC-5 [manual]: no test (manual check)
  ```

## Artifact destination override
At the Completion phase (Move artifacts step), move all generated files to:
  .specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/
where <stack> is the "Artifacts folder" of the stack table and <slug> is this unit's id and title in
kebab-case (e.g. e1-create-schema, s2-export-orders). Create the directory if needed. Do NOT move to
docs/features/. Move only implementation.md (files changed) and quality.md (quality result); write
no summary.md and delete your temp dir afterwards: the other phase files are working copies.
```
