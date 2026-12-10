# App architecture: auth gate, offline-first, native services, EAS

Load when wiring authentication, offline support, native device APIs or build/release pipelines in an Expo app.

## Expo vs bare React Native

Default to Expo (managed + config plugins + EAS Build). Go bare only when a required native SDK cannot be wrapped by a config plugin or custom dev client. Native modules in Expo require a development build (`developmentClient: true`), not Expo Go.

## Auth gate with Expo Router

Keep tokens in `expo-secure-store` (never AsyncStorage). Redirect from one place only (the root layout) based on the first route segment, and render a splash until the initial token check finishes, otherwise the app flashes the login screen.

```tsx
// providers/AuthProvider.tsx (essentials)
const segments = useSegments()
const router = useRouter()

useEffect(() => {
  if (isLoading) return                       // token check still running
  const inAuthGroup = segments[0] === '(auth)'
  if (!user && !inAuthGroup) router.replace('/login')
  else if (user && inAuthGroup) router.replace('/(tabs)')
}, [user, segments, isLoading])

async function checkAuth() {
  try {
    const token = await SecureStore.getItemAsync('authToken')
    if (token) setUser(await api.getUser(token))
  } catch {
    await SecureStore.deleteItemAsync('authToken') // invalid/expired token: clear it
  } finally {
    setIsLoading(false)
  }
}
```

Sign-out must clear the secure token AND the query cache (`queryClient.clear()`), or the next user sees the previous user's data.

## Offline-first with TanStack Query

Three things make it work: connectivity wired into `onlineManager`, `networkMode: 'offlineFirst'`, and a persisted cache with `gcTime` at least as long as the persister `maxAge`.

```ts
onlineManager.setEventListener((setOnline) =>
  NetInfo.addEventListener((s) => setOnline(!!s.isConnected)))

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { gcTime: 24 * 60 * 60 * 1000, staleTime: 5 * 60 * 1000, retry: 2, networkMode: 'offlineFirst' },
    mutations: { networkMode: 'offlineFirst' },
  },
})
// <PersistQueryClientProvider client={queryClient} persistOptions={{ persister: createAsyncStoragePersister({ storage: AsyncStorage }) }}>
```

Optimistic mutation skeleton: `onMutate` (cancel queries, snapshot, `setQueryData`, return snapshot) → `onError` (restore snapshot) → `onSettled` (invalidate). Use `placeholderData: (prev) => prev` to avoid list flicker while revalidating. Paused mutations resume when `onlineManager` flips online; give mutations a `mutationKey` + `setMutationDefaults` so they can resume after an app restart.

## Native services (wrap each in a thin module)

- Wrap every device API in `services/<name>.ts` so screens never import `expo-*` directly (easy to mock, one place for platform guards).
- Haptics: guard with `Platform.OS !== 'web'`.
- Biometrics: check `hasHardwareAsync()` then `isEnrolledAsync()` before `authenticateAsync()`; always offer a passcode fallback.
- Push notifications: on Android create the notification channel BEFORE requesting permission; read `projectId` from `Constants.expoConfig?.extra?.eas?.projectId`; get the token with `Notifications.getExpoPushTokenAsync({ projectId })`; return `null` (do not throw) when permission is denied. Set the foreground handler once at module load.

## EAS Build, Submit, Update

```json
{
  "cli": { "version": ">= 5.0.0" },
  "build": {
    "development": { "developmentClient": true, "distribution": "internal", "ios": { "simulator": true } },
    "preview": { "distribution": "internal", "android": { "buildType": "apk" } },
    "production": { "autoIncrement": true }
  },
  "submit": { "production": { "ios": { "ascAppId": "<id>" }, "android": { "serviceAccountKeyPath": "./play-key.json" } } }
}
```

```bash
eas build --platform ios --profile development
eas build --platform all --profile production
eas submit --platform ios            # and android
eas update --branch production --message "Bug fixes"   # OTA: JS/assets only, no native changes
```

OTA updates cannot ship native code changes: any new native module or SDK bump needs a new store build (use `runtimeVersion` to keep builds and updates compatible). Never commit store credentials or service-account keys; use EAS secrets.

## Performance extras not in list-optimization.md

- Prefer `@shopify/flash-list` (with `estimatedItemSize`) over FlatList for long lists; memoize row components and keep `renderItem`/`keyExtractor` stable.
- Animations on the UI thread with Reanimated; never drive animations with `setTimeout`/`waitFor`.
- Wrap screens in an error boundary; a mobile crash closes the app.
