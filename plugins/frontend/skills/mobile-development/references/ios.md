# Native iOS (Swift / SwiftUI)

Only what is easy to get wrong; the model already knows the basics.

## Architecture and state
- SwiftUI first, UIKit through `UIViewRepresentable` / `UIHostingController` only where SwiftUI lacks the control. Match the project's pattern (MVVM with `ObservableObject` vs the Observation framework) and do not mix both in one screen.
- With iOS 17+ prefer `@Observable` + `@State` (owner) / plain property (consumer) / `@Bindable`; with older targets `@StateObject` owns, `@ObservedObject` borrows. Creating an `ObservableObject` with `@ObservedObject` in the view that builds it resets it on every redraw.
- Navigation: `NavigationStack` with a typed path (value-based `navigationDestination`) instead of nested `NavigationLink(destination:)` that builds views eagerly.
- Keep `body` cheap: no formatting, sorting or I/O inside it; give `ForEach` stable `id`s.

## Concurrency (Swift 6)
- UI types are `@MainActor`; mark view models `@MainActor` instead of hopping with `DispatchQueue.main`.
- Crossing actors needs `Sendable` types; resolve the warnings instead of `@unchecked Sendable` or `nonisolated(unsafe)`, which hide data races.
- Tie work to the view lifecycle with `.task { }` (cancelled automatically) rather than unstructured `Task { }` in `onAppear`; check `Task.isCancelled` / `try Task.checkCancellation()` in long loops.
- Capture `[weak self]` in long-lived closures and Combine sinks; store `AnyCancellable`s.

## Persistence
- SwiftData (iOS 17+) for new apps; Core Data when the project already uses it. Never touch a Core Data `NSManagedObject` outside its context's queue; use a background context for imports and pass `NSManagedObjectID`s.
- CloudKit sync requires optional or defaulted attributes and no unique constraints; plan schema migrations before shipping, they cannot be undone for users.
- Keychain for credentials (`kSecAttrAccessibleAfterFirstUnlock` for background use); `UserDefaults` is not secret storage.

## Platform behaviour
- Background work is opportunistic: `BGTaskScheduler` tasks may never run; long uploads use a background `URLSession`. Push (APNs) tokens change; send the current token on every launch.
- Universal links need the `apple-app-site-association` file served over HTTPS without redirects, plus the Associated Domains entitlement.
- Biometrics: `LAContext.canEvaluatePolicy` first, always offer a passcode or other fallback, add `NSFaceIDUsageDescription`.
- Live Activities / widgets run in separate processes: share data through an App Group, never through singletons.
- Dynamic Type, VoiceOver labels, 44 pt touch targets and Reduce Motion are checked at review, not afterwards.

## App Store readiness
- Privacy manifest (`PrivacyInfo.xcprivacy`) with required-reason API declarations, and accurate privacy nutrition labels; third-party SDKs need theirs too.
- Every permission string (`NS*UsageDescription`) states the real reason; a missing one crashes at first use.
- Apps with account creation must offer in-app account deletion; digital goods use StoreKit, not external payment links.
- Guideline 4.8: when third-party social logins are offered, also offer Sign in with Apple or an equivalent privacy-preserving login service (collects only name and email, lets the user hide the email, no ad tracking without consent).

## Verify
`xcodebuild -scheme <S> -destination 'platform=iOS Simulator,name=<device>' build test` (or `swift test` for packages); run SwiftLint/SwiftFormat if configured; profile with Instruments for leaks and hangs when performance is in scope.
