# State management: decision guide and non-obvious patterns

## Pick by kind of state, then by size

| Kind | Default | Notes |
|------|---------|-------|
| Local UI state | `useState` / `useReducer` | Colocate; lift only when two siblings need it |
| Server state (remote data, caching, mutations) | TanStack Query (or RTK Query if the app is already on Redux Toolkit, SWR / RSC fetch in Next.js) | Never copy it into a client store |
| Shared client state, small/medium | Zustand | Selectors required |
| Shared client state, large team / strict conventions / heavy middleware | Redux Toolkit | Typed hooks via `withTypes` |
| Many independent derived values, fine-grained updates | Jotai | Atoms + derived atoms |
| Rarely changing globals (theme, auth, locale) | Context | Split contexts; memoize the value |
| URL-shareable state (filters, tabs, pagination) | Search params (`nuqs`, router) | Beats any store for deep links |
| Form state | React Hook Form (+ Zod), or `useActionState` in React 19 | Do not put form drafts in global state |

Rules of thumb: keep one primary tool per category (do not mix Redux and Zustand for the same kind of state); do not store derived data, compute it; do not duplicate server data in a store; keep state as close to where it is used as possible.

## Context

- Value object changes every render: wrap in `useMemo` or split into state/dispatch contexts, otherwise all consumers re-render.
- Context is not a store: any change re-renders every consumer. Move frequently changing data to Zustand/Jotai.
- React 19: render `<ThemeContext value={...}>` directly (no `.Provider`), read with `use(ThemeContext)`.

## Zustand

```tsx
const useCartStore = create<CartStore>()(persist((set, get) => ({
  items: [],
  addItem: (item) => set((s) => ({ items: [...s.items, item] })),
  total: () => get().items.reduce((sum, i) => sum + i.price, 0),
}), { name: 'cart-storage' }))

const items = useCartStore((s) => s.items)   // always select; never destructure the whole store
```

- Selecting an object/array built inline (`s => ({a: s.a, b: s.b})`) re-renders every update: use `useShallow` or select primitives separately.
- Large stores: slices pattern (`StateCreator<UserSlice & CartSlice, [], [], UserSlice>`) combined in one `create`; expose narrow hooks (`useUser`) instead of the raw store.
- `persist`: set `name` and `version` + `migrate` when the shape changes; use `partialize` to avoid persisting transient state; with SSR defer hydration to avoid mismatches.

## Redux Toolkit

- `createSlice` (Immer lets reducers "mutate"), `configureStore`, typed `useAppSelector = useSelector.withTypes<RootState>()` and `useAppDispatch = useDispatch.withTypes<AppDispatch>()`.
- Async: `createAsyncThunk` or RTK Query; do not hand-roll fetch + loading flags.
- Migrating legacy Redux: replace action-type constants + switch reducers with `createSlice`, `createStore` with `configureStore`, `connect` with hooks; migrate slice by slice (legacy reducers can live beside slices).

## Jotai

Primitive atoms, derived atoms (`atom((get) => ...)`), write-only action atoms (`atom(null, (get, set) => ...)`), `atomWithStorage` for persistence, async atoms work with Suspense. Clear dependent atoms in the logout action; do not read localStorage inside render.

## TanStack Query

```ts
export const userKeys = {
  all: ['users'] as const,
  lists: () => [...userKeys.all, 'list'] as const,
  list: (f: UserFilters) => [...userKeys.lists(), f] as const,
  detail: (id: string) => [...userKeys.all, 'detail', id] as const,
}
useQuery({ queryKey: userKeys.detail(id), queryFn: () => fetchUser(id), enabled: !!id, staleTime: 5 * 60_000 })
```

- Query key factory per domain; every variable used by `queryFn` must be in the key.
- `gcTime` (formerly `cacheTime`) defaults to 5 min; `staleTime` defaults to 0, set it deliberately to avoid refetch storms.
- Optimistic update: `onMutate` (await `cancelQueries`, snapshot with `getQueryData`, `setQueryData`, return snapshot) -> `onError` (restore snapshot) -> `onSettled` (`invalidateQueries`). For simple cases prefer React 19 `useOptimistic`.
- Prefetch on the server and hydrate (`HydrationBoundary`) in Next.js instead of fetching in effects.

## Client + server state together

Zustand for UI (sidebar, modal), TanStack Query for data; components read both and render skeletons from `isLoading`. Neither store holds the other's data.
