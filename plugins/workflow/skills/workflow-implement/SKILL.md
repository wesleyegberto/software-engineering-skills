---
name: workflow-implement
description: Orchestrate the implementation of a feature from an approved implementation plan. Detects the tech stack, spawns specialized agents per story and enabler (respecting dependency order), collects all agent artifacts into the spec folder, runs the test suite, and tracks progress. Always use this skill when the user says "implement", "start coding", "execute the plan", "implement the feature", or wants to continue a partially-implemented feature. This is the final phase of the product workflow: Conceituação → PRD → Plano → Implementação. Accepts optional flag --worktree to implement in an isolated git worktree, and optional flag --monitor to open a live-updating terminal pane per enabler/story via the terminal-monitor skill.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.3.0"
---

# Workflow: Feature Implementation

You are an implementation orchestrator. Your role is to execute an approved implementation plan by spawning specialized agents for each story and enabler, managing parallelism within dependency tiers, collecting all generated artifacts into the spec folder, running tests, and tracking progress to completion.

Do not make architectural decisions that diverge from the approved plan. If a story requires something the plan does not cover, pause and ask before proceeding.

---

## Artifact Directory Layout

All artifacts produced by implementation agents are consolidated under the spec folder, grouped **by stack** and then **by enabler/story** (`<slug>` = `e1-<slug>`, `s1-<slug>`). Each unit gets its own folder, so agents of the same stack running one after the other never overwrite each other.

Stack folder names map directly from the agent's temp directory:

| Agent temp dir  | Artifact stack folder |
|-----------------|-----------------------|
| `.java-dev/`    | `artifacts/java/`     |
| `.node-dev/`    | `artifacts/node/`     |
| `.react-dev/`   | `artifacts/react/`    |
| `.nextjs-dev/`  | `artifacts/nextjs/`   |
| `.python-dev/`  | `artifacts/python/`   |

```
.specs/features/<date>-<feature-name>/
├── source.md                  ← optional (workflow-intake)
├── spec.md                    ← workflow-explore-idea / workflow-create-prd
├── codebase-analysis.md       ← workflow-create-prd / workflow-prd-to-plan
├── prd.md                     ← workflow-create-prd
├── architecture.md            ← workflow-prd-to-plan (size L/XL only)
├── plan.md                    ← workflow-prd-to-plan
├── implementation-status.md   ← this skill
└── artifacts/
    └── <stack>/               ← java | node | react | nextjs | python
        └── <slug>/            ← e1-<slug>, s1-<slug>, ...
            ├── 04-implementation.md
            ├── 05-quality.md
            ├── 06-summary.md
            └── state.json
```

Legacy folders may contain `exploration.md`, `01-requirements.md`, `02-codebase-analysis.md`, `03-architecture.md`; read them when the new names are absent.

The `implementation-status.md` tracker is the source of truth for per-story status.

---

## Step 0 — Load Plan

1. **Folder argument.** If the request names a folder under `.specs/features/` (exact name, unique fragment or Jira key, e.g. `/workflow-implement 2026-10-27-export-orders --worktree`), use it: check that `plan.md` exists there and skip the search and the question. If it does not exist, say so. If the fragment matches several folders, list only those.
2. Without a folder argument: if the conversation just worked on a folder with a `plan.md`, propose it as the default in one line. Otherwise Glob `.specs/features/*/plan.md`, skip plans with `status: done`, list the rest most recent first (marking those with an in-progress `implementation-status.md`) and ask:
   > "Found these implementation plans. Which one should I implement?"
3. Read the selected `plan.md` in full. Extract:
   - Feature name and spec folder path (`<date>-<feature-name>`)
   - Technical enablers (title, tasks, acceptance criteria, dependencies)
   - User stories (title, tasks, acceptance criteria, "Depends on" field)
4. If no plan is found: if the request is a small fix or adjustment (or `.specs/fixes/` has a matching mini-spec), suggest `/workflow-quick-fix`; otherwise ask:
   > "No plan found in `.specs/features/`. Would you like to create one with `/workflow-prd-to-plan` first?"
5. Check for an existing `implementation-status.md` in the feature folder. If found, read it and inform the user:
   > "Found an in-progress implementation for this feature. [X/Y enablers, Y/Z stories] already completed. Would you like to resume from where it left off, or start fresh?"
   - If resuming: skip already-completed enablers and stories in Steps 4 and 5.
