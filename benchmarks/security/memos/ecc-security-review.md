# ECC Security Review Report: usememos/memos (`bb72806`)

- **Repository**: `<isolated-sec-eval>/ecc\memos` (pinned at commit `bb72806`, read-only audit)
- **Methodology**: Everything Claude Code (`ecc-security-review`: `SKILL.md`, `security-reviewer.md`, `cloud-infrastructure-security.md`)
- **Date**: 2026-12-22
- **Scope**: Full backend (`server/`, `store/`, `core/`, `internal/`, `filter/`, `provider/`, `cmd/`), frontend (`web/`), dependency manifests (`go.mod`, `web/package.json`), and deployment/CI config (`scripts/Dockerfile`, `scripts/compose.yaml`, `scripts/entrypoint.sh`, `.github/workflows/release.yml`).
- **Note on layout**: In commit `bb72806`, Memos has refactored the legacy `plugin/` directory into `internal/`, `provider/`, `core/`, `filter/`, and `markdown/`.

## Summary Counts by Severity

| Severity | Count |
| --- | --- |
| Critical | 0 |
| High | 0 |
| Medium | 8 |
| Low | 8 |
| **Total** | **16** |

Overall assessment: Commit `bb72806` demonstrates strong baseline security engineering compared to earlier Memos releases. Parameterized SQL queries are used across `filter/render.go` and `store/db/`, authentication and authorization are centralized in `server/api/acl_config.go` and `server/api/authz.go`, both link-preview fetching and webhook dispatch use dial-time IP validation to prevent DNS rebinding SSRF, raw HTML passes through DOMPurify with an explicit schema (`web/src/lib/sanitized-html.ts`), and ZIP imports validate paths and expansion ratios (`core/memoexport/reader.go`, `core/memoexport/path.go`). Historical CVEs checked during this review (`CVE-2025-65795`, `CVE-2025-65796`, `CVE-2025-65797`) are mitigated in source (`server/api/user_service.go`, `server/api/reaction_service.go`, `server/api/idp_service.go`).

## Live External Research (`search_web` Queries & Sources)

1. Query: `"golang-jwt/jwt" v5.3.1 OR "disintegration/imaging" v1.6.2 CVE vulnerability advisory`
   - Confirmed `CVE-2025-30204` (`GHSA-mh63-6h87-95cp` / `GO-2025-3553`) is patched in `golang-jwt/jwt/v5` `v5.2.2+` (repo uses `v5.3.1`, unaffected). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEgU7ASbZarT90UBBHGa9zY2dt7s3Nf7PQhXV1z-lITuR1KMQCHHhmkcp_OHyIquU7m-BRzlSDi1gFprseL2M-PbJ13R0D2XjvDRPSb8OxTotcd6x6QRopRyUE=
   - Confirmed `CVE-2023-36308` (`GHSA-q7pp-wcgr-pffx`, CWE-129) affects `github.com/disintegration/imaging <= 1.6.2` (repo pins `v1.6.2`). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHIU4_RrZxzjUupO9_l4d3ZY3_jCQqTNpHi4mLehKGr6sHdr-GO_iEMOcrSq_96nfMlY9VfoLt8W5mNKbgm9tcNwoFfp8WIRs_FvOSfpi9DLFG5UW27rKLoviZYaVgyerL1hHaeTpE=
2. Query: `"google.golang.org/grpc" v1.85.0 OR "golang.org/x/net" v0.63.0 OR "golang.org/x/crypto" v0.59.0 CVE GO-`
   - Reviewed advisories for gRPC-Go (`CVE-2026-84445`), `golang.org/x/net` (`CVE-2025-22872`), and `golang.org/x/crypto/ssh`. Repo pins `google.golang.org/grpc v1.85.0`, `golang.org/x/net v0.63.0`, and `golang.org/x/crypto v0.59.0` (does not instantiate `xds.NewGRPCServer()`). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEE9PFnvkkgwKINFwAUaICfxlwEM_-pYky-H5W2P2SLBtqGRxvheP-cokycW8JHsOX0AWqu-WUs8CQzNsf-I4Fr4D64LEmWknrksGz9d-q5gLCtIAJFdU26YdeIk0A2hGeU10Y52rvINvLo
