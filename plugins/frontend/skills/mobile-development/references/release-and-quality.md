# Release, testing and security

## CI/CD and signing
- Keep signing material out of the repo: CI secrets plus Fastlane `match` (iOS) / Play App Signing (Android). A lost Android upload key or iOS distribution certificate blocks releases.
- Build numbers must increase monotonically per store; derive them from CI run numbers, not by hand.
- Pipeline order: lint, unit tests, build both platforms, UI/E2E smoke on a simulator, then distribute to TestFlight / Play internal testing. Production release is a manual or staged step (Play staged rollout, iOS phased release).
- OTA updates (EAS Update, CodePush): JS/asset changes only, scoped by runtime version; never use them to bypass store review for behaviour changes.

## Testing
- Pyramid: unit (Jest, `flutter test`, XCTest/Swift Testing) for logic; component/widget tests for screens; a small E2E set (Maestro, Detox, Patrol, XCUITest) on critical journeys (login, purchase, onboarding).
- E2E flakiness comes from animations, network and shared state: disable animations, mock the backend, reset app data per test.
- Test the release configuration at least once per release (minification, Hermes, ProGuard/R8 strip things debug keeps).
- Device matrix: smallest and largest supported screen, one low-memory Android device, current and oldest supported OS.

## Security (OWASP MASVS essentials)
- Credentials in Keychain / Keystore-backed storage; no secrets in the bundle (anything shipped can be extracted).
- TLS only; certificate pinning is optional and must have a rotation plan (a pinned expired cert bricks the app).
- Biometrics unlock a stored secret; they are not authentication by themselves.
- Clear sensitive screens from app-switcher snapshots and disable logging of PII in release builds.
- Validate deep link and notification inputs; do not execute actions without re-checking authorization on the server.

## Accessibility and localisation
- Labels and roles on every interactive element, minimum touch target (44 pt iOS, 48 dp Android), respect system font scaling and Reduce Motion.
- Externalise strings from the start; test long German and right-to-left layouts.
