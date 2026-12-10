---
name: mobile-development
description: Router for mobile app work - choosing between React Native, Flutter and native iOS (Swift/SwiftUI) or Android (Kotlin/Compose), and the non-obvious rules for each. Use when building or reviewing a mobile feature, picking a cross-platform approach, working with SwiftUI, Swift concurrency, Core Data/SwiftData, push, deep links, offline sync, app store release, code signing, or mobile security and testing. React Native and Expo implementation detail lives in react-native-expert.
metadata:
  version: "1.0.0"
  domain: frontend
  triggers: mobile app, iOS, Swift, SwiftUI, Android, Flutter, React Native, cross-platform, offline sync, push notifications, deep links, App Store, TestFlight
  role: specialist
  scope: implementation
  output-format: code
  related-skills: react-native-expert, wcag-audit-patterns
---

# Mobile development

Detect first: `app.json`/`app.config.*` + `expo` (Expo), `react-native` in `package.json` (React Native), `pubspec.yaml` (Flutter), `*.xcodeproj`/`Package.swift` (iOS), `build.gradle*` + `AndroidManifest.xml` (Android). Follow the project's architecture, navigation and state libraries; do not introduce a second one.

## Which reference

| Task | Load |
|------|------|
| Swift, SwiftUI, UIKit interop, Core Data/SwiftData, Swift concurrency, App Store review rules, privacy manifests | `references/ios.md` |
| Kotlin, Jetpack Compose, WorkManager/foreground services, Play signing and target SDK, R8, permissions | `references/android.md` |
| Choosing React Native vs Flutter vs native; Flutter specifics; native modules/platform channels; offline-first sync; deep links and push | `references/cross-platform.md` |
| Signing, CI/CD, OTA updates, store release, mobile testing, security, accessibility | `references/release-and-quality.md` |
| React Native / Expo code (navigation, lists, storage, EAS) | skill `react-native-expert` (`frontend:react-native-expert`) |
| Accessibility audit of a UI | `frontend:wcag-audit-patterns` |

## Rules that apply on every platform

1. The platform decides the interaction: back navigation, permissions prompts, keyboard, safe areas and system dialogs follow iOS/Android conventions, not the web's.
2. Test on a real device (or at least both simulators) for gestures, keyboard, permissions, push, background and low-memory behaviour; unit tests do not cover these.
3. Treat the network as unreliable: timeouts, retries with backoff, an offline state and idempotent writes.
4. Secrets and tokens go to Keychain/Keystore (or `expo-secure-store`), never to plain preferences, logs or the bundle.
5. A change is done only after the project's build and tests ran for the platform(s) touched; report what ran on which platform.