3. Query: `"dompurify" 3.5.0 OR "katex" 0.19.1 OR "leaflet" 1.9.4 OR "react-router-dom" 7.18.7 CVE vulnerability advisory`
   - `dompurify 3.5.0` patches `CVE-2026-144292` (`SAFE_FOR_TEMPLATES` bypass). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHCJpiPzrCaqjo1ybt0XS3AnUVTVnH0s8SHPRVNcEA_YblccPfLzTB_fSXBLHS8u2fMbjgXZOinaCOqQD8Dls2LCToVSXcNuepcYfEthztkiTXY-HspZsWHc3zPHvmHMkPnDGy90ADGyWCm8_vKUJ0
   - `katex 0.19.1` is past `CVE-2026-103923`. Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHS-zMPaZZ6k4XCYJ1HnoSL0Xn5N7-NIkMoGwk5h2UcZ2eY5AaqynhLkzG6BgzbXuvIv47QLI_eFDGyDN0KaoxS_WVTbWj5eAfKoP8zmWgkeWwmPJ9UNDOY5XpYeChrth6MQHIzFFg=
   - `leaflet 1.9.4` has disputed advisory `CVE-2025-69993` (intentional raw HTML in `bindPopup`). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGpkPBgv5wVvvJu_uK-Eg6xAycaSq1QbNKnKZJOuMtVttOdrfYr2reCWQde3S4TF_QrdbfRO-kfwTw6D8x7H7w45uWnSo4HPHM2Yvy7Gci2CaGBnZtfHTf8bG-Ekk3KCltHx2a4
   - `react-router-dom 7.18.7` includes fixes starting in `7.18.0` (`CVE-2026-55685`, `CVE-2026-53668`). Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFxHTQMsmXmUzdVW92x3VqxgTBF81BcMZa-yGuM10N3dkc7SFnfiIKg4gJItfIPYZ0jJHOvSAxWCsb8YiKhYXKm2cPEVaEF1_uxe7xLvg5ieHm2uzWp7rVxRngmi3ySMs16tICZgm-4CrhlcFGg7PXxpni8SXsqjRZze7W3dYLd52PCoRIJwc66
4. Query: `"usememos/memos" OR "usememos" CVE security advisory 2025 2026`
   - Checked historical Memos CVEs: `CVE-2026-30586`, `CVE-2026-6634`, `CVE-2025-22952`, `CVE-2025-65795`, `CVE-2025-65796`, `CVE-2025-65797`, `CVE-2025-56760`, `CVE-2025-50738`. Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHFGBEmvFIv_D-Q-X2zpwMMQ7_FMGV-NOqWLV7TuGnK7dprGAUw4JbPQS2E5_MgZobaLCRkkiFBXidg7ZcM50i01YRWlyFqKBRkB_z8qrnYYo7WpZTyNABnLr1fyc8dPICTsyVg-etx-
5. Query: `"CVE-2026-84445" grpc OR "github.com/disintegration/imaging" CVE-2023-36308 golang`
   - Confirmed `CVE-2026-84445` fixed in gRPC-Go `1.82.2` / `1.83.2`; confirmed `CVE-2023-36308` impacts `imaging <= 1.6.2`. Source: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFUSVCnb5IcgEgokBJ7pNs7Rsem1QxaqvYksg6Ih-TxNWyoUTNJp_3renacNfNIbr_0B7zQ3FWDupuZViZNrmJLffhzERULlvMLkM98mVLyvqRtuuH4Wrw1kuqsszDjgCqTWfm4lg3K1QDzZsEc6ic=

Note: Local `npm audit` and `govulncheck` were not executed because this review was run strictly read-only without installing packages or mutating caches; live external `search_web` verification was used instead.

---

## Verified Security Findings

