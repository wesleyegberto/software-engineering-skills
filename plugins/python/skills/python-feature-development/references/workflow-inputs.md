# Find the inputs before you interview

Canonical source: `scripts/shared/references/workflow-inputs.md` (repository root). Copies live in each feature-development skill's `references/` folder; refresh them with `scripts/sync-shared.sh`. Do not edit a copy.

Read this before the skill's own discovery. The goal is to build on what the project already has, and to explore the code the same way whether or not the workflow plugin produced documents. Skip all of it in **workflow mode** (the prompt has a section named "Pre-supplied context (workflow mode)"): the prompt already lists the files.

## 1. Ask about existing documentation

Ask once (`AskUserQuestion`), unless the request already names documents:

> Is there existing documentation for this feature or this project that I should read first (a spec, a PRD, ADRs, a README, wiki pages, a ticket)? If so, where?

Do not assume where it lives or what format it has. If the user points to files or folders, read what the feature needs and nothing more. If there is none, go on.

## 2. Look for the workflow documents

The workflow plugin keeps a feature's documents in `.specs/features/<date>-<slug>/`: `prd.md`, `codebase-analysis.md`, `spec.md`, `architecture.md`, `plan.md`. If that folder exists, match the request against the folder names (with several candidates, ask once) and use what it has, from the latest document backwards:

| It has | What it means | What to do |
|--------|---------------|------------|
| `plan.md` (approved or later) | The plan is the scope | Implement the unit or units the user named, or the next one whose dependencies are done, in dependency order. Read the unit's block, the scenarios it lists in `spec.md`, `codebase-analysis.md` (its `## Projects` table gives the project, stack and test command) and `architecture.md` when present. Do not redo discovery, analysis or architecture. Do not edit `spec.md` or `plan.md`: if they contradict the code, stop and say where |
| `spec.md`, no plan | The spec is the requirements | No interview. Read the use cases, scenarios, contracts and `codebase-analysis.md`; plan the slice yourself |
| `prd.md` only | The PRD is the intent | Take its journeys and business rules as the requirements and ask only for what is missing |
| Nothing | No documents | Run the skill's own discovery and codebase analysis |

With a plan or a spec, proceed as the skill's **Workflow mode** section describes, taking the files you found as the files the prompt would have listed. The differences: you are interactive, so you may ask when blocked, and you show the unit or units you are about to implement before you start.

## 3. Suggest workflow skills only if they are installed

A workflow skill may be suggested **only when it is among the skills available to you**: `/workflow-explore-idea` (a large or unclear feature with no documents), `/workflow-specify` (a PRD with no spec), `/workflow-plan` (a spec with no plan, or more than one vertical slice), and `/workflow-implement` or `/workflow-factory` (to run a whole plan with tracking). When the plugin is not installed, do not mention it: keep going with the steps of this skill.

## 4. Do not

- assume a documentation layout other than the one above;
- overwrite or reformat a document that exists;
- ask what a document you found already answers.
