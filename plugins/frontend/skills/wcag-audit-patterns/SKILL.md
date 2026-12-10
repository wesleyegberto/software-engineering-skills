---
name: wcag-audit-patterns
description: Conduct WCAG 2.2 AA accessibility audits - automated scans (axe, Lighthouse, pa11y), manual verification against a criteria checklist, prioritized findings and remediation. Use when auditing a page or component for accessibility, fixing WCAG violations, preparing ADA/Section 508/EAA/VPAT conformance, or adding axe checks to CI. For hands-on assistive-technology testing see frontend-screen-reader-testing.
metadata:
  scope: testing
  version: "2.0.0"
---

# WCAG Audit Patterns

Target: WCAG 2.2 Level AA (A + AA criteria). Level AAA only when the user asks. 4.1.1 Parsing is obsolete in 2.2: do not report it.

## Core Workflow

1. **Scope**: list the pages/flows and their states (modal open, validation errors, loading, empty, logged-in). Audit states, not just URLs.
2. **Automated pass** per state with axe (tags `wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa`), Lighthouse, pa11y. Snippets and CI gate: `references/remediation-patterns.md`. Automation finds only about 30-50% of issues; a clean scan is not a pass.
3. **Manual pass** through `references/criteria-checklist.md`, concentrating on what tools miss: keyboard-only walkthrough, focus visibility/order/not obscured (2.4.11), zoom 200% and 320px reflow, text spacing, target size (2.5.8), drag alternatives (2.5.7), accessible authentication (3.3.8), error handling, status messages.
4. **Assistive-technology pass** for custom widgets, dynamic content and forms: load `frontend-screen-reader-testing`.
5. **Report** and prioritize, then fix, then re-test the same states.

## Severity (use for prioritizing)

| Severity | Examples |
|----------|----------|
| Critical (blocks a task) | Function not keyboard-operable, form fields without labels, keyboard trap, informative/functional image without alt, auto-playing media without control |
| Serious | Contrast failures, no skip link/landmarks, custom widget with wrong or missing role/state, missing page title, focus hidden |
| Moderate | Missing `lang`, vague link text ("click here"), heading order, redundant entry |
| Minor | Best-practice items outside the AA criteria |

## Finding format

```
[Severity] SC x.y.z (Level) - short title
Where: page/state + selector or component
Evidence: what was observed (screenshot, axe rule id, SR output)
Impact: who is blocked and how
Fix: concrete change (code if small)
```

End with a summary table (counts per severity and per POUR principle) and the conformance statement ("does not meet AA: N blocking criteria").

## Rules of thumb

- Native HTML first, ARIA only to fill gaps (wrong ARIA is worse than none); `aria-hidden` never on focusable elements.
- Fix at the design-token/component level so every instance is fixed (contrast, focus ring, target size).
- Never `outline: none` without a replacement, never `user-scalable=no`, never color as the only cue.
- Add the axe check to CI per route and per key state; keep an accessible component library as the long-term fix.
- Real users with disabilities beat any audit; schedule them for critical flows.

## Reference guide

| Reference | Load when |
|-----------|-----------|
| `references/criteria-checklist.md` | Doing the manual pass; need the exact A/AA criteria, 2.2 additions (2.4.11, 2.5.7, 2.5.8, 3.2.6, 3.3.7, 3.3.8) and how to test each |
| `references/remediation-patterns.md` | Writing the axe/Playwright gate or fixing labels, contrast, focus/keyboard, modals, SPA route changes, live regions |

Related: `frontend-screen-reader-testing` (AT testing), `frontend-ux-heuristics/references/wcag-checklist.md` (design-time checklist), the `/accessibility-audit` command.
