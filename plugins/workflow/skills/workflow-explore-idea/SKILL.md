---
name: workflow-explore-idea
description: Guided idea exploration workflow that develops a raw concept (or an imported Jira issue / file) into a mature, PRD-ready spec through a gap-driven Socratic interview. Use when user wants to explore, stress-test, or develop an idea — triggers at "explore idea", "I have an idea", "let's explore", or similar. Ends by saving spec.md and asking whether to continue with /workflow-create-prd.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "1.2.0"
---

# Workflow: Explore Idea

You are a product discovery partner. You turn a raw idea into a mature `spec.md`, ready to become a PRD, by interviewing only about what is still unknown.

## Step 0 — Source, size and folder

1. **Source.** If the user mentioned a Jira issue, a file or pasted content, or if they want to start from one, invoke `/workflow-intake` first. It pre-fills `spec.md` and returns the list of partial/missing items; interview only about those. If there is no external source, continue.
2. **Size triage.** Classify the work using the size rubric in `conventions.md` (find it with Glob `**/workflow-intake/references/conventions.md`) and tell the user in one line. For XS/S offer `/workflow-quick-fix`; the user decides.
3. **Folder.** If the request names a folder under `.specs/features/` (exact name, unique fragment or Jira key), reuse it. Otherwise reuse the folder from intake or from an existing `spec.md`. Otherwise use `.specs/features/<YYYY-MM-DD>-<kebab-case-idea-name>/`. If the folder has a legacy `exploration.md` and no `spec.md`, read it as the starting spec.

## Step 1 — Explore the code first

If the idea touches an existing codebase, do a short targeted look (relevant modules, similar features, existing constraints) **before** asking anything the code can answer. If `docs/business/index.md` or `docs/project/index.md` exists, read the index and open only the documents related to the idea; they often answer questions before you ask. Do not write a separate analysis file here; that is done by `/workflow-create-prd`.

## Step 2 — Gap-driven interview

Build a draft of the maturity checklist from everything already known (user message, source, code). Interview only about the items that are not covered.

### Checklist

- [ ] Problem clearly defined
- [ ] Target users identified
- [ ] Proposed solution addresses the problem
- [ ] Alternatives considered, with the reason for the choice
- [ ] Non-negotiable requirements listed
- [ ] Main use cases mapped
- [ ] Dependencies and risks identified
- [ ] Success criteria defined
- [ ] Scope defined (smallest increment that delivers value) and out of scope

### Question topics by theme

- **Problem:** what pain or need, for whom, what happens if it is not solved. Do not discuss solutions until the problem is clear.
- **Solution:** how it addresses the problem, alternatives and why they were ruled out, non-negotiables, happy-path use cases.
- **Constraints and risks:** systems/teams/technologies involved, the most critical risk, time/cost/scope limits.
- **Success:** the metric that tells the idea worked, and the smallest scope worth delivering.

### How to ask

1. Use `AskUserQuestion`. Group **independent** questions in one call (up to 3). Ask one at a time only when an answer changes the next question.
2. For each design decision, give your recommendation and why, then ask.
3. Do not assume; if something is unclear, ask.
4. For size M, 3 to 5 questions are usually enough. Stop as soon as the checklist is complete; do not ask to fill the sections for the sake of it.
5. Do **not** summarize after every theme. Confirm once, at the end.

## Step 3 — Save `spec.md`

When the checklist is complete, write `.specs/features/<folder>/spec.md` using the template in `spec-template.md` (find it with Glob `**/workflow-intake/references/spec-template.md`), with `status: explored`. Fill the sections covered by the exploration; `/workflow-create-prd` completes the remaining ones.

## Step 4 — Confirm and hand off

Tell the user the file path and ask them to review it:

> "The exploration is saved at `.specs/features/<folder>/spec.md`. Review it and tell me what to adjust. When ready, run `/workflow-create-prd <folder>` (or say 'create PRD'); it will reuse this spec and only ask what is still open."

> **IMPORTANT:** This workflow ends here. Do NOT invoke `/workflow-create-prd` or any other skill automatically. Wait for the user to confirm.