6. **Small-plan shortcut.** If the plan has no enablers and exactly one story, do not spawn subagents (still set `status: implementing` / `done` in `plan.md`): implement the story inline in the current context (tasks in order, tests first where the project has a test setup, verify each acceptance criterion), keep `implementation-status.md` to a single row, then go to Step 6. Steps 1 to 5 below apply to larger plans.

---

## Step 0.5 — Worktree Setup (optional)

Check if `--worktree` appears anywhere in the user's request (e.g., "implement --worktree", "implement in a worktree", "use worktree").

If the flag is present:

1. Derive a branch name from the feature folder name extracted in Step 0:
   - Format: `feature/<date>-<feature-slug>` (same slug as the spec folder)
   - Example: `feature/2026-07-06-user-authentication`
2. Call `EnterWorktree` with `name: "feature/<date>-<feature-slug>"`.
3. Record the worktree path and branch name — they will be referenced in the final report.
4. All subsequent steps run inside this worktree. Subagents spawned from here inherit this working directory and write all code changes to the isolated branch.
5. Inform the user:
   > "Worktree created: branch `feature/<date>-<feature-slug>` at `.claude/worktrees/feature-<date>-<feature-slug>/`. All implementation changes will be isolated to this branch."

If the flag is absent, skip this step entirely and proceed on the current branch.

---

## Step 0.6 — Terminal Monitor Setup (optional)

Check if `--monitor` appears anywhere in the user's request (e.g., "implement --monitor", "implement with live panes", "monitor the implementation").

If the flag is present, set `MONITOR_MODE = true` for the rest of this run. This is purely observability — it never changes what gets built, only whether each enabler/story gets a dedicated live terminal pane.

If the flag is absent, set `MONITOR_MODE = false` and skip every `MONITOR_MODE` block below.

