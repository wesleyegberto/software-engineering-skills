# Write the input by hand

The [README](../README.md) starts from documents written by the `workflow-*` skills. This page is for the other case: you write the input yourself, with any AI (ChatGPT, Claude Code, Codex, DeepSeek) or by hand. The factory needs only one of the files below in the feature folder.

Create the folder first:

```bash
mkdir -p .specs/features/2026-10-27-export-orders
```

Then add one of these files. The factory starts from the latest one it finds.

## `prd.md`: what and why

Write the problem, the users, the high-level journeys, the business rules and the validation criteria. The template is [`prd-template.md`](../../skills/workflow-intake/references/prd-template.md). A `source.md` with the raw request works too.

The factory starts at stage **A. Readiness**. It assesses the PRD and asks questions if it is immature. Then it writes `spec.md` (and `architecture.md` for large features), creates `plan.md` and implements.

## `spec.md`: how the system behaves

Write the use cases, the Given/When/Then test scenarios `SC-n` with a test-level tag, the contracts and the NFRs. The template is [`spec-template.md`](../../skills/workflow-specify/references/spec-template.md).

The factory skips the readiness check and the spec stage, writes `plan.md` and implements.

The factory recognizes a spec by its scenarios (`- **SC-n — <title>**`). A `spec.md` without them (the product document of earlier versions, or a hand-written one) is treated as a product document. The factory then starts at readiness, and the spec stage writes the technical spec.

## `plan.md`: direct execution

Write the units as headings:

```markdown
## Enabler 1: Database Migration
### Acceptance Criteria
- [ ] **E1-AC1 — Migration applies cleanly** `[integration]`

## Story 1: Export Orders to CSV
**Depends on:** Enabler 1
### Acceptance Criteria
- [ ] **SC-1**
- [ ] **SC-2**
```

A criterion is the id of a scenario of `spec.md`. Its title, tag and Given/When/Then live there. An enabler with no scenario has its own one-line criterion with an id and a test-level tag (`[unit]`, `[integration]`, `[e2e]`, `[manual]`).

The implementer writes a test per `[unit]` or `[integration]` scenario, named with its id. The reviewer checks each id against its test.

Without a `spec.md`, write the criteria inline (`S1-AC1` with Given/When/Then) or as plain `- [ ] <criterion>` bullets. Older plans still work.

The factory starts directly at stage **D. Units** and implements immediately.

## Run it

```bash
wfactory init .specs/features/2026-10-27-export-orders
wfactory run .specs/features/2026-10-27-export-orders
```

Or ask `/workflow-factory` in Claude Code to run the folder.
