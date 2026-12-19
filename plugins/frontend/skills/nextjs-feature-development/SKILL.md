---
name: nextjs-feature-development
description: Orchestrate end-to-end Next.js feature development from idea or plan to reviewed, committed code. Use this skill proactively when the user wants to implement a feature, page, component, route, or Server Action in a Next.js application — even if they just say "implement this", "build this", "add this to the app", "develop this plan", or "create this screen". Spawns parallel specialist subagents for codebase exploration, UX design, Next.js implementation, testing, and code review, then guides the user through approval, commit, and optional PR creation.
license: MIT
metadata:
  author: Wesley Egberto
  version: "1.2.1"
  domain: frontend
  triggers: Next.js, App Router, Server Components, Server Actions, feature, implement, build, develop, plan, component, page, route, UI, screen, interface, frontend
  role: orchestrator
  scope: implementation
  output-format: code + summary
  related-skills: nextjs-expert, react-expert, frontend-design, e2e-testing-patterns, terminal-monitor
---

# Next.js Feature Development Orchestrator

## Objective

Orchestrate the complete development of a Next.js feature — from requirements through implementation, testing, review, and delivery. Uses specialized subagents running in parallel where possible to accelerate the workflow without sacrificing quality.

---

## Subagent Team

This skill **starts a team of specialist subagents** to parallelize and accelerate the implementation. Before proceeding, inform the user which agents will be used:

Announcement text and options: `references/team.md`.

Present this message to the user and wait for confirmation (`AskUserQuestion`) before continuing.
If the user selects option 2, stop and let them proceed on their own.

---

## Terminal Monitoring

Each agent step MUST open a dedicated terminal pane before launching so the user can follow progress in real time.

use skill `programming-skills:terminal-monitor` — handles detection (tmux / iTerm2 / none) and pane opening. Call it once per agent with the parameters below.

Pane parameters per step (label, pane name, output file): `references/team.md`.

---

## Workflow mode (pre-supplied context)

If the prompt that invoked this skill contains a section named **"Pre-supplied context (workflow mode)"** (sent by `/workflow-implement`), the requirements, codebase analysis and architecture were already produced and approved by the workflow plugin (`spec.md`, `codebase-analysis.md`, `plan.md` and, for large features, `architecture.md`). In that case this section **overrides** the rules below that forbid skipping steps:

1. Do **not** interview the user and skip Phase 1 and PHASE CHECKPOINT 1.
2. Read the files listed in the prompt. Do not copy them: write one-line pointers to them in the `.nextjs-dev/` phase files that later steps expect, and run `$SESSION step 3`. When a later step says to insert the full contents of one of those phase files into a subagent prompt, give the subagent the **path** of the supplied file instead and tell it to read that file first (requirements: the story in `plan.md` and the use cases and scenarios it lists in `spec.md`; codebase analysis: `codebase-analysis.md`; architecture: `architecture.md`, or the "Architectural Decisions" section of `spec.md` (older plans: of `plan.md`) when there is no `architecture.md`).
3. Continue at **Phase 2** (implementation), then run the quality phase (tests, verification, review, bounded fix loop) as written. In workflow mode you run unattended inside a subagent: do **not** ask the user anything (`AskUserQuestion`), so PHASE CHECKPOINTS 2 and 3 are not stops (write their summaries into the phase files and your final report instead), and do **not** commit, push or open a PR: in Phase 5, skip the delivery summary and the approval, commit and PR sub-steps: run `$SESSION finish --dest <artifact destination the prompt gives> --only "implementation.md quality.md"`, which moves only those two files and deletes `.nextjs-dev/` (the other phase files and `state.json` are working copies; the orchestrator reads only those two). If you cannot spawn subagents, run each quality step inline, in the same order and with the same instructions.
4. If a required file is missing or contradicts the story, stop and ask instead of guessing.

