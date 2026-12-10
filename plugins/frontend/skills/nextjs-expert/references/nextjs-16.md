# Next.js 16 — what changed (and how to write it today)

Target: **Next.js 16.2 + React 19.2 + Turbopack**, Node 20.9+. Old patterns (13/14/15), shown after "Before", must not be copied.

## Request APIs are async

`params`, `searchParams`, `cookies()`, `headers()` and `draftMode()` return a `Promise`. Synchronous access was removed.

```tsx
// Before (14): export default function Page({ params }: { params: { id: string } })
export default async function Page({ params, searchParams }: {
  params: Promise<{ id: string }>
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>
}) {
  const { id } = await params
  const { page } = await searchParams
}

// Server Action / Route Handler
const cookieStore = await cookies()
cookieStore.set('theme', 'dark')
const h = await headers()
```

In Client Components use `use(params)` (React) instead of `await`.

## `middleware.ts` → `proxy.ts`

The `middleware.ts` file is **deprecated**; use `proxy.ts` (at the root or in `src/`) exporting `proxy` (or default). It runs on the Node.js runtime (not Edge). Same API (`NextRequest`/`NextResponse`, `config.matcher`).

```ts
// src/proxy.ts
import { NextResponse, type NextRequest } from 'next/server'
export function proxy(request: NextRequest) {
  return NextResponse.next()
}
export const config = { matcher: ['/((?!_next|api|.*\\..*).*)'] }
```

Codemod: `npx @next/codemod@canary middleware-to-proxy .`. In projects that still use `middleware.ts`, migrating is a separate task (check the matcher rules first, e.g. SSO routes and Server Actions).

## Cache Components (`use cache`)

Opt-in via `cacheComponents: true` in `next.config.ts`. Replaces `unstable_cache`, `experimental.ppr` and the per-segment `dynamic`/`revalidate` flags. Everything is dynamic by default; cache explicitly.

```tsx
'use cache'
import { cacheLife, cacheTag } from 'next/cache'

export async function getProducts() {
  cacheLife('hours')
  cacheTag('products')
  return fetch(`${process.env.API_URL}/products`).then(r => r.json())
}
```

## Invalidation

```ts
import { revalidateTag, updateTag, refresh } from 'next/cache'

revalidateTag('products', 'max') // 2nd argument (cacheLife profile) is required; stale-while-revalidate
updateTag('products')            // Server Actions only: expires and reads the fresh data in the same request (read-your-writes)
refresh()                        // Server Actions only: refreshes uncached data
```

## Other changes

- **Turbopack is the default bundler** (`next dev`/`next build`); `--turbopack` is no longer needed. Config moved from `experimental.turbo` to top-level `turbopack`.
- **`next lint` was removed**: run ESLint/Biome directly (`"lint": "eslint"`).
- `next/legacy/image` e `images.domains` deprecated → `next/image` with `images.remotePatterns`.
- `next/form` (`<Form>`) for GET forms with prefetch and client-side navigation.
- React 19.2: `useActionState` (replaces `useFormState`), `useOptimistic`, `use`, `<Activity>`, `useEffectEvent`; `ref` as a prop (no `forwardRef`).
- `generateStaticParams` and `generateMetadata` also receive `params` as a `Promise`.

## 14/15 → 16 migration checklist

1. `await` `params`/`searchParams`/`cookies()`/`headers()`.
2. Rename `middleware.ts` → `proxy.ts` (export `proxy`).
3. `revalidateTag(tag, 'max')`; use `updateTag` in Server Actions that need to read their own write.
4. `useFormState` → `useActionState` (import from `react`).
5. Remove `next lint`, `experimental.ppr`, `unstable_cache` (→ `use cache`).
