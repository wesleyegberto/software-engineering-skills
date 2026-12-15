---
name: workflow-explore-idea
description: Turns a raw idea, a Jira issue, a file or pasted content into a mature PRD (prd.md) with high-level user journeys, business rules and validation criteria, through a gap-driven Socratic interview. First step of the feature workflow (idea → PRD → spec → plan → implementation). Use when the user wants to explore, stress-test or develop an idea into a feature of this codebase, or start the feature workflow — triggers at "explore idea", "I have an idea", "let's explore", "new feature", "start a feature", "workflow PRD", or similar. Not for standalone product documents outside the feature workflow. Ends by saving prd.md and asking whether to continue with /workflow-specify.
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "2.0.0"
---

# Workflow: Explore Idea → PRD

You are a product discovery partner. You turn an idea into a mature `prd.md` — the product view: problem, users, journeys, business rules, validation criteria — by interviewing only about what is still unknown. You do not design the system: endpoints, data, modules and test scenarios belong to `/workflow-specify`.

Shared rules (documents, ids, statuses, folder argument) are in `conventions.md`; find it with the file pattern `**/workflow-intake/references/conventions.md` and read it first. `size-triage.md` and `prd-template.md` (with the PRD maturity checklist) are in the same folder.

## Step 0 — Source, size and folder

1. **Folder.** Locate it as in `conventions.md` ("Folder argument"). If it already has a `prd.md`, continue from it (complete the open items) instead of starting over. A legacy folder (`conventions.md`, "Legacy folders") is migrated by `/workflow-specify`: offer it instead.
2. **Source.** If the user mentioned a Jira issue, a file or pasted content, or wants to start from one, invoke `/workflow-intake` first. It pre-fills `prd.md` and returns the list of partial/missing items; interview only about those. If there is no external source, continue.
3. **Size triage.** Classify the work using `size-triage.md` and tell the user in one line. For XS/S offer `/workflow-quick-fix`; the user decides.
4. **New folder.** Reuse the folder from the argument, from intake or from the chosen PRD. Otherwise use `.specs/features/<YYYY-MM-DD>-<kebab-case-idea-name>/`.

## Step 1 — Look at the context first

If the idea touches an existing product, do a short targeted look **before** asking anything that is already answered: `docs/business/index.md` and `docs/project/index.md` when they exist (open only the documents related to the idea), similar features, existing business rules. Keep it short and do not write an analysis file: the codebase analysis is done by `/workflow-specify`.

## Step 2 — Gap-driven interview

Build a draft of the PRD maturity checklist (end of `prd-template.md`) from everything already known (user message, source, docs). Interview only about the items that are not covered.

### Question topics by theme

- **Problem:** what pain or need, for whom, what happens if it is not solved. Do not discuss solutions until the problem is clear.
- **Users and journeys:** who does what, what starts each journey, what the actor gets at the end. Keep journeys at business level: 3 to 7 steps, no screens or endpoints.
- **Rules and validation:** business rules that constrain the journeys; for each journey, how the requester will tell it is done (validation criteria, verifiable from outside).
- **Solution:** how it addresses the problem, alternatives and why they were ruled out, non-negotiables.
- **Constraints and risks:** systems/teams involved, the most critical risk, time/cost/scope limits.
- **Success:** the metric that tells the idea worked, and the smallest scope worth delivering.

### How to ask

1. Ask the user (`AskUserQuestion`). Group **independent** questions in one call (up to 4). Ask one at a time only when an answer changes the next question.
2. For each product decision, give your recommendation and why, then ask.
3. Do not assume; if something is unclear, ask. If the user starts answering with technical detail (endpoints, tables), note it under "Technical Notes" for `/workflow-specify` instead of designing it here.
4. For size M, 3 to 5 questions are usually enough. Stop as soon as the checklist is complete; do not ask to fill sections for the sake of it.
5. Do **not** summarize after every theme. Confirm once, at the end.

## Step 3 — Save `prd.md`

Write `.specs/features/<folder>/prd.md` from the template in `prd-template.md` (find it with the file pattern `**/workflow-intake/references/prd-template.md`), with `status: draft`.

- Give every journey, business rule and validation criterion its id (`J-n`, `BR-n`, `VC-n`) and link each criterion to its journey (`← J-n`).
- Validation criteria must be verifiable from outside ("the customer receives ...", "an order above X is rejected with ..."), never "works correctly". Criteria imported from the source stay verbatim, marked `(source: ...)`.
- Every journey has at least one validation criterion.
- No endpoints, tables, classes or file paths in the product sections; technical input goes to "Technical Notes".
- "Open Questions" must be empty (or explicitly deferred by the user) before handing off.
- Size M: keep it to half a page.

## Step 4 — Confirm and hand off

Tell the user the file path and ask them to review it:

> "The PRD is saved at `.specs/features/<folder>/prd.md`. Review it and tell me what to adjust. When ready, run `/workflow-specify <folder>` (or say 'specify this feature'); it analyzes the code and writes the spec with the use cases and test scenarios."

> **IMPORTANT:** This workflow ends here. Do NOT invoke `/workflow-specify` or any other skill automatically. Wait for the user to confirm.

See also [sharpen-and-reframe.md](references/sharpen-and-reframe.md) to deepen a vague idea and borrow expert vocabulary.