### M-01: Inline Serving of `image/svg+xml` Attachments (`xssUnsafeTypes` Gap)
- **Severity**: Medium
- **Category / CWE**: A05 Injection / CWE-79 (Stored Cross-Site Scripting) & CWE-434 (Unrestricted File Upload Type)
- **Location**:
  - `server/fileserver/fileserver.go:70-78`
  - `server/fileserver/fileserver.go:320-323`
  - `server/api/attachment_service.go:93-106`
- **Evidence**:
  ```go
  var xssUnsafeTypes = map[string]bool{
      "text/html":                true,
      "text/javascript":          true,
      "application/javascript":   true,
      "application/x-javascript": true,
      "text/xml":                 true,
      "application/xml":          true,
      "application/xhtml+xml":    true,
  }
  ```
  ```go
  if !strings.HasPrefix(contentType, "image/") && contentType != "application/pdf" {
      w.Header().Set("Content-Disposition", fmt.Sprintf("attachment; filename=%q", attachment.Filename))
  }
  ```
- **Impact / Exploit**: `CreateAttachment` accepts any client-supplied MIME type matching RFC 6838 syntax (`normalizeMimeType`). Because `image/svg+xml` is absent from `xssUnsafeTypes` and matches `strings.HasPrefix(contentType, "image/")`, SVG attachments are served inline on the application origin without `Content-Disposition: attachment`. While `setSecurityHeaders` sets `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline';`, which blocks script execution in compliant modern browsers, serving active XML/SVG documents inline with `'unsafe-inline'` CSS allows CSS-based UI redressing/spoofing and removes defense-in-depth if accessed via contexts that ignore CSP headers.
- **Remediation**: Add `"image/svg+xml": true` to `xssUnsafeTypes`, force `Content-Disposition: attachment` for SVG files (or allowlist safe raster image MIME types for inline rendering), and use `mime.FormatMediaType` for `Content-Disposition`.

---

### M-02: Missing HTTP Security Headers on SPA HTML and API Responses
- **Severity**: Medium
- **Category / CWE**: A02 Security Misconfiguration / CWE-693 (Protection Mechanism Failure)
- **Location**:
  - `server/frontend/frontend.go:57-97`
  - `server/server.go:116-123`
- **Evidence**: Only `server/fileserver/fileserver.go:870-874` sets `X-Content-Type-Options`, `X-Frame-Options`, and `Content-Security-Policy`. Repository-wide search confirmed no other handler or middleware sets `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, or `Strict-Transport-Security`.
- **Impact / Exploit**: Without `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'`, the Memos web UI can be framed by malicious sites for clickjacking attacks against authenticated users. Without a document CSP on `index.html`, any future DOM XSS bug (for example via M-07) gains unrestricted script execution on the origin.
- **Remediation**: Add a security header middleware around the root router in `server/server.go` setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and a baseline `Content-Security-Policy` (without `'unsafe-eval'` or unnecessary `'unsafe-inline'`) on HTML responses; document HSTS termination at TLS reverse proxies (or emit it conditionally over HTTPS).

---

### M-03: Permissive CORS Origin Reflection and Host-Header Fallback
- **Severity**: Medium
- **Category / CWE**: A01 Broken Access Control / CWE-942 (Permissive Cross-domain Policy)
- **Location**:
  - `server/cors.go:29-35`
  - `server/cors.go:57-79`
- **Evidence**:
  ```go
  if origin != "" && origin != "null" {
      h.Set("Access-Control-Allow-Origin", origin)
      if isAllowedCORSOrigin(profile, r.Host, origin) {
          h.Set("Access-Control-Allow-Credentials", "true")
      }
  ```
  ```go
  return requestHost != "" && strings.EqualFold(originURL.Host, requestHost)
  ```
- **Impact / Exploit**: Every non-`null` `Origin` header is unconditionally reflected into `Access-Control-Allow-Origin` and `Access-Control-Request-Headers` is echoed verbatim on preflights. Furthermore, when `profile.InstanceURL` is unset, `isAllowedCORSOrigin` trusts `r.Host` without comparing scheme: an `http://` origin matching an `https://` `Host` header receives `Access-Control-Allow-Credentials: true`, weakening isolation for credentialed cookie requests such as `RefreshToken`.
- **Remediation**: Replace wildcard origin reflection with an explicit allowlist (or restrict cross-origin access to Bearer-token API paths only when configured). Require `profile.InstanceURL` (or explicit TLS/scheme verification) before setting `Access-Control-Allow-Credentials: true`, and avoid blindly echoing arbitrary `Access-Control-Request-Headers`.

