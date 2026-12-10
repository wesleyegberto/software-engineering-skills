# JavaScript / TypeScript coding conventions

Load when writing or reviewing JS/TS code for style, naming, structure and common pitfalls. Project lint/format config always wins over this file.

## Naming and structure
- Variables are nouns, booleans read as questions (`isActive`, `hasAccess`, `canRetry`); functions are verb-noun (`fetchOrder`, `calculateTotal`, `isValidEmail`).
- Replace magic numbers/strings with named constants carrying the unit (`DEBOUNCE_DELAY_MS`, `MAX_RETRIES`).
- Files: components `PascalCase.tsx`, hooks `useThing.ts`, utilities `camelCase.ts`, types `thing.types.ts` (or follow the existing project pattern).
- Functions over ~40-50 lines or 3+ levels of nesting: split, and use early returns/guard clauses instead of pyramids.
- One responsibility per module; no barrel files that re-export everything in hot paths (hurts tree shaking and circular imports).

## Immutability and data
- Never mutate parameters or shared state: spread (`{ ...user, name }`, `[...items, item]`), `toSorted`/`toSpliced`/`with` on Node 20+ instead of in-place `sort`/`splice`.
- `structuredClone` for deep copies (not `JSON.parse(JSON.stringify())`, which drops Dates, Maps, undefined).
- `const` by default; `let` only for reassignment; never `var`.

## Async and errors
- Independent awaits run in parallel with `Promise.all` (or `Promise.allSettled` when partial failure is acceptable); sequential `await` in a loop only when order or backpressure matters.
- Never leave a promise floating: `await` it, return it, or attach `.catch` (enable `@typescript-eslint/no-floating-promises`).
- Do not wrap an already-async call in `new Promise`; do not `return await` outside try/catch.
- Check `response.ok` after `fetch` (it does not reject on 4xx/5xx); set timeouts with `AbortSignal.timeout(ms)`.
- Throw `Error` subclasses (with `cause`), not strings; catch only where you can handle or add context; rethrow otherwise. `catch (e)` is `unknown` in TS: narrow before use.
- Remove event listeners, timers and subscriptions on teardown; they are the usual memory-leak source.

## Types (TypeScript)
- No `any`; use `unknown` and narrow. Explicit return types on exported functions; infer locals.
- Model state with discriminated unions rather than several optional booleans. See `node:typescript-advanced-types`.
- Validate untrusted input at the boundary (Zod/Joi); do not trust a cast.

## Comments and docs
- Comment why (constraints, trade-offs, non-obvious workarounds), not what. JSDoc/TSDoc on public APIs only; delete commented-out code.

## Performance basics
- Measure before optimizing. Debounce user-driven calls, throttle scroll/resize; memoize only pure, expensive computations with stable keys.
- Avoid N+1 queries (batch or join), select only needed columns, paginate unbounded lists.
- Lazy-load heavy modules with `import()` on the rare path.

## Pitfalls checklist
- `this` lost in callbacks: use arrow functions or bind.
- `==` coercion, `parseInt` without radix, `Array.prototype.sort` default string comparison, floating-point money (use integer minor units or a decimal library).
- `for...in` on arrays; `forEach` with `await` (does not wait); mutation inside `map`.
- Large synchronous loops or sync fs/crypto on the event loop in Node.

## React notes
- Use functional state updates when the next state depends on the previous one: `setCount(prev => prev + 1)`.
- No nested ternaries in JSX (extract a variable or small component); type component props explicitly.
