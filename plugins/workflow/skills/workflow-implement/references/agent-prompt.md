# Agent prompt template

Used by `workflow-implement` Steps 3 and 4. Replace `<date>-<feature-name>`, `<Feature Name>`, `<stack>`, `<slug>` and, in worktree mode, `<WORKTREE_ROOT>` with real values before spawning (`<stack>` is the stack of the unit's main project). Pass paths, never paste documents, except the unit block, its scenarios and the "Acceptance scenarios" rule of `quality.md` (below).

**Run the script, do not fill the template by hand.** It renders everything below into a file, so the unit block, the scenarios and the rules reach the agent exactly as written:

```bash
python3 scripts/extract_unit.py <folder> <unit id> [--worktree-root <WORKTREE_ROOT>] [--monitor]
```

It writes `artifacts/<stack>/<slug>/prompt.md` and prints JSON with the spawn parameters: the agent type, `description`, `prompt` (a one-line pointer to that file), `prompt_file` and, with `--monitor`, `name`. Spawn the agent (`Agent`) with those values as they are; do not rewrite or expand `prompt`. Exit 2 (for example "cites SC-9, which spec.md does not have") means do not spawn: fix the plan or the spec with the user first. The agent, the stack's artifacts folder and the Java and monorepo rule lines are chosen by the script from the unit's stack and `**Project:**`.

The sections below are the specification the script implements (and the manual path when `python3` is not available): fill the template by hand only then.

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
- A plan without `spec.md` (criteria written inline in the plan): nothing to copy; omit the section.

## Prompt body

```
Implement this <enabler | user story> as part of the <Feature Name> feature.

## Working directory
<worktree mode only; omit the section otherwise>
Work only in <WORKTREE_ROOT>: run every command as `cd "<WORKTREE_ROOT>" && <command>` and read and
write files under it. The paths below are relative to it.

<Unit block heading>
<unit block>

## Scenarios of this unit (copied from spec.md)
<the unit's SC-n scenarios, see "Unit scenarios"; omit the section when there are none>

## Reference files (read before implementing; paths only)
- Plan: .specs/features/<date>-<feature-name>/plan.md
- Spec: .specs/features/<date>-<feature-name>/spec.md (use cases, the Given/When/Then of every SC-n scenario,
  contracts, NFRs)
- Codebase analysis: .specs/features/<date>-<feature-name>/codebase-analysis.md
- Architecture: .specs/features/<date>-<feature-name>/architecture.md (size L/XL only; otherwise the decisions
  are in spec.md, section "Architectural Decisions")

<generic-skill line, only for a stack with no `*-feature-development` skill (Angular, Ruby, PHP, Go, Rust, .NET, anything but Java, Node, Python, React and Next.js): "## How\nLoad the skill `programming-skills:feature-development` and follow it, starting at its implementation phase (Phase 3). For the technology's own idioms also load the knowledge skills that exist for it (Angular: `frontend:angular-expert`)." Omit it for the stacks that have their own skill.>

## Pre-supplied context (workflow mode)
This run was started by /workflow-implement. Requirements, codebase analysis and architecture are
already approved. Do not re-interview the user and do not redo your discovery, codebase-analysis or
architecture phases (nor their checkpoints): treat the files above as the outputs of those phases and
start at the implementation phase.

## External review (factory mode)
Once every unit is done, a separate, independent agent reviews the whole feature (code and spec).
So skip your skill's own code review step (no reviewer subagent, no review file). Still write the
tests, run them yourself and run the verification step: the handoff must carry real results.

## Rules
- Follow the existing code patterns of this project.
- Tests: follow the project's testing strategy and the "Testing rules" of the workflow-implement
  `references/quality.md`: the smallest suite that catches a real regression, behavior through the public
  interface, no mocks of internal collaborators, no tests of trivial code (getters, DTOs, mappers, wiring).
- Acceptance scenarios:
  <paste the bullets of the "Acceptance scenarios" section of references/quality.md, verbatim>
- Quality is mandatory, not optional: run the skill's testing and verification (build, lint, tests, audit)
  steps, and fix failed tests and gates (at most 2 fix rounds). The code review is not yours: it happens
  once, on the whole feature, after every unit. Never state that something builds or passes unless a
  command ran.<verification line, Java only: " Write the tests by the strategy of
  `java:java-spring-boot-testing`; the `java:java-verification-suite` skill adds ArchUnit, jqwik and a
  test-gap audit; you may add the missing test-scoped dependencies (Testcontainers, ArchUnit, jqwik,
  JaCoCo) to `pom.xml` or `build.gradle*`, nothing else, and list each in `quality.md`. Run the `java:java-spring-boot-verification-loop` skill for the verification step (build,
  static analysis, tests with coverage, security and secrets scan); the diff review is covered by the
  feature review." Omit for every other stack.><monorepo line, only when the
  unit block has `**Project:**`: " Your unit works in <the projects, main first>. Verify each one on its
  own, from the repository root: `bash <workflow-implement base dir>/scripts/verify.sh --project <folder>`
  once per project (add `--out <slug dir>/quality-<project>.md` if you want the table kept), and report
  one Quality result block per project. Never merge two projects' results."> Omit it in a single project.
- Never weaken a check to make it pass (`quality.md`, "Testing rules"): fix a failure in the code, not by editing
  the test, skipping or deleting it, adding a suppression, lowering a threshold or bypassing a gate. A check
  that is wrong or cannot apply is a blocker: list it under Unresolved items; do not work around it.
- You run unattended: do not ask the user questions, do not commit, push or open a PR. The orchestrator
  owns approval and delivery.
- <Rules line of the unit type>
- When done, summarize: files created/modified, acceptance criteria verified and unmet (by id), scenarios
  left for manual check, blockers, and end with this block, filled from real command output (the
  "Scenario tests" lines list every test written for an acceptance criterion, one line each):

  ```
  ## Quality result            (monorepo: one block per project, headed `## Quality result — <folder>`)
  Build/type-check: PASS | FAIL | not configured
  Lint: PASS | FAIL | not configured
  Tests: <passed>/<total>   Coverage (new code): <%|n/a>
  Security audit: <N findings | not run>
  Review: left to the feature-level review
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