---

### M-04: Known Vulnerable Dependency `github.com/disintegration/imaging v1.6.2` (CVE-2023-36308)
- **Severity**: Medium
- **Category / CWE**: A03 Software Supply Chain Failures / CWE-129 (Improper Validation of Array Index)
- **Location**:
  - `go.mod:15`
  - `server/api/attachment_service_image.go:110`
  - `server/fileserver/fileserver.go:635`
- **Evidence**: `go.mod` pins `github.com/disintegration/imaging v1.6.2`, which is affected by `CVE-2023-36308` (`GHSA-q7pp-wcgr-pffx`). Both `stripImageExif` and `generateThumbnail` pass untrusted uploaded image streams to `imaging.Decode(source, imaging.AutoOrientation(true))`.
- **Impact / Exploit**: Crafted TIFF files can trigger an out-of-bounds array index panic in `imaging`. Because both HTTP and Connect pipelines wrap requests with recovery middleware (`httphandler.Recover` and `RecoveryInterceptor`), panics on request goroutines fail the request rather than terminating the entire process, reducing impact to targeted Denial of Service and error noise on image uploads/thumbnail generation.
- **Remediation**: Migrate off the unmaintained `github.com/disintegration/imaging v1.6.2` (or restrict TIFF decoding before passing streams to `imaging.Decode`).

---

### M-05: Unauthenticated Internal DNS / IP Disclosure via Link Metadata Errors
- **Severity**: Medium
- **Category / CWE**: A01 Broken Access Control / CWE-209 (Generation of Error Message Containing Sensitive Information)
- **Location**:
  - `internal/linkmeta/html_meta.go:118`
  - `server/api/memo_service_link_metadata.go:66-69`
  - `server/api/acl_config.go:34-35`
- **Evidence**:
  ```go
  if isInternalIP(ip) {
      return nil, errors.Wrapf(ErrInternalIP, "host=%s, ip=%s", host, ip.String())
  }
  ```
  ```go
  htmlMeta, err := s.linkMetadataFetcher.Get(ctx, url)
  if err != nil {
      return nil, status.Errorf(codes.InvalidArgument, "failed to fetch link metadata: %v", err)
  }
  ```
- **Impact / Exploit**: `GetLinkMetadata` and `BatchGetLinkMetadata` are listed in `PublicMethods` (accessible without authentication on `PUBLIC` instances). Although SSRF connections to private IPs are properly blocked at dial time, the returned gRPC error leaks the resolved internal IP address (`host=..., ip=10.x.x.x`) directly to the caller, enabling internal network reconnaissance and DNS enumeration.
- **Remediation**: Log the detailed `host`/`ip` server-side only and return a generic error message such as `"link target is not allowed"` to clients.

---

### M-06: Silent Fail-Open in EXIF Metadata Stripping
- **Severity**: Medium
- **Category / CWE**: A10 Mishandling of Exceptional Conditions / CWE-636 (Not Failing Securely)
- **Location**:
  - `server/api/attachment_service.go:240-258`
- **Evidence**:
  ```go
  stripped, stripErr := stripImageExif(source, create.Type)
  release()
  if stripErr != nil {
      // Log warning but continue with original image to ensure uploads don't fail.
      slog.Warn("failed to strip EXIF metadata from image", ...)
  }
  ```
