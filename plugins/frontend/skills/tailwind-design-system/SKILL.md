---
name: tailwind-design-system
description: Build and maintain design systems with Tailwind CSS v4 - CSS-first @theme tokens (OKLCH), semantic color/radius/animation tokens, dark mode, CVA component variants, accessible form controls, responsive and container-query layouts, and v3-to-v4 migration. Use when creating a Tailwind component library, defining design tokens or theming, setting up dark mode, standardizing UI patterns, or migrating a project from Tailwind v3 to v4.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Tailwind Design System (v4)

First detect the project's Tailwind major version (`package.json`, presence of `tailwind.config.*` vs `@import "tailwindcss"`) and whether shadcn/ui, CVA and `tailwind-merge` are already used. Extend the existing tokens and components; do not introduce a parallel system.

## v4 mental model

| v3 | v4 |
|----|----|
| `tailwind.config.ts` | `@theme { --color-*: ... }` in CSS |
| `@tailwind base/components/utilities` | `@import "tailwindcss"` |
| `darkMode: 'class'` | `@custom-variant dark (&:where(.dark, .dark *))` |
| plugins / `tailwindcss-animate` | `@utility`, `@custom-variant`, `--animate-*` + `@keyframes`, `@starting-style` |
| `w-10 h-10` | `size-10` |

Tokens flow brand value -> semantic token (`--color-primary`) -> utility (`bg-primary`). Components use semantic tokens only.

## Decision rules

- **Tokens**: define in `@theme` using OKLCH; `@theme inline` when a value references another variable (e.g. `next/font`), `@theme static` to always emit; `--color-*: initial` to replace the default palette. Prefer extending `@theme` over arbitrary values (`bg-[#123]`).
- **Dark mode**: override the same CSS variables under `.dark`; resolve theme before first paint to avoid a flash; support `system`.
- **Variants**: one `cva` per component (variant, size, defaults), merge consumer `className` last via `cn()` (`twMerge(clsx())`). Style states with attribute variants (`aria-invalid:`, `data-[state=open]:`) rather than conditional strings.
- **Responsive**: mobile-first; container queries (`@container`, `@md:`) for components that live in variable-width parents.
- **Interactive primitives** (dialog, menu, tabs, combobox): build on Radix/Base UI; do not hand-roll ARIA.
- **Motion**: native CSS animations, wrapped in `motion-safe:`; never rely on color alone for states.
- **Accessibility baseline**: visible `focus-visible` ring on all controls (3:1), contrast checked in both themes, hit targets >= 24px (44px on touch), labelled inputs.

## Gotchas

- Default border/divide color is now `currentColor`; set it explicitly (base layer `* { @apply border-border }`).
- Renamed scales (`shadow-sm` -> `shadow-xs`, `rounded` -> `rounded-sm`), `outline-none` -> `outline-hidden`, `bg-opacity-*` -> `/50`, important is a suffix `p-4!`. Full list: `references/v3-to-v4-migration.md`.
- `@apply` inside component-scoped CSS (Vue/Svelte/CSS modules) needs `@reference`.
- Dynamic class names built by string concatenation are not detected; use full class strings or a lookup map.
- No `forwardRef` with React 19: `ref` is a prop.

## Reference guide

| Reference | Load when |
|-----------|-----------|
| `references/theme-tokens.md` | Writing the `@theme` block, dark-mode tokens, theme switching, animations, theme modifiers/namespaces, `@utility` |
| `references/component-patterns.md` | Building CVA components (button), compound components, form controls, responsive grids |
| `references/v3-to-v4-migration.md` | Upgrading a v3 project: checklist and silent behavior changes |