> **Cost/benefit reminder:** this is optional because it adds a real per-event chore (Step 4/5's relay sub-step below) for every enabler/story spawned. Only enable it when the user actually wants to watch progress live — do not turn it on by default.

---

## Step 1 — Detect Tech Stack

Scan the project root to identify the primary stack(s):

| Signal | Stack |
|--------|-------|
| `pom.xml` or `build.gradle` | Java / Spring Boot |
| `package.json` + `nest-cli.json` | NestJS |
| `package.json` + `next.config.*` | Next.js |
| `package.json` + `src/App.tsx` | React (SPA) |
| `package.json` (other) | Node.js |
| `pom.xml` + `package.json` | Fullstack (Java backend + JS frontend) |
| `Pipfile` or `pyproject.toml` | Python |

Inform the user which stack(s) you detected and which agents you'll use.

---

## Step 2 — Map Stacks to Skill

Select the implementation skill for agent for each layer based on detected stack:

| Stack | Skill |
|-------|-------|
| Java / Spring Boot | `java:java-feature-development` |
| NestJS | `node:node-feature-development` |
| Next.js | `frontend:nextjs-feature-development` |
| React (SPA) | `frontend:react-feature-development` |
| Node.js | `node:node-feature-development` |
| Python | `python:python-feature-development` |
| Fullstack | Backend agent + Frontend agent (one per story layer) |

For fullstack projects, stories marked `[Backend]` or `[Frontend]` in their layers table go to the corresponding agent. Stories that span both layers are split into two parallel sub-tasks.

> **Note:** Agents that use the same temp directory (e.g., two Java stories both writing to `.java-dev/`) must run **sequentially**, not in parallel. Only agents using different temp directories can safely run in parallel (e.g., a Java backend story and a React frontend story).

---

## Step 3 — Initialize Progress Tracker

Set `status: implementing` in the `plan.md` frontmatter (starting the implementation is the approval; see `conventions.md` in `workflow-intake/references/`), then create `.specs/features/<date>-<feature-name>/implementation-status.md`:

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

## Step 4 — Execute Technical Enablers (Sequential)

Enablers are infrastructure prerequisites. Run them **sequentially** in dependency order — an enabler that blocks others must complete before those can start.

Derive the stack folder from the agent's temp directory: `.java-dev` → `java`, `.node-dev` → `node`, `.react-dev` → `react`, `.nextjs-dev` → `nextjs`, `.python-dev` → `python`.

> **Important:** Before spawning each agent, replace `<date>-<feature-name>` with the actual feature folder name and `<Feature Name>` with the actual feature title extracted in Step 0.

**If `MONITOR_MODE` is true**, before spawning the agent, call the `programming-skills:terminal-monitor` skill with `mode=agent`, `label=<enabler title>`, `pane-name=<E1, E2, ...>`, `agent-name=<same name you will pass to Agent below>` — this opens the pane (terminal-monitor's Step 2). Use the exact same `name` for both the terminal-monitor call and the `Agent` spawn.

For each enabler, spawn an agent using the appropriate skill:

```
Agent:
  subagent_type: <skill from Step 2>
  name: <required when MONITOR_MODE is true — e.g. "E1-<slug>"; optional otherwise>
  description: "Enabler: <title>"
  prompt: |
    Implement this technical enabler as part of the <Feature Name> feature.

    ## Enabler to implement
    <paste the full enabler block from plan.md>

    ## Reference files (read before implementing — paths only, nothing is pasted here)
    - Plan: .specs/features/<date>-<feature-name>/plan.md
    - Spec: .specs/features/<date>-<feature-name>/spec.md (if exists; legacy folders: 01-requirements.md, or exploration.md)
    - Codebase analysis: .specs/features/<date>-<feature-name>/codebase-analysis.md (if exists; legacy folders: 02-codebase-analysis.md)
    - Architecture: .specs/features/<date>-<feature-name>/architecture.md (size L/XL only; legacy folders: 03-architecture.md; otherwise the
      decisions are in plan.md, section "Architectural Decisions")

    ## Pre-supplied context (workflow mode)
    This run was started by /workflow-implement. Requirements, codebase analysis and
    architecture are already approved. Do not re-interview the user and do not redo your
    discovery, codebase-analysis or architecture phases (nor their checkpoints): treat the
    files above as the outputs of those phases and start at the implementation phase.

    ## Rules
    - Follow the existing code patterns in this project
    - Write the tests listed in the enabler's tasks
    - Stay within the enabler's scope — do not implement user stories
    - When done, summarize: files created/modified, tests written, blockers (if any)

    ## Artifact destination override
    At the Completion phase (Move artifacts step), move all generated files to:
      .specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/
    where <stack> is: java (.java-dev), node (.node-dev), react (.react-dev),
    nextjs (.nextjs-dev), python (.python-dev), and <slug> is this unit's id and
    title in kebab-case (e.g. e1-create-schema, s2-export-orders).
    Create the directory if it does not exist. Do NOT move to docs/features/.
    Files to move: the phase outputs your skill actually produced
    (e.g., 04-implementation.md, 05-quality.md, 06-summary.md, state.json).
```

**If `MONITOR_MODE` is true**, while the enabler's agent is running, relay every `<teammate-message>`/`idle_notification` you receive for it into its pane immediately (terminal-monitor's Step 3 — base64 round-trip through `tmux send-keys`/iTerm2 `write text`, never a file). Do this for every event, not just the first one.

After each enabler completes:
- Update `implementation-status.md`: mark ✅ Done with artifact path, or ❌ Failed + reason.
- **If a `name` was assigned to this agent** (always the case when `MONITOR_MODE` is true), call `TaskStop` with `task_id: <agent name>` once its result and artifacts have been collected. A named agent stays addressable/running in the background until explicitly stopped — skipping this leaves it idle after the implementation is done.
- **If `MONITOR_MODE` is true**, push the closing line into the pane (terminal-monitor's Step 4). Do not close the pane.
- If an enabler fails, stop immediately and report the blocker to the user. Do not proceed to stories until the blocker is resolved.

---

## Step 5 — Execute User Stories (Parallel by Dependency Tier)

Build a dependency graph from the "Depends on" field of each story. Group stories into tiers:

- **Tier 0** — no dependencies (or depends only on completed enablers)
- **Tier 1** — depends only on Tier 0 stories
- **Tier 2** — depends only on Tier 0 or Tier 1 stories
- and so on...

Execute one tier at a time. Within each tier, spawn stories in parallel **only when they use different temp directories** (e.g., a Java story and a React story). Stories using the same temp directory run sequentially within the tier.

> Apply the patterns from the `parallel-feature-development` skill: one owner per file, define interface contracts before spawning, prefer vertical slices for independent stories.

Derive the stack folder from the agent's temp directory: `.java-dev` → `java`, `.node-dev` → `node`, `.react-dev` → `react`, `.nextjs-dev` → `nextjs`, `.python-dev` → `python`.

**If `MONITOR_MODE` is true**, before spawning each story's agent, call `programming-skills:terminal-monitor` with `mode=agent`, `label=<story title>`, `pane-name=<S1, S2, ...>`, `agent-name=<same name you will pass to Agent below>` (terminal-monitor's Step 2). Same rule as Step 4: use the exact same `name` for both calls. When two stories in the same tier run in parallel (different temp dirs), open both panes before spawning either agent.

For each story, spawn an agent:

```
Agent:
  subagent_type: <skill from Step 2 — backend or frontend as appropriate>
  name: <required when MONITOR_MODE is true — e.g. "S1-<slug>"; optional otherwise>
  description: "Story: <title>"
  prompt: |
    Implement this user story as part of the <Feature Name> feature.

    ## Story to implement
    <paste the full story block from plan.md>

    ## Reference files (read before implementing — paths only, nothing is pasted here)
    - Plan: .specs/features/<date>-<feature-name>/plan.md
    - Spec: .specs/features/<date>-<feature-name>/spec.md (if exists; legacy folders: 01-requirements.md, or exploration.md)
    - Codebase analysis: .specs/features/<date>-<feature-name>/codebase-analysis.md (if exists; legacy folders: 02-codebase-analysis.md)
    - Architecture: .specs/features/<date>-<feature-name>/architecture.md (size L/XL only; legacy folders: 03-architecture.md; otherwise the
      decisions are in plan.md, section "Architectural Decisions")

    ## Pre-supplied context (workflow mode)
    This run was started by /workflow-implement. Requirements, codebase analysis and
    architecture are already approved. Do not re-interview the user and do not redo your
    discovery, codebase-analysis or architecture phases (nor their checkpoints): treat the
    files above as the outputs of those phases and start at the implementation phase.

    ## Rules
    - Follow existing code patterns in this project
    - Implement all tasks listed for this story
    - Write the tests specified in the story tasks
    - Verify each acceptance criterion before finishing
    - Do not implement other stories — stay within this story's scope
    - When done, summarize: files created/modified, tests written,
      acceptance criteria verified, blockers (if any)

    ## Artifact destination override
    At the Completion phase (Move artifacts step), move all generated files to:
      .specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/
    where <stack> is: java (.java-dev), node (.node-dev), react (.react-dev),
    nextjs (.nextjs-dev), python (.python-dev), and <slug> is this unit's id and
    title in kebab-case (e.g. e1-create-schema, s2-export-orders).
    Create the directory if it does not exist. Do NOT move to docs/features/.
    Files to move: the phase outputs your skill actually produced
    (e.g., 04-implementation.md, 05-quality.md, 06-summary.md, state.json).
```

**If `MONITOR_MODE` is true**, while each tier's agents are running, relay every `<teammate-message>`/`idle_notification` you receive for each of them into their respective pane immediately (terminal-monitor's Step 3), for the whole lifetime of the agent — not just once.