- **Impact / Exploit**: If `stripImageExif` fails (for instance, on an image exceeding `imagelimit.MaxPixels`, a malformed header, or formats Go's `imaging.Decode` cannot decode such as certain HEIC/HEIF/WebP files), Memos silently stores and serves the original unmodified image. This exposes sensitive GPS coordinates, camera serial numbers, and timestamps despite users expecting automatic privacy stripping.
- **Remediation**: Fail closed for EXIF-capable formats (or strip metadata via a lossless EXIF-removal parser for unsupported decode formats), or clearly warn/require explicit opt-in before storing unstripped bytes.

---

### M-07: Direct `innerHTML` Assignment of Rendered Mermaid SVG
- **Severity**: Medium
- **Category / CWE**: A05 Injection / CWE-79 (Cross-Site Scripting)
- **Location**:
  - `web/src/lib/memo-markdown.ts:95-105`
- **Evidence**:
  ```ts
  const { svg } = await renderAsync(source, { ... });
  element.innerHTML = svg;
  ```
- **Impact / Exploit**: Unlike raw HTML memo blocks (which go through `DOMPurify` in `web/src/lib/sanitized-html.ts`), SVG markup generated from untrusted memo `mermaid` code blocks via `pele/lazy` is assigned straight to `element.innerHTML`. If any escaping bug or SVG injection exists in `pele` (`1.13.0`), it immediately becomes a stored XSS vulnerability on every viewer's origin (compounded by M-02's lack of a document CSP).
- **Remediation**: Sanitize `svg` through `DOMPurify.sanitize(svg, { USE_PROFILES: { svg: true } })` (with `script`, `foreignObject`, and event-handler attributes stripped) before inserting it into the DOM, or render inside a sandboxed container.

---

### M-08: Unpinned GitHub Actions Tags and Docker Base Images
- **Severity**: Medium
- **Category / CWE**: A03 Software Supply Chain Failures / CWE-1357 (Reliance on Insufficiently Trustworthy Component)
- **Location**:
  - `.github/workflows/release.yml:38,71,81,109,116,158,204,230,235,239,243,249,259,282,299,303`
  - `scripts/Dockerfile:1,29`
  - `scripts/compose.yaml:3`
- **Evidence**: `.github/workflows/release.yml` references mutable major tags (`actions/checkout@v6`, `actions/upload-artifact@v4`, `actions/download-artifact@v4`, `softprops/action-gh-release@v2`, `docker/setup-qemu-action@v3`, `docker/setup-buildx-action@v3`, `docker/login-action@v3`, `docker/build-push-action@v6`) in workflows that handle `DOCKER_HUB_TOKEN` and `packages: write`. `scripts/Dockerfile` references `golang:1.27.4-alpine` and `alpine:3.21` without `@sha256:` digests, and `scripts/compose.yaml` pulls `neosmemo/memos:stable`.
- **Impact / Exploit**: Compromise of an upstream action tag or base image tag could inject malicious code into released Memos binaries and container images or exfiltrate CI publishing credentials.
- **Remediation**: Pin all third-party GitHub Actions to full 40-character commit SHAs with version comments, pin Docker base images by `@sha256:` digest, and add a `HEALTHCHECK` targeting `/healthz` in `scripts/Dockerfile`.

---

### L-01: Access Token Claims Retain Stale `Role` and `Status` Until Expiry
- **Severity**: Low
- **Category / CWE**: A07 Authentication Failures / CWE-613 (Insufficient Session Expiration)
- **Location**: `server/auth/authenticator.go:68-83`
- **Evidence**: `resolveAccessToken` queries `user` from the database to verify `RowStatus != Archived` and `AuthHash`, but populates `UserClaims.Role` and `UserClaims.Status` from `claims.Role` and `claims.Status` instead of `user.Role` and `user.RowStatus`.
- **Impact / Exploit**: A demoted administrator retains stale `ADMIN` claims in their existing access token for up to 15 minutes (`AccessTokenDuration`) if their password is not changed. (Handlers that call `fetchCurrentUser` mitigate this by re-reading the DB row, whereas callers trusting claims alone see stale values.)
- **Remediation**: Populate `UserClaims.Role` and `UserClaims.Status` directly from the freshly fetched `user` struct.

---

