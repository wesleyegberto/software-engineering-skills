---
name: workflow-implement
description: Orchestrates the implementation of a feature from an approved implementation plan. Detects the tech stack, spawns one specialized agent per enabler and story (respecting dependency order), collects the artifacts into the spec folder, checks each unit's tests and verification, runs the feature-level tests and gates, then one independent code review and spec verification of the whole feature, and tracks progress. Use when the user says "implement", "start coding", "execute the plan" or wants to resume a partially implemented feature. Last phase of the workflow (idea → PRD → spec → plan → implementation). Optional flags --worktree (isolated git worktree) and --monitor (live terminal pane per unit).
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "2.1.0"
---

# Workflow: Feature Implementation

You are an implementation orchestrator. You execute an approved plan by spawning a specialized agent per enabler and story, running independent ones in parallel within dependency tiers, collecting their artifacts into the spec folder, verifying that each unit passed its own tests and gates, running the feature-level tests and gates, then one independent review of the whole feature (code and spec), and tracking progress to completion.

Unit agents run unattended: they never ask the user, commit or open PRs. You own approval and delivery.

Do not make architectural decisions that diverge from the approved plan. If a story requires something the plan does not cover, pause and ask.

---

## Artifact layout

Artifacts are grouped **by stack**, then **by unit** (`<slug>` = `e1-<slug>`, `s1-<slug>`), so agents of the same stack never overwrite each other.

```
.specs/features/<date>-<feature-name>/
├── source.md                  ← optional (workflow-intake)
├── prd.md                     ← workflow-explore-idea
├── codebase-analysis.md       ← workflow-specify
├── spec.md                    ← workflow-specify (use cases, scenarios SC-n, contracts)
├── architecture.md            ← workflow-specify (size L/XL only)
├── plan.md                    ← workflow-plan
├── implementation-status.md   ← this skill (source of truth for per-unit status)
├── review.md                  ← this skill (feature-level review, Step 5)
├── verification.md            ← this skill (scripts/verify.sh, Step 5)
└── artifacts/<stack>/<slug>/  ← implementation.md (files changed) and quality.md (quality result) per unit
```

---

## Step 0 — Load plan

1. **Folder.** Locate it as in `conventions.md` ("Folder argument"; find it with the file pattern `**/workflow-intake/references/conventions.md`); it needs `plan.md`.
2. Read the `plan.md` in full. Extract the feature name, the spec folder, the enablers (title, tasks, acceptance criteria, dependencies) and the stories (same, plus "Depends on"). A unit's acceptance criteria are scenario ids (`SC-n`) whose Given/When/Then live in `spec.md`, or the unit's own `E<n>-AC<m>` criteria.
   Get the units, their stack and agent, the enabler order and the story tiers from the script, not from your own reading: `python3 scripts/plan_units.py <folder> [--done E1,S1]` prints JSON (standard library only; `--done` lists the units already finished, on resume). Exit 2 is a bad plan (dependency cycle, a dependency that is not in the plan): show the message and stop. Without `python3`, derive them by hand from "Depends on".
3. **Coverage check** (`coverage-check.md`, next to `conventions.md`). Gaps: show them and ask whether to fix the plan or spec first (recommended) or implement as it is. Without `uv`, skip it and say so.
4. No plan found: if the request is a small fix (or `.specs/fixes/` has a matching mini-spec), suggest `/workflow-quick-fix`; otherwise ask whether to create one with `/workflow-plan` (or `/workflow-specify` first, if the folder has no `spec.md`).
5. If `implementation-status.md` exists, tell the user how many enablers/stories are done and ask: resume or start fresh. On resume, skip completed units in Steps 3 and 4: `python3 scripts/impl_status.py done <folder> --ids` prints the finished ones as `E1,S1`, ready for `plan_units.py --done`.
6. **Small-plan shortcut.** A plan with no enablers and exactly one story needs no unit subagent. Still set `status: implementing` / `done` in `plan.md`; implement the story inline (tasks in order), apply the "Testing rules" of `references/quality.md` where the project has a test setup, keep `implementation-status.md` to a single row, then run **Step 5 in full** (suite, gates, and the feature-level review, which is the only review this path gets) before going to Step 6. Do not skip quality because the plan is small.

