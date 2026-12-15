---
name: project-verification
description: Give a project a scripted way to drive the real app and prove behavior (launch, exercise a feature as a user would, capture evidence) as a project-local verify skill with a feature map, and keep that skill honest as the app changes. Use when a change touches a UI, CLI, TUI, API or service and no scripted way to run it exists, when you are about to claim "done" on behavior you could only unit test, when a verify skill exists but its feature map is stale, or when asked to "make a control skill for this repo".
metadata:
  scope: testing
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/create-verification-skill
  version: "1.1.0"
  credits: "Formal checks reference adapted from pstack statechart, create-formal-verification-skill and maintain-formal-verification-skill by Lauren Tan"
---

# Project Verification

A verification skill is a lever that proves behavior: it launches the app, exercises a feature the way a user would and captures evidence. Without one, every agent re-invents how to run the app, or skips it and reports "done" from unit tests. Generate it once, then keep its feature map honest.

## When to Use This Skill

- Mid-workflow you notice behavior can only be proven by running the real app and nothing scripts that.
- You are about to claim a UI, CLI, API or service change works, with only mocks or unit tests behind you.
- The repo has a `verify-*` skill but features changed since the map was written.
- Concurrency, retries or state machines need more than tests (a model check or a proof).
- The user asks for a control or verification skill for the repo.

Do not wait for a setup step. Offer to create it as soon as you see the gap, and keep going with the closest manual check meanwhile.

## Core Workflow

1. **Look for an existing verify skill** (`.claude/skills/verify-*/`). If found, run its doctor and drive the affected feature. If its map is stale, go to step 5.
2. **Interview the repo, not the user.** Surface, run command, how to drive it, what evidence to capture, whether instances can be isolated. See [references/create.md](references/create.md).
3. **Generate `.claude/skills/verify-<app>/`** with Launch, Doctor, Drive, Evidence, Cleanup and Helpers sections, grounded in real commands, plus a feature map of the top 3 to 5 user-facing features (shape in [references/feature-map-example/](references/feature-map-example/)). For races, retries, state machines and invariants, add a model-checked or proven property as one more target (see [references/formal-checks.md](references/formal-checks.md)).
4. **Prove it before handing over.** Run its own instructions end to end on one feature, confirm the evidence survives cleanup, and fix what fails. A skill that was never executed is a draft.
5. **Maintain.** Index hygiene, one read-only source reader per feature, a live pass that exercises every feature, triage into doc drift, harness gap or product gap, then one PR of proven corrections. See [references/maintain.md](references/maintain.md).

## Rules

- Exercise the real user path. No internal setters or test-only endpoints. Mocks only where a production boundary already isolates the external system.
- Capture the action and the resulting state, and verify side effects (files, rows, messages).
- Never kill by process name. Kill what you started. Cleanup removes instances and scratch state, never the evidence.
- When maintaining, edit only the verify skill's own directory. A behavior the map describes that the app no longer has is doc drift or a product regression. Report the regression, do not paper over it in docs.
- Never weaken a journey to make it pass. Record the missing precondition in the feature's Gotchas.

## Generated skill layout

- `SKILL.md` with frontmatter that names the app and the surface (without it the skill never registers).
- Launch reaches a usable state from an empty data dir. Ready means usable, not only that a process answers.
- Doctor: one read-only check that answers "is this instance worth driving?".
- `features/README.md` plus one file per feature: how to reach it, how to drive it, what end state proves it.

## Output

Report what the verify skill covers, how to launch and drive it, where evidence is saved, and which features are still unmapped or unreachable (with the prerequisite).

## Related Skills

- `build-the-lever` for the general rule behind this skill.
- `coding-discipline` for verifying against the real artifact.
- `tests-expert` for E2E patterns the harness can reuse.
- `workflow-verify` and `feature-development` for the verification step of a feature.
