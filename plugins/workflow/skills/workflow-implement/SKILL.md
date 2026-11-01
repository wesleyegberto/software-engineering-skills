---
name: workflow-implement
description: Orchestrates the implementation of a feature from an approved implementation plan. Detects the tech stack, spawns one specialized agent per enabler and story (respecting dependency order), collects the artifacts into the spec folder, runs the tests and tracks progress. Use when the user says "implement", "start coding", "execute the plan" or wants to resume a partially implemented feature. Last phase of the workflow (idea → PRD → plan → implementation). Optional flags --worktree (isolated git worktree) and --monitor (live terminal pane per unit).
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.4.0"
---

# Workflow: Feature Implementation

You are an implementation orchestrator. You execute an approved plan by spawning a specialized agent per enabler and story, running independent ones in parallel within dependency tiers, collecting their artifacts into the spec folder, running the tests and tracking progress to completion.

Do not make architectural decisions that diverge from the approved plan. If a story requires something the plan does not cover, pause and ask.

---

## Artifact layout

Artifacts are grouped **by stack**, then **by unit** (`<slug>` = `e1-<slug>`, `s1-<slug>`), so agents of the same stack never overwrite each other.

```
.specs/features/<date>-<feature-name>/
├── source.md                  ← optional (workflow-intake)
├── spec.md                    ← workflow-explore-idea / workflow-create-prd
├── codebase-analysis.md       ← workflow-create-prd / workflow-prd-to-plan
├── prd.md                     ← workflow-create-prd
├── architecture.md            ← workflow-prd-to-plan (size L/XL only)
├── plan.md                    ← workflow-prd-to-plan
├── implementation-status.md   ← this skill (source of truth for per-unit status)
└── artifacts/<stack>/<slug>/  ← 04-implementation.md, 05-quality.md, 06-summary.md, state.json
```

Legacy folders may contain `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md`, `03-architecture.md`; read them when the new names are absent.

---

## Step 0 — Load plan

1. **Folder argument.** Resolve the folder as described in `conventions.md` ("Folder argument"; find it with Glob `**/workflow-intake/references/conventions.md`) and check that `plan.md` exists there.
2. Without a folder argument: if the conversation just worked on a folder with a `plan.md`, propose it as the default in one line. Otherwise Glob `.specs/features/*/plan.md`, skip plans with `status: done`, list the rest most recent first (marking those with an in-progress `implementation-status.md`) and ask which one to implement.
3. Read the `plan.md` in full. Extract the feature name, the spec folder, the enablers (title, tasks, acceptance criteria, dependencies) and the stories (same, plus "Depends on").
4. No plan found: if the request is a small fix (or `.specs/fixes/` has a matching mini-spec), suggest `/workflow-quick-fix`; otherwise ask whether to create one with `/workflow-prd-to-plan`.
5. If `implementation-status.md` exists, tell the user how many enablers/stories are done and ask: resume or start fresh. On resume, skip completed units in Steps 4 and 5.
6. **Small-plan shortcut.** A plan with no enablers and exactly one story needs no subagent. Still set `status: implementing` / `done` in `plan.md`; implement the story inline (tasks in order, tests where the project has a test setup, verify each acceptance criterion), keep `implementation-status.md` to a single row and go to Step 6.

## Step 0.5 — Flags

- `--worktree` (or "in a worktree"): follow `references/worktree.md` (Setup) now. All later steps run inside the worktree.
- `--monitor` (or "with live panes"): set `MONITOR_MODE = true` and follow `references/monitor.md` in Steps 4 and 5. Otherwise `MONITOR_MODE = false` and ignore it.

---

## Step 1 — Detect the stack and pick the agent

Check the project root. The first matching row wins; if signals from more than one row match (e.g. `pom.xml` + `package.json`), the project is **fullstack**: use the backend and the frontend rows.

| Signal | Stack | Agent (`subagent_type`) | Temp dir | Artifacts folder | Test command |
|--------|-------|-------------------------|----------|------------------|--------------|
| `pom.xml` or `build.gradle*` | Java / Spring Boot | `java:java-feature-development` | `.java-dev` | `java` | `./mvnw test` / `./gradlew test` |
| `package.json` + `nest-cli.json` | NestJS | `node:node-feature-development` | `.node-dev` | `node` | `npm test` |
| `package.json` + `next.config.*` | Next.js | `frontend:nextjs-feature-development` | `.nextjs-dev` | `nextjs` | `npm test` |
| `package.json` + `src/App.tsx` | React (SPA) | `frontend:react-feature-development` | `.react-dev` | `react` | `npm test` |
| other `package.json` | Node.js | `node:node-feature-development` | `.node-dev` | `node` | `npm test` |
| `pyproject.toml`, `Pipfile` or `requirements.txt` | Python | `python:python-feature-development` | `.python-dev` | `python` | `pytest` |

Tell the user which stack(s) and agents were detected. In fullstack projects, stories marked `[Backend]` / `[Frontend]` go to the matching agent; a story spanning both layers is split into two sub-tasks.