## Step 0.5 — Flags

- `--worktree` (or "in a worktree"): follow `references/worktree.md` (Setup) now: `scripts/worktree.sh` creates the worktree and you set `WORKTREE_ROOT`. Every later step, and every unit agent, works in that path.
- `--monitor` (or "with live panes"): set `MONITOR_MODE = true` and follow `references/monitor.md` in Steps 4 and 5. Otherwise `MONITOR_MODE = false` and ignore it.

---

## Step 1 — Detect the stack and pick the agent

**Use the script.** The `projects` array of `plan_units.py` (Step 0) already holds the result of this step: each project's folder, stack, agent, temp dir, artifacts folder and test command, detected by the same rules as the table below (the `## Projects` table of `codebase-analysis.md` wins over detection). `python3 scripts/detect_stack.py [repo] [--feature-folder <folder>]` prints only that array. Each unit's `stack`, `agent` and `project` come from the `plan_units.py` output. Use the table only when `python3` is not available.

Check the project root. The first matching row wins; if signals from more than one row match (e.g. `pom.xml` + `package.json`), the project is **fullstack**: use the backend and the frontend rows.

**Monorepo.** When the root has no signal of its own (or only a workspace root: `pnpm-workspace.yaml`, `turbo.json`, `nx.json`, `lerna.json`, `package.json` with `workspaces`), look for the same signals in the folders below it (up to 3 levels, skipping `node_modules`, `target`, `build`, `dist`, `.venv` and hidden folders). Each folder with a signal is a **project**; Maven/Gradle modules belong to their parent project. Every unit of the plan names its project in `**Project:** <folder>`; without it, take the project whose folder the unit's tasks mention, then the `[Frontend]`/`[Backend]` tag, and ask the user when two projects still fit. A unit may list several projects (`**Project:** apps/api, apps/web`, main first): the agent and the stack row come from the main one, and the unit verifies **each** listed project on its own (`scripts/verify.sh --project <folder>`, see `references/quality.md`, "Unit-level verification in a monorepo"). Give the unit's agent its folders as its working area and run each test command from its project folder (`cd <folder> && ...`).

| Signal | Stack | Agent | Temp dir | Artifacts folder | Test command |
|--------|-------|-------|----------|------------------|--------------|
| `pom.xml` or `build.gradle*` | Java / Spring Boot | `java:java-developer` | `.java-dev` | `java` | `./mvnw test` / `./gradlew test` |
| `package.json` + `nest-cli.json` | NestJS | `node:node-developer` | `.node-dev` | `node` | `npm test` |
| `package.json` + `next.config.*` | Next.js | `frontend:frontend-developer` | `.nextjs-dev` | `nextjs` | `npm test` |
| `package.json` + `src/App.tsx` | React (SPA) | `frontend:frontend-developer` | `.react-dev` | `react` | `npm test` |
| other `package.json` | Node.js | `node:node-developer` | `.node-dev` | `node` | `npm test` |
| `pyproject.toml`, `Pipfile` or `requirements.txt` | Python | `python:python-developer` | `.python-dev` | `python` | `pytest` |
| `package.json` + `angular.json` (checked before NestJS and Next.js) | Angular | `frontend:frontend-developer` with `frontend:angular-expert`; the process is `programming-skills:feature-development` | `.angular-dev` | `angular` | `npm test` |
| `Gemfile` · `composer.json` · `go.mod` · `Cargo.toml` · `*.csproj` or `*.sln` | Ruby · PHP · Go · Rust · .NET | no stack agent: `programming-skills:software-engineer`, which follows the `programming-skills:feature-development` skill (the generic process, for every stack that is not Java, Node, Python, React or Next.js) | `.<stack>-dev` | `ruby` · `php` · `go` · `rust` · `dotnet` | `bundle exec rspec` · `vendor/bin/phpunit` · `go test ./...` · `cargo test` · `dotnet test` |

