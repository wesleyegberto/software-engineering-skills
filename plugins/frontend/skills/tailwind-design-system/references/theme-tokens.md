# Theme tokens, dark mode and animation (Tailwind v4)

## Token layers

```
Brand/raw value -> semantic token (purpose) -> utility
oklch(45% 0.2 260) -> --color-primary -> bg-primary
```

Components consume semantic tokens only (`bg-primary`, `text-muted-foreground`), never raw palette steps (`bg-blue-500`).

## app.css skeleton

```css
@import "tailwindcss";

@custom-variant dark (&:where(.dark, .dark *));   /* class-based dark mode; omit to follow prefers-color-scheme */

@theme {
  --color-background: oklch(100% 0 0);
  --color-foreground: oklch(14.5% 0.025 264);
  --color-primary: oklch(14.5% 0.025 264);
  --color-primary-foreground: oklch(98% 0.01 264);
  --color-secondary: oklch(96% 0.01 264);
  --color-muted: oklch(96% 0.01 264);
  --color-muted-foreground: oklch(46% 0.02 264);
  --color-accent: oklch(96% 0.01 264);
  --color-destructive: oklch(53% 0.22 27);
  --color-border: oklch(91% 0.01 264);
  --color-ring: oklch(14.5% 0.025 264);
  --radius-md: 0.375rem;
  --radius-lg: 0.5rem;

  --animate-fade-in: fade-in 0.2s ease-out;
  @keyframes fade-in { from { opacity: 0 } to { opacity: 1 } }   /* keyframes inside @theme are emitted when referenced */
}

.dark {                                   /* override the same variables; utilities follow automatically */
  --color-background: oklch(14.5% 0.025 264);
  --color-foreground: oklch(98% 0.01 264);
  --color-primary: oklch(98% 0.01 264);
  --color-primary-foreground: oklch(14.5% 0.025 264);
  --color-muted-foreground: oklch(65% 0.02 264);
  --color-border: oklch(22% 0.02 264);
}

@layer base {
  * { @apply border-border; }
  body { @apply bg-background text-foreground antialiased; }
}
```

Pair every `*-foreground` with its surface and check contrast in both themes (4.5:1 text, 3:1 borders/rings).

## Dark mode switching

- Resolve the theme BEFORE first paint (inline script in `<head>` reading `localStorage`/`matchMedia` and adding `.dark` to `<html>`), otherwise the page flashes light. In Next.js use `next-themes` or `suppressHydrationWarning` on `<html>`.
- Three states: `light | dark | system`; persist the choice; subscribe to the `prefers-color-scheme` media query for `system`.
- Update `<meta name="theme-color">` and set `color-scheme: light dark` so native controls/scrollbars match.

## Entry/exit animations without plugins

Replace `tailwindcss-animate` with native CSS: `--animate-*` tokens + `@keyframes`, and `@starting-style` for entry transitions (popovers, dialogs: transition `display` and `overlay` with `transition-behavior: allow-discrete`). Always add `motion-safe:`/`motion-reduce:` variants for non-essential motion.

## Theme modifiers and namespaces

```css
@theme inline { --font-sans: var(--font-inter), system-ui; }  /* when the value references another CSS variable (e.g. next/font) */
@theme static { --color-brand: oklch(65% 0.15 240); }          /* always emit the variable even if unused */
@theme { --color-*: initial; --color-primary: oklch(45% 0.2 260); }   /* drop default palette; `--*: initial` clears everything */
@theme { --color-primary-50: color-mix(in oklab, var(--color-primary) 5%, transparent); }  /* alpha scale from one token */
```

Custom utilities replace plugins: `@utility text-gradient { @apply bg-linear-to-r from-primary to-accent bg-clip-text text-transparent; }`.
Container queries are built in (`@container` on the parent, `@md:` on the child); tune sizes with `--container-*`.
