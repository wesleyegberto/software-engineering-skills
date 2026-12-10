# Vitest / Jest gotchas (mocks, async, fake timers, Testing Library)

Load when a test is flaky, hangs, or a mock does not take effect. Examples use Vitest (`vi`); run once with `CI=true npm test`.

## Structure
- `*.test.ts(x)` next to the code or in `__tests__`; names describe behavior (`does X when Y`); nested `describe` to group.
- Use the same path aliases as `tsconfig` (`@components`, `@services`, ...) in the test config.
- Vary test data and include edge cases, not only the happy path.

## Mocks
- Always mock external dependencies (API/BFF, storage, `next/navigation`).
- `vi.mock('module', () => ({ ... }))` is hoisted to the top of the file; variables used inside the factory must come from `vi.hoisted()`.
- `vi.spyOn(obj, 'method')` for one-off mocks; `vi.fn()` for callbacks; `mockReturnValue` / `mockResolvedValue` / `mockImplementation` for behavior.
- Clean up between tests with `vi.clearAllMocks()` / `vi.resetAllMocks()` / `vi.restoreAllMocks()` in `afterEach` (clear = calls only, reset = also implementations, restore = also spies).
- CSS Modules: `vi.mock('./page.module.css', () => ({ default: new Proxy({}, { get: (_t, p) => String(p) }) }))`.
- Modules importing `server-only` need an alias to a stub in `vitest.config.ts`.

## Async
- Use `async/await` with `resolves` / `rejects`.
- Loading states: use a deferred promise plus `waitFor`:
```ts
let resolveAuth!: (v: unknown) => void;
mockAuth.mockReturnValue(new Promise((r) => { resolveAuth = r; }));
const click = user.click(btn);               // do not await yet
await waitFor(() => expect(btn).toBeDisabled());
resolveAuth(value);
await click;
```
- Per-test timeout: `it('...', async () => {}, 10_000)` or `vi.setConfig({ testTimeout })`.

## Fake timers
- `vi.useFakeTimers()` breaks `userEvent.type()` and `waitFor()` (both rely on `setTimeout`).
- Timer-only tests: use `fireEvent` (synchronous) and `await act(async () => { vi.advanceTimersByTime(ms) })`.
- To combine `userEvent` with fake timers: `userEvent.setup({ advanceTimers: vi.advanceTimersByTime.bind(vi) })` and avoid `waitFor` (use `await act(async () => {})`).
- Always `vi.useRealTimers()` in `afterEach`.

## Testing Library
- Test behavior and accessibility, never Enzyme/implementation details. Query by role/label/text (`getByRole`, `getByLabelText`), not by class.
- `userEvent.setup()` instead of `fireEvent` (except with fake timers).
- With a custom design system, check the classes used in selectors against the real CSS.
- Snapshots only for small, stable output; review the diff before committing.

## Jest <-> Vitest
| Jest | Vitest |
|---|---|
| `jest.fn()` / `jest.spyOn()` | `vi.fn()` / `vi.spyOn()` |
| `jest.mock()` (hoisted) | `vi.mock()` (hoisted; `vi.hoisted` for variables) |
| `jest.useFakeTimers()` | `vi.useFakeTimers()` |
| `jest.requireActual(m)` | `await vi.importActual(m)` |
| `jest.setTimeout(ms)` | `vi.setConfig({ testTimeout: ms })` |
