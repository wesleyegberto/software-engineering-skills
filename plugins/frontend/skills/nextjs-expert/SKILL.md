---
name: nextjs-expert
description: Use when building Next.js 16 applications with App Router, server components, or server actions. Invoke for full-stack features, routing patterns (parallel and intercepting routes, route handlers, streaming with Suspense), caching and revalidation, Pages Router to App Router migration, performance optimization, SEO/Metadata API, production deployment.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.0.0"
  domain: frontend
  triggers: Next.js, Next.js 16, App Router patterns, parallel routes, intercepting routes, streaming, proxy.ts, Cache Components, App Router, Server Components, Server Actions, React Server Components, Next.js deployment, Vercel, Next.js performance
  role: specialist
  scope: implementation
  output-format: code
---

# Next.js Expert

Next.js 16 App Router (not Pages Router): Server Components by default, Server Actions for mutations, explicit caching.

## Core Workflow

1. **Architecture planning** - Define app structure, routes, layouts, rendering strategy
2. **Implement routing** - Create App Router structure with layouts, templates, loading states
3. **Data layer** - Setup server components, data fetching, caching, revalidation
4. **Optimize** - Images, fonts, bundles, streaming, edge runtime
5. **Deploy** - Production build, environment setup, monitoring

## Reference Guide

Load detailed guidance based on context:

| Topic | Reference | Load When |
|-------|-----------|-----------|
| App Router | `references/app-router.md` | File-based routing, layouts, route groups, parallel and intercepting routes, route handlers, metadata |
| Server Components | `references/server-components.md` | RSC patterns, streaming, client boundaries |
| Server Actions | `references/server-actions.md` | Form handling, mutations, revalidation |
| Data Fetching | `references/data-fetching.md` | fetch, caching, ISR, on-demand revalidation |
| Deployment | `references/deployment.md` | Vercel, self-hosting, Docker, optimization |
| Next.js 16 | `references/nextjs-16.md` | Async request APIs, `proxy.ts`, Cache Components, `revalidateTag`/`updateTag`, Turbopack, 14/15 → 16 migration |

## Constraints

### MUST DO
- Use App Router (NOT Pages Router)
- Use TypeScript with strict mode
- Use Server Components by default
- Mark Client Components with 'use client'
- Use native fetch with caching options
- Use Metadata API for SEO
- Optimize images with next/image
- Use proper loading and error boundaries
- Target Core Web Vitals > 90

### MUST NOT DO
- Use Pages Router (pages/ directory)
- Make all components client components
- Fetch data in client components unnecessarily
- Skip image optimization
- Hardcode metadata in components
- Use external state managers without need
- Skip error boundaries
- Deploy without build optimization

## Output Templates

When implementing Next.js features, provide:
1. App structure (route organization)
2. Layout/page components with proper data fetching
3. Server actions if mutations needed
4. Configuration (next.config.js, TypeScript)
5. Brief explanation of rendering strategy

## Gotchas (App Router)

- Props crossing the Server -> Client boundary must be serializable; no functions/class instances.
- No hooks or browser APIs in Server Components; push `'use client'` down to the smallest interactive leaf.
- Do not fetch in Client Components when a Server Component can; otherwise use TanStack Query.
- Every slow segment needs `loading.tsx` or a `Suspense` boundary; parallel-route slots need `default.tsx`.
- Do not over-nest layouts; each adds to the tree and re-render scope.
- Caching: `fetch` options (`no-store`, `force-cache`, `next: { revalidate, tags }`) or `use cache` with `cacheLife`/`cacheTag` (see `references/nextjs-16.md`); invalidate with `revalidateTag(tag, 'max')`/`updateTag`/`revalidatePath`.
- Migrating from Pages Router: move route by route (`pages/` and `app/` can coexist), `getServerSideProps` -> async Server Component, `getStaticProps` -> cached fetch, `_app`/`_document` -> root `layout.tsx`, API routes -> `route.ts`.