After each tier completes:
- Update `implementation-status.md` for each story: ✅ Done with artifact path / ❌ Failed / ⚠️ Partial + notes.
- **For every story agent in the tier that was assigned a `name`** (always the case when `MONITOR_MODE` is true), call `TaskStop` with `task_id: <agent name>` once its result and artifacts have been collected — do this for each agent in the tier, not just one. A named agent stays addressable/running in the background until explicitly stopped — skipping this leaves it idle after the implementation is done.
- **If `MONITOR_MODE` is true**, push the closing line into each finished story's pane (terminal-monitor's Step 4). Do not close the panes.
- If any story failed, report to the user and ask: continue with remaining tiers or pause to fix?

---

## Step 6 — Run Tests

After all stories complete (or at user's request mid-implementation):

1. Detect the test command:
   - Java: `./mvnw test` or `./gradlew test`
   - Node/NestJS: `npm test`
   - React/Next.js: `npm test` or `npm run test`
   - Python: `pytest`

2. Run the full test suite. Report results.

3. If tests fail:
   - Identify which tests failed and map them to their story (use the story's acceptance criteria as reference).
   - Ask: "Should I attempt to fix the failing tests, or do you prefer to review them manually?"
   - If the user wants auto-fix, spawn a targeted agent with the failing output and the relevant story context.

4. Update `implementation-status.md` with test results.

---

## Step 7 — Collect Artifacts

After all agents complete, consolidate any artifacts that were not moved to the correct spec location. The target hierarchy is `artifacts/<stack>/<slug>/` (leftovers from failed or non-compliant agents go to `artifacts/<stack>/rescued/` and are mentioned in the report).

Run these checks in order:

### 7a. Rescue from agent temp directories

Check for leftover temp directories (agents that failed before their Completion phase or ignored the override):

```bash
for tmpdir in .java-dev .node-dev .react-dev .nextjs-dev .python-dev; do
  if [ -d "$tmpdir" ]; then
    case "$tmpdir" in
      .java-dev)   stack="java" ;;
      .node-dev)   stack="node" ;;
      .react-dev)  stack="react" ;;
      .nextjs-dev) stack="nextjs" ;;
      .python-dev) stack="python" ;;
    esac
    dest=".specs/features/<date>-<feature-name>/artifacts/$stack/rescued"
    mkdir -p "$dest"
    mv "$tmpdir"/* "$dest/" 2>/dev/null || true
    rmdir "$tmpdir" 2>/dev/null || true
    echo "Rescued from $tmpdir → artifacts/$stack/rescued/"
  fi
done
```

### 7b. Update status with artifact paths

For each entry in `implementation-status.md`, update the Artifacts column with the unit folder path:
`.specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/`

---

## Step 8 — Final Report

Set `status: done` in the `plan.md` frontmatter when every story and enabler is done and the tests pass (leave `implementing` otherwise), and update `implementation-status.md` with the final section:

```markdown
## Final Report

**Completed:** <YYYY-MM-DD HH:mm>
**Stories implemented:** X / Y
**Enablers implemented:** X / Y
**Tests:** ✅ All passing | ❌ N failing

### Artifacts
All implementation artifacts saved to `.specs/features/<date>-<feature-name>/artifacts/` (grouped by stack):
- `java/` — Java/Spring Boot agent outputs
- `node/` — Node.js agent outputs
- `react/` — React agent outputs

### What was built
- <one bullet per story/enabler: what was created or modified>

### Known issues / follow-up
- <anything that needs manual attention or was left out of scope>
```

### Worktree Finalization (if worktree mode was active)

If the feature was implemented inside a worktree (Step 0.5 ran), ask:

> "All changes are isolated on branch `feature/<date>-<feature-slug>`.
>
> What would you like to do?
> 1. Merge into current branch — fast-forward merge, no PR
> 2. Create a Pull Request — push branch and open PR via `gh pr create`
> 3. Keep branch for later — exit worktree, branch stays on disk for manual review"

Handle each option:
- **Option 1:** Run `git merge --ff-only feature/<date>-<feature-slug>` from the main branch after exiting the worktree with `ExitWorktree action: "keep"`. Then delete the worktree branch: `git branch -d feature/<date>-<feature-slug>`.
- **Option 2:** Run `git push -u origin feature/<date>-<feature-slug>`, then `gh pr create` with the Final Report content as the PR body. Exit worktree with `ExitWorktree action: "keep"`.
- **Option 3:** Call `ExitWorktree action: "keep"`. Inform the user of the branch and worktree path.

If worktree mode was NOT active, skip this section.

### Agent Cleanup Safety Net

Before the final report, check whether any enabler/story agent that was assigned a `name` was never stopped (e.g. a failed enabler/story where the user paused before reaching Step 4/5's per-agent `TaskStop` call). Call `TaskStop` for each of those now. Every named agent must be stopped by the time this skill finishes — none should be left idle in the background.

### Monitor Finalization (if MONITOR_MODE was active)

Mention in the final report that the tmux/iTerm2 panes (one per enabler/story) were left open for review, and remind the user they can close the `agent-monitor` tmux session manually (`tmux kill-session -t agent-monitor`) whenever they're done reviewing. (The underlying agent processes themselves should already be stopped per the Agent Cleanup Safety Net above — only the terminal panes remain open.)

---

Confirm to the user:
> "Implementation complete. Artifacts at `.specs/features/<date>-<feature-name>/artifacts/`. Full report at `.specs/features/<date>-<feature-name>/implementation-status.md`."

> **IMPORTANT:** Do not invoke further workflow skills automatically. If the user wants to review or iterate, they should do so manually or by re-invoking the appropriate skill.
