---
name: frontend-ux-heuristics
description: 'Evaluate and improve interface usability using heuristic analysis. Use when the user mentions "usability audit", "UX review", "users are confused", "heuristic evaluation", "form usability", or "navigation problems". Covers Nielsen''s 10 heuristics, severity ratings, and information architecture. For visual design fixes, see frontend-refactoring-ui. For accessibility audits, see wcag-audit-patterns.'
license: MIT
metadata:
  author: wondelai
  version: "2.0.0"
  scope: design
---

# UX Heuristics

Usability evaluation of existing or proposed UIs. Users scan, satisfice and muddle through: every question mark in their head is a defect. For visual fixes use `frontend-refactoring-ui`; for the "why is this confusing" model-level analysis use `frontend-design-everyday-things`.

## Core Workflow

1. Define the user, task and screen/flow (evaluate flows, not isolated screens).
2. Walk it against the three Krug laws, the Trunk Test and Nielsen's 10 heuristics (below); note each violation with location and evidence.
3. Rate each finding with severity and the three factors; then give the fix.
4. Report with `references/audit-template.md`; give an overall 0-10 score and the changes needed to reach 10 when asked to rate.
5. Heuristic evaluation precedes user testing (cheap, finds major violations); validate with real users or analytics afterwards.

## Krug's laws and the Trunk Test

- **Do not make me think**: clear beats clever; plain labels ("Sign in", verb + noun buttons); no jargon; ambiguous links/buttons cause hesitation.
- **Click count does not matter, confidence does**: three obvious clicks beat one confusing one; show step indicators and breadcrumbs.
- **Get rid of half the words**: cut happy-talk, unread instructions, polite fluff; errors and tooltips state problem + fix in one line.
- **Trunk Test** (drop the user on a random page): can they tell the site, the page, the major sections, options at this level, where they are in the hierarchy, and how to search?

## Nielsen's 10 heuristics (what to check)

1. **System status**: feedback for every action (progress, saved/sent confirmation, skeletons); no silent failures.
2. **Match real world**: users' words and natural ordering; one term per concept.
3. **User control**: undo beats "Are you sure?"; cancel/exit in every flow; back button never broken; soft delete.
4. **Consistency**: internal (same word, style, behavior) and platform conventions.
5. **Error prevention**: constrained inputs, sensible defaults, unsaved-changes warnings; distinguish slips from mistakes.
6. **Recognition over recall**: show options, recent items, decoded values (country names, not codes).
7. **Flexibility**: shortcuts, bulk actions, saved searches, command palette for experts; progressive disclosure for novices.
8. **Minimalism**: every element earns its place; one primary CTA per view.
9. **Error recovery**: say what happened, why, how to fix, in plain language; never blame; preserve input.
10. **Help**: searchable, task-based, contextual (inline hints), not a manual.

Details and examples: `references/nielsen-heuristics.md`, `references/krug-principles.md`.

## Severity

| Rating | Meaning | Action |
|--------|---------|--------|
| 0 | Not a usability problem | Ignore |
| 1 | Cosmetic | Fix if time |
| 2 | Minor: delay or frustration | Schedule |
| 3 | Major: significant task failure | Fix soon |
| 4 | Catastrophic: blocks the task | Fix immediately |

Rate by frequency x impact x persistence.

## Frequent defects

Icon-only navigation without labels; too many equal choices (aim for about 7 plus or minus 2 groups); no "you are here"; validation only on submit (validate on blur with specific messages); optional fields not marked (mark optional, not required); walls of text; no loading indicators; touch targets < 44px (WCAG minimum 24px); hover-only information; no undo; "Invalid input" errors; contrast below 4.5:1; navigation that moves between pages; hijacked browser history.

## When heuristics conflict

Simplicity vs flexibility: progressive disclosure. Consistency vs context: consistent pattern, contextual prominence. Efficiency vs error prevention: prefer undo over confirmation dialogs. Discoverability vs minimalism: primary actions visible, secondary hidden. Framework: `references/heuristic-conflicts.md`.

## Dark patterns

Forced continuity, roach motel (easy in, hard out), confirmshaming, hidden costs, preselected upsells are deliberate violations: flag them as ethical/legal findings and propose the honest alternative. Taxonomy and regulations: `references/dark-patterns.md`.

## Reference guide

| Reference | Load when |
|-----------|-----------|
| `references/audit-template.md` | Writing the evaluation report |
| `references/nielsen-heuristics.md` | Detailed examples/copy patterns for each heuristic |
| `references/krug-principles.md` | Scanning behavior, navigation clarity, word cutting |
| `references/heuristic-conflicts.md` | Two heuristics point in opposite directions |
| `references/dark-patterns.md` | Manipulative patterns, regulation, ethical alternatives |
| `references/wcag-checklist.md` | Design-time accessibility checklist (for a full audit use `wcag-audit-patterns`) |
| `references/cultural-ux.md` | RTL, colour meaning, form conventions, localization |