**External review.** If the prompt also contains a section named **"External review (factory mode)"** (sent by the workflow factory), an independent reviewer and the orchestrator's own test run follow your work. In that case skip this skill's code review: do not spawn the code reviewer, do not write its review file and do not run the review part of the fix loop. Still write the tests, run them and run the verification step, and still fix failed tests and failed verification gates within the bounded fix loop. In the quality summary, where the code review findings would go, write that the code review was left to the external reviewer.

When no such section is present, ignore this one and follow the full flow.

---

## Behavioral rules

1. **Execute steps in order.** Do NOT skip ahead, reorder, or merge steps.
2. **Write output files.** Each step MUST produce its output file in `.nextjs-dev/` before the next step begins. Read from prior step files — do NOT rely on context window memory.
3. **Stop at checkpoints.** When you reach a `PHASE CHECKPOINT`, you MUST stop and wait for explicit user approval (`AskUserQuestion`). Do NOT continue automatically.
4. **Halt on failure.** If any agent errors or a step cannot be completed, STOP immediately and ask the user how to proceed.
5. **Respect scope.** This is a Next.js-focused orchestrator. For a non-Next.js React SPA use `frontend:react-feature-development` instead; for full-stack features spanning a separate backend, use the general `feature-development` command.
6. **Never enter plan mode autonomously.** Do NOT call `EnterPlanMode` — this skill IS the plan. Execute it.
7. **Verified means executed.** Never describe code as built, tested or passing unless a command ran and its result is in a phase file.
8. **Never weaken a check to make it pass.** When a test, lint rule, type check, coverage threshold or gate fails, fix the cause in the code. Do not edit a test to fit a wrong result or loosen an assertion; skip or delete a test (`@Disabled`, `xfail`, `.skip`); add a suppression (`eslint-disable`, `@ts-ignore`, `# noqa`, `@SuppressWarnings`); lower a threshold or narrow what a check covers; or bypass a gate (`-DskipTests`, `--no-verify`). Change a test only when the expected behavior itself changed. If the rule is wrong or the check cannot apply, stop and report it as a blocker with the evidence: the user decides.

---

## Scripts

Two scripts ship in this skill's `scripts/` folder. Resolve them from this skill's base directory and run them from the project root:

- `$SESSION` = `bash <skill base dir>/scripts/feature-session.sh nextjs` is the only writer of `.nextjs-dev/state.json`; never create or edit that file by hand. Commands: `status`, `init "<feature>"`, `archive`, `step <step> [<phase>]`, `done <step>`, `fix-round`, `pause`, `resume`, `finish`.
- `$VERIFY` = `bash <skill base dir>/scripts/verify.sh` runs the quality gates and records their real results (exit codes, test counts, coverage).

---

## Pre-flight Checks

### 1. Check for existing session

Run `$SESSION status`.

- `status=in_progress` or `status=paused`: ask the user (`AskUserQuestion`):

  ```
  Found an in-progress Next.js feature session:
  Feature: [feature from status]
  Current step: [step from status]

  1. Resume from where we left off
  2. Start fresh (archives the existing session to .nextjs-dev/archive/)
  ```

  Resume: run `$SESSION resume` and continue at the reported step, reading the phase files already in `.nextjs-dev/`. Start fresh: run `$SESSION archive`.
- `status=complete`: ask whether to archive it (`$SESSION archive`) and start fresh.

### 2. Initialize state

Run `$SESSION init "$ARGUMENTS"`. It creates `.nextjs-dev/state.json` with the feature, its slug and today's date, which later name the artifact folder.

`$FEATURE` is the full content of `$ARGUMENTS`.

### 3. Find the inputs (not in workflow mode)

Read `references/workflow-inputs.md` and follow it before Phase 1. It asks the user whether documentation already exists (any format), looks for the feature's workflow documents in `.specs/features/`, and, when it finds a plan or a spec, has you proceed as the **Workflow mode** section above describes (skipping the interview and the analysis it already covers) instead of starting from zero. When it finds nothing, go on with Phase 1.

