# Tailwind v3 -> v4 migration

Prefer the official codemod first: `npx @tailwindcss/upgrade`, then review the diff. Needs Node 20+ and a modern-browser target (Safari 16.4+, Chrome 111+, Firefox 128+).

## Checklist

- [ ] `tailwind.config.ts` -> CSS `@theme` (keep `@config "./tailwind.config.js"` only as a temporary bridge for legacy plugins)
- [ ] `@tailwind base/components/utilities` -> `@import "tailwindcss"`
- [ ] `theme.extend.colors` -> `@theme { --color-*: ... }`; `darkMode: 'class'` -> `@custom-variant dark (...)`
- [ ] `tailwindcss-animate` -> native `--animate-*` + `@keyframes` / `@starting-style`
- [ ] Custom plugins -> `@utility` / `@custom-variant`
- [ ] `h-10 w-10` -> `size-10`; `forwardRef` -> ref prop (React 19)
- [ ] Build via `@tailwindcss/vite` or `@tailwindcss/postcss` (autoprefixer and postcss-import no longer needed)

## Silent behavior changes (look for these in visual diffs)

| v3 | v4 |
|----|----|
| `shadow-sm`, `shadow`, `rounded-sm`, `rounded`, `blur-sm`, `blur` | shifted one step: `shadow-xs`, `shadow-sm`, `rounded-xs`, `rounded-sm`, `blur-xs`, `blur-sm` |
| `outline-none` | `outline-hidden` (v4 `outline-none` truly removes the outline); `ring` default is now 1px (use `ring-3` for old 3px) |
| Default border/divide color `gray-200` | `currentColor`: always set a border color explicitly |
| `bg-opacity-*`, `text-opacity-*` | `bg-black/50` slash syntax |
| `flex-shrink-*`, `flex-grow-*`, `overflow-ellipsis` | `shrink-*`, `grow-*`, `text-ellipsis` |
| `!` important prefix `!p-4` | suffix `p-4!` |
| Variant stacking right-to-left (`first:*:pt-0`) | left-to-right |
| `space-y-*` / `divide-*` selectors | changed to `:not(:last-child)` margin-based; prefer `flex gap-*` |
| `@apply` in scoped CSS (Vue/Svelte/CSS modules) | needs `@reference "../app.css"` |
| `hover:` applies on touch | only `@media (hover: hover)` devices |
| `bg-[--brand]` arbitrary var | `bg-(--brand)` |
