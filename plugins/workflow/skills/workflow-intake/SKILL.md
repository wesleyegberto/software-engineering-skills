---
name: workflow-intake
description: Imports an external source (Jira issue, file or pasted content) for a feature or fix, snapshots it when needed, pre-fills prd.md and reports which PRD maturity items are covered, partial or missing so only the gaps are asked about. Use when /workflow-explore-idea or /workflow-quick-fix start from a Jira issue, file or pasted content, or when the user says "use this Jira issue", "start from this file" or "import this spec".
metadata:
  scope: workflow
  author: Wesley Egberto
  version: "2.0.0"
---

# Workflow: Source Intake

You turn an external source into a pre-filled `prd.md` and a gap report. You do **not** interview the user about things the source already answers.

## Modes

- **Feature mode (default):** all steps below.
- **Fix mode** (requested by `/workflow-quick-fix`): do Steps 1 and 2 only, then return the essentials to the caller (title, description, expected behavior, acceptance criteria, relevant comments, reference). Do **not** create a feature folder, `source.md`, `prd.md` or the maturity table: a fix is not a feature. The caller records the reference in its mini-spec.

## Step 1 — Pick the source type

Three source types are supported: **Jira**, **file**, **pasted content**.

1. If the caller or the user already provided a source, infer its type:
   - Looks like an issue key (`ABC-123`) or a Jira URL → **Jira**.
   - Looks like a file path or an `@file` reference → **file**.
   - Long free text in the message → **pasted content**.
2. If no source was provided, ask the user once (`AskUserQuestion`):
   - **Jira** — import from a Jira issue
   - **File** — import from a file
   - **Pasted content** — I will paste the text
   - **No external source** — go on with the normal interview (return to the caller and stop)
3. Then ask only for what is missing for that type: the issue key/URL, the file path, or the text.

Never query Jira on your own when the user did not choose it as the source.

## Step 2 — Read the source

- **Jira:** use the Atlassian MCP tools to fetch the issue: title, description, acceptance criteria, comments, linked issues, attachments (names and relevant text). If the Atlassian tools are not available or ask for authentication, call the server's `authenticate` tool and share the link with the user. If it still fails, tell the user and offer to switch to **file** or **pasted content**; do not switch silently.
- **File:** read it with the Read tool. For large files read only the relevant sections.
- **Pasted content:** use the text as given.

## Step 3 — Resolve the feature folder and snapshot

Folder: `.specs/features/<YYYY-MM-DD>-<kebab-name>/` (today's date). For Jira, prefix the name with the lowercase issue key (e.g. `2026-10-27-abc-123-export-orders`). If the caller already resolved a folder, reuse it.

Write `source.md` (immutable snapshot, never edited later) when:

| Source | Snapshot? |
|--------|-----------|
| Jira | Always (description, acceptance criteria, relevant comments) |
| Pasted content | Always (it exists nowhere else) |
| File inside the repo | No — only record its path in `source:` |
| File outside the repo, or one that changes often | Yes |

Frontmatter of `source.md`: `type`, `reference` (key/URL/path), `captured` (date). Downstream agents read `prd.md`, not `source.md`; the snapshot is for audit and cross-checking.

**Re-import.** If the folder already has a `source.md` (the issue changed since it was captured), never edit it: write the new snapshot to `source-<YYYY-MM-DD>.md`, show the user what changed between the two, and update `prd.md` only for the changes the user confirms.

## Step 4 — Pre-fill `prd.md` and report the gaps

1. Map the source content to the sections of `prd.md` (template in `references/prd-template.md`). Do not invent content; leave a section empty when the source says nothing about it.
   - **Acceptance criteria of the source** (e.g. Jira) become validation criteria `VC-n` with their **original wording**, marked `(source: Jira AC <n>)`. They are the contract with the requester: do not paraphrase them. A rewrite, when needed, goes to the spec's scenarios later.
   - Business rules and journeys taken from the source are marked `(source: ...)` the same way, so a review can tell what was asked from what was decided later.
   - Technical detail the source brings (endpoints, tables, payloads) is not decided in the PRD: list it under "Technical Notes" as input for `/workflow-specify`.
2. Set the frontmatter `source:` to `jira:<KEY>`, the file path, or `pasted`, and `status: draft`.
3. Classify each PRD maturity item as **covered**, **partial** or **missing**, and show the table:

| Item | Status | Where in the source |
|------|--------|---------------------|
| Problem | covered | description |
| Target users | missing | — |

Items: the PRD maturity checklist at the end of `references/prd-template.md`.

4. Return to the caller with: the folder, whether `source.md` was written, and the list of partial/missing items. The caller interviews only about those.

## Optional write-back (Jira)

Only when the user explicitly asks, and only after showing the exact text: add a comment to the issue linking the produced PRD, spec or plan. This is visible to other people, so never do it automatically.