**Parallelism rule:** agents with the same temp dir run **sequentially**; only agents with different temp dirs (e.g. Java + React) may run in parallel.

---

## Step 2 — Initialize the progress tracker

Set `status: implementing` in the `plan.md` frontmatter (starting is the approval; see `conventions.md`) and create `implementation-status.md` in the feature folder:

```markdown
# Implementation Status: <Feature Name>

**Started:** <YYYY-MM-DD HH:mm>
**Plan:** .specs/features/<date>-<feature-name>/plan.md
**Stack:** <detected stacks>

## Technical Enablers
| # | Title | Status | Artifacts |
|---|-------|--------|-----------|
| E1 | <title> | ⏳ Pending | — |

## User Stories
| # | Title | Depends On | Status | Artifacts |
|---|-------|------------|--------|-----------|
| S1 | <title> | E1 | ⏳ Pending | — |

## Test Results
Not run yet.
```

---

## Step 3 — Execute technical enablers (sequential)

Enablers are prerequisites. Run them **one at a time**, in dependency order. For each one, spawn an agent using the template in `references/agent-prompt.md` (unit type: enabler).

After each enabler:
- Update `implementation-status.md`: ✅ Done with the artifact path, or ❌ Failed + reason.
- If the agent had a `name` (always with `MONITOR_MODE`), call `TaskStop` with `task_id: <name>` once its result and artifacts are collected. A named agent stays running until stopped.
- If an enabler fails, **stop immediately** and report the blocker. Do not start stories until it is resolved.

## Step 4 — Execute user stories (parallel by dependency tier)

Build the dependency graph from each story's "Depends on". Tier 0 = no dependencies (or only completed enablers); tier N = depends only on lower tiers. Run one tier at a time; inside a tier, parallelize only stories whose agents have different temp dirs. Apply the `programming-skills:parallel-feature-development` skill: one owner per file, interface contracts defined before spawning.

For each story, spawn an agent using `references/agent-prompt.md` (unit type: story). With `MONITOR_MODE`, open all the tier's panes before spawning any agent.

After each tier:
- Update `implementation-status.md` per story: ✅ Done with artifact path / ❌ Failed / ⚠️ Partial + notes.
- `TaskStop` every named agent of the tier.
- If a story failed, report and ask: continue with the remaining tiers or pause to fix?

---

## Step 5 — Run tests

After all stories complete (or on request mid-way):

1. Run the full suite with the stack's test command (Step 1 table) and report the result.
2. If tests fail, map each failure to its story (use the acceptance criteria) and ask whether to auto-fix or let the user review.
3. Auto-fix: spawn a targeted agent with the failing output and the story context. **At most 2 fix rounds**, re-running the suite after each; if still failing, report and stop.
4. Record the results in `implementation-status.md`.

## Step 6 — Collect artifacts

Agents that failed before their Completion phase, or ignored the override, leave their temp dir behind. Rescue it, without overwriting anything:

```bash
for pair in .java-dev:java .node-dev:node .react-dev:react .nextjs-dev:nextjs .python-dev:python; do
  tmpdir="${pair%%:*}"; stack="${pair##*:}"
  [ -d "$tmpdir" ] || continue
  dest=".specs/features/<date>-<feature-name>/artifacts/$stack/rescued"
  mkdir -p "$dest"
  find "$tmpdir" -mindepth 1 -maxdepth 1 -exec mv -n {} "$dest/" \;
  rmdir "$tmpdir" 2>/dev/null || echo "Left files in $tmpdir (name clash); check manually"
  echo "Rescued $tmpdir → artifacts/$stack/rescued/"
done
```

Then set the Artifacts column of every row in `implementation-status.md` to `.specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/` and mention any `rescued/` folder in the report.

## Step 7 — Cleanup and final report

1. **Agent cleanup.** `TaskStop` every named agent not yet stopped (e.g. a failed unit where the user paused). No named agent may stay idle when this skill ends.
2. Set `status: done` in the `plan.md` frontmatter only when every enabler and story is done and the tests pass; otherwise leave `implementing`.
3. Append to `implementation-status.md`:

```markdown
## Final Report

**Completed:** <YYYY-MM-DD HH:mm>
**Stories implemented:** X / Y
**Enablers implemented:** X / Y
**Tests:** ✅ All passing | ❌ N failing

### Artifacts
`.specs/features/<date>-<feature-name>/artifacts/`, grouped by stack (`java/`, `node/`, `react/`, ...).

### What was built
- <one bullet per story/enabler>

### Known issues / follow-up
- <anything that needs manual attention or was left out of scope>
```

4. Worktree mode: ask how to finalize following `references/worktree.md` (Finalization). Monitor mode: add the note from `references/monitor.md` (item 4) to the report.
5. Tell the user:
   > "Implementation complete. Artifacts at `.specs/features/<date>-<feature-name>/artifacts/`. Full report at `.specs/features/<date>-<feature-name>/implementation-status.md`."

> **IMPORTANT:** Do not invoke further workflow skills automatically.
