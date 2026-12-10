# Cross-platform and native integration

For React Native / Expo implementation (navigation, lists, storage, EAS) use the `frontend:react-native-expert` skill; this file covers the decision and what is shared across frameworks.

## Choosing the approach
| Situation | Choice |
|-----------|--------|
| Team is JS/TS, shares code with a React web app | React Native (Expo by default) |
| Custom rendering, heavy animation, one UI on mobile + desktop/web | Flutter |
| Deep OS integration (ARKit, widgets, Live Activities, watch apps), or a single platform | Native (Swift/SwiftUI, Kotlin/Compose) |
| Existing native app, add screens gradually | RN or Flutter in brownfield mode; embed as a module |
| Existing web app, thin shell | Capacitor/PWA; accept the performance ceiling |
Do not switch frameworks inside an existing project unless asked.

## React Native (only the gotchas beyond react-native-expert)
- New Architecture (Fabric, TurboModules): a library without New Architecture support blocks the migration; check each native dependency before enabling it.
- Native modules and config plugins need a development build; Expo Go covers only bundled modules. Prefer an existing Expo module over writing a Swift/Kotlin one.
- Hermes is the engine; avoid `Intl` features it lacks without a polyfill, and test the release build, not only the debug one.
- Over-the-air updates cannot ship native changes: gate them by runtime version.

## Flutter
- State: follow the project's choice (Riverpod, Bloc, Provider); keep widgets small and `const` where possible, and keep `build` free of side effects.
- `setState` on a disposed widget throws: guard async gaps with `if (!mounted) return;` before using `BuildContext`.
- Long lists use `ListView.builder`; heavy parsing goes to `compute`/isolates; images need `cacheWidth/cacheHeight`.
- Platform channels / FFI for native APIs; keep the channel surface small, typed (Pigeon) and tested on both platforms.
- Impeller is the renderer on iOS (and Android where enabled): profile shader jank on a real device in profile mode, never in debug.

## Offline-first and sync
- The local database is the source of truth for the UI; the network updates it. Reads never wait for the network.
- Writes go to an outbox with a client-generated id (idempotent for the server), retried with exponential backoff and jitter when connectivity returns.
- Pick the conflict rule explicitly per entity (last-write-wins with server timestamp, field-level merge, or user prompt) and document it; version rows (`updated_at` or a revision counter) and sync deltas, not full tables.
- Run sync from a foreground trigger and an OS background task; never assume the background one runs.

## Deep links and push
- Handle the cold-start link (app launched by the link) and the warm link (app already running) separately; both must reach the same router.
- Verify ownership: Universal Links (`apple-app-site-association`) and Android App Links (`assetlinks.json`) must be served over HTTPS with no redirects.
- Push tokens rotate: register on every launch and on token refresh; remove tokens the provider reports as invalid. Ask permission in context, not at first launch (iOS grants once).
- Treat notification payloads as untrusted input; navigate only to allow-listed routes.