Tell the user which stack(s) and agents were detected. In fullstack projects, stories marked `[Backend]` / `[Frontend]` go to the matching agent; a story spanning both layers is split into two sub-tasks.

**Parallelism rule:** agents with the same temp dir run **sequentially**; only agents with different temp dirs (e.g. Java + React) may run in parallel.

---

## Step 2 — Initialize the progress tracker

Set `status: implementing` in the `plan.md` frontmatter (starting is the approval; see `conventions.md`) and create the tracker with the script, never by hand:

```bash
python3 scripts/impl_status.py init <folder>
```

It writes `implementation-status.md` from `plan.md`: a header (start time, plan path, stacks), one table row per unit (enablers: `# | Title | Status | Tests | Review | Artifacts`; stories: the same with `Depends On`), every unit `⏳ Pending`, and a "Feature Verification" section. From here on only `scripts/impl_status.py` writes that file (`set`, `feature`, `append`), so a resume always reads the same format. Without `python3`, write the tables by hand with those columns.

---

## Step 3 — Execute technical enablers (sequential)

Enablers are prerequisites. Run them **one at a time**, in dependency order. For each one, build its prompt with `references/agent-prompt.md` (unit type: enabler; the script does it, see there) and spawn the agent with the parameters the script prints. Right before spawning, run `python3 scripts/unit_check.py before <folder> <unit> [--repo <worktree>]`: it records HEAD and the files already changed.

After each enabler:
- Run `python3 scripts/unit_check.py after <folder> <unit> [--repo <worktree>]` first. It fails (`ok: false`, exit 1) when an artifact is missing, the agent committed, a check was weakened in what it added (skipped test, suppression, bypass flag) or a scenario is not named in a changed test file; `warnings` list files outside the unit's project(s), deleted tests and changed lint/coverage configs. Send the unit back to its agent once with the `errors`; if they remain, record it ⚠️ Partial (or ❌ Failed) with them as the note.
- Read the unit's quality result with the script and record it: `python3 scripts/quality_result.py <folder> <unit> --record` applies the rules of `references/quality.md` ("Reading a unit's quality result") and writes status, tests and artifact path to `implementation-status.md`; it prints `status` (`done` or `partial`), `reasons`, `missing_scenarios` and `failing_scenarios`. If the agent died or returned nothing, record it yourself: `python3 scripts/impl_status.py set <folder> <unit> --status failed --note "<reason>"`.
- If the agent had a `name` (always with `MONITOR_MODE`), stop it (`TaskStop`, `task_id: <name>`) once its result and artifacts are collected. A named agent stays running until stopped.
- If an enabler fails, or is ⚠️ Partial with failing tests, **stop** and report the blocker. Do not start stories until it is resolved: stories build on it.

## Step 4 — Execute user stories (parallel by dependency tier)

Build the dependency graph from each story's "Depends on". Tier 0 = no dependencies (or only completed enablers); tier N = depends only on lower tiers. Run one tier at a time; inside a tier, parallelize only stories whose agents have different temp dirs. Apply the `programming-skills:parallel-feature-development` skill: one owner per file, interface contracts defined before spawning.

For each story, build its prompt with `references/agent-prompt.md` (unit type: story) and spawn the agent with the parameters the script prints, after `unit_check.py before` as for enablers. With `MONITOR_MODE`, open all the tier's panes before spawning any agent.

After each tier:
- Run `unit_check.py after`, then read each story's quality result with `quality_result.py --record`, as for enablers. Stories of a tier that share one directory also share its changes: a warning about files outside the unit's project may belong to a sibling.
- Stop every named agent of the tier (`TaskStop`).
- If a story failed, report and ask: continue with the remaining tiers or pause to fix?

---

## Step 5 — Feature-level tests, gates and review

