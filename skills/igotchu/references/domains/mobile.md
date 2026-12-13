# Mobile engineering

Covers native iOS/Android, React Native/Expo, Flutter and Capacitor apps. The device is untrusted and the network is unreliable, and released binaries live on for months, so the backend must keep serving old app versions.

## When this applies

- Discovery signal `mobile` is strong: `AndroidManifest.xml`, `*.xcodeproj`, `Info.plist`, `pubspec.yaml`, or `react-native`/`expo`/`@capacitor/core` imports.
- A web app wrapped in a WebView or Capacitor also gets the frontend rules. Its native shell config (cleartext, deep links, permissions) still applies.
- Backend changes consumed by a shipped mobile app pull in the compatibility rules below even if the app is in another repo. Ask where the app lives.

## Commonly overlooked — by task

### Storing tokens, credentials or sensitive data
- Use Keychain/Keystore (`expo-secure-store`, `react-native-keychain`, `flutter_secure_storage`). Never AsyncStorage, SharedPreferences, UserDefaults or plain files. [MOB-SEC-001]
- Exclude secrets from cloud/device backups (`allowBackup` rules, iOS data-protection class). [MOB-CFG-001]
- No API secrets in the bundle. Anything shipped in the app is public; use a backend proxy for privileged keys. [SEC-SECRETS-004, SEC-SECRETS-001]
- Clear sensitive data on logout and on account switch, including caches, image caches and the offline DB. [MOB-SEC-001]

### Authentication lifecycle
- Short-lived access token plus a refresh token in secure storage, refreshed proactively, with a single-flight refresh so parallel 401s do not stampede. [MOB-SEC-001, SEC-AUTH-001]
- Server-side revocation: logout, password change and device removal must invalidate refresh tokens. [SEC-SESS-001]
- OAuth/OIDC on mobile uses the system browser with PKCE, never an embedded WebView that captures credentials. [MOB-DEEP-001]
- Biometric unlock is a local gate on a stored credential, not authentication to the server.

### Network calls
- Cleartext disabled (`usesCleartextTraffic`, network security config, ATS); any exception is scoped to dev builds. [MOB-NET-001]
- Every request has a timeout. Retry only idempotent requests, with backoff. Show the user an offline/retry state. [MOB-OFF-001, BE-TIMEOUT-001, BE-RETRY-001]
- Mutations retried after a network drop need an idempotency key from the client, because the first attempt may have succeeded. [BE-IDEMP-001]
- Certificate pinning only with a rotation plan (backup pins, remote kill switch). A wrong pin bricks the app. [MOB-NET-001]

### Offline support and sync
- Decide explicitly (a product question): read-only cache, queued writes, or full offline. [MOB-OFF-001]
- Queued writes must be durable across app kills, carry idempotency keys and have a conflict policy (last-write-wins, server-wins or merge). [MOB-OFF-001, BE-IDEMP-001]
- Schema migrations for local DBs (SQLite/Realm/WatermelonDB) need tests that upgrade from the oldest supported version.

### Releasing a new version / changing the backend API
- Old versions keep working: backend changes are additive, and removed fields are tolerated for N releases. [MOB-REL-001, BE-API-001, FS-COMPAT-001]
- Minimum-supported-version check with a forced-update path (store link) and a soft-update prompt. [MOB-REL-001]
- Send the app version and platform in a header so the backend can branch, measure adoption and block broken versions. [MOB-REL-001]
- Use staged rollout (Play staged release, App Store phased release) and watch crash-free rate before going to 100%. [OPS-OBS-001]
- OTA updates (Expo Updates/CodePush) must respect store policy and the native-binary compatibility of the JS bundle (runtime version).

### Permissions
- Request at the point of use, with a rationale, and handle denial and "don't ask again". [MOB-PERM-001]
- Every declared permission maps to a feature. Remove unused SDK-transitive permissions (merged manifest). [MOB-PERM-001]
- Store privacy declarations (Data Safety, privacy nutrition labels, iOS privacy manifest) match actual SDK behaviour. [SEC-PRIV-001]

### Deep links and push notifications
- Treat deep-link parameters as untrusted input. Sensitive actions need confirmation, and verified App Links/Universal Links are used for auth callbacks. [MOB-DEEP-001]
- Push payloads must not carry sensitive data (they appear on lock screens and in provider logs). Send an id and fetch over an authenticated API.
- Push tokens rotate: update them on each launch, delete them server-side on logout, and handle `Unregistered` responses.

