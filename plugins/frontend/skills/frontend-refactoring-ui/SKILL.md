---
name: frontend-refactoring-ui
description: 'Audit and fix visual hierarchy, spacing, color, and depth in web UIs. Use when the user mentions "my UI looks off", "fix the design", "Tailwind styling", "color palette", or "visual hierarchy". Covers grayscale-first workflow, constrained design scales, shadows, and component styling. For brand/award-level visual design, see frontend-design. For usability audits, see frontend-ux-heuristics.'
license: MIT
metadata:
  author: wondelai
  version: "2.0.0"
  scope: design
---

# Refactoring UI

Practical visual-design rules for product UIs (not brand/award sites: see `frontend-design`). Use the project's scales and tokens (Tailwind classes shown as examples). Constrained scales, not talent, produce consistent results.

## Core Workflow

1. Design in grayscale first (hierarchy via size, weight, space); add colour last.
2. Start with too much white space, then remove; you will almost never remove enough.
3. Pick from fixed scales; never type arbitrary values (13px, 17px).
4. Score the screen with the diagnostic below; fix the highest-impact gap first. When rating, give 0-10 and the concrete changes to reach 10.

## Rules

**Hierarchy.** Three levers: size, weight, colour. Combine at most two for primary content; all three only for the single most important element. Labels support values: make them smaller/lighter/uppercase-small. Semantic colour is not visual weight: routine "delete" is a muted secondary button, the destructive style belongs to the confirm step. Button hierarchy: primary filled, secondary outlined/muted, tertiary text.

**Spacing.** Scale 4, 8, 16, 24, 32, 48, 64 (`p-1,2,4,6,8,12,16`). Space between groups > space within groups (proximity = relation). Text blocks 45-75ch (`max-w-prose`); forms 300-500px; full-width content is almost never right.

**Typography.** Modular scale 12, 14, 16, 20, 24, 30, 36+. Headings line-height 1.0-1.25, body 1.5-1.75 (wider text = taller line-height). Body weight >= 400, emphasis 600-700. Max two families. Left-align by default; centre only short headlines, heroes, single CTAs and empty states.

**Colour.** 5-9 shades per hue (50-900); darkest is a tinted dark grey (#111827), never #000. Tint greys (cool `#64748b`, warm `#78716c`). Lighter shade: raise lightness, lower saturation, hue toward 60; darker: lower lightness, raise saturation, hue toward 0/240. Text contrast >= 4.5:1 (3:1 for large). Body text gray-700+ on white; text levels 900/600/400 (400 is for decorative/secondary only; check contrast). Never colour alone to convey state.

**Depth.** Small shadow = raised (button/card), large = floating (dropdown/modal); pair a tight dark shadow with a larger soft one; transparent-black shadows. Flat alternative: lighter top border + darker bottom border. If everything floats, nothing has depth.

**Images and icons.** Fixed `aspect-ratio` + `object-fit: cover`; gradient overlay (`from-black/60 to-transparent`) for text on photos; avatars with initials fallback; one icon set with consistent stroke; size icons by context (16 inline, 24 nav, 32 feature); empty states get an illustration or guidance plus a CTA.

**Layout.** Cards need not hold everything: let images bleed, overlap, vary emphasis in lists (feature one, minimize others). Sidebars 240-320px, lighter than the main area. Align unrelated elements to create relationships.

## Quick diagnostic

| Question | If no |
|----------|-------|
| Does hierarchy survive squinting (blur test)? | Raise contrast between primary and secondary |
| Does it work in grayscale? | Strengthen size/weight/space hierarchy |
| Enough white space, especially between groups? | Increase it |
| Labels de-emphasized vs values? | Smaller/lighter labels |
| Only scale values used for spacing and type? | Snap to scales |
| Text width constrained? | `max-w-prose` |
| Contrast passes WCAG? | Darken text, test pairs |
| Shadows match elevation? | Map shadow scale to purpose |

## Common complaints to fixes

| Complaint | Fix |
|-----------|-----|
| Looks amateur | More white space, constrained widths, fixed scales |
| Feels flat | Subtle shadows, section borders |
| Hard to read | Longer line-height, narrower measure, more contrast |
| Everything looks the same | Vary size/weight/colour between primary and secondary |
| Cluttered | Group related items, widen gaps between groups |
| Colours clash | Fewer hues, more tinted greys, one system |
| Buttons do not pop | Contrast with surroundings, shadow |

Ethical boundary: hierarchy, spacing, size and shadow must never hide prices, terms, cancellation or privacy controls (see `frontend-ux-heuristics/references/dark-patterns.md`).

## Reference guide

| Reference | Load when |
|-----------|-----------|
| `references/advanced-patterns.md` | Empty states, forms, image treatment, interaction states, border radius, truncation, responsive breakpoints |
| `references/theming-dark-mode.md` | Dark palette, dark elevation, theme implementation |
| `references/animation-microinteractions.md` | When to animate, easing, durations, loading states |
| `references/accessibility-depth.md` | WCAG AA checklist, focus, keyboard, screen reader basics |
| `references/data-visualization.md` | Chart choice, chart colour, tables, dashboard layouts |
