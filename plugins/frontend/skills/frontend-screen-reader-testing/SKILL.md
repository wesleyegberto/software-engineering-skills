---
name: frontend-screen-reader-testing
description: Test web pages and components with real screen readers (NVDA, VoiceOver macOS/iOS, JAWS, TalkBack) - announcement checks, browse vs focus mode, focus management for modals/SPAs, live regions, forms and tables, with command cheat sheets and test scripts. Use when validating screen reader compatibility, debugging "reader says nothing / reads wrong thing" issues, or verifying ARIA widgets after an audit. For criteria-based conformance audits see wcag-audit-patterns.
metadata:
  scope: testing
  version: "2.0.0"
---

# Screen Reader Testing

Manual, assistive-technology-level verification. It complements (does not replace) the criteria audit in `wcag-audit-patterns` and automated axe scans.

## Coverage matrix

| Level | Combinations |
|-------|--------------|
| Minimum | NVDA + Firefox (Windows), VoiceOver + Safari (macOS), VoiceOver + Safari (iOS) |
| Comprehensive | + JAWS + Chrome, TalkBack + Chrome (Android), Narrator + Edge |

Always test keyboard-only first (a flow that fails with Tab/Enter/Space/Esc/arrows will fail with every reader). Commands per reader: `references/commands.md`.

## Browse vs focus mode (the source of most "works in one reader" bugs)

Browse/virtual mode reads content with arrow keys; focus/forms mode sends keys to the widget. Readers switch automatically for form fields and `role="application"`/composite widgets. If a custom widget (tabs, menu, grid, combobox) needs arrow keys but the reader stays in browse mode, the role/state model is wrong; do not "fix" with `role="application"` unless the whole region is a true app.

## Test script (run per flow, per reader)

1. **Load**: page title announced; navigate by landmarks (one `main`, labelled when repeated), headings (logical levels) and the elements list; skip link works.
2. **Links/buttons**: name + role + state announced ("Menu, button, collapsed"); link purpose is clear out of context; new-tab links say so; icon-only controls have names.
3. **Forms**: label, required state, hint and format read with the field; invalid input announces the error (via `aria-describedby`/`aria-invalid`) and focus goes to the first error or an error summary; success is announced.
4. **Dynamic content**: toasts, validation results, loading and "N results" updates are announced once, without moving focus; live region exists before its content changes.
5. **Dialogs/menus**: opening moves focus inside and announces the dialog name (`role="dialog"` + `aria-modal` + `aria-labelledby`); Tab is trapped; Esc closes; focus returns to the trigger; background is inert.
6. **SPA navigation**: route change updates the title, moves focus (new `h1` or container with `tabindex="-1"`), and announces the new page.
7. **Tables/lists**: header-cell association, caption, list counts ("list, 5 items"); no layout tables.
8. **Error and edge states**: empty state, failed load, session expiry, disabled controls, long-running progress.

Record per finding: reader + browser + version, steps, what was announced, what was expected, SC or ARIA pattern violated.

## Fixes that come up repeatedly

| Symptom | Cause | Fix |
|---------|-------|-----|
| "button" with no name | Icon-only control | `aria-label` or visually-hidden text; `aria-hidden="true"` on the icon |
| Update silent | Region inserted with its content | Render `role="status"`/`aria-live="polite"` container on load, then change text; use `role="alert"` only for errors |
| Error not read | Error is a sibling `span` | `aria-invalid="true"` + `aria-describedby` to the message id |
| Reads twice / noisy | Duplicate label text, `aria-label` on non-interactive `div`/`span` | Remove redundancy; use real elements |
| Dialog content still reachable behind | No inert background | `<dialog>.showModal()` or `inert` on siblings |
| Tabs/menus not arrow-navigable | Wrong roles or no roving tabindex | Follow the WAI-ARIA APG pattern for the widget |
| State not announced | `aria-expanded/selected/pressed/current` not updated | Update state with the visual change |
| Visible text differs from name | `aria-label` overrides label | Name must contain the visible label (2.5.3) |

## Debug aids

- Chrome/Edge DevTools Accessibility pane: computed name, role, states and the accessibility tree for any node.
- Firefox Accessibility Inspector: tree view, "Check for issues".
- VoiceOver Caption Panel (VO+Shift+F8) / NVDA Speech Viewer: read the output text without audio, handy to record evidence.

## Rules

- Native HTML first; ARIA only where no native element exists; no ARIA is better than wrong ARIA.
- One reader is never enough; mobile readers behave differently from desktop ones.
- Test error states and dynamic content, not just the happy path.
- Automated tools cannot judge announcement quality: wording and order must be heard.