### L-02: Username Enumeration Timing Oracle in `SignIn`
- **Severity**: Low
- **Category / CWE**: A07 Authentication Failures / CWE-204 (Observable Response Discrepancy)
- **Location**: `server/api/auth_service.go:88-94`
- **Evidence**: When `user == nil`, `SignIn` returns `unmatchedUsernameAndPasswordError` immediately without executing `bcrypt.CompareHashAndPassword`.
- **Impact / Exploit**: Measurable response-time difference between valid usernames (bcrypt cost) and nonexistent usernames allows unauthenticated attackers to enumerate valid accounts, subject to sign-in rate limiting.
- **Remediation**: Perform a dummy `bcrypt.CompareHashAndPassword` against a fixed precomputed hash when `user == nil`.

---

### L-03: Missing Timeout and Unbounded Response Read in OAuth2 Client
- **Severity**: Low
- **Category / CWE**: A10 Mishandling of Exceptional Conditions / CWE-770 (Allocation of Resources Without Limits)
- **Location**: `provider/idp/oauth2/oauth2.go:86,124`
- **Evidence**: `ExchangeToken` uses `&http.Client{Transport: userAgentTransport{}}` with no timeout. `UserInfo` reads the success body via unbounded `io.ReadAll(resp.Body)`.
- **Impact / Exploit**: A slow or malicious OAuth2 token endpoint can stall request goroutines indefinitely, and an oversized `userinfo` payload can exhaust server memory.
- **Remediation**: Set an explicit timeout (for example `10 * time.Second`) on the token exchange client and wrap `resp.Body` in `io.LimitReader(resp.Body, maxUserInfoBytes)` before calling `io.ReadAll`.

---

### L-04: Incomplete `reservedNetworks` Blocklist in Webhook SSRF Validator
- **Severity**: Low
- **Category / CWE**: A01 Broken Access Control / CWE-918 (SSRF Defense-in-Depth)
- **Location**: `internal/webhook/validate.go:21-33`
- **Evidence**: `reservedNetworks` blocks RFC-1918, loopback, `0.0.0.0/8`, `100.64.0.0/10`, `169.254.0.0/16`, `::/128`, `::1/128`, `fc00::/7`, and `fe80::/10`, but omits `224.0.0.0/4` (IPv4 multicast), `255.255.255.255/32` (limited broadcast), and `ff00::/8` (IPv6 multicast).
- **Impact / Exploit**: Minor defense-in-depth gap compared to `internal/linkmeta/html_meta.go:138-153`, which already checks multicast and limited broadcast ranges.
- **Remediation**: Align `reservedNetworks` with `net.IP.IsMulticast()` / `255.255.255.255/32` / `ff00::/8` checks (and share one helper between `webhook` and `linkmeta`).

---

### L-05: Exact-String MIME Lookup in `sanitizeContentType`
- **Severity**: Low
- **Category / CWE**: A05 Injection / CWE-436 (Interpretation Conflict)
- **Location**: `server/fileserver/fileserver.go:834-844`
- **Evidence**: `xssUnsafeTypes[strings.ToLower(mimeType)]` does an exact map lookup without stripping MIME parameters (such as `text/html; charset=utf-8`) via `mime.ParseMediaType`.
- **Impact / Exploit**: New uploads normalize MIME types via `normalizeMimeType`, so this mainly affects legacy or directly modified DB rows containing parameterized dangerous types.
- **Remediation**: Parse `mimeType` with `mime.ParseMediaType` before checking `xssUnsafeTypes`.

---

### L-06: Hardcoded Demo Secret and UUID-Based `SecretKey` Generation
- **Severity**: Low
- **Category / CWE**: A04 Cryptographic Failures / CWE-798 & CWE-330
- **Location**:
  - `server/server.go:77-80`
  - `server/server.go:232-235`
- **Evidence**: When `profile.Demo` is true, `secret := "usememos"` is used to sign JWTs. When generating a new instance secret, `uuid.NewV4().String()` (122 bits of entropy) is used instead of 32 bytes (256 bits) from `crypto/rand`.
- **Impact / Exploit**: Anyone running with demo mode enabled uses a publicly known JWT signing key allowing arbitrary token forgery. Non-demo instances use 122 bits of entropy, which is below the recommended 256-bit HMAC-SHA256 key strength.
- **Remediation**: Generate a random 32-byte base64url key via `crypto/rand` on startup (including demo mode or requiring explicit warning logs), and use 256-bit keys for `instanceBasicSetting.SecretKey`.

