---
name: react-feature-development
description: Orchestrate end-to-end React feature development from idea or plan to reviewed, committed code. Use this skill proactively when the user wants to implement a feature, page, component, or UI flow in a React application — even if they just say "implement this", "build this", "add this to the app", "develop this plan", or "create this screen". Spawns parallel specialist subagents for codebase exploration, UX design, React implementation, testing, and code review, then guides the user through approval, commit, and optional PR creation.
license: MIT
metadata:
  author: Wesley Egberto
  version: "1.2.1"
  domain: frontend
  triggers: React, feature, implement, build, develop, plan, component, page, UI, screen, interface, frontend
  role: orchestrator
  scope: implementation
  output-format: code + summary
  related-skills: react-expert, react-patterns, react-state-management, frontend-design, e2e-testing-patterns, terminal-monitor
---

# React Feature Development Orchestrator

## Objective

Orchestrate the complete development of a React feature — from requirements through implementation, testing, review, and delivery. Uses specialized subagents running in parallel where possible to accelerate the workflow without sacrificing quality.

---

## Subagent Team

This skill **starts a team of specialist subagents** to parallelize and accelerate the implementation. Before proceeding, inform the user which agents will be used:

```
This skill will coordinate a team of specialist subagents to implement your feature:

  🔍 Code Explorer      — maps the existing codebase, patterns, and impact areas
  🎨 UX Designer        — designs user flows, component hierarchy, and interaction states
  ⚛️  React Developer    — implements components, hooks, services, and routing
  🧪 Test Automator     — writes a focused suite: logic unit tests, behavior-level component/flow tests, no mocks of internal collaborators
  🔎 Code Reviewer      — reviews for correctness, performance, security, and consistency

Agents run in parallel where possible to save time. After tests and review, the build, lint, tests with coverage and dependency audit are run and recorded.
Each agent will open in a dedicated terminal pane (tmux or iTerm2) so you can follow progress in real time.

Shall I start the team and begin the feature development workflow?
1. Yes — let's go
2. No — I'll implement manually
```

Use `AskUserQuestion` to present this message and wait for confirmation before continuing.
If the user selects option 2, stop and let them proceed on their own.

---

## Terminal Monitoring

Each agent step MUST open a dedicated terminal pane before launching so the user can follow progress in real time.

use skill `programming-skills:terminal-monitor` — handles detection (tmux / iTerm2 / none) and pane opening. Call it once per agent with the parameters below.

### Pane parameters per step

| Step | `mode` | `label` | `pane-name` | `output-file` |
|------|--------|---------|------------|---------------|
| 2a – Code Explorer | `subagent` | `🔍 Code Explorer` | `🔍 explorer` | `.react-dev/analysis.md` |
| 2b – UX Designer | `subagent` | `🎨 UX Designer` | `🎨 ux` | `.react-dev/analysis.md` |
| 3 – React Developer | `subagent` | `⚛️ React Developer` | `⚛️ react` | `.react-dev/implementation.md` |
| 4a – Test Automator | `subagent` | `🧪 Test Automator` | `🧪 tests` | `.react-dev/tests.md` |
| 4b – Code Reviewer | `subagent` | `🔎 Code Reviewer` | `🔎 reviewer` | `.react-dev/review.md` |

---

## Workflow mode (pre-supplied context)

If the prompt that invoked this skill contains a section named **"Pre-supplied context (workflow mode)"** (sent by `/workflow-implement`), the requirements, codebase analysis and architecture were already produced and approved by the workflow plugin (`spec.md`, `codebase-analysis.md`, `plan.md` and, for large features, `architecture.md`). In that case this section **overrides** the rules below that forbid skipping steps:

