# prd.md template

Used by `/workflow-explore-idea` (writes it), `/workflow-intake` (pre-fills it) and the factory's readiness stage. The PRD maturity checklist is at the end. Find this file with the file pattern `**/workflow-intake/references/prd-template.md`.

The PRD is the product document: **what** and **why**, from the user's perspective. No endpoints, tables, classes or file paths: those belong to `spec.md` and `architecture.md`. Leave out sections that do not apply instead of writing "N/A". Ids are explained in `conventions.md` ("Ids").

Size M: half a page; Problem, Users, Journeys, Validation Criteria and Scope are usually enough.

```markdown
---
title: <Name>
date: <YYYY-MM-DD>
status: draft             # draft -> approved (see conventions.md)
size: <S | M | L | XL>
source: <jira:KEY | file path | pasted | none>
---

# PRD: <Name>

## Problem
<the pain or need, for whom, and what happens if it is not solved>

## Target Users
<who uses it; roles or personas that behave differently>

## Goals and Success Metrics
- <metric that tells the feature worked, with a target when known>

## Proposed Solution
<the solution from the user's perspective, in a few lines>

### Alternatives Considered
- <alternative> — <why it was ruled out>

## User Journeys
### J-1: <name>
**Actor:** <role> · **Trigger:** <what starts it> · **Outcome:** <what the actor gets>
1. <high-level step, in business language>
2. ...

## Business Rules
- **BR-1:** <rule the business imposes, independent of the implementation>

## Validation Criteria
- **VC-1:** <verifiable business-level criterion: "the customer can ...", "an order over X requires ..."> ← J-1
  <!-- Criteria from the source (e.g. Jira acceptance criteria) are copied verbatim, with (source: Jira AC n). -->

## Non-Negotiable Requirements and Constraints
- <compliance, deadline, policy, compatibility the business imposes>

## Dependencies and Risks
- <other teams, systems, decisions; the most critical risk>

## Scope and Out of Scope
**In scope (smallest increment that delivers value):** ...
**Out of scope:** ...

## Technical Notes
- <technical detail the source or the user already gave (endpoints, tables, payloads, systems): input for /workflow-specify, not decided here>

## Open Questions
- <product questions still open; must be empty before /workflow-specify>
```

## PRD maturity checklist

Shared by `/workflow-explore-idea` (interview), `/workflow-intake` (gap report) and the factory's readiness stage. Classify each item as covered, partial or missing, and ask only about the rest:

problem · target users · goals and success metrics · proposed solution and alternatives considered (and why this one) · user journeys · business rules · validation criteria · non-negotiable requirements and constraints · dependencies and risks · scope (smallest increment that delivers value) and out of scope.

Technical items (API, data, integrations, NFRs, UI states) are not PRD items: `/workflow-specify` covers them.