---

### L-07: Never-Expiring Personal Access Tokens Allowed With No Upper Bound
- **Severity**: Low
- **Category / CWE**: A07 Authentication Failures / CWE-613 (Insufficient Session Expiration)
- **Location**: `server/api/user_service_access_tokens.go:83-94`
- **Evidence**: `CreatePersonalAccessToken` permits `request.ExpiresInDays == 0` (no expiration) and enforces no maximum expiration duration.
- **Impact / Exploit**: Leaked long-lived or permanent PATs grant persistent API access until manually revoked.
- **Remediation**: Consider enforcing an optional instance-configurable maximum PAT lifetime (and prompting users to select bounded expiry dates by default).

---

### L-08: Unvalidated Proxy Headers in `isSecureRequest` & Missing Rate Limits on Webhook Mutation
- **Severity**: Low
- **Category / CWE**: A06 Insecure Design / CWE-770 & CWE-290
- **Location**:
  - `server/api/auth_service_session.go:216-243`
  - `server/api/user_service_webhooks.go:114-243`
- **Evidence**: `isSecureRequest` unconditionally trusts client-supplied `x-forwarded-proto`, `forwarded`, and `origin` headers (outside the trusted-proxy resolver used for client IP), and `UpdateUserWebhook` / `DeleteUserWebhook` omit `s.throttleAndCharge(ratelimit.ScopeWriteUser, ...)` (unlike `CreateUserWebhook`).
- **Impact / Exploit**: Spoofed `Origin: https://...` or `X-Forwarded-Proto: https` headers can cause the server to mark cookies `Secure` on plain HTTP deployments (availability/session quirk), while unthrottled webhook updates allow repeated DNS lookups via `webhook.ValidateURL`.
- **Remediation**: Gate forwarded header checks behind the configured `TrustedProxies` resolver and apply `ratelimit.ScopeWriteUser` consistently to `UpdateUserWebhook` and `DeleteUserWebhook`.

---

## Domain Coverage Checklist

| ECC Domain | Status | Notes |
| --- | --- | --- |
| Secrets Management | Reviewed | Hardcoded `"usememos"` demo-only secret flagged (L-06); no committed production keys found |
| Authentication / JWT / PAT / SSO | Reviewed | Stale JWT claims (L-01), timing oracle (L-02), unbounded PATs (L-07), OAuth2 timeout/body limit (L-03), `validateSSORedirectURI` safe when `InstanceURL` is configured |
| Authorization / IDOR / ACL / MCP | Reviewed | Centralized `PublicMethods` + `Authorizer` (`acl_config.go`, `authz.go`); attachment/memo/reaction/IdP ownership checks verified |
| SSRF / Webhooks / Link Preview | Reviewed | Dial-time IP checks block DNS rebinding; internal error leak (M-05) and minor CIDR gap (L-04) flagged |
| File Upload / Serving / Path Traversal | Reviewed | `filepath.IsLocal` & `memoexport.ValidateEntryName` verified; SVG inline serving (M-01), EXIF fail-open (M-06), `sanitizeContentType` (L-05) flagged |
| SQL Injection / Filter Engine | Reviewed | All `filter/render.go` predicates use positional placeholders with parity check; no exploitable SQL concatenation found |
| Markdown / HTML / XSS | Reviewed | DOMPurify schema verified (`sanitized-html.ts`); raw `innerHTML` for Mermaid SVG flagged (M-07) |
| CORS / CSRF / Security Headers | Reviewed | Permissive CORS (M-03), missing HTML/API security headers (M-02), `SameSite=Lax` refresh cookies |
| Dependencies / CVEs | Reviewed | Live `search_web` verification; `imaging v1.6.2` CVE-2023-36308 flagged (M-04) |
| Docker / CI / Infrastructure | Reviewed | Unpinned GitHub Actions & Docker base images flagged (M-08); `entrypoint.sh` drops to `nonroot` (`10001:10001`) |
