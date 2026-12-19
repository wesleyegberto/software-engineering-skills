# `/workflow-implement`: how it works

Summary, main files and limits are in the [plugin README](../README.md#workflow-implement). This page has the step by step, the scripts, the agent per stack and the `--monitor` example.

## Steps

| Step | Action |
|------|--------|
| 0 — Load plan | `scripts/plan_units.py` parses `plan.md` into units, the enabler order and the story tiers (cycles and unknown dependencies fail); resumes with `impl_status.py done --ids`; single-story plans run inline without unit subagents (they still go through Step 5) |
| 0.5 — Flags | Optional `--worktree` (`references/worktree.md`) and `--monitor` (`references/monitor.md`) |
| 1 — Stack | The `projects` array of `plan_units.py` (also `detect_stack.py`): per project the stack, agent, temp dir, artifacts folder and test command; the `## Projects` table of `codebase-analysis.md` wins over detection |
| 2 — Tracker | `impl_status.py init` writes `implementation-status.md` (Tests and Review columns per unit); the script is its only writer |
| 3 — Enablers | Sequential, in dependency order. Per unit: `extract_unit.py` writes the prompt file, `unit_check.py before`, spawn, `unit_check.py after`, `quality_result.py --record`. A failing or Partial enabler stops the run |
| 4 — Stories | Parallel by dependency tier, same per-unit scripts; a story is Done only if its tests pass, its gates did not fail and every scenario it must test has a passing test |
| 5 — Feature QA | Full test suite per stack, feature-level gates (build/type-check, lint, audit), feature review (`review.md`) with an acceptance matrix per scenario id; at most 2 auto-fix rounds in total |
| 6–7 — Artifacts, report | Consolidates artifacts under `artifacts/<stack>/<slug>/`; cleanup and final report |

## Scripts and files

The mechanical steps are standard-library Python scripts in `skills/workflow-implement/scripts/` (run with plain `python3`; no `uv`, no factory). The model decides and spawns; the scripts parse, render, record and check.

| Script | Does | Writes |
|--------|------|--------|
| `plan_units.py` | Units, enabler order, story tiers, `projects` (JSON) | nothing |
| `extract_unit.py` | Renders the unit's prompt (unit block, `SC-n` scenarios from `spec.md`, project note, rules, Quality result block); an unknown `SC-n` aborts before the spawn | `artifacts/<stack>/<slug>/prompt.md` |
| `unit_check.py before/after` | Records HEAD; afterwards checks artifacts, no commit, no weakened check (skipped test, suppression, bypass flag) in the added lines, each scenario named in a changed test; warns on files outside the project, deleted tests, changed lint/coverage config | `artifacts/.../base.json` |
| `quality_result.py` | Applies the fixed rules to the agent's `## Quality result` block: done or partial, tests cell, missing and failing scenarios (`--record` stores it) | via `impl_status.py` |
| `impl_status.py` | `init`, `set`, `feature`, `append`, `show`, `done` | `implementation-status.md` |
| `verify.sh`, `worktree.sh`, `log.sh` | Feature-level gates, worktrees, log helpers | as before |

Files under `.specs/features/<folder>/`: `plan.md` (status `implementing`), `implementation-status.md`, and per unit `artifacts/<stack>/<slug>/` with `prompt.md` and `base.json` (scripts) and `implementation.md` and `quality.md` (the agent). Not deterministic yet: the agents' work and the content of `quality.md`, the decision to fail or resend a unit, the Step 5 feature review, the cleanup of leftover temp dirs and the final report.

`/workflow-factory` shares only the `wfcore` library with these scripts (see [`factory/docs/internals.md`](../factory/docs/internals.md#shared-with-workflow-implement)); its state, tests and prompts are its own.

With `--monitor`, `programming-skills:terminal-monitor` drives the panes through its `scripts/monitor.py` (`open`, `push`, `close`, `kill`; tmux or iTerm2; with neither, the run continues without panes).

The agent prompt template lives in `references/agent-prompt.md`; testing rules, gates and the feature reviewer prompt in `references/quality.md`. Agents get file paths and a "Pre-supplied context (workflow mode)" block: the stack agents start the `*-feature-development` skills, which skip their own interview, analysis and architecture phases and start at implementation. Each unit agent still runs its own quality phase (focused tests, verification, review, at most 2 fix rounds), but unattended: no questions to the user, no commit and no PR. The orchestrator reads the unit's `Quality result` and owns approval and delivery.