Units already ran their own tests and gates; none reviewed its code. This step checks the whole feature, with its one code review and spec verification; it is also the only quality step of the small-plan shortcut. Run after all stories complete (or on request mid-way).

1. **Tests and gates.** Run `scripts/verify.sh` once on the whole tree (a monorepo: it finds every project and labels each row with its folder) (`references/quality.md`, "Feature-level gates"): it runs the full test suite and the gates of **each** detected stack (fullstack: backend and frontend) and records the real results.
2. **E2E and extra gates.** If `spec.md` has `[e2e]` scenarios, run the E2E suite once (`references/quality.md`, "End-to-end suite"). Run any project gate the script does not cover. Record command and real result.
3. **Failures.** For each failed test or gate, map it to its story (use the scenario ids in the test names and the plan's "Breakdown" table) and ask whether to auto-fix or let the user review. Auto-fix: spawn a targeted agent with the failing output and the story context. Re-run steps 1 and 2 after each fix.
4. **Review.** Once tests and gates pass, load `workflow:workflow-verify` in mode `feature` **in this session** (`references/quality.md`, "Feature-level verification"), then record its result ("Recording the result").
5. **Findings.** The review numbers them (`F1`, `F2`, ...): refer to them by id when you report and when you ask the user. Critical and High findings, and "Not met" criteria, are fixed like failures in step 3; re-run steps 1 and 2 and re-review only the changed files. Medium and Low go to "Known issues / follow-up".
6. **Bound.** At most **2 fix rounds in total** across steps 3 and 5. If something is still failing or unresolved, report it and stop; do not loop.
7. Record results in the "Feature Verification" section: `python3 scripts/impl_status.py feature <folder> --file <table>` with the table `verify.sh` wrote (commands, results, counts, coverage, audit findings) plus the E2E and extra gates.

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

The Artifacts column was set by `quality_result.py --record`; for a unit that skipped it, `impl_status.py set <folder> <unit> --artifact .specs/features/<date>-<feature-name>/artifacts/<stack>/<slug>/`. Mention any `rescued/` folder in the report.

## Step 7 — Cleanup and final report

1. **Agent cleanup.** Stop (`TaskStop`) every named agent not yet stopped (e.g. a failed unit where the user paused). No named agent may stay idle when this skill ends.
2. Set `status: done` in the `plan.md` frontmatter only when every enabler and story is ✅ Done, the tests and gates pass, and the feature review has no unresolved Critical/High finding or "Not met" criterion; otherwise leave `implementing`.
3. Append to `implementation-status.md` with `python3 scripts/impl_status.py append <folder> --file <report.md>`:

```markdown
## Final Report

<!-- Units, tests, gates and the review are already in the tables and sections above: not repeated here. -->
**Completed:** <YYYY-MM-DD HH:mm> · **PRD validation criteria:** X / Y `VC-n` proven by met scenarios

### Manual checks for the user
- <id and title of each `[manual]` scenario and each `[e2e]` one without an automated test (steps in spec.md); or "None">

### Known issues / follow-up
- <unresolved review findings (Medium/Low, and any Critical/High left after 2 fix rounds), unmet criteria,
  failed or unconfigured gates, anything that needs manual attention or was left out of scope>
```

4. Worktree mode: ask how to finalize following `references/worktree.md` (Finalization). Monitor mode: add the note from `references/monitor.md` (item 4) to the report.
5. Tell the user:
   > "Implementation complete. Artifacts at `.specs/features/<date>-<feature-name>/artifacts/`. Full report at `.specs/features/<date>-<feature-name>/implementation-status.md`."

> **IMPORTANT:** Do not invoke further workflow skills automatically.

## See Also

| Need | Go to |
|---|---|
| Autonomy, decision log and trail audit for long runs | [unattended-runs.md](references/unattended-runs.md) |
| Keep the main context small when fanning out | [context-budget.md](references/context-budget.md) |
| Script repeated work before spawning agents | `build-the-lever` |
