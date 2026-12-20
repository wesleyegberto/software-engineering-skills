# `/workflow-intake`: how it works

Summary is in the [plugin README](../README.md#skills). This page has the step by step.

You rarely call this skill yourself. `/workflow-explore-idea` and `/workflow-quick-fix` run it when the work starts from a Jira issue, a file or pasted text. It turns the source into a pre-filled `prd.md` and a gap report, so the interview asks only about what the source does not answer.

## Modes

| Mode | Caller | What it does |
|------|--------|--------------|
| Feature (default) | `/workflow-explore-idea` | All steps below |
| Fix | `/workflow-quick-fix` | Steps 1 and 2 only. Returns title, description, expected behavior, acceptance criteria, relevant comments and reference. No folder, `source.md`, `prd.md` or maturity table is created |

## Steps

| Step | Action |
|------|--------|
| 1 — Source type | Infers **Jira** (an issue key or URL), **file** (a path or `@file`) or **pasted content** (long free text). If there is no source, it asks once, and "no external source" returns to the caller. It never queries Jira on its own |
| 2 — Read | Jira: fetches title, description, acceptance criteria, comments, links and attachments through the Atlassian MCP tools (it asks you to authenticate when needed, and offers file or paste if that fails). File: reads the relevant sections. Paste: uses the text as given |
| 3 — Folder and snapshot | Resolves `.specs/features/<YYYY-MM-DD>-<name>/` (Jira keys prefix the name, such as `abc-123-`) and writes `source.md` when the source exists nowhere else |
| 4 — Pre-fill and gaps | Maps the content to `prd.md`, sets `source:` and `status: draft`, and classifies each PRD maturity item as covered, partial or missing |

## Snapshot rules

| Source | `source.md`? |
|--------|--------------|
| Jira | Always |
| Pasted content | Always |
| File inside the repo | No, only its path in `source:` |
| File outside the repo, or one that changes often | Yes |

`source.md` is never edited. If the source changed, the new version goes to `source-<YYYY-MM-DD>.md`, the differences are shown, and `prd.md` changes only where you confirm.

## How the source maps to the PRD

- Acceptance criteria become `VC-n` with their original wording, marked `(source: Jira AC <n>)`. They are the contract with the requester, so they are not paraphrased.
- Journeys and business rules from the source carry the same `(source: ...)` mark.
- Technical detail (endpoints, tables, payloads) goes under "Technical Notes" for `/workflow-specify`.
- A section stays empty when the source says nothing about it. Nothing is invented.

## Jira write-back

Only when you explicitly ask, and only after it shows the exact text: a comment on the issue linking the PRD, spec or plan. It is visible to other people, so it is never automatic.

## References

The shared references live in `skills/workflow-intake/references/`: `conventions.md` (documents, ids, statuses, folder argument), `size-triage.md`, `prd-template.md` (with the maturity checklist) and `coverage-check.md`.