### App lifecycle and performance
- Handle background, foreground and termination: in-flight requests, timers, and re-auth after long background. [MOB-OFF-001]
- Watch cold-start time, JS bundle size (RN), list virtualization, image sizing/caching and main-thread work. Measure on a low-end Android device, not a flagship.
- Crash and ANR reporting (Sentry, Crashlytics) with source maps or dSYMs uploaded per release. [OPS-OBS-001]

### Device compatibility and accessibility
- Declare min OS versions and test on the oldest supported OS and a low-memory device; feature-detect newer APIs.
- Support dynamic type/font scaling, screen readers (VoiceOver/TalkBack labels), sufficient touch targets and dark mode. Mobile a11y issues mirror WCAG. [FE-A11Y-001]
- Handle locale, RTL layouts, time zones and small screens/foldables; never hard-code date or number formats.

### Analytics, third-party SDKs and privacy
- Every SDK (analytics, ads, crash, attribution) is a data processor and a supply-chain dependency. Review its data collection and permissions, and pin its version. [SEC-PRIV-001, SC-DEP-003]
- Respect consent (ATT on iOS, regional consent rules) before initializing tracking SDKs. Policy is a business decision: ask.

## Standards

**Mandatory**
- Credentials only in platform secure storage. [MOB-SEC-001]
- No global cleartext/arbitrary-load exceptions in release builds. [MOB-NET-001]
- Release manifests are not debuggable; backups exclude secrets. [MOB-CFG-001]
- No privileged secrets in the app bundle or client-exposed env vars. [SEC-SECRETS-004]

**Conditionally mandatory**
- If the app talks to a backend you own: version header, minimum-version enforcement and additive API changes. [MOB-REL-001, BE-API-001]
- If deep links trigger actions or auth: validation plus verified links. [MOB-DEEP-001]
- If offline writes exist: durable queue, idempotency keys and a conflict policy. [MOB-OFF-001, BE-IDEMP-001]

**Strongly recommended**
- Least-privilege permissions requested in context. [MOB-PERM-001]
- Defined offline/network-failure UX for every network-backed screen. [MOB-OFF-001]
- Crash reporting with symbolication and staged rollouts. [OPS-OBS-001]

**Optional / later**
- Certificate pinning (with a rotation plan), root/jailbreak detection, app attestation (Play Integrity / App Attest) when fraud or high-value data justifies it.

## Decisions and trade-offs

- **Cross-platform (RN/Flutter) vs native.** Default: follow the existing stack. Go native for platform-heavy features (background processing, complex media, widgets) only when bridging cost is measured.
- **Offline-first vs online-only.** Default: online-only with good error states. Offline-first adds sync, conflicts and migrations; choose it when users genuinely work without connectivity.
- **OTA JS updates vs store releases.** OTA is fast for JS-only fixes but must match the native runtime version. Store releases are needed for native changes, permissions and policy-relevant changes.
- **Forced update.** Use it sparingly, for security fixes or breaking backend changes; prefer backward-compatible APIs.

## Don't overengineer

- No certificate pinning without an operational plan for key rotation.
- No local database plus sync engine when an HTTP cache and retry suffice.
- No custom crypto for local storage. Use platform secure storage and file protection.
- No jailbreak/root detection for low-risk apps: it is bypassable and causes false positives.

## How to verify

- `igc.py audit` detectors: `mobile` (insecure storage, cleartext, debuggable, permissions inventory).
- Inspect the merged Android manifest of a release build. Check `Info.plist` ATS keys for the release configuration.
- Network: run the app through a proxy (e.g. mitmproxy) on a test device. Confirm no cleartext, no tokens in URLs and no sensitive push payloads.
- Upgrade test: install the oldest supported version, create data, upgrade, verify the migration and the session.
- Offline test: airplane mode during a write. Kill the app, relaunch, reconnect, and assert exactly one server-side effect.
- Compatibility: run the previous app version against the new backend in staging before releasing the backend.
- MASTG test cases for storage, network and platform interaction, where risk justifies it.

## References

- OWASP MASVS 2.1 — https://mas.owasp.org/MASVS/ (storage: https://mas.owasp.org/MASVS/05-MASVS-STORAGE/)
- Android network security config — https://developer.android.com/privacy-and-security/security-config
- Apple App Transport Security — https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity
- Expo SecureStore — https://docs.expo.dev/versions/latest/sdk/securestore/
- Android permissions — https://developer.android.com/training/permissions/requesting
- Android App Links verification — https://developer.android.com/training/app-links/verify-android-applinks
- Android in-app updates — https://developer.android.com/guide/playcore/in-app-updates
- Android offline-first data layer — https://developer.android.com/topic/architecture/data-layer/offline-first
