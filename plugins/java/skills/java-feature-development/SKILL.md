---
name: java-feature-development
description: Orchestrate end-to-end Java Spring Boot feature development from idea or plan to reviewed, committed code. Use this skill proactively when the user wants to implement a feature, endpoint, service, domain object, or integration in a Spring Boot application — even if they just say "implement this", "add this endpoint", "build this service", "develop this plan", or "create this API". Spawns parallel specialist subagents for codebase exploration, architecture planning, Spring Boot implementation, testing, and code review, then guides the user through approval, commit, and optional PR creation.
license: MIT
metadata:
  author: Wesley Egberto
  version: "2.1.1"
  domain: backend
  triggers: Java, Spring Boot, Spring, feature, implement, build, develop, endpoint, API, service, domain, repository, entity, backend
  role: orchestrator
  scope: implementation
  output-format: code + summary
  related-skills: java-spring-boot-expert, java-spring-boot-testing, java-spring-boot-security, java-spring-boot-verification-loop, java-code-review, java-tools, java-test-log, terminal-monitor
---

# Java Spring Boot Feature Development Orchestrator

## Objective

Orchestrate the complete development of a Java Spring Boot feature — requirements, codebase analysis, architecture, implementation, testing, verification, review and delivery — using specialist subagents, with user approval at each checkpoint.

The prompts for the subagents and the output-file skeletons live in `references/` and are loaded at the step that needs them:

| Step | Reference |
|------|-----------|
| 2 Code Explorer | `references/prompt-explorer.md` |
| 3 Backend Architect | `references/prompt-architect.md` |
| 4 Spring Boot Engineer | `references/prompt-engineer.md` |
| 5a Test Automator | `references/prompt-tester.md` |
| 5b Code Reviewer | `references/prompt-reviewer.md` |
| Output files | `references/templates.md` |

Agents never receive file contents pasted into their prompt. Each prompt lists the `.java-dev/` files to read; the agent reads them itself.

---

## Subagent Team

Before proceeding, inform the user which agents will be used:

```
This skill will coordinate a team of specialist subagents to implement your feature:

  🔍 Code Explorer        — maps the existing codebase, baseline, patterns and impact areas
  🏗️  Backend Architect    — designs the component structure, API, data model, and security
  ☕ Spring Boot Engineer  — implements controller, service, repository, entities, DTOs, and migrations
  🧪 Test Automator       — writes a focused suite: unit tests for pure logic, integration tests per flow (no mocks of internal collaborators)
  🔎 Code Reviewer        — reviews with the java-code-review criteria plus requirements/architecture conformance

Then the build, tests, coverage and security scan are run (java-spring-boot-verification-loop).
Each agent opens in a dedicated terminal pane (tmux or iTerm2) so you can follow progress.

Shall I start the team and begin the feature development workflow?
1. Yes — let's go
2. No — I'll implement manually
```

Present this message to the user and wait for confirmation (`AskUserQuestion`). If the user selects option 2, stop.

---

## Terminal Monitoring

Each agent step MUST open a dedicated terminal pane before launching.

use skill `programming-skills:terminal-monitor` — handles detection (tmux / iTerm2 / none) and pane opening. Call it once per agent with the parameters below.

| Step | `mode` | `label` | `pane-name` | `output-file` |
|------|--------|---------|------------|---------------|
| 2 – Code Explorer | `subagent` | `🔍 Code Explorer` | `🔍 explorer` | `.java-dev/codebase-analysis.md` |
| 3 – Backend Architect | `subagent` | `🏗️ Backend Architect` | `🏗️ architect` | `.java-dev/architecture.md` |
| 4 – Spring Boot Engineer | `subagent` | `☕ Spring Boot Engineer` | `☕ engineer` | `.java-dev/implementation.md` |
| 5a – Test Automator | `subagent` | `🧪 Test Automator` | `🧪 tests` | `.java-dev/tests.md` |
| 5b – Code Reviewer | `subagent` | `🔎 Code Reviewer` | `🔎 reviewer` | `.java-dev/review.md` |

---

## Workflow mode (pre-supplied context)

If the prompt that invoked this skill contains a section named **"Pre-supplied context (workflow mode)"** (sent by `/workflow-implement`), the requirements, codebase analysis and architecture were already produced and approved by the workflow plugin (`spec.md`, `codebase-analysis.md`, `plan.md` and, for large features, `architecture.md`). In that case this section **overrides** the rules below that forbid skipping steps:

