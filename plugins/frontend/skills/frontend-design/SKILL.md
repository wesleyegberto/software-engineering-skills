---
name: frontend-design
description: Create distinctive, production-grade frontend interfaces and award-level web experiences that avoid generic AI aesthetics. Use when the user asks to build or review web components, pages, landing pages or applications with strong visual design, or mentions "premium website", "portfolio site", "Awwwards quality", "brand experience", "scroll animations", dramatic typography, purposeful motion or a design score/critique. For product UI hygiene see frontend-refactoring-ui; for usability audits see frontend-ux-heuristics.
license: Complete terms in LICENSE.txt
metadata:
  author: Anthropic; wondelai
  scope: design
  version: "2.0.0"
---

# Frontend Design

Build interfaces with a committed aesthetic point of view and working, performant code. Nothing default, nothing accidental. Follow the project's stack and tokens (Tailwind 4 / shadcn/ui: extend their tokens, do not fight them).

## Step 1: Decide the direction before coding

Answer in 4 lines, then commit:

```
PURPOSE: problem solved, who uses it
TONE: pick an extreme (brutalist, editorial, luxury/refined, retro-futuristic, organic, playful, industrial, art-deco...) - intentional, not intense
SIGNATURE MOMENT: the one thing people will screenshot (design it FIRST, header later)
CONSTRAINTS: framework, performance budget, accessibility, brand tokens already in the repo
```

Typography picks the personality: choose the display typeface first and let it dictate palette mood, motion style and spacing rhythm. Vary across projects (light/dark, fonts, layouts); never converge on a favourite (Space Grotesk, Inter, Roboto, Arial, system-ui, purple-on-white gradients are the "AI default" tells).

## Step 2: Apply the rules

| Area | Rules that matter |
|------|-------------------|
| Typography | Display:body scale >= 10:1 for hero experiences; tracking -0.02 to -0.05em on large type; body 16-18px, line-height 1.5-1.7, measure 45-75ch; distinctive display + refined body pairing; control headline line breaks (`text-wrap: balance`); variable fonts for weight animation; subset + preload fonts |
| Composition | Strong grid so breaks are deliberate: asymmetry, overlap, bleed, scale shifts, alternate dense and breathing sections; white space as tension; vary card sizes; never centre everything or space everything equally |
| Motion | Every animation answers "why does it move?"; no `ease`/`linear`, use custom curves (expo-out `cubic-bezier(0.16,1,0.3,1)`, quart-out `(0.25,1,0.5,1)`, expo in-out `(0.87,0,0.13,1)`); page-load choreography: structure 0-200ms, hero words staggered 200-600ms (80ms stagger), subtitle 400-800ms, nav 600-900ms, rest 800-1200ms; one orchestrated reveal beats scattered micro-interactions; animate only `transform`/`opacity` |
| Scroll | Smooth scroll (Lenis) only if it does not trap users; parallax only on decorative elements, never text; pinned sections for storytelling; horizontal galleries need an affordance; always a non-scroll fallback; never hijack scroll pace |
| Colour | Colour should feel invented for the project: monochrome + one accent, bold signature pair, or contextual shifts per section; no pure #000/#fff (use warm variants); functional tokens (`text-primary`, `text-secondary` ~60%, `text-tertiary` ~40%, `surface`, `border` ~10%); accent on CTAs/links only; CSS variables for everything |
| Atmosphere | Gradient meshes, grain/noise, layered transparency, dramatic shadows, decorative borders instead of flat solids |
| Details | Branded `::selection`, designed `:focus-visible` (beautiful AND visible), hover state on every link/card, designed loading/empty/error/404 states, micro-typography (smart quotes, dashes, no orphans). Custom cursors and magnetic buttons are OPT-IN: ask the user first |
| Performance | LCP < 2.5s, CLS ~ 0 (reserve space with `aspect-ratio`/min-height), AVIF/WebP + `srcset` + lazy-load below the fold, `will-change` sparingly, profile at 4x CPU throttle, 60fps or simplify |

Guardrails (never traded for aesthetics): WCAG AA contrast; `prefers-reduced-motion` respected and content usable without animation; animations over ~1.2s must not block interaction; no emoji as UI chrome in professional interfaces; no unmodified default form controls or stock icon sets in "premium" work.

Match implementation weight to the vision: maximalism needs elaborate motion code, minimalism needs restraint and precise spacing.

## Step 3: Review / score (when asked to critique or rate)

Rate 0-10 and always list concrete changes needed to reach the next level.

`Total = Typography*0.25 + Composition*0.25 + Motion*0.20 + Color*0.15 + Details*0.15`

| Score | Meaning |
|-------|---------|
| 0-2 | Default fonts, no hierarchy, template feel |
| 3-4 | Decent but forgettable |
| 5-6 | Clean fundamentals, no soul |
| 7-8 | Strong type, intentional motion, clear point of view |
| 9 | Signature moments, near-flawless craft |
| 10 | Would win Awwwards SOTD |

Quick diagnostic (any "no" is a finding): does the hero type make someone pause? Would anyone screenshot a section? Does hierarchy survive blur (type) and squint (colour)? Are all easings custom? Is composition asymmetric somewhere? Is load choreographed? Are selection/focus/loading/error states designed? Is CLS ~0 and LCP < 2.5s?

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Typography | `references/typography.md` | Font pairing, scale systems, advanced CSS type |
| Motion & scroll | `references/animation-patterns.md` | Scroll animations, page transitions, micro-interactions with code |
| Layout | `references/layout-systems.md` | Grid frameworks, breakpoints, responsive patterns |
| Tech stack & performance | `references/technical-stack.md` | Libraries (GSAP, Lenis, Motion, WebGL), tooling, optimization |
| Agency breakdowns | `references/case-studies.md` | Studying techniques of Locomotive, Studio Freight, AREA 17, Hello Monday |

See also [experience-first.md](references/experience-first.md): choose user delight over implementation convenience.
