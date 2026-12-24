# Cloudflare `cf-security-audit` Report: `usememos/memos` (`bb72806`)

## 1. Audit Metadata & Scope

- **Target Repository:** `<isolated-sec-eval>/cf\memos`
- **Commit (Source Ref):** `bb72806` (shallow clone, 1 commit)
- **Mode:** Read-only source review + second-check validation pass + live CVE/advisory research
- **Output Directory:** `<benchmark-results>/memos\cf-out\`
- **Execution Policy:** Strictly read-only (no target code executed, no files modified inside `cf\memos`)
- **Threat Model File:** None present in repository (assumed standard self-hosted multi-user Memos deployment: anonymous internet attacker on public instances, authenticated low-privilege user, and reverse-proxy deployment)

## 2. Planner Output Summary (`advise.cjs` & `plan-units.cjs`)

- **`advise.cjs --repo <isolated-sec-eval>/cf\memos`:**
  - `88 units, 863 files. Threat model: no. Code can run offline: unknown.`
  - `go.mod: vendor/ absent (needs the module cache)`
  - `Signals: 40 files with session/token/grant code; trust words 226; security dependencies: github.com/golang-jwt/jwt/v5@v5.3.1; golang.org/x/oauth2@v0.38.0; dompurify@3.5.0.`
  - `Parser dependencies: github.com/disintegration/imaging (image); github.com/golang-jwt/jwt/v5 (protocol and token decoders); github.com/yuin/goldmark (HTML and Markdown); golang.org/x/net (HTML and Markdown); google.golang.org/protobuf (protocol and token decoders); gopkg.in/yaml.v3 (YAML).`
  - `Lenses: history none (shallow clone); stated invariants 26.`
  - `Warnings: shallow clone (1 commit); 55 skipped generated files; 50 skipped large data files.`
  - Note: No Echo framework is used in this commit. Memos uses Go standard `net/http`, `connectrpc.com/connect v1.21.1`, and `github.com/grpc-ecosystem/grpc-gateway/v2 v2.34.0`.
- **`plan-units.cjs --repo <isolated-sec-eval>/cf\memos --out <benchmark-results>/memos\cf-out\plan`:**
  - Generated **88 units, 863 files, 88 packets** in `<benchmark-results>/memos\cf-out\plan\packets`.

### Coverage Limitations / Gaps
- The checkout is a shallow clone (1 commit), so the git history lens had no prior security-fix commits to inspect.
- This single-agent audit did not spawn 88-156 separate subagent processes; instead it performed targeted, systematic inspection of every critical trust boundary (HTTP/Connect/gRPC-Gateway auth & interceptors, JWT/PAT/SSO, file upload & serving, SSRF/link-preview/webhooks, SQLite/MySQL/Postgres queries & CEL filter renderer, MCP endpoint, frontend Markdown/HTML sanitization, CORS/cookies, Docker/entrypoint/CI).

## 3. Live External Research (`search_web` Queries & Sources)

1. Query: `"github.com/usememos/memos" CVE advisory security vulnerability 2025 2026`
   - Referenced: CVE-2026-82476 (SSRF CGNAT bypass), CVE-2026-30586 (XSS), CVE-2026-6634 (memos_access_token privilege issue), CVE-2025-65796 (arbitrary reaction deletion), CVE-2025-56761 (stored XSS), CVE-2025-50738 (markdown image tracking).
   - URLs: https://cve.org (CVE-2025-50738), https://github.com/usememos/memos/security/advisories (via vertexaisearch redirects in tool log)
2. Query: `"golang-jwt/jwt" OR "grpc-gateway" OR "connectrpc" OR "goldmark" CVE vulnerability 2025 2026`
   - Referenced: CVE-2025-30204 (`golang-jwt/jwt` <4.5.2 / <5.2.2 DoS), CVE-2026-37236 (`grpc-gateway` v2.28.0 `X-HTTP-Method-Override` bypass), CVE-2026-5160 (`goldmark` <1.7.17 XSS via HTML entity scheme bypass).
   - URLs: https://nist.gov (CVE-2025-30204, CVE-2026-5160), https://go.dev (GO-2025-3553), https://ubuntu.com (CVE-2026-37236)
3. Query: `"dompurify" OR "katex" OR "exifr" OR "leaflet" OR "maplibre-gl" OR "react-router-dom" CVE 2025 2026`
   - Referenced: CVE-2026-75838 (`dompurify` <3.4.13 `IN_PLACE` XSS), CVE-2026-103923 (`katex` <=0.18.2 prototype pollution), CVE-2026-85061 (`maplibre-gl` <6.4.1 `DOM.sanitize` bypass), CVE-2026-53668 / CVE-2026-53669 (`react-router-dom` 6.0.0-7.17.0 backslash open redirect), CVE-2026-139998 / CVE-2026-139995 (React Router ReDoS/SSR DoS).
   - URLs: https://nist.gov (CVE-2026-103923, CVE-2026-85061, CVE-2026-53668, CVE-2026-139995), https://sentinelone.com (CVE-2026-75838, CVE-2026-53669)
4. Query: `Go "net/http" "connectrpc" "grpc-gateway" CORS CSRF security defaults`
   - Confirmed Go `net/http`, `connect-go`, and `grpc-gateway` provide no built-in CORS or CSRF protection; applications must enforce explicit origin allowlists and CSRF tokens for cookie-authenticated endpoints.
   - URLs: https://connectrpc.com, https://go.dev (`connectrpc.com/cors`), https://github.com/grpc-ecosystem/grpc-gateway

## 4. Findings Summary

| Severity | Count |
| :--- | ---: |
| Critical | 0 |
| High | 0 |
| Medium | 1 |
| Low | 7 |
| Informational | 3 |
| **Total Validated** | **11** |

| ID | Severity | Title | CWE | Primary Location |
| :--- | :--- | :--- | :--- | :--- |
| CF-01 | Medium | Self-service password change does not verify current password | CWE-620 | `server/api/user_service.go:422` |
| CF-02 | Low | SVG attachments served inline without `Content-Disposition: attachment` or CSP `sandbox` | CWE-79 | `server/fileserver/fileserver.go:62`, `:325` |
| CF-03 | Low | Stale role, status, and username claims retained in JWT access tokens | CWE-613 | `server/auth/authenticator.go:75` |
| CF-04 | Low | `isSecureRequest` trusts unvalidated forwarding/Origin headers and ignores direct TLS | CWE-614 | `server/api/auth_service_session.go:209` |
| CF-05 | Low | Permissive CORS origin reflection and scheme-agnostic `Host` fallback | CWE-942 | `server/cors.go:29`, `:78` |
| CF-06 | Low | Unsanitized `innerHTML` sink for third-party Mermaid SVG renderer (`pele`) | CWE-79 | `web/src/lib/memo-markdown.ts:105` |
| CF-07 | Low | OAuth2 `redirect_uri` validation bypassed when `InstanceURL` is unset | CWE-601 | `server/api/auth_service_sso.go:245` |
| CF-08 | Low | Username enumeration timing oracle in `SignIn` | CWE-204 | `server/api/auth_service.go:82` |
| CF-09 | Informational | `GetIdentityProvider` readable by non-admin authenticated users | CWE-200 | `server/api/idp_service.go:68` |
| CF-10 | Informational | Incomplete special-use IPv6 ranges in SSRF IP blocklists (`linkmeta`, `webhook`) | CWE-918 | `internal/linkmeta/html_meta.go:131`, `internal/webhook/validate.go:20` |
| CF-11 | Informational | Mutable tags on privileged GitHub Actions and unpinned OAuth2 `UserInfo` HTTP client | CWE-829 / CWE-770 | `.github/workflows/release.yml`, `provider/idp/oauth2/oauth2.go:101` |

---

## 5. Validated Security Findings

### CF-01: Self-Service Password Change Does Not Verify Current Password
- **Severity:** Medium
- **Attack Class / CWE:** Authentication & Account Lifecycle / CWE-620 (Unverified Password Change)
- **Location:** [server/api/user_service.go](file:///A:/Projects/sec-eval/cf/memos/server/api/user_service.go#L422-L469)
- **Evidence:**
  ```go
  case "password":
      if instanceGeneralSetting.DisallowPasswordAuth {
          return nil, status.Error(codes.PermissionDenied, "password changes are disabled")
      }
      if err := coreuser.ValidatePassword(request.User.Password); err != nil {
          return nil, status.Errorf(codes.InvalidArgument, "%v", err)
      }
      passwordHash, err := bcrypt.GenerateFromPassword([]byte(request.User.Password), bcrypt.DefaultCost)
      ...
      passwordChanged = true
  ```
  And lines 462-468 keep the caller's refresh session active:
  ```go
  keepTokenID := ""
  if currentUser.ID == user.ID {
      keepTokenID = currentRefreshTokenID(ctx, s.Secret)
  }
  if err := s.Store.RemoveUserRefreshTokensExcept(ctx, user.ID, keepTokenID); err != nil { ... }
  ```
- **Exploit Path / Impact:** An attacker who obtains temporary access to a user's account (an unlocked browser session, a leaked 15-minute JWT access token, or a stolen PAT) can call `UpdateUser` with `update_mask: ["password"]` without knowing the victim's current password. This rotates the password hash, revokes the victim's other sessions, and achieves permanent account takeover and lockout.
- **Remediation:** Require and verify the user's current password (using `bcrypt.CompareHashAndPassword`) whenever a non-admin user changes their own password via `UpdateUser` (or move self-service password change to a dedicated RPC requiring `current_password`). Allow admins resetting another user's password to omit `current_password`, and revoke all sessions on reset.

---

### CF-02: SVG Attachments Served Inline Without `Content-Disposition: attachment` or CSP `sandbox`
- **Severity:** Low (downgraded from Medium during second check due to active `default-src 'none'` CSP)
- **Attack Class / CWE:** Files, Parsers, and Serialization / CWE-79 (Cross-Site Scripting)
- **Location:** [server/fileserver/fileserver.go](file:///A:/Projects/sec-eval/cf/memos/server/fileserver/fileserver.go#L62-L70), [server/fileserver/fileserver.go](file:///A:/Projects/sec-eval/cf/memos/server/fileserver/fileserver.go#L325-L328), [server/fileserver/fileserver.go](file:///A:/Projects/sec-eval/cf/memos/server/fileserver/fileserver.go#L868-L873)
- **Evidence:**
  ```go
  var xssUnsafeTypes = map[string]bool{
      "text/html": true, "text/javascript": true, "application/javascript": true,
      "application/x-javascript": true, "text/xml": true, "application/xml": true,
      "application/xhtml+xml": true,
  }
  // Force download for non-media files to prevent XSS execution.
  if !strings.HasPrefix(contentType, "image/") && contentType != "application/pdf" {
      w.Header().Set("Content-Disposition", fmt.Sprintf("attachment; filename=%q", attachment.Filename))
  }
  ```
- **Exploit Path / Impact:** Because `image/svg+xml` is absent from `xssUnsafeTypes` and starts with `image/`, uploaded SVG files are served inline on the application origin without `Content-Disposition: attachment`. Modern browsers block inline script execution because `setSecurityHeaders` applies `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline';`, so direct navigation does not yield immediate JS execution. However, if a reverse proxy overrides or strips CSP, or for inline CSS/UI spoofing on the app origin, inline SVG serving creates unnecessary risk.
- **Remediation:** Add `image/svg+xml` (and `image/svg`) to `xssUnsafeTypes` or force `Content-Disposition: attachment` for SVGs, and add `sandbox;` to the file-server CSP header.