1. Do **not** interview the user, and skip Phases 1 to 3 and PHASE CHECKPOINT 1.
2. Read the files listed in the prompt. Do not copy them: write one-line pointers to them in the `.java-dev/` phase files that later steps expect (`requirements.md`, `codebase-analysis.md`, `architecture.md`), and run `$SESSION step 4`.
3. Where an agent prompt says to read a `.java-dev/` phase file, tell the agent to read the **supplied file** instead (requirements: the story in `plan.md` and the use cases and scenarios it lists in `spec.md`; codebase analysis: `codebase-analysis.md`; architecture: `architecture.md`, or the "Architectural Decisions" section of `spec.md` (older plans: of `plan.md`) when there is no `architecture.md`).
4. Continue at **Phase 4** (implementation), then run the quality phase (tests, verification, review, bounded fix loop) as written. In workflow mode you run unattended inside a subagent: do **not** ask the user anything (`AskUserQuestion`), so PHASE CHECKPOINTS 2 and 3 are not stops (write their summaries into the phase files and your final report instead), and do **not** commit, push or open a PR: in Phase 6, skip the delivery summary and the approval, commit and PR sub-steps: run `$SESSION finish --dest <artifact destination the prompt gives> --only "implementation.md quality.md"`, which moves only those two files and deletes `.java-dev/` (the other phase files and `state.json` are working copies; the orchestrator reads only those two). If you cannot spawn subagents, run each quality step inline, in the same order and with the same instructions.
5. If a required file is missing or contradicts the story, stop and ask instead of guessing.

**External review.** If the prompt also contains a section named **"External review (factory mode)"** (sent by the workflow factory), an independent reviewer and the orchestrator's own test run follow your work. In that case skip this skill's code review: do not spawn the code reviewer, do not write its review file and do not run the review part of the fix loop. Still write the tests, run them and run the verification step, and still fix failed tests and failed verification gates within the bounded fix loop. In the quality summary, where the code review findings would go, write that the code review was left to the external reviewer.

When no such section is present, ignore this one and follow the full flow.

---

## Behavioral rules

1. **Execute steps in order.** Do NOT skip ahead, reorder, or merge steps.
2. **Write output files.** Each step MUST produce its output file in `.java-dev/` before the next step begins. Read from prior step files — do NOT rely on context window memory.
3. **Stop at checkpoints.** At a `PHASE CHECKPOINT`, stop and wait for explicit approval (`AskUserQuestion`). Do NOT continue automatically.
4. **Halt on failure.** If any agent errors or a step cannot be completed, STOP and ask the user how to proceed.
5. **Architecture before code.** The architect step MUST complete and be approved before implementation begins.
6. **Never enter plan mode autonomously.** This skill IS the plan. Execute it.
7. **Run tests through `java-test-log`.** Whenever you or a subagent run tests (Phase 4 build checks, Phase 5 tests, the fix loop), use the `java-test-log` skill instead of raw `mvn test` / `gradle test`: it keeps the build log out of the context and prints only the summary and the failed tests.
8. **Verified means executed.** Never describe code as built, tested or passing unless a command ran and its result is in a phase file.

---

## Scripts

Two scripts ship in this skill's `scripts/` folder. Resolve them from this skill's base directory and run them from the project root:

- `$SESSION` = `bash <skill base dir>/scripts/feature-session.sh java` is the only writer of `.java-dev/state.json`; never create or edit that file by hand. Commands: `status`, `init "<feature>"`, `archive`, `step <step> [<phase>]`, `done <step>`, `fix-round`, `pause`, `resume`, `finish`.
- `$VERIFY` = `bash <skill base dir>/scripts/verify.sh` runs the quality gates and records their real results (exit codes, test counts, coverage).

---

## Pre-flight Checks

### 1. Check for existing session

Run `$SESSION status`.

- `status=in_progress` or `status=paused`: ask the user (`AskUserQuestion`):

  ```
  Found an in-progress Java feature session:
  Feature: [feature from status]
  Current step: [step from status]

  1. Resume from where we left off
  2. Start fresh (archives the existing session to .java-dev/archive/)
  ```

  Resume: run `$SESSION resume` and continue at the reported step, reading the phase files already in `.java-dev/`. Start fresh: run `$SESSION archive`.
- `status=complete`: ask whether to archive it (`$SESSION archive`) and start fresh.

### 2. Initialize state

