# spec.md template

Used by `/workflow-explore-idea` (writes it), `/workflow-intake` (pre-fills it) and `/workflow-create-prd` (completes it). Find this file with Glob `**/workflow-intake/references/spec-template.md`.

`spec.md` is the single source of requirements for the whole workflow. Later skills complete it instead of creating new requirement files. Leave out sections that do not apply instead of writing "N/A". Each fact lives in one place; the PRD summarizes and links.

```markdown
---
title: <Name>
date: <YYYY-MM-DD>
status: explored          # explored -> specified (see conventions.md)
size: <S | M | L>
source: <jira:KEY | file path | pasted | none>
---

# Spec: <Name>

## Problem
## Target Users
## Proposed Solution
## Alternatives Considered
## Non-Negotiable Requirements
## Main Use Cases
## Dependencies & Risks
## Success Criteria
## Scope and Out of Scope

<!-- Completed by /workflow-create-prd, only the sections that apply to this delivery: -->
## API Contract
## Data and Persistence
## Integrations
## UI / UX
## Non-Functional Requirements
## Acceptance Criteria      <!-- verifiable; EARS style works well: "While <precondition>, when <trigger>, the system shall <response>." -->
## Open Questions
```