1. Do **not** interview the user and skip Phase 1 and PHASE CHECKPOINT 1.
2. Read the files listed in the prompt. Do not copy them: write one-line pointers to them in the `.react-dev/` phase files that later steps expect, and set `state.json` to the implementation step. When a later step says to insert the full contents of one of those phase files into a subagent prompt, give the subagent the **path** of the supplied file instead and tell it to read that file first (requirements: the story in `plan.md` and the use cases and scenarios it lists in `spec.md`; codebase analysis: `codebase-analysis.md`; architecture: `architecture.md`, or the "Architectural Decisions" section of `spec.md` (older plans: of `plan.md`) when there is no `architecture.md`).
3. Continue at **Phase 2** (implementation), then run the quality phase (tests, verification, review, bounded fix loop) as written. In workflow mode you run unattended inside a subagent: do **not** call `AskUserQuestion`, so PHASE CHECKPOINTS 2 and 3 are not stops (write their summaries into the phase files and your final report instead), and do **not** commit, push or open a PR: in Phase 5, skip the delivery summary and the approval, commit and PR sub-steps: move only `implementation.md` and `quality.md` to the artifact destination the prompt gives, then delete `.react-dev/` (the other phase files and `state.json` are working copies; the orchestrator reads only those two). If you cannot spawn subagents, run each quality step inline, in the same order and with the same instructions.
4. If a required file is missing or contradicts the story, stop and ask instead of guessing.

**External review.** If the prompt also contains a section named **"External review (factory mode)"** (sent by the workflow factory), an independent reviewer and the orchestrator's own test run follow your work. In that case skip this skill's code review: do not spawn the code reviewer, do not write its review file and do not run the review part of the fix loop. Still write the tests, run them and run the verification step, and still fix failed tests and failed verification gates within the bounded fix loop. In the quality summary, where the code review findings would go, write that the code review was left to the external reviewer.

When no such section is present, ignore this one and follow the full flow.

---

## CRITICAL BEHAVIORAL RULES

Follow these rules exactly. Violating any of them is a failure.

1. **Execute steps in order.** Do NOT skip ahead, reorder, or merge steps.
2. **Write output files.** Each step MUST produce its output file in `.react-dev/` before the next step begins. Read from prior step files — do NOT rely on context window memory.
3. **Stop at checkpoints.** When you reach a `PHASE CHECKPOINT`, you MUST stop and wait for explicit user approval using `AskUserQuestion`. Do NOT continue automatically.
4. **Halt on failure.** If any agent errors or a step cannot be completed, STOP immediately and ask the user how to proceed.
5. **Respect scope.** This is a React/frontend-focused orchestrator. For full-stack features, use the general `feature-development` command instead.
6. **Never enter plan mode autonomously.** Do NOT call `EnterPlanMode` — this skill IS the plan. Execute it.
7. **Verified means executed.** Never describe code as built, tested or passing unless a command ran and its result is in a phase file.

---

## Pre-flight Checks

### 1. Check for existing session

Check if `.react-dev/state.json` exists:

- If `status` is `"in_progress"`: Read it and ask the user via `AskUserQuestion`:

  ```
  Found an in-progress React feature session:
  Feature: [name from state]
  Current step: [step from state]

  1. Resume from where we left off
  2. Start fresh (archives existing session to .react-dev/archive/)
  ```

- If `status` is `"complete"`: Ask whether to archive and start fresh.

### 2. Initialize state

Create `.react-dev/` directory and `state.json`:

```json
{
  "feature": "$ARGUMENTS",
  "status": "in_progress",
  "current_step": 1,
  "current_phase": 1,
  "completed_steps": [],
  "files_created": [],
  "started_at": "ISO_TIMESTAMP",
  "last_updated": "ISO_TIMESTAMP"
}
```

The feature description (`$FEATURE`) is the full content of `$ARGUMENTS`.

---

## Phase 1: Discovery (Steps 1–2) — Interactive

### Step 1: Requirements Gathering

Gather requirements through interactive Q&A using `AskUserQuestion`. Ask ONE question at a time — do NOT dump all questions at once.

**Questions to ask (in order):**