Run `$SESSION init "$ARGUMENTS"`. It creates `.java-dev/state.json` with the feature, its slug and today's date, which later name the artifact folder.

`$FEATURE` is the full content of `$ARGUMENTS`.

### 3. Find the inputs (not in workflow mode)

Read `references/workflow-inputs.md` and follow it before Phase 1. It asks the user whether documentation already exists (any format), looks for the feature's workflow documents in `.specs/features/`, and, when it finds a plan or a spec, has you proceed as the **Workflow mode** section above describes (skipping the interview and the analysis it already covers) instead of starting from zero. When it finds nothing, go on with Phase 1.

---

## Phase 1: Discovery (Step 1) — Interactive

Gather requirements by asking the user (`AskUserQuestion`), ONE question at a time, in this order:

1. **Feature description**: purpose and business domain.
2. **API contract**: HTTP methods, paths, request/response payloads; share any OpenAPI spec.
3. **Acceptance criteria**: when is the feature "done"?
4. **Data and persistence**: new entities or extensions of existing ones; schema or relationships.
5. **Integrations**: external services, queues, other microservices and their contracts.
6. **Non-functional requirements**: latency, throughput, security rules, multi-tenancy, audit, transaction boundaries.
7. **Out of scope**: what is explicitly excluded.

Write `.java-dev/requirements.md` using the skeleton in `references/templates.md`.
Run `$SESSION done 1` and `$SESSION step 2`.

---

## Phase 2: Codebase Analysis (Step 2)

Open the Code Explorer pane (`terminal-monitor`), then launch the agent with the prompt in `references/prompt-explorer.md`.

Save the output to `.java-dev/codebase-analysis.md`. Its first section is the project **baseline** (Boot/Java versions, build tool, web stack, persistence); later steps rely on it.

Run `$SESSION done 2` and `$SESSION step 3`.

---

## Phase 3: Architecture Planning (Step 3)

Open the Backend Architect pane, then launch the agent with the prompt in `references/prompt-architect.md`.

Save the output to `.java-dev/architecture.md`.
Run `$SESSION done 3` and `$SESSION step checkpoint-1`.

---

## PHASE CHECKPOINT 1 — Architecture Review

Stop and ask the user (`AskUserQuestion`):

```
Architecture design complete. Review .java-dev/architecture.md for full details.

Baseline: [Boot/Java versions, stack]
Components: [controller/service/repository names]
Data model: [new entities/tables and migrations]
API: [new endpoints]
Security: [auth requirements summary]

1. Approve — proceed to implementation
2. Request changes — tell me what to adjust
3. Pause — save progress and stop here
```

Proceed only on option 1. On option 2, revise `architecture.md` and re-checkpoint. On option 3, run `$SESSION pause` and stop.

---

## Phase 4: Spring Boot Implementation (Step 4)

Open the Spring Boot Engineer pane, then launch the agent with the prompt in `references/prompt-engineer.md`.

Save the agent's summary to `.java-dev/implementation.md` (skeleton in `references/templates.md`).
Run `$SESSION done 4` and `$SESSION step checkpoint-2`.

---

## PHASE CHECKPOINT 2 — Implementation Review

Stop and ask the user (`AskUserQuestion`):