---

## Phase 1: Discovery (Steps 1–2) — Interactive

### Step 1: Requirements Gathering

Gather requirements by asking the user (`AskUserQuestion`). Ask ONE question at a time — do NOT dump all questions at once.

**Questions to ask (in order):**

1. **Feature description**: "Describe the feature, page, or route to be built. What is its purpose and who will use it?"
2. **Routes and components**: "Which routes (App Router segments) or existing components are affected or need to be created?"
3. **Acceptance criteria**: "What are the key acceptance criteria? When is this feature 'done'?"
4. **Design references**: "Are there mockups, Figma files, or design references? If so, share them. If not, should I propose a design approach?"
5. **Data source**: "Does this feature fetch data from an API, database, or CMS? Should it use Server Components / `fetch` with caching, Server Actions for mutations, or a client-side data library (SWR, React Query)? Share any endpoint/data contracts."
6. **Technical constraints**: "Any technical constraints? (e.g., must use specific rendering mode — SSR/SSG/ISR/PPR, existing component library, performance budget, edge vs. node runtime)"

After gathering answers, write:

**Output file:** `.nextjs-dev/requirements.md`

Skeleton: `references/templates.md` → *Requirements*.

Run `$SESSION done 1` and `$SESSION step 2`.

---

### Step 2: Parallel Analysis — Codebase + UX Design

Read `.nextjs-dev/requirements.md`. Then open monitoring panes and launch TWO subagents in parallel in a single response (`Agent`):

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔍 Code Explorer`, `pane-name: 🔍 explorer`, `output-file: .nextjs-dev/analysis.md`
use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🎨 UX Designer`, `pane-name: 🎨 ux`, `output-file: .nextjs-dev/analysis.md`

**2a. Codebase Explorer:**

Prompt: `references/prompt-explorer.md` (replace `$FEATURE`; the agent reads the files itself, do not paste their contents).

**2b. UX Designer:**

Prompt: `references/prompt-ux-designer.md` (replace `$FEATURE`; the agent reads the files itself, do not paste their contents).

After both agents complete, consolidate their outputs into:

**Output file:** `.nextjs-dev/analysis.md`

```markdown
# Codebase & UX Analysis: $FEATURE

## Codebase Findings

[Full output from code explorer — App Router structure, patterns, impact map]

## UX Design Approach

[Full output from UX designer — user flows, route/component hierarchy, state design]
```

Run `$SESSION done 2` and `$SESSION step checkpoint-1`.

---

## PHASE CHECKPOINT 1 — Analysis Review

You MUST stop here. Present a concise summary and ask the user (`AskUserQuestion`):

Use the prompt in `references/checkpoints.md` → *Phase Checkpoint 1*.

Do NOT proceed to Phase 2 until the user selects option 1.
If they select option 2, revise the relevant section of `.nextjs-dev/analysis.md` and re-checkpoint.
If option 3, run `$SESSION pause` and stop.

---

## Phase 2: Next.js Implementation (Step 3)

### Step 3: Implement the Feature

Read `.nextjs-dev/requirements.md` and `.nextjs-dev/analysis.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: ▲ Next.js Developer`, `pane-name: ▲ nextjs`, `output-file: .nextjs-dev/implementation.md`

Then launch the Next.js developer agent.

Prompt: `references/prompt-engineer.md` (replace `$FEATURE`; the agent reads the files itself, do not paste their contents).

Save the agent's summary to:

**Output file:** `.nextjs-dev/implementation.md`

Skeleton: `references/templates.md` → *Implementation summary*.

Run `$SESSION done 3` and `$SESSION step checkpoint-2`.

---

## PHASE CHECKPOINT 2 — Implementation Review

You MUST stop here. Present a summary and ask the user (`AskUserQuestion`):

Use the prompt in `references/checkpoints.md` → *Phase Checkpoint 2*.

Do NOT proceed to Phase 3 until the user selects option 1.

---

