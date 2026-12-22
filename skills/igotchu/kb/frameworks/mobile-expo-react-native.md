# Mobile, React Native & Expo Knowledge Pack

Applies when `react-native`, `expo`, `flutter`, or Android/iOS native manifests are present (`MOB-*`, `FE-PERF-001`, `OPS-LEAK-001`).

## High-Signal Pitfalls
1. **Insecure Credential Storage (`MOB-SEC-001`)**: Never store JWTs, session tokens, refresh tokens, PINs, or API secrets in React Native `AsyncStorage`, Android `SharedPreferences`, or iOS `UserDefaults` (readable via device backups or rooted inspection). Require `expo-secure-store`, `react-native-keychain`, EncryptedSharedPreferences, or `flutter_secure_storage`.
2. **Cleartext Traffic, Debuggable Builds & Backups**: Production `AndroidManifest.xml` must not enable `android:usesCleartextTraffic="true"` (except debug-only manifests for Metro dev), `android:debuggable="true"`, or unrestricted `android:allowBackup="true"`. iOS `Info.plist` must avoid `NSAllowsArbitraryLoads: true` without domain justification.
3. **Deep Links & Universal Links (`MOB-DEEP-001`)**: Validate scheme/domain origin, verify Associated Domains (`apple-app-site-association`) / Digital Asset Links (`assetlinks.json`), sanitize route params, and never trust redirect query params with auth tokens without signature/PKCE state checks.
4. **Performance, Bundle & Memory Hygiene**: Replace `ScrollView` wrapping dynamic lists with `FlatList` / `FlashList` (note: FlashList v2 deprecated `estimatedItemSize`, check installed version!), clean up native `AppState` / `BackHandler` / `Linking` subscriptions on unmount, and analyze JS/Hermes bundle barrel imports.
5. **Permissions & Forced Upgrades**: Request sensitive permissions (`CAMERA`, `ACCESS_FINE_LOCATION`, `READ_CONTACTS`) strictly in-context with OS rationale strings, and ensure API version/force-update handling for older installed mobile binaries.
