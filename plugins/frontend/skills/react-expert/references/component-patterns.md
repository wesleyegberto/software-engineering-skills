# Component patterns, forms and accessibility

Load when designing reusable components, compound APIs, forms or keyboard/focus behavior. Basic hooks and memoization live in `hooks-patterns.md` and `performance.md`.

## Composition over configuration

Prefer `children`/slots over a prop per variation. Pass `className` and rest props through. Do not inherit; compose.

## Compound components (shared implicit state)

Use when parts must be arranged freely by the consumer (Tabs, Accordion, Menu, Select). State lives in the root; parts read it through a context and throw when used outside the root.

```tsx
const TabsContext = createContext<{ active: string; setActive: (id: string) => void } | null>(null)
function useTabs() {
  const ctx = useContext(TabsContext)
  if (!ctx) throw new Error('Tab parts must be used within <Tabs>')
  return ctx
}
export function Tabs({ defaultTab, children }: { defaultTab: string; children: React.ReactNode }) {
  const [active, setActive] = useState(defaultTab)
  const value = useMemo(() => ({ active, setActive }), [active])
  return <TabsContext value={value}>{children}</TabsContext>
}
export function Tab({ id, children }: { id: string; children: React.ReactNode }) {
  const { active, setActive } = useTabs()
  return <button role="tab" aria-selected={active === id} onClick={() => setActive(id)}>{children}</button>
}
```

For interactive widgets (tabs, menus, comboboxes, dialogs) prefer a headless library (Radix, React Aria, Base UI) over hand-rolled ARIA.

## Render props / headless hooks

Render props are rarely needed now: extract a custom hook for logic reuse; keep render props only when the parent must inject render-time data into arbitrary child markup (virtualized rows, drag layers).

## Controlled forms

- React 19 forms: `<form action={fn}>` + `useActionState` + `useFormStatus` + `useOptimistic` (see `react-19-features.md`).
- Client-heavy forms: React Hook Form + Zod resolver; validate on blur, re-validate on change after first error.
- Every input has a visible `<label>`; errors use `aria-invalid`, `aria-describedby` pointing at the message, and the first invalid field receives focus on submit. Announce submit results with `role="status"` / `role="alert"`.
- Disable submit only while pending, not while invalid (users cannot discover why).

## Error boundaries

Class component or `react-error-boundary`; wrap each async/independent subtree, not the whole app only. Provide a reset (`resetErrorBoundary`) and log in `onError`. Boundaries do not catch event-handler or async errors: handle those explicitly.

## Keyboard and focus

- Custom interactive elements need role, name, `tabIndex`, and Enter/Space (buttons) or arrow-key (composite widgets, roving `tabIndex`) handling. Use `<button>`/`<a>` first.
- Dialogs: move focus in on open, trap Tab inside, close on Escape, restore focus to the opener on close (the native `<dialog>` + `showModal()` does most of this).
- Route changes in SPAs: move focus to the new page heading or a live region.
- Never remove focus outlines without an equivalent `:focus-visible` style.

## Animation

Framer Motion / Motion: animate `transform`/`opacity` only, use `AnimatePresence` for exit, honor `prefers-reduced-motion` (`useReducedMotion`). Keep layout animations off large lists.
