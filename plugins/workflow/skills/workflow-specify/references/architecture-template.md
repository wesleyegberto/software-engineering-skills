# architecture.md template

Written by `/workflow-specify` only for size L/XL. Find this file with Glob `**/workflow-specify/references/architecture-template.md`.

Architecture decisions only: modules, architectural components and impacts. Endpoints, payloads, tables, fields and scenarios live in `spec.md`; link to their ids (`API-n`, `DATA-n`, `INT-n`, `NFR-n`, `UC-n`) instead of repeating them. No code snippets or file-level detail.

```markdown
---
title: Architecture — <Name>
date: <YYYY-MM-DD>
status: draft             # approved together with spec.md
spec: spec.md
---

# Architecture: <Name>

## Context
<two or three lines: what changes in the system and the main forces (scale, coupling, team boundaries)>

## Modules and Components
| Module / component | New or changed | Responsibility | Interfaces (provided / used) | Delivers |
|--------------------|----------------|----------------|------------------------------|----------|
| <name> | new | <one line> | <API-1 / INT-1> | UC-1, NFR-2 |

<optional Mermaid diagram of components and their dependencies>

## Impacts
- **Existing modules:** <what changes in each and why>
- **Data:** <migration strategy, backfill, reversibility> (details in DATA-n)
- **Contracts:** <compatibility of changed APIs/events, versioning> (details in API-n / INT-n)
- **Other teams or systems:** <who must change or be informed>
- **Operations:** <deploy order, feature flags, configuration, observability>

## Decisions
### AD-1: <decision>
**Options:** <A>, <B> · **Chosen:** <A> · **Why:** <trade-off that decided it> · **Consequences:** <what it costs or constrains>

## Risks
| Risk | Impact | Mitigation |
|------|--------|------------|
| <what could break in production, what is hard to reverse> | <high/medium/low> | <mitigation> |
```
