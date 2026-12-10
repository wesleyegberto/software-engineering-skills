---
name: javascript-expert
description: Entry point for modern JavaScript (ES2023+) on Node.js and the browser — async patterns and error handling, ESM vs CommonJS, Node.js core APIs (streams, fs, worker threads), browser APIs (Fetch, Web/Service Workers), coding conventions and naming, performance and memory. Use when writing, refactoring or reviewing JavaScript/TypeScript code, modernizing legacy code (ES6+, promises, destructuring, generators), choosing module formats, debugging async or event-loop behavior, or applying JS coding standards. Replaces the former javascript-modern-patterns and javascript-coding-standards skills.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "2.0.0"
  domain: language
  triggers: JavaScript, ES2023, ES6, modern JavaScript, refactor legacy JS, async await, promises, Node.js, vanilla JavaScript, Web Workers, Fetch API, browser API, module system, ESM, CommonJS, coding standards, naming conventions
  role: specialist
  scope: implementation
  output-format: code
---

# JavaScript Expert

Single entry point for JavaScript language and runtime questions. Detect the context first, then load only the reference that applies.

## First, detect

Read `package.json` (`type`, `engines`, `exports`), the lockfile, tsconfig/eslint/prettier config and browserslist. Use the module system, Node version and style already in the project; do not introduce ESM into a CommonJS codebase (or the reverse) as a side effect of a feature.

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Conventions | `references/coding-conventions.md` | Style, naming, immutability, error handling, pitfalls, review of JS/TS code |
| Modern syntax | `references/modern-syntax.md` | Optional chaining, private fields, top-level await, array/object/string additions, iterator helpers |
| Async | `references/async-patterns.md` | Promise combinators, concurrency limits, cancellation (`AbortController`), async generators, event loop |
| Modules | `references/modules.md` | ESM vs CJS interop, dynamic import, `package.json` `exports`, circular dependencies |
| Node.js | `references/node-essentials.md` | `fs/promises`, streams, EventEmitter, worker threads, child processes, cluster |
| Browser | `references/browser-apis.md` | Fetch, Web/Service Workers, storage, observers, performance APIs |

Related skills: `node:typescript-advanced-types` (types), `node:javascript-testing-patterns` (tests), `node:nodejs-backend-patterns` (servers), `node:playwright-expert` (browser E2E).

## Decision rules

- New code: ESM, `const`/`let`, `async/await`, optional chaining and `??`, `structuredClone`, `Array.prototype.toSorted`/`with` when the runtime supports them (check `engines`/browserslist before using ES2023+ features).
- Independent async work: `Promise.all`; tolerate partial failure: `Promise.allSettled`; first success: `Promise.any`; bounded concurrency: a small pool/queue (not `Promise.all` over thousands of items).
- Every `fetch`/outbound call gets a timeout (`AbortSignal.timeout`) and an `ok` check; every promise is awaited, returned or caught.
- Large or streaming data: streams with `pipeline` from `node:stream/promises`, not reading whole files into memory.
- CPU-bound work: worker threads / Web Workers; never block the event loop with sync I/O or long loops.
- Callbacks only where an API demands them; promisify (`util.promisify`, `fs/promises`) at the edge.
- Prefer small pure functions and immutable updates; use classes when state and behavior belong together (private `#fields`), not by default.
- Watch for leaks: unremoved listeners, timers, unbounded caches/Maps (use `WeakMap`/`WeakRef` or an LRU with a cap).

## Output

For implementation requests deliver the module with clean exports, tests (see `node:javascript-testing-patterns`), JSDoc only on public APIs, and a short note on the non-obvious choices.