1. **Feature description**: "Describe the feature, page, or component to be built. What is its purpose and who will use it?"
2. **Screens and components**: "Which existing screens or components are affected or need to be created?"
3. **Acceptance criteria**: "What are the key acceptance criteria? When is this feature 'done'?"
4. **Design references**: "Are there mockups, Figma files, or design references? If so, share them. If not, should I propose a design approach?"
5. **API / data contracts**: "Does this feature consume APIs or backend data? If so, what are the endpoints or data shapes? (Share contracts if available)"
6. **Technical constraints**: "Any technical constraints? (e.g., must use specific state management, library version, existing component library, performance budget)"

After gathering answers, write:

**Output file:** `.react-dev/requirements.md`

```markdown
# Requirements: $FEATURE

## Feature Description

[From Q1]

## Screens and Components Affected

[From Q2]

## Acceptance Criteria

- [ ] [Criterion 1]
- [ ] [Criterion 2]

## Design References

[From Q4 — mockup links, descriptions, or "design to be proposed"]

## API / Data Contracts

[From Q5 — endpoints, request/response shapes, or "no external API"]

## Technical Constraints

[From Q6]
```

Update `state.json`: set `current_step` to 2, add `"requirements.md"` to `files_created`.

---

### Step 2: Parallel Analysis — Codebase + UX Design

Read `.react-dev/requirements.md`. Then open monitoring panes and launch TWO agents in parallel in a single response using the `Agent` tool:

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔍 Code Explorer`, `pane-name: 🔍 explorer`, `output-file: .react-dev/analysis.md`
use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🎨 UX Designer`, `pane-name: 🎨 ux`, `output-file: .react-dev/analysis.md`

**2a. Codebase Explorer:**

```
Agent:
  subagent_type: "programming-skills:code-explorer"
  description: "Explore React codebase for $FEATURE"
  prompt: |
    You are a codebase explorer. Analyze the React project to map the existing patterns
    and identify what needs to change to implement this feature.

    ## Feature Requirements
    (Read `.react-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## What to explore and document:
    1. **Project structure**: Folder layout, where components, pages, hooks, stores, services live.
    2. **Component patterns**: How existing components are structured (file naming, prop types, exports).
    3. **State management**: What library is used (Redux, Zustand, Context, etc.) and how stores/slices are organized.
    4. **Routing**: How routes are defined and how new routes should be added.
    5. **API integration**: How API calls are made (axios, fetch, react-query, SWR, etc.) and where service files live.
    6. **Styling approach**: CSS modules, Tailwind, styled-components, or other — with examples.
    7. **Testing patterns**: Existing test setup, libraries used (Jest, Vitest, RTL, Playwright), and test file conventions.
    8. **Impact map**: List the specific files/directories that will likely be created or modified for this feature, with a brief reason for each.

    Write your findings as a structured markdown document with clear headings.
    Focus on what a developer needs to know to implement this feature consistently with the existing codebase.
