---
name: react-expert
description: Use when building or reviewing React 19.2+ code - component architecture and reusable patterns (compound components, custom hooks, forms, error boundaries, keyboard/focus), state management decisions (Context, Zustand, Redux Toolkit, Jotai, TanStack Query), Server Components, performance optimization, Suspense, React 19 features (<Activity>, useEffectEvent, cacheSignal, form actions, use()).
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.0.0"
  domain: frontend
  triggers: React, React patterns, compound components, state management, JSX, hooks, useState, useEffect, useContext, Server Components, React 19, React 19.2, Suspense, TanStack Query, Redux, Zustand, component, frontend, Activity, useEffectEvent, cacheSignal, Performance Tracks
  role: specialist
  scope: implementation
  output-format: code
  related-skills: nextjs-expert, e2e-testing-patterns, wcag-audit-patterns
---

# React Expert

Single entry point for React work. Detect the project's React version, router (Vite/React Router vs Next.js), state and test libraries first and follow them; do not introduce a second tool for the same job.

## Core Workflow

1. Map component hierarchy, state kinds (local / server / shared client / URL / form) and data flow.
2. Pick patterns: state via `references/state-management.md`, components via `references/component-patterns.md`.
3. Implement in TypeScript (strict) with error boundary + Suspense around async subtrees.
4. Optimize only after measuring (React DevTools Profiler); with React Compiler enabled, drop manual `memo`/`useMemo`/`useCallback` unless profiling says otherwise.
5. Test with React Testing Library (queries by role); then check the acceptance list below.

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Component patterns, forms, error boundaries, keyboard/focus, animation | `references/component-patterns.md` | Creating or reviewing any reusable component |
| State management | `references/state-management.md` | Choosing/implementing Context, Zustand, Redux Toolkit, Jotai, TanStack Query; optimistic updates |
| React 19 / 19.2 | `references/react-19-features.md` | `use()`, `useActionState`, form actions, `<Activity>`, `useEffectEvent`, `cacheSignal` |
| Server Components | `references/server-components.md` | RSC, async components, client boundaries |
| Hooks | `references/hooks-patterns.md` | Custom hooks, effect cleanup, `useCallback`/`useMemo` |
| Performance | `references/performance.md` | memo, lazy loading, virtualization, slow renders, transitions |
| Testing | `references/testing-react.md` | Testing Library, mocking |
| Legacy migration | `references/migration-class-to-modern.md` | Class components, old lifecycle code |
| Worked examples | `references/code-examples.md` | useFetch, ErrorBoundary, form actions, optimistic updates |

For Next.js specifics (caching, routing, Server Actions) load `nextjs-expert` instead of re-deriving them here.

## Rules that are easy to get wrong

- Never mutate state; stable unique `key` (not array index for dynamic lists).
- Every effect that subscribes/sets timers cleans up; prefer deriving values during render, event handlers, or `useEffectEvent` over effects.
- No functions/objects created in JSX passed to memoized children.
- `startTransition`/`useDeferredValue` for non-urgent updates; `React.lazy` for heavy routes/widgets.
- Mark Client Components `'use client'` only at interactive leaves.
- No `import React` needed (JSX transform). Class components only for error boundaries (or use `react-error-boundary`).
- Semantic HTML first; ARIA only where no native element fits. Escalate full audits to `wcag-audit-patterns`.

## Component scaffold

```tsx
interface ExampleProps { id: string; onAction: (id: string) => void }

export function Example({ id, onAction }: ExampleProps) {
  return (
    <ErrorBoundary fallback={<div role="alert">Something went wrong</div>}>
      <Suspense fallback={<div aria-busy="true">Loading…</div>}>
        <ExampleContent id={id} onAction={onAction} />
      </Suspense>
    </ErrorBoundary>
  )
}
```

## Done when

- `tsc --noEmit` clean with `strict`; no Strict Mode warnings.
- Semantic HTML, keyboard operable, labelled controls.
- Non-trivial branches covered by Testing Library tests.
- Async/fetch subtrees wrapped by error boundary and Suspense.
