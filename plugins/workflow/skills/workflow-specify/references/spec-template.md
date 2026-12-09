# spec.md template

Used by `/workflow-specify` (writes it) and read by `/workflow-plan`, `/workflow-implement` and the factory. Find this file with the file pattern `**/workflow-specify/references/spec-template.md`.

The spec is the system's behavior: **how** the system responds, observable from outside, plus the test scenarios that prove it. It links to the PRD by id (`J-n`, `BR-n`, `VC-n`) and never copies its text. Leave out sections that do not apply instead of writing "N/A". Ids and test-level tags are explained in `conventions.md`. A removed scenario or item keeps its id with `(dropped: <reason>)` on its line: the coverage checks then skip it. PRD coverage is the back-links themselves (`← J-n` on each use case, `← VC-n` / `← BR-n` on the scenarios): there is no coverage table; `wfactory check` verifies them.

```markdown
---
title: <Name>
date: <YYYY-MM-DD>
status: draft             # draft -> approved (see conventions.md)
size: <S | M | L | XL>
---

# Spec: <Name>

## Use Cases

### UC-1: <name> ← J-1
**Actor:** <role> · **Preconditions:** <state before>
**Main flow:**
1. <actor action or system response>
2. ...
**Alternative and exception flows:**
- <condition> → <system response>

**Scenarios:**
- **SC-1 — <behavior in a few words>** `[integration]` ← VC-1
  - Given <precondition, with concrete data>
  - When <one action or event>
  - Then <observable outcome>
  - And <another observable outcome, optional>
- **SC-2 — <failure or edge behavior>** `[integration]` ← BR-2
  - Given ...
  - When ...
  - Then ...
- **SC-3 — <rule with several inputs>** `[unit]` ← BR-1
  - Given <precondition>
  - When <action> with <input>
  - Then <result>
  - Examples:
    | input | result |
    |-------|--------|
    | ...   | ...    |

## API Contract
- **API-1:** `<METHOD> <path>` — <purpose>; request <schema summary>; responses <status: meaning>; errors <code: when>. ← UC-1

## Data and Persistence
- **DATA-1:** <new entity or change: fields, constraints, indexes; migration notes> ← UC-1

## Integrations
- **INT-1:** <external system or queue: contract, timeouts, retries, failure behavior> ← UC-2

## UI / UX
<screens and their states (empty, loading, error, success); references>

## Non-Functional Requirements
- **NFR-1:** <measurable requirement: latency, throughput, security, audit, multi-tenancy, transactions> — verified by SC-n | by gate <name> | manual

## Architectural Decisions
<!-- Size S/M only: the modules and components to create or modify, their responsibilities, and the
impacts on existing modules, in a few bullets. Size L/XL: one line linking to architecture.md. -->

## Not Covered
<!-- only PRD items deliberately left out of this delivery; omit the section otherwise -->
- VC-4 — not covered: <reason>

## Open Questions
- <only questions still open; must be empty before /workflow-plan>
```