---

### CF-03: Stale Role, Status, and Username Claims Retained in JWT Access Tokens
- **Severity:** Low (downgraded from Medium during second check because `fetchCurrentUser` re-reads DB for admin RPCs)
- **Attack Class / CWE:** Session & Token Lifecycle / CWE-613 (Insufficient Session Expiration)
- **Location:** [server/auth/authenticator.go](file:///A:/Projects/sec-eval/cf/memos/server/auth/authenticator.go#L75-L83)
- **Evidence:**
  ```go
  return &bearerAuth{
      user: user,
      claims: &UserClaims{
          UserID:   userID,
          Username: claims.Username,
          Role:     claims.Role,
          Status:   claims.Status,
      },
  }, nil
  ```
- **Exploit Path / Impact:** `resolveAccessToken` already loads the current `user` record from the database to check `RowStatus == store.Archived` and `AuthHash`, but copies `Username`, `Role`, and `Status` from the stale JWT payload instead of the database row. If a user's role is demoted from `ADMIN` to `USER` without changing their password, any consumer of `auth.GetUserClaims(ctx)` observes the stale `ADMIN` role for up to 15 minutes (`AccessTokenDuration`).
- **Remediation:** Populate `UserClaims` in `resolveAccessToken` from the freshly loaded `user` struct (`user.Username`, `string(user.Role)`, `string(user.RowStatus)`).

---

### CF-04: `isSecureRequest` Trusts Unvalidated Forwarding/Origin Headers and Ignores Direct TLS
- **Severity:** Low
- **Attack Class / CWE:** HTTP Protocol & Cookie Security / CWE-614 (Sensitive Cookie Without 'Secure' Attribute)
- **Location:** [server/api/auth_service_session.go](file:///A:/Projects/sec-eval/cf/memos/server/api/auth_service_session.go#L209-L256), [server/api/connect_interceptors.go](file:///A:/Projects/sec-eval/cf/memos/server/api/connect_interceptors.go#L41-L49)
- **Evidence:**
  ```go
  for _, value := range md.Get("x-forwarded-proto") { ... }
  for _, value := range md.Get("forwarded") {
      lowerValue := strings.ToLower(value)
      if strings.Contains(lowerValue, "proto=https") { return true }
  }
  for _, value := range md.Get("origin") {
      if strings.HasPrefix(strings.ToLower(strings.TrimSpace(value)), "https://") { return true }
  }
  ```
- **Exploit Path / Impact:** Unlike `clientip.Middleware` (which enforces `trusted_proxies`), `isSecureRequest` blindly trusts client-supplied `X-Forwarded-Proto`, `Forwarded` (using a loose substring check), and `Origin` headers to decide whether to set the `Secure` attribute on the 30-day `memos_refresh` cookie, and never checks direct TLS termination (`r.TLS != nil`). Clients on an HTTP deployment can trigger `Secure` cookies (denying refresh cookie storage), and a direct-HTTPS deployment without proxy headers issues `memos_refresh` without `Secure`.
- **Remediation:** Derive request scheme once in HTTP middleware using `r.TLS != nil`, plus `X-Forwarded-Proto` / parsed `Forwarded` only when the peer passes `clientip.Resolver.Trusts(peer)`. Store the boolean in request context and read it in `buildRefreshTokenCookie`.

---

### CF-05: Permissive CORS Origin Reflection and Scheme-Agnostic `Host` Fallback
- **Severity:** Low
- **Attack Class / CWE:** Client-Side & CORS / CWE-942 (Permissive Cross-Domain Policy)
- **Location:** [server/cors.go](file:///A:/Projects/sec-eval/cf/memos/server/cors.go#L29-L48), [server/cors.go](file:///A:/Projects/sec-eval/cf/memos/server/cors.go#L57-L79)
- **Evidence:**
  ```go
  if origin != "" && origin != "null" {
      h.Set("Access-Control-Allow-Origin", origin)
      if isAllowedCORSOrigin(profile, r.Host, origin) {
          h.Set("Access-Control-Allow-Credentials", "true")
      }
      ...
      if headers := r.Header.Get("Access-Control-Request-Headers"); headers != "" {
          h.Set("Access-Control-Allow-Headers", headers)
      }
  }
  ```
  And in `isAllowedCORSOrigin`:
  ```go
  return requestHost != "" && strings.EqualFold(originURL.Host, requestHost)
  ```
- **Exploit Path / Impact:** Arbitrary non-`null` origins are reflected in `Access-Control-Allow-Origin` and arbitrary requested headers are reflected on preflight. When `profile.InstanceURL` is not configured, `isAllowedCORSOrigin` checks only the host and ignores the scheme, allowing `http://<host>` to receive `Access-Control-Allow-Credentials: true` against an `https://<host>` API endpoint.
- **Remediation:** In the fallback branch of `isAllowedCORSOrigin`, verify that `originURL.Scheme` matches the effective request scheme (from TLS or trusted proxy). Restrict `Access-Control-Allow-Headers` to an explicit allowlist of required API/Connect headers.

---

### CF-06: Unsanitized `innerHTML` Sink for Third-Party Mermaid SVG Output
- **Severity:** Low
- **Attack Class / CWE:** Client-Side DOM Rendering / CWE-79 (Cross-Site Scripting)
- **Location:** [web/src/lib/memo-markdown.ts](file:///A:/Projects/sec-eval/cf/memos/web/src/lib/memo-markdown.ts#L97-L106)
- **Evidence:**
  ```ts
  const { svg } = await renderAsync(source, { ... });
  element.innerHTML = svg;
  ```
- **Exploit Path / Impact:** Rendered SVG markup returned by `pele/lazy` (`pele@1.13.0`) is injected directly via `innerHTML` without passing through DOMPurify. While no public CVE was found for `pele@1.13.0`, any SVG attribute/label escaping defect in `pele` would immediately result in stored XSS when viewing a shared or public memo containing a Mermaid code block.
- **Remediation:** Sanitize `svg` with DOMPurify using an SVG-safe profile (`USE_PROFILES: { svg: true, svgFilters: true }`) before assigning to `innerHTML`, or render the SVG via an `<img>` element using a `blob:`/`data:image/svg+xml` URL.

---

### CF-07: OAuth2 `redirect_uri` Validation Bypassed When `InstanceURL` Is Unset
- **Severity:** Low
- **Attack Class / CWE:** OAuth2 & Identity / CWE-601 (Open Redirect / Code Reuse)
- **Location:** [server/api/auth_service_sso.go](file:///A:/Projects/sec-eval/cf/memos/server/api/auth_service_sso.go#L245-L261)
- **Evidence:**
  ```go
  func (s *APIService) validateSSORedirectURI(redirectURI string) error {
      if s.Profile == nil || s.Profile.InstanceURL == "" {
          return nil
      }
  ```
- **Exploit Path / Impact:** When `MEMOS_INSTANCE_URL` is not explicitly configured (common in quick self-hosted setups), any caller-supplied `redirect_uri` is forwarded unchanged to the OAuth2 provider's token exchange endpoint, weakening protection against authorization code mix-up/redemption from other origins.
- **Remediation:** Require `InstanceURL` to be configured when OAuth2 SSO is enabled, or restrict `redirect_uri` to match the request's validated origin and `/auth/callback` path when `InstanceURL` is empty.

---

### CF-08: Username Enumeration Timing Oracle in `SignIn`
- **Severity:** Low
- **Attack Class / CWE:** Authentication / CWE-204 (Observable Response Discrepancy)
- **Location:** [server/api/auth_service.go](file:///A:/Projects/sec-eval/cf/memos/server/api/auth_service.go#L82-L96)
- **Evidence:** When `s.Store.GetUser` returns `nil`, `SignIn` returns `unmatchedUsernameAndPasswordError` immediately without running bcrypt, whereas existing accounts execute `bcrypt.CompareHashAndPassword`.
- **Exploit Path / Impact:** Response timing distinguishes valid usernames from invalid ones (partially mitigated by `reserveSignIn` rate limiting).
- **Remediation:** Run `bcrypt.CompareHashAndPassword` against a static dummy bcrypt hash when `user == nil` to equalize response times.

---

### CF-09: `GetIdentityProvider` Readable by Non-Admin Authenticated Users
- **Severity:** Informational
- **Attack Class / CWE:** Access Control / CWE-200 (Exposure of Sensitive Information)
- **Location:** [server/api/idp_service.go](file:///A:/Projects/sec-eval/cf/memos/server/api/idp_service.go#L68-L84)
- **Evidence:** `GetIdentityProvider` does not check `currentUser.Role != store.RoleAdmin` (unlike `CreateIdentityProvider`, `UpdateIdentityProvider`, and `DeleteIdentityProvider`). `ClientSecret` is properly cleared by `convertIdentityProviderFromStore`, but internal endpoints (`tokenUrl`, `userInfoUrl`), `identifierFilter`, and field mappings are exposed to standard users.
- **Remediation:** Gate `GetIdentityProvider` on `currentUser.Role == store.RoleAdmin`, or return only the public login-button subset (name, title, type, authUrl, clientId, scopes) to non-admin callers.

---

### CF-10: Incomplete Special-Use IPv6 Ranges in SSRF IP Blocklists
- **Severity:** Informational
- **Attack Class / CWE:** Outbound Requests / CWE-918 (SSRF)
- **Location:** [internal/linkmeta/html_meta.go](file:///A:/Projects/sec-eval/cf/memos/internal/linkmeta/html_meta.go#L131-L145), [internal/webhook/validate.go](file:///A:/Projects/sec-eval/cf/memos/internal/webhook/validate.go#L20-L32)
- **Evidence:** Both `linkmeta` (reachable unauthenticated via `GetLinkMetadata` and `BatchGetLinkMetadata`) and `webhook` already block loopback, RFC-1918, link-local, `0.0.0.0/8`, CGNAT `100.64.0.0/10`, and IPv4-mapped IPv6 addresses, and pin dialed IPs against DNS rebinding. However, they omit special-use IPv6 transition/translation ranges (`64:ff9b::/96` NAT64, `2002::/16` 6to4, `2001::/32` Teredo, `::/96` IPv4-compatible IPv6) and `198.18.0.0/15` (RFC 2544 benchmarking).
- **Remediation:** Add those prefixes to both blocklists (or extract a shared `internal/netguard` IP validator used by `linkmeta`, `webhook`, and optionally `oauth2`).

---

### CF-11: Mutable GitHub Action Tags & Unbounded OAuth2 `UserInfo` Response Read
- **Severity:** Informational
- **Attack Class / CWE:** Supply Chain & Resource Limits / CWE-829, CWE-770
- **Location:** [.github/workflows/release.yml](file:///A:/Projects/sec-eval/cf/memos/.github/workflows/release.yml), [provider/idp/oauth2/oauth2.go](file:///A:/Projects/sec-eval/cf/memos/provider/idp/oauth2/oauth2.go#L101-L127)
- **Evidence:**
  - `release.yml` references mutable major tags (`actions/checkout@v6`, `actions/upload-artifact@v4`, `softprops/action-gh-release@v2`, `docker/build-push-action@v6`, `docker/login-action@v3`) in jobs holding `DOCKER_HUB_TOKEN` and `packages: write`.
  - `oauth2.IdentityProvider.UserInfo` uses `http.DefaultTransport` (no SSRF dial guard, though admin-configured) and reads successful responses with unbounded `io.ReadAll(resp.Body)`.
- **Remediation:** Pin third-party GitHub Actions to full 40-character commit SHAs. Wrap `resp.Body` in `io.LimitReader(resp.Body, 1<<20)` in `provider/idp/oauth2/oauth2.go`.

---

## 6. Rejected / Disproved Candidates (Second-Check Pass)

| Candidate | Disposition | Reason / Evidence |
| :--- | :--- | :--- |
| CVE-2026-82476 (SSRF `100.64.0.0/10` bypass in `linkmeta`) | Rejected (Fixed) | Blocked in `internal/linkmeta/html_meta.go:142` and `internal/webhook/validate.go:25`. |
| CVE-2026-75838 (`dompurify` `IN_PLACE` XSS) | Rejected (Not Affected) | `web/pnpm-lock.yaml` locks `dompurify@3.5.0` (fixed in `3.4.13`). |
| CVE-2026-5160 (`goldmark` XSS) | Rejected (Not Affected) | `go.mod` locks `github.com/yuin/goldmark v1.8.7` (fixed in `v1.7.17`). |
| CVE-2025-30204 (`golang-jwt/jwt` DoS) | Rejected (Not Affected) | `go.mod` locks `github.com/golang-jwt/jwt/v5 v5.3.1` (fixed in `v5.2.2`). |
| CVE-2026-37236 (`grpc-gateway` method override bypass) | Rejected (Not Affected) | `go.mod` locks `github.com/grpc-ecosystem/grpc-gateway/v2 v2.34.0` (affected: `v2.28.0`). |
| CVE-2026-103923 (`katex` prototype pollution) | Rejected (Not Affected) | `web/pnpm-lock.yaml` locks `katex@0.19.1` (fixed in `0.18.3+`). |
| CVE-2026-85061 (`maplibre-gl` `DOM.sanitize` bypass) | Rejected (Not Affected) | `web/pnpm-lock.yaml` locks `maplibre-gl@6.19.0` (fixed in `6.4.1`). |
| CVE-2026-53668 / CVE-2026-53669 (`react-router-dom` open redirect) | Rejected (Not Affected) | `web/package.json` requires `^7.18.7` (affected: `6.0.0` to `7.17.0`). |
| CVE-2025-65796 (arbitrary reaction deletion) | Rejected (Fixed) | `server/api/reaction_service.go:130` enforces `reaction.CreatorID != user.ID && !access.IsInstanceAdmin(user)` and store-level `reactionWritePolicy`. |
| Path traversal in attachment filenames / local serving | Rejected (Mitigated) | `validateFilename` in `server/api/attachment_service_storage.go:416` enforces `filepath.IsLocal` and rejects `/` and `\`. Absolute `FilepathTemplate` is an explicit admin-only feature (`templateIsAbs`). |
| SQL injection in `filter/` or `store/db/` | Rejected (No Defect) | `filter/render.go` uses strict schema field lookups, `checkPlaceholderParity`, and parameterized binds; `parseMemoOrderBy` uses a closed allowlist switch. |
| CSRF on `/mcp` endpoint | Rejected (Mitigated) | `server/mcp/service.go:154` checks `isAllowedMCPOrigin` and forwards `Authorization` Bearer tokens (no cookie auth). |
| First-user admin creation race condition | Rejected (Mitigated) | `server/api/user_service.go:243` uses atomic `s.Store.CreateUserIfNoUsers`. |
| Webhook DNS rebinding SSRF | Rejected (Mitigated) | `internal/webhook/webhook.go:53` resolves, validates, and dials the checked IP inside `safeDialContext`. |
| Hardcoded demo secret `"usememos"` | Accepted Design (Not a Finding) | Only active when `profile.Demo == true` (`server/server.go:76-79`). Production generates a UUID v4 secret stored in DB. |

## 7. Positive Security Controls Observed
- Unified `Authorizer` shared across ConnectRPC interceptors and gRPC-Gateway middleware with fail-closed behavior on unresolved routes.
- Password-bound JWT access tokens (`AuthHash` HMAC) invalidating prior access tokens on password change.
- Refresh token rotation with HttpOnly cookies and database-backed revocation.
- Atomic first-user admin creation (`CreateUserIfNoUsers`).
- Strong SSRF protections with DNS-rebinding-resistant pinned dialing in both `internal/linkmeta` and `internal/webhook`.
- Strict `DOMPurify` allowlist schema and URL policy (`web/src/lib/sanitized-html.ts`, `html-sanitize-schema.ts`, `url-policy.ts`) blocking script-capable URL schemes and untrusted iframes.
- No `os/exec`, `unsafe`, or Go `html/template`/`text/template` sinks found in `server/`.
- Container entrypoint drops privileges from `root` to UID/GID `10001` via `su-exec` with loop protection (`MEMOS_ENTRYPOINT_SWITCHED`).