```
Implementation complete. Review .java-dev/implementation.md for full details.

Files created: [count] | Files modified: [count]
Key changes: [2-3 bullets]
Migrations: [list, or "None"]
Build/test run by the engineer: [command and result]

1. Approve — proceed to testing, verification and code review
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Proceed to Phase 5 only on option 1.

---

## Phase 5: Quality — Testing, Review and Verification (Step 5)

### 5a + 5b: tests and review in parallel

Open the Test Automator and Code Reviewer panes, then launch BOTH agents in a single response, with the prompts in `references/prompt-tester.md` and `references/prompt-reviewer.md`.

Save the results to `.java-dev/tests.md` and `.java-dev/review.md` (separate files — the two agents run concurrently).

### 5c: verification (after 5a and 5b finish)

Run the gates yourself on the current tree with the verify script; do not delegate and do not infer results:

```bash
$VERIFY --stack java --out .java-dev/verification.md
```

It detects what the project configures (the Maven or Gradle wrapper: build, Checkstyle/PMD/SpotBugs when configured, tests with JaCoCo coverage, OWASP Dependency-Check when configured), runs each gate, and writes a table with the command, the result (PASS, FAIL, NOT CONFIGURED, NOT INSTALLED, FINDINGS), the exit code, and the test counts and coverage read from the report files, plus the tail of every failing log. Exit code 1 means a blocking gate failed. Coverage and security findings are informational, not gates; never auto-upgrade dependencies.

If the project has a gate the script does not run (a Makefile target, a custom `check` or `verify` script), run it yourself and append a row with its command and real result.

Then run the check the script does not cover, from the `java-spring-boot-verification-loop` skill: the diff review (Phase 6). Append its result to the same file. The script already runs the secrets scan of `src/` (gate `secrets`).

### Consolidate

Write `.java-dev/quality.md` from 05a, 05b and 05c (skeleton in `references/templates.md`).

### Fix loop (bounded)

If there are Critical or High review findings, or failed verification gates (coverage is informational, not a gate):

1. Run `$SESSION fix-round` first. Exit code 3 means both rounds were already used: do not start another one.
2. Fix them (directly, or with a focused `java:java-developer` agent).
3. Update `.java-dev/implementation.md` with any additional files changed.
4. Re-run verification (5c) and re-review only the changed files.

Do at most **2 fix rounds**. If problems remain after that, stop and present them at the checkpoint instead of looping.

Run `$SESSION done 5` and `$SESSION step checkpoint-3`.

---

## PHASE CHECKPOINT 3 — Quality Review

Stop and ask the user (`AskUserQuestion`):

```
Testing, verification and review complete. Review .java-dev/quality.md for full details.

Build: [PASS/FAIL] | Static analysis: [PASS/FAIL]
Tests: [passed]/[total] | Coverage (new code): [%]
Security scan: [N CVE findings]
Code review: [Critical] Critical | [High] High | [Medium] Medium
Overall assessment: [Approved / Approved with minor fixes / Requires changes]
Fix rounds used: [0-2]  Unresolved items: [list, or "None"]

1. Approve — proceed to final delivery
2. Request changes — tell me what to fix
3. Pause — save progress and stop here
```

Proceed to Phase 6 only on option 1.

---

## Phase 6: Delivery (Step 6)

### 6a. Final summary

Read all `.java-dev/*.md` files and write `.java-dev/summary.md` (skeleton in `references/templates.md`).

Present the summary and ask the user (`AskUserQuestion`):

```
Feature implementation is complete. Here's what was built:

[Paste "What Was Built", "API Surface" and "Points of Attention" inline]

Please review the code, and manually verify using the steps in .java-dev/summary.md.

1. Approve — commit the changes
2. Request changes — tell me what to fix
3. Abort — discard the changes made for this feature
```

- If they request changes, implement them and return to this checkpoint.
- **Abort is destructive.** Before touching anything, list the files that would be removed (created files) or restored (modified files), based on `implementation.md` and `tests.md`, and ask for explicit confirmation. Discard only those files. Never discard anything else.

### 6b. Commit

Once the user approves:

1. Run `git status` to confirm the changed files match the implementation summary.
2. Stage the implementation and test files explicitly (do NOT use `git add .`).
3. Check recent `git log` to match the project's commit message convention, then commit:

```
feat(<domain>): <brief description of the feature>

- <key change 1>
- <key change 2>
- Add database migration: <migration file name>
```

Append the attribution trailer your environment specifies for commits, if any.

4. Confirm the commit succeeded with `git status`.

Then ask the user (`AskUserQuestion`):

```
Changes committed.

Branch: [current branch]
Commit: [hash and message]

Would you like to open a Pull Request?

1. Yes — create a PR now
2. No — I'll open the PR manually later
```

### 6c. Pull Request (if requested)

Create the PR with `gh pr create`:

- **Title**: `feat(<domain>): <feature name>` (under 70 characters)
- **Body**: What Was Built, API Surface, files changed, how to test manually, and Points of Attention from `summary.md`. Append the attribution your environment specifies for PRs, if any.

Return the PR URL.

---

## Completion

Run `$SESSION finish`. It marks the session complete, moves every `.java-dev/*.md` file and `state.json` to `.specs/features/<date>-<slug>/artifacts/java/` (date and slug fixed at `init`), removes `.java-dev/` and prints the destination as `dest=`. Call that path `$DEST`.

Present the final message:

```
Java Spring Boot feature development complete: $FEATURE

Artifacts saved to $DEST/:
- requirements.md, codebase-analysis.md, architecture.md
- implementation.md
- tests.md, review.md, verification.md, quality.md
- summary.md

Next steps (if any):
[Deferred items from "Points of Attention"]
```
