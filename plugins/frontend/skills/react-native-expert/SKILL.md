---
name: react-native-expert
description: Use when building, architecting or releasing cross-platform mobile apps with React Native or Expo. Invoke for Expo Router/React Navigation, auth flows, offline-first sync with React Query, platform-specific code (iOS/Android), native modules and device APIs, FlatList/FlashList optimization, AsyncStorage/MMKV, EAS Build/Submit/OTA updates.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "2.0.0"
  domain: frontend
  triggers: React Native, Expo, Expo Router, EAS, mobile app, iOS, Android, cross-platform, native module, offline-first, FlashList, React Navigation
  role: specialist
  scope: implementation
  output-format: code
  related-skills: react-expert, tests-expert
---

# React Native Expert

Default stack: Expo (managed workflow) + Expo Router + TypeScript, TanStack Query for server state, Zustand for client state, Reanimated for animation, MMKV/SecureStore for storage. Detect the project's actual versions and conventions first and follow them (Expo Router vs React Navigation, FlatList vs FlashList).

## Core Workflow

1. Setup: Expo Router (or React Navigation), TypeScript, feature-based folders.
2. Implement screens with explicit platform handling (safe areas, keyboard, Android back button).
3. Optimize lists, images and subscriptions.
4. Verify on both platforms (real devices for gestures, keyboard, permissions, push).

## Reference guide

| Topic | Reference | Load when |
|-------|-----------|-----------|
| Navigation | `references/expo-router.md` | Tabs, stacks, deep linking, typed routes |
| Platform code | `references/platform-handling.md` | iOS/Android differences, SafeArea, keyboard |
| Lists | `references/list-optimization.md` | FlatList/FlashList tuning, memoization |
| Storage | `references/storage-hooks.md` | AsyncStorage, MMKV, persistence hooks |
| Project structure | `references/project-structure.md` | Folder layout, new project setup |
| App architecture | `references/app-architecture.md` | Auth gate, offline-first with React Query, native services (biometrics, push, haptics), EAS Build/Submit/OTA |

## Rules that are easy to get wrong

- Lists: FlatList/FlashList/SectionList, never ScrollView + map for long data; memoize rows and keep `renderItem`/`keyExtractor` stable.
- Wrap screens in `SafeAreaView`/safe-area insets; use `KeyboardAvoidingView` on forms; handle Android hardware back.
- No hardcoded dimensions (use flex / `useWindowDimensions`); avoid inline style objects in hot paths (`StyleSheet.create`).
- Always unsubscribe listeners/timers in effect cleanup (NetInfo, AppState, Keyboard, notifications).
- Animations: Reanimated on the UI thread, not `setTimeout`/`waitFor`.
- Secrets/tokens: `expo-secure-store`, never AsyncStorage or bundled env vars. OTA updates cannot ship native changes.
- Native modules need a development build; Expo Go only covers the bundled SDK modules.

## Output

Component code in TypeScript, the platform-specific handling called out, navigation integration, and a note on performance and what was verified on which platform.
