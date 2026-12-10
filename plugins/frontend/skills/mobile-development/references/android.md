# Android (Kotlin / Jetpack Compose) rules

Only the non-obvious rules; the model already knows the basics.

## Compose state
- Hoist state: a composable takes `value` + `onValueChange` (or state + event lambdas) and owns no state it does not need to; keep screen state in a `ViewModel` exposed as `StateFlow`, collected with `collectAsStateWithLifecycle()`.
- `remember` survives recomposition only; use `rememberSaveable` for UI state that must survive rotation and process death (it needs a `Bundle`-able type or a custom `Saver`). Never put large objects in it.
- Pass stable/immutable types (or `@Immutable`/`@Stable`) and lambdas that do not capture changing state; use `key` in lazy lists; read fast-changing state (scroll, animation) inside `Modifier` lambdas or `derivedStateOf`, not in the composition body.
- Side effects only in `LaunchedEffect`/`DisposableEffect`/`rememberCoroutineScope`, never in the composable body.

## Background work
- Deferrable, must finish even if the app is killed or the device reboots: WorkManager (constraints, backoff, unique work).
- User-visible, ongoing, time-critical work (playback, navigation, active call): foreground service with the correct `foregroundServiceType` declared in the manifest plus its type permission; persistent notification required.
- Exact alarms and `START_STICKY` services are restricted on recent Android versions; prefer WorkManager unless the use case is an alarm clock/calendar.

## Platform behaviour
- Edge-to-edge is the default on recent target SDKs: call `enableEdgeToEdge()`, apply `WindowInsets` (`safeDrawing`, `imePadding`) to content and scrolling lists, and do not hard-code status/navigation bar heights.
- Predictive back: use `BackHandler`/`PredictiveBackHandler` (or `OnBackPressedCallback`) and opt in via `android:enableOnBackInvokedCallback`; do not intercept `KEYCODE_BACK`/`onBackPressed()`.
- Target SDK: Google Play requires new apps and updates to target a recent API level by a yearly deadline; check the current Play requirement before release and read the behaviour-change notes for that level.

## Release
- Use Play App Signing: Google holds the app signing key, you keep only the upload key (which can be reset if lost). Never lose or commit the keystore; keep passwords in CI secrets.
- Publish an Android App Bundle (`.aab`), not an APK.
- R8 shrinks and obfuscates release builds: add keep rules for anything reached by reflection or by name (JSON models without codegen, `Class.forName`, JNI, serialization, `@Keep`-less DI). Test the minified release build, not just debug; keep the mapping file for crash deobfuscation.

## Permissions
- Request at the point of use, never at startup. Flow: check -> if `shouldShowRequestPermissionRationale` show an in-app rationale -> request via `ActivityResultContracts.RequestPermission` -> handle "denied" and "don't ask again" by degrading the feature or linking to app settings.
- Prefer scoped alternatives (photo picker, `ACTION_OPEN_DOCUMENT`, coarse location) over broad permissions; declare only what is used.
