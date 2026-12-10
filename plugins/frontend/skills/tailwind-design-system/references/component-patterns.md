# Component patterns (Tailwind v4 + React 19)

## Utilities

```ts
import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs))
```

Always pass `className` last through `cn()` so consumers can override.

## CVA variants (button)

Order of concerns: base -> variants -> sizes -> states -> overrides. One `cva` per component, exported so other components (e.g. a link styled as a button) reuse it.

```tsx
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        default: 'bg-primary text-primary-foreground hover:bg-primary/90',
        destructive: 'bg-destructive text-white hover:bg-destructive/90',
        outline: 'border border-border bg-background hover:bg-accent',
        ghost: 'hover:bg-accent',
        link: 'text-primary underline-offset-4 hover:underline',
      },
      size: { default: 'h-10 px-4', sm: 'h-9 px-3', lg: 'h-11 px-8', icon: 'size-10' },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)

// React 19: ref is a normal prop, no forwardRef
function Button({ className, variant, size, asChild, ref, ...props }:
  React.ComponentProps<'button'> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return <Comp ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} />
}
```

Icon-only buttons need an accessible name; give touch targets >= 44px on mobile (24px minimum for WCAG 2.5.8).

## Compound components (Card, Dialog parts)

Small function components sharing a root style, each taking `className` and rest props (`Card`, `CardHeader`, `CardTitle`, `CardContent`, `CardFooter`). Use a context only when parts share state (Tabs, Accordion); for interactive widgets build on Radix/Base UI primitives rather than re-implementing ARIA.

## Form controls

- `Label` bound by `htmlFor`/`id` (use `useId()`); error text linked with `aria-describedby`, `aria-invalid={!!error}`; error styling via `aria-invalid:border-destructive`.
- Style states with attribute variants (`aria-invalid:`, `data-[state=open]:`, `disabled:`, `has-[:checked]:`) instead of conditional class strings.
- Input font-size >= 16px on mobile to prevent iOS zoom.

## Responsive grids

Mobile-first; `grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4`. For components that live in variable-width containers use container queries (`@container` / `@md:`), not viewport breakpoints. Auto-fit grids: `grid-cols-[repeat(auto-fit,minmax(16rem,1fr))]`.
