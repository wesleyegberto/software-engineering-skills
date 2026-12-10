# Screen reader command cheat sheet

## VoiceOver (macOS, Safari) - toggle Cmd+F5; VO = Ctrl+Option

| Action | Keys |
|--------|------|
| Next/previous item | VO+Right / VO+Left |
| Enter/exit group | VO+Shift+Down / VO+Shift+Up |
| Read all / stop | VO+A / Ctrl |
| Activate | VO+Space |
| Rotor (headings, links, forms, landmarks) | VO+U, Left/Right to change list, Up/Down to move, Enter |
| Next heading / form control / link / table (Quick Nav off) | VO+Cmd+H / J / L / T |

Safari needs "Press Tab to highlight each item" enabled (Safari > Settings > Advanced) for Tab to reach links; Full Keyboard Access for buttons.

## VoiceOver (iOS, Safari)

Swipe right/left: next/previous; double-tap: activate; rotor: two-finger twist (Headings, Links, Form controls); three-finger swipe: scroll. Test with the screen curtain (triple-tap with 3 fingers) to avoid peeking.

## NVDA (Windows, Firefox/Chrome) - start Ctrl+Alt+N; NVDA key = Insert (or Caps Lock)

| Action | Keys |
|--------|------|
| Say all / stop | NVDA+Down / Ctrl |
| Heading next/prev, level 1-6 | H / Shift+H, 1-6 |
| Landmark / form field / button / edit / checkbox / combo | D / F / B / E / X / C |
| Link / table | K / T |
| Elements list (links, headings, landmarks, fields) | NVDA+F7 |
| Toggle browse/focus mode | NVDA+Space |
| Table cell navigation | Ctrl+Alt+Arrows |

NVDA switches to focus mode automatically in form fields and on `role="application"`; a widget that needs focus mode but does not trigger it is a bug (usually a missing role).

## JAWS (Windows, Chrome)

Quick keys: H heading, T table, F form field, B button, G graphic, L list, ; landmark. Lists: Insert+F7 links, Insert+F6 headings, Insert+F5 form fields. Forms mode: Enter to enter, Numpad+ to exit. Say all: Insert+Down.

## TalkBack (Android, Chrome)

Enable: Settings > Accessibility > TalkBack (or volume keys held 3s). Swipe right/left: next/previous; double-tap: activate; swipe up then right etc. via the local context menu / reading controls (Headings, Links, Controls); two-finger swipe: scroll; Back gesture closes dialogs, so test that focus returns correctly.

## Narrator (Windows, Edge)

Ctrl+Win+Enter toggles; Caps Lock = Narrator key; Narrator+Ctrl+Enter opens landmarks list. Include only in comprehensive passes.
