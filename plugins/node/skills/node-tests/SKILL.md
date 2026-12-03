---
name: "node-tests"
description: 'Best practices for writing JavaScript/TypeScript tests with Vitest or Jest and Testing Library: structure, mocks, async, timers and React components. Includes Jest equivalents.'
metadata:
  scope: testing
  version: "1.0.0"
---

> Examples use **Vitest** (`vi`) + Testing Library + `userEvent`. Run with `CI=true npm test` (single run).
> For Jest, replace `vi` with `jest` (table at the end).

### Structure
- `*.test.ts` / `*.test.tsx` files next to the code or in `__tests__`
- Names that describe the expected behavior; nested `describe` to group
- Pattern: `describe('Component/Function', () => { it('does X when Y', () => {}) })`
- Aliases identical to `tsconfig` (e.g. `@components`, `@services`, `@util`)
- Varied test data with edge cases (not only the happy path): audit with the `anti-victor` skill

### Mocks
- External dependencies (API/BFF, storage, `next/navigation`) are always mocked
- `vi.mock('module', () => ({ ... }))` at module level; values used in the factory need `vi.hoisted()`
- `vi.spyOn(obj, 'method')` for one-off mocks; `vi.fn()` for callbacks
- `mockReturnValue` / `mockResolvedValue` / `mockImplementation` to define behavior
- Clean up between tests: `vi.clearAllMocks()` / `vi.resetAllMocks()` / `vi.restoreAllMocks()` in `afterEach`
- CSS Modules: `vi.mock('./page.module.css', () => ({ default: new Proxy({}, { get: (_t, p) => String(p) }) }))`
- Modules that import `server-only` need an alias to a stub in `vitest.config.ts`

### Async
- Always `async/await`; use `resolves` / `rejects`
- Loading states: "deferred" promise + `waitFor`
```ts
let resolveAuth!: (v: unknown) => void;
mockAuth.mockReturnValue(new Promise((r) => { resolveAuth = r; }));
const click = user.click(btn);               // do not await yet
await waitFor(() => expect(btn).toBeDisabled());
resolveAuth(value);
await click;
```
- Specific timeout: `it('...', async () => {}, 10_000)` or `vi.setConfig({ testTimeout })`

### Fake timers
- `vi.useFakeTimers()` breaks `userEvent.type()` and `waitFor()` (both use `setTimeout`)
- Cooldown/timer-only tests: use `fireEvent` (synchronous) and `await act(async () => { vi.advanceTimersByTime(ms) })`
- If you need `userEvent` + fake timers: `userEvent.setup({ advanceTimers: vi.advanceTimersByTime.bind(vi) })` and avoid `waitFor` (use `await act(async () => {})`)
- Always `vi.useRealTimers()` in `afterEach`

### Snapshots
- Only for small, stable outputs; review the diff before committing

### React components
- Testing Library, never Enzyme; test behavior and accessibility
- Query by role/label/text (`getByRole`, `getByLabelText`), not by class
- `userEvent.setup()` instead of `fireEvent` (except with fake timers)
- With a custom design system, check the classes used in selectors against the real CSS

### Common matchers
- `toBe`, `toEqual`, `toStrictEqual`, `toBeTruthy/Falsy`, `toBeNull`
- `toBeGreaterThan`, `toBeCloseTo`
- `toMatch(/re/)`, `toContain`, `toHaveLength`, `toHaveProperty('k', v)`
- `toThrow()`, `toThrow(Error)`; jest-dom: `toBeInTheDocument`, `toBeDisabled`, `toHaveAttribute`, `toHaveTextContent`

### Jest ⇄ Vitest
| Jest | Vitest |
|---|---|
| `jest.fn()` / `jest.spyOn()` | `vi.fn()` / `vi.spyOn()` |
| `jest.mock()` (hoisted) | `vi.mock()` (hoisted; use `vi.hoisted` for variables) |
| `jest.useFakeTimers()` | `vi.useFakeTimers()` |
| `jest.requireActual(m)` | `await vi.importActual(m)` |
| `jest.setTimeout(ms)` | `vi.setConfig({ testTimeout: ms })` |