## Phase 3: Quality — Testing & Review (Step 4)

### Step 4a + 4b: Tests and Code Review (parallel)

Read `.nextjs-dev/requirements.md`, `.nextjs-dev/analysis.md`, and `.nextjs-dev/implementation.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🧪 Test Automator`, `pane-name: 🧪 tests`, `output-file: .nextjs-dev/tests.md`
use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔎 Code Reviewer`, `pane-name: 🔎 reviewer`, `output-file: .nextjs-dev/review.md`

Launch TWO agents in parallel in a single response:

**4a. Test Automator:**

Prompt: `references/prompt-tester.md` (replace `$FEATURE`; the agent reads the files itself, do not paste their contents).

**4b. Code Reviewer:**

Prompt: `references/prompt-reviewer.md` (replace `$FEATURE`; the agent reads the files itself, do not paste their contents).

After both finish, save their results to `.nextjs-dev/tests.md` and `.nextjs-dev/review.md` (separate files: the two agents run concurrently).

### Step 4c: Verification (after 4a and 4b finish)

Run the gates yourself on the current tree with the verify script; do not delegate and do not infer results:

```bash
$VERIFY --stack nextjs --out .nextjs-dev/verification.md
```

It detects what the project configures (the package manager from the lockfile; the `typecheck` script or `tsc --noEmit`, and the `lint`, `build` and `test` scripts; `npm audit --omit=dev` (or the pnpm/yarn equivalent); the `build` script is the `next build` gate), runs each gate, and writes a table with the command, the result (PASS, FAIL, NOT CONFIGURED, NOT INSTALLED, FINDINGS), the exit code, and the test counts and coverage read from the report files, plus the tail of every failing log. Exit code 1 means a blocking gate failed. Coverage and security findings are informational, not gates; never auto-upgrade dependencies.

If the project has a gate the script does not run (a Makefile target, a custom `check` or `verify` script), run it yourself and append a row with its command and real result.

### Consolidate

Write `.nextjs-dev/quality.md` from the three files:

```markdown
# Quality Report: $FEATURE

## Test Suite            (from 4a: files, coverage areas, what was deliberately not tested)
## Verification Results  (from 4c: build/type-check, lint, tests passed/failed/total, coverage %, security audit)
## Code Review           (from 4b: findings by severity, overall assessment)
## Action Items          (Critical and High findings and failed gates that MUST be fixed before delivery)
```

### Fix loop (bounded)

If there are Critical or High review findings, or failed gates (build, type-check, lint, tests; coverage is informational, not a gate):
1. Run `$SESSION fix-round` first. Exit code 3 means both rounds were already used: do not start another one.
2. Fix them (directly, or with a focused `frontend:frontend-developer` agent).
3. Update `.nextjs-dev/implementation.md` with any additional files changed.
4. Re-run verification (4c) and re-review only the changed files.

Do at most **2 fix rounds**. If problems remain after that, stop and present them at the checkpoint (or in the final report, in workflow mode) instead of looping.

Run `$SESSION done 4` and `$SESSION step checkpoint-3`.

---

## PHASE CHECKPOINT 3 — Quality Review

You MUST stop here. Ask the user (`AskUserQuestion`):

Use the prompt in `references/checkpoints.md` → *Phase Checkpoint 3*.

Do NOT proceed to Phase 4 until the user selects option 1.

---

## Phase 4: Delivery (Step 5)

Read `references/delivery.md` and follow it: generate the summary, ask for approval (never commit before it), commit with explicit file staging (never `git add .`), open a PR only if requested.

---

## Completion

Run `$SESSION finish`. It marks the session complete, moves every `.nextjs-dev/*.md` file and `state.json` to `.specs/features/<date>-<slug>/artifacts/nextjs/` (date and slug fixed at `init`), removes `.nextjs-dev/` and prints the destination as `dest=`. Call that path `$DEST`.

Present the final message:

Final message text: `references/delivery.md` → *Final message*.
