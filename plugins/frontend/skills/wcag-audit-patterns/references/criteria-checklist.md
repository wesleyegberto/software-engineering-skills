# WCAG 2.2 criteria checklist (A + AA) with how to test

Use as the manual-verification pass after automated scans. "Auto" = axe/Lighthouse catches most cases; "Manual" = needs a human.

## 1 Perceivable

| SC | Level | Check | How |
|----|-------|-------|-----|
| 1.1.1 Non-text content | A | Informative images have meaningful `alt`; decorative `alt=""`/`aria-hidden`; icon-only buttons have an accessible name; complex images have a long description | Auto (presence) + Manual (quality) |
| 1.2.1-1.2.5 Time-based media | A/AA | Transcripts for audio-only; captions for prerecorded video; audio description or text alternative | Manual |
| 1.3.1 Info and relationships | A | Headings are real `h1-h6` in order; lists/tables use native markup with `th scope`/`caption`; inputs have programmatic labels; groups use `fieldset/legend` | Auto + Manual |
| 1.3.2 Meaningful sequence | A | DOM order matches visual order (CSS `order`/grid reorder does not break it) | Manual |
| 1.3.3 Sensory characteristics | A | No "click the green button on the right" as only instruction | Manual |
| 1.3.4 Orientation | AA | Not locked to portrait/landscape | Manual |
| 1.3.5 Input purpose | AA | Personal-data fields carry `autocomplete` tokens | Auto |
| 1.4.1 Use of color | A | Links in text underlined or 3:1 against text plus another cue; errors not color-only | Manual |
| 1.4.2 Audio control | A | Audio that auto-plays > 3s can be paused/muted | Manual |
| 1.4.3 Contrast (minimum) | AA | Text 4.5:1 (3:1 for >= 24px or >= 18.66px bold), including hover/focus/disabled-looking states and text over images | Auto (not over images/gradients) |
| 1.4.4 Resize text | AA | 200% zoom without loss of content/function; no `maximum-scale`/`user-scalable=no` | Manual |
| 1.4.5 Images of text | AA | Real text instead of text in images | Manual |
| 1.4.10 Reflow | AA | 320 CSS px wide (400% zoom) without two-dimensional scroll (except maps, tables, code) | Manual |
| 1.4.11 Non-text contrast | AA | UI component boundaries, focus indicators and meaningful graphics >= 3:1 | Manual |
| 1.4.12 Text spacing | AA | Content survives line-height 1.5, paragraph 2x, letter 0.12em, word 0.16em | Bookmarklet |
| 1.4.13 Content on hover/focus | AA | Tooltips dismissible (Esc), hoverable, persistent | Manual |

## 2 Operable

| SC | Level | Check | How |
|----|-------|-------|-----|
| 2.1.1 Keyboard | A | Every function reachable with keyboard; custom widgets follow APG key patterns | Manual (Tab through) |
| 2.1.2 No keyboard trap | A | Focus can always leave (modals trap by design but close on Esc) | Manual |
| 2.1.4 Character key shortcuts | A | Single-key shortcuts can be turned off/remapped | Manual |
| 2.2.1/2.2.2 Timing, pause/stop/hide | A | Time limits adjustable; auto-moving content > 5s pausable; honour `@media (prefers-reduced-motion: reduce)` | Manual |
| 2.3.1 Three flashes | A | No content flashing > 3 times/second | Manual |
| 2.4.1 Bypass blocks | A | Skip link or landmarks | Auto |
| 2.4.2 Page titled | A | Unique descriptive `<title>`, updated on SPA route change | Auto + Manual |
| 2.4.3 Focus order | A | Logical order; after dynamic insertions/route changes focus is moved deliberately | Manual |
| 2.4.4/2.4.6 Link purpose, headings and labels | A/AA | No bare "click here"/"read more" without context | Auto + Manual |
| 2.4.5 Multiple ways | AA | 2+ ways to find a page (nav, search, sitemap) | Manual |
| 2.4.7 Focus visible | AA | Visible indicator on every focusable element | Manual |
| **2.4.11 Focus not obscured (min)** | AA (2.2) | Focused element not entirely hidden by sticky headers/cookie banners (use `scroll-padding-top`) | Manual |
| **2.5.7 Dragging movements** | AA (2.2) | Every drag operation has a single-pointer alternative (buttons, click-to-move) | Manual |
| **2.5.8 Target size (min)** | AA (2.2) | Pointer targets >= 24x24 CSS px (or spacing exception) | Manual/Auto |
| 2.5.4 Motion actuation | A | Shake/tilt actions have a control alternative and can be disabled | Manual |
| 2.5.3 Label in name | A | Accessible name contains the visible label text | Auto |
| 2.5.1/2.5.2 Pointer gestures/cancellation | A | Multi-point/path gestures have single-pointer alternative; actions fire on `up`, can be aborted | Manual |

## 3 Understandable

| SC | Level | Check | How |
|----|-------|-------|-----|
| 3.1.1/3.1.2 Language | A/AA | `<html lang>`; `lang` on foreign-language passages | Auto |
| 3.2.1/3.2.2 On focus/on input | A | No context change on focus or on input without warning | Manual |
| 3.2.3/3.2.4 Consistent navigation/identification | AA | Same nav order and same names for same functions across pages | Manual |
| **3.2.6 Consistent help** | A (2.2) | Help/contact mechanism in the same place across pages | Manual |
| 3.3.1/3.3.3 Error identification/suggestion | A/AA | Errors in text, linked to field (`aria-describedby`, `aria-invalid`), suggest a fix | Manual |
| 3.3.2 Labels or instructions | A | Visible labels, required/format hints | Auto + Manual |
| 3.3.4 Error prevention (legal/financial/data) | AA | Reversible, checked, or confirmed | Manual |
| **3.3.7 Redundant entry** | A (2.2) | Do not ask again for info already entered in the same process (autofill/prefill) | Manual |
| **3.3.8 Accessible authentication (min)** | AA (2.2) | No cognitive-function test to log in; allow paste and password managers; no CAPTCHA without alternative | Manual |

## 4 Robust

| SC | Level | Check | How |
|----|-------|-------|-----|
| 4.1.2 Name, role, value | A | Custom controls expose name/role/state (`aria-expanded`, `aria-pressed`, `aria-selected`, `aria-current`); states update | Auto + SR |
| 4.1.3 Status messages | AA | Toasts, form results, search counts announced via `role="status"`/`alert`/`aria-live` without moving focus | Auto (partial) + SR |

4.1.1 Parsing is obsolete in 2.2 (removed); do not report it. 2.4.12/2.4.13, 2.5.5, 3.3.9 are AAA: out of scope unless requested.
