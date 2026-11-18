# Agent prompt template

Used by `workflow-implement` Steps 4 and 5. Replace `<date>-<feature-name>`, `<Feature Name>`, `<stack>` and `<slug>` with real values before spawning. Pass paths, never paste documents (except the unit block itself).

## Table of contents

- Spawn call
- Unit block (enabler vs story)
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

## Prompt body

```
Implement this <enabler | user story> as part of the <Feature Name> feature.

<Unit block heading>
<unit block>

## Reference files (read before implementing; paths only)
- Plan: .specs/features/<date>-<feature-name>/plan.md
- Spec: .specs/features/<date>-<feature-name>/spec.md (legacy folders: 01-requirements.md or exploration.md)
- Codebase analysis: .specs/features/<date>-<feature-name>/codebase-analysis.md (legacy: 02-codebase-analysis.md)
- Architecture: .specs/features/<date>-<feature-name>/architecture.md (size L/XL only; legacy: 03-architecture.md;
  otherwise the decisions are in plan.md, section "Architectural Decisions")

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
- Acceptance scenarios: write at least one test per `[unit]` and `[integration]` scenario of the unit, at
  that level (Given = arrange, When = act, Then/And = assert; an Examples table is one parameterized test),
  with the scenario id (`S2-AC1`) in the test name or in a comment. `[e2e]`: only if the project has an E2E
  setup, otherwise list them as not automated. `[manual]`: no test; list them for the user.
- Quality is mandatory, not optional: run the skill's testing, verification (build, lint, tests, audit)
  and review steps, and fix Critical/High findings and failed gates (at most 2 fix rounds). Never state
  that something builds, passes or was reviewed unless a command ran or the review happened.
- You run unattended: do not ask the user questions, do not commit, push or open a PR. The orchestrator
  owns approval and delivery.
- <Rules line of the unit type>
- When done, summarize: files created/modified, tests written (with the scenario id each covers),
  acceptance criteria verified and unmet (by id), scenarios left for manual check, blockers,
  and end with this block, filled from real command output:

  ```
  ## Quality result
  Build/type-check: PASS | FAIL | not configured
  Lint: PASS | FAIL | not configured
  Tests: <passed>/<total>   Coverage (new code): <%|n/a>
  Security audit: <N findings | not run>
  Review: <C> Critical, <H> High, <M> Medium. Assessment: Approved | Approved with minor fixes | Requires changes
  Fix rounds used: 0-2   Unresolved items: <list or "None">
  ```

## Artifact destination override
At the Completion phase (Move artifacts step), move all generated files to:
  .specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/
where <stack> is the "Artifacts folder" of the stack table and <slug> is this unit's id and title in
kebab-case (e.g. e1-create-schema, s2-export-orders). Create the directory if needed. Do NOT move to
docs/features/. Files to move: the phase outputs your skill actually produced
(e.g. implementation.md, quality.md, tests.md, review.md, verification.md,
summary.md, state.json).
```