```

**2b. UX Designer:**

```
Agent:
  subagent_type: "frontend:ui-ux-designer"
  description: "Design UX approach for $FEATURE"
  prompt: |
    You are a UX designer specializing in React applications.
    Analyze the feature requirements and propose a detailed UX/UI design approach.

    ## Feature Requirements
    (Read `.react-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Your deliverables:
    1. **User flows**: Step-by-step interaction flow from the user's perspective. Use a simple numbered or flowchart-style format.
    2. **Component hierarchy**: Propose the component tree for new screens/components (parent → child relationships).
    3. **State and interaction design**: Identify loading states, empty states, error states, and optimistic updates needed.
    4. **Accessibility considerations**: Key ARIA roles, keyboard navigation requirements, focus management.
    5. **Responsive behavior**: How the UI should adapt across breakpoints (if applicable).
    6. **Design decisions**: Explain key UI/UX choices and trade-offs.

    If design references were provided in the requirements, use them as the primary source.
    If no references exist, propose a design that is consistent with a modern React application.

    Write your findings as a structured markdown document.
    Use the `Skill` tool with skill name "frontend:frontend-design" to guide your aesthetic and UX decisions.
```

After both agents complete, consolidate their outputs into:

**Output file:** `.react-dev/analysis.md`

```markdown
# Codebase & UX Analysis: $FEATURE

## Codebase Findings

[Full output from code explorer — project structure, patterns, impact map]

## UX Design Approach

[Full output from UX designer — user flows, component hierarchy, state design]
```

Update `state.json`: set `current_step` to `"checkpoint-1"`, add step 2 to `completed_steps`.

---

## PHASE CHECKPOINT 1 — Analysis Review

You MUST stop here. Present a concise summary and ask via `AskUserQuestion`:

```
Analysis complete. Review .react-dev/analysis.md for full details.

Codebase summary: [2-3 bullet points from explorer — key patterns and impact map]
UX design summary: [2-3 bullet points from designer — user flows and component hierarchy]

1. Approve — proceed to implementation
2. Request changes — tell me what to adjust
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 2 until the user selects option 1.
If they select option 2, revise the relevant section of `.react-dev/analysis.md` and re-checkpoint.
If option 3, update `state.json` status to `"paused"` and stop.

---

## Phase 2: React Implementation (Step 3)

### Step 3: Implement the Feature

Read `.react-dev/requirements.md` and `.react-dev/analysis.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: ⚛️ React Developer`, `pane-name: ⚛️ react`, `output-file: .react-dev/implementation.md`

Then launch the React developer agent:

```
Agent:
  subagent_type: "frontend:react-developer"
  description: "Implement React feature: $FEATURE"
  prompt: |
    You are a senior React developer. Implement this feature based on the approved
    requirements and analysis.

    ## Feature Requirements
    (Read `.react-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Codebase & UX Analysis
    (Read `.react-dev/analysis.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Implementation Instructions
    1. Follow the component hierarchy and user flows from the UX analysis exactly.
    2. Match the existing code patterns documented in the codebase analysis — naming conventions,
       file structure, state management approach, API integration style, and styling method.
    3. Implement all required states: loading, empty, error, success, and any optimistic updates.
    4. Add accessibility: semantic HTML, ARIA labels where needed, keyboard navigation.
    5. Keep components focused and composable — avoid monolithic components.
    6. Add inline comments only where logic is non-obvious.
    7. Do NOT introduce new libraries unless clearly necessary and not already available in the project.

    Use the `Skill` tool with the following skills as needed:
    - "frontend:react-expert" — for React 19+ patterns, hooks, Server Components
    - "frontend:react-patterns" — for reusable component patterns
    - "frontend:react-state-management" — for state management decisions

    Write all code files directly to the project directory.
    After implementation, report a complete summary as a markdown document listing:
    - Every file created or modified (with path and brief description of changes)
    - Key implementation decisions and patterns used
    - Any deviations from the analysis and why
```

Save the agent's summary to:

**Output file:** `.react-dev/implementation.md`

```markdown
# Implementation Summary: $FEATURE

## Files Created

- `src/components/FeatureName/FeatureName.tsx`: [description]
- `src/components/FeatureName/FeatureName.module.css`: [description]
- `src/hooks/useFeatureName.ts`: [description]
- `src/services/featureNameService.ts`: [description]

## Files Modified

- `src/routes/index.tsx`: Added route for new feature page.
- `src/store/featureSlice.ts`: Added state slice for feature data.

## Key Decisions

- [Decision 1 and rationale]
- [Decision 2 and rationale]

## Deviations from Analysis

- [Any deviations and why — or "None"]
```

Update `state.json`: set `current_step` to `"checkpoint-2"`, add step 3 to `completed_steps`.

---

## PHASE CHECKPOINT 2 — Implementation Review

You MUST stop here. Present a summary and ask via `AskUserQuestion`:

```
Implementation complete. Review .react-dev/implementation.md for full details.

Files created: [count] | Files modified: [count]
Key changes: [2-3 bullet points of most important changes]

1. Approve — proceed to testing and code review
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 3 until the user selects option 1.

---

## Phase 3: Quality — Testing & Review (Step 4)

### Step 4a + 4b: Tests and Code Review (parallel)

Read `.react-dev/requirements.md`, `.react-dev/analysis.md`, and `.react-dev/implementation.md`.

use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🧪 Test Automator`, `pane-name: 🧪 tests`, `output-file: .react-dev/tests.md`
use skill `programming-skills:terminal-monitor` with: `mode: subagent`, `label: 🔎 Code Reviewer`, `pane-name: 🔎 reviewer`, `output-file: .react-dev/review.md`

Launch TWO agents in parallel in a single response:

**4a. Test Automator:**

```
Agent:
  subagent_type: "programming-skills:test-automator"
  description: "Create test suite for $FEATURE"
  prompt: |
    You are a frontend test engineer. Write a focused test suite for this
    React feature.

    ## Read first
    - The testing skill(s) listed below (their rules override any default habit)
    - `.react-dev/requirements.md`, `.react-dev/implementation.md` (supplied equivalents in workflow mode)
    - `.react-dev/analysis.md` (existing test infrastructure and patterns)

    ## Goal
    Write the SMALLEST test suite that would catch a real regression in this feature.
    Fewer, higher-value tests beat exhaustive ones. Coverage is NOT a goal.

    ## Before writing anything
    1. List existing tests, render helpers, MSW/fetch mocks, fixtures and E2E specs.
       REUSE them; do not create parallel infrastructure.
    2. Extend existing test files that already cover the touched screens/flows instead of
       adding new ones.

    ## What to write
    - Logic (custom hooks with logic, reducers, utilities, validators):
      plain unit test, one per business rule/boundary. Parameterized: at most 8 rows.
    - Components: React Testing Library, through what the user sees and does. One test per
      distinct behavior (main interaction; loading/error/empty states only when the
      component implements them with logic). Query by role/label, not by test id or
      class. Mock only the network boundary (MSW or the fetch/API client); never mock
      child components or internal hooks.
    - Flows: one integration test per user flow in the requirements, rendering the real
      component tree with only the network boundary faked.
    - E2E: at most ONE test for the primary happy path, and only if the project already
      has an E2E framework; do not duplicate what the integration test covers.

    ## Do NOT write tests for
    Styling/classNames, markup snapshots, prop pass-through, trivial wrappers and
    presentational components without behavior, constants, types, framework behavior
    .

    ## Budget
    - Trivial feature: a handful of tests total.
    - One test file per component/hook; no *-edge-cases sibling files.
    - Before finishing, name the real bug each test would catch; delete the ones you
      cannot justify and the ones duplicating another test's scenario.

    ## Run
    Run the tests you wrote and fix failures that come from the tests themselves. If a
    failure points to a bug in the implementation, do not change production code: report it.

    Use the `Skill` tool with "frontend:e2e-testing-patterns" for E2E test guidance.

    Write all test files directly to the project directory.
    Report: test files created (each with its test count), what each covers, what you deliberately did NOT test and why, the test command and its result.
```

**4b. Code Reviewer:**

```
Agent:
  subagent_type: "programming-skills:code-reviewer"
  description: "Code review for $FEATURE"
  prompt: |
    You are a senior React code reviewer. Perform a thorough review of this
    feature implementation.

    ## Requirements
    (Read `.react-dev/requirements.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Codebase Patterns (for consistency check)
    (Read the "Codebase Findings" section of `.react-dev/analysis.md` yourself.)

    ## Implementation Summary
    (Read `.react-dev/implementation.md` yourself; its content is not pasted here. In workflow mode read the supplied equivalent.)

    ## Review Dimensions
    Review ALL of these dimensions. For each finding, include severity
    (Critical, High, Medium, Low), the affected file:line if known, and a specific fix recommendation.

    1. **Correctness**: Logic errors, off-by-one bugs, incorrect API usage, missing null checks.
    2. **React patterns**: Correct hook usage, unnecessary re-renders, missing dependencies in useEffect/useCallback/useMemo, key props in lists.
    3. **Code consistency**: Does the code match existing patterns documented in the codebase analysis?
    4. **Accessibility**: Missing ARIA attributes, keyboard navigation issues, insufficient color contrast descriptions.
    5. **Performance**: Unnecessary re-renders, missing memoization, large bundle additions, unoptimized images.
    6. **Security**: XSS vectors (dangerouslySetInnerHTML), unvalidated user input rendered to DOM, sensitive data in state.
    7. **Maintainability**: Overly complex components, missing error boundaries, hardcoded values that should be constants.

    Format your findings as a structured markdown list:
    ```
    - **Severity**: High
      **File**: `src/components/Feature/Feature.tsx:42`
      **Finding**: useEffect missing dependency causing stale closure.
      **Fix**: Add `userId` to the dependency array.
    ```

    Provide an overall assessment: Approved / Approved with minor fixes / Requires changes.
```

After both finish, save their results to `.react-dev/tests.md` and `.react-dev/review.md` (separate files: the two agents run concurrently).

### Step 4c: Verification (after 4a and 4b finish)

Run the gates yourself on the current tree; do not delegate and do not infer results. Use the project's own scripts (`package.json` / `pyproject.toml` / Makefile); a gate that is not configured is recorded as "not configured", not as passed.

- Type check: `npx tsc --noEmit` (TypeScript projects).
- Lint: the project's `lint` script, if configured.
- Build: the project's `build` script.
- Tests with coverage: the project's test script (e.g. `npm test -- --coverage`); record passed/failed/total and coverage of the new code (informational, not a gate).
- Security: `npm audit --omit=dev` (record findings; do not auto-upgrade).

Save the commands, pass/fail, test counts, coverage % and findings to `.react-dev/verification.md`.

### Consolidate

Write `.react-dev/quality.md` from the three files:

```markdown
# Quality Report: $FEATURE

## Test Suite            (from 4a: files, coverage areas, what was deliberately not tested)
## Verification Results  (from 4c: build/type-check, lint, tests passed/failed/total, coverage %, security audit)
## Code Review           (from 4b: findings by severity, overall assessment)
## Action Items          (Critical and High findings and failed gates that MUST be fixed before delivery)
```

### Fix loop (bounded)

If there are Critical or High review findings, or failed gates (build, type-check, lint, tests; coverage is informational, not a gate):
1. Fix them (directly, or with a focused `frontend:react-developer` agent).
2. Update `.react-dev/implementation.md` with any additional files changed.
3. Re-run verification (4c) and re-review only the changed files.
4. Increment `fix_rounds` in `state.json`.

Do at most **2 fix rounds**. If problems remain after that, stop and present them at the checkpoint (or in the final report, in workflow mode) instead of looping.

Update `state.json`: set `current_step` to `"checkpoint-3"`, add step 4 to `completed_steps`.

---

## PHASE CHECKPOINT 3 — Quality Review

You MUST stop here. Ask via `AskUserQuestion`:

```
Testing and code review complete. Review .react-dev/quality.md for full details.

Build/type-check: [PASS/FAIL/not configured] | Lint: [PASS/FAIL/not configured]
Tests: [passed]/[total] | Coverage (new code): [%]
Security audit: [N findings]
Code review: [count Critical] Critical | [count High] High | [count Medium] Medium findings
Overall assessment: [Approved / Approved with minor fixes / Requires changes]

Fix rounds used: [0-2]  Unresolved items: [list, or "None"]

1. Approve — proceed to final delivery
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Do NOT proceed to Phase 4 until the user selects option 1.

---

## Phase 4: Delivery (Step 5)

### Step 5: Summary, Review, and Commit

#### 5a. Generate Final Summary

Read all `.react-dev/*.md` files and write:

**Output file:** `.react-dev/summary.md`

```markdown
# Feature Delivery Summary: $FEATURE

## What Was Built

[2-4 sentence description of the feature and its purpose]

## Files Created

[Complete list from implementation.md + quality.md test files]

## Files Modified

[Complete list of modified files]

## Quality Assurance

- Tests: [list of test files and what they cover]
- Code review assessment: [overall assessment]
- Issues resolved: [list of Critical/High findings addressed, or "None found"]

## Points of Attention

[List any Medium/Low review findings NOT fixed — explain why deferred and recommended follow-up]
[List any known limitations or TODOs left in the code]
[Any areas where the implementation deviates from requirements and why]

## Impact Map

[From codebase analysis — which parts of the app were touched and how they interact]

## How to Test Manually

1. [Step 1 to verify the feature works end-to-end]
2. [Step 2]
3. [Step 3 — edge cases to check]
```

Present the summary to the user and then ask via `AskUserQuestion`:

```
Feature implementation is complete. Here's what was built:

[Paste the "What Was Built" and "Points of Attention" sections inline]

Please:
1. Review the code in the files listed above
2. Run the test suite: [insert the project's test command, e.g., `npm test`]
3. Perform manual verification using the steps in .react-dev/summary.md

When you're ready:
1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard all changes
```

Wait for user response. If they request changes, implement them and return to this checkpoint.

#### 5b. Commit

Once the user approves, perform the commit:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage all implementation and test files (be explicit — do NOT use `git add .`).
3. Create a commit with a descriptive message following the project's commit convention (check recent `git log` to match the style):

```
feat(react): [brief description of the feature]

- [Key change 1]
- [Key change 2]
- [Key change 3]

Co-Authored-By: Claude Code
```

4. Confirm the commit succeeded with `git status`.

Then ask via `AskUserQuestion`:

```
Changes committed successfully.

Branch: [current branch name]
Commit: [commit hash and message]

Would you like to open a Pull Request?

1. Yes — create a PR now
2. No — I'll open the PR manually later
```

#### 5c. Pull Request (if requested)

If the user says yes, create the PR using `gh pr create`:

- **Title**: `feat: [feature name]` (short, under 70 characters)
- **Body**: Include What Was Built, files changed, how to test manually, and the points of attention from `.react-dev/summary.md`

Return the PR URL to the user.

---

## Completion

Update `state.json`:

```json
{
  "status": "complete",
  "last_updated": "ISO_TIMESTAMP"
}
```

#### Move artifacts to feature docs folder

Derive the feature folder name from `$FEATURE`: lowercase, spaces replaced by hyphens, special characters removed (e.g., `"User Profile Page"` → `user-profile-page`). Call this `$FEATURE_SLUG`. Also capture today's date as `$DATE` (format `YYYY-MM-DD`).

Create the destination directory and move all generated files:

```bash
DATE=$(date +%Y-%m-%d)
mkdir -p .specs/features/$DATE-$FEATURE_SLUG/artifacts/react
mv .react-dev/requirements.md    .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/analysis.md        .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/implementation.md  .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/quality.md         .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/tests.md         .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/review.md         .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/verification.md         .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/summary.md         .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
mv .react-dev/state.json            .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/
```

After moving, remove the now-empty `.react-dev/` directory:

```bash
rmdir .react-dev
```

Present the final message:

```
React feature development complete: $FEATURE

Artifacts saved to .specs/features/$DATE-$FEATURE_SLUG/artifacts/react/:
- requirements.md    — Requirements
- analysis.md        — Codebase & UX analysis
- implementation.md  — Implementation summary
- quality.md         — Tests & code review
- tests.md, review.md, verification.md — Quality detail
- summary.md         — Final delivery summary

Next steps (if any):
[List any deferred items from points of attention]
```
