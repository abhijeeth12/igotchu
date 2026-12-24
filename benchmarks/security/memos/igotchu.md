# Igotchu v3 Security Audit Report: `usememos/memos`

- **Target Repository:** `<isolated-sec-eval>/igotchu\memos` (`main@bb728064`)
- **Mode / Flags:** `/security-audit` (`--focus security --online`, strictly read-only)
- **Audit Output Directory:** `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3`
- **Read-Only Integrity:** Verified via `git status --short` (`?? .igotchu/` only; zero source files modified)

---

## 1. Headline Metrics

| Metric | Value |
|---|---|
| Total In-Scope Checks | 91 |
| Provisional State Distribution | `PASS=13, ISSUE FOUND=13, NOT APPLICABLE=25, UNVERIFIED=31, BLOCKED=9` |
| Final Verified State Distribution | `PASS=38, ISSUE FOUND=13, NOT APPLICABLE=29, UNVERIFIED=2, BLOCKED=9` |
| Confirmed Genuine Issues | 11 (5 `major`, 6 `minor`, 0 `blocker`) |
| Production-Readiness Improvements | 2 (`SC-DEP-004`, `SC-PROV-002`, both `minor`) |
| Verification Notes (Before / After Blind Verifier) | 23 before / 2 after |
| Blind Verifier Actions (`igc-verifier`) | 35 challenged claims independently re-derived and recorded (all `rc=0`) |
| False Positives Dismissed with Evidence | 71 detector hits dismissed across `BE-AUTH-001` (26), `BE-WEBHOOK-001` (5), `SEC-SECRETS-001` (38), `FE-XSS-001` (1), `SEC-UPLOAD-001` (1), `INF-CTR-001` (1), `SEC-TLS-001` (1) (73 total dismissed items) |
| Research Completeness Status | `COMPLETE` (14 researched components, 14 entries in `.igotchu/research.json`) |
| Live `search_web` Queries Executed | 15 |
| SARIF 2.1.0 Export | 50 results (`error=32`, `warning=18`) at `.igotchu/audits/sec-v3/report.sarif` |
| Disposition | `READINESS NOT ESTABLISHED` (0 confirmed/suspected blockers; 1 mandatory blocker-severity check remains blocked/unverified; 2 improvements identified) |

---

## 2. Bidirectional Coverage Summary

| Component Category | Total Discovered | Inspected in Audit | Coverage |
|---|---|---|---|
| Routes | 75 | 60 | 80.0% |
| Schemas | 2 | 0 | 0.0% |
| Migrations | 0 | 0 | 100.0% |
| CI Workflows | 8 | 7 | 87.5% |
| Background Jobs | 0 | 0 | 100.0% |
| External Clients | 0 | 0 | 100.0% |

Note: `coverage` flagged 2 data models not evaluated for integrity constraints, PII classification, or indexing.

---

## 3. Retrieved Local RAG Guides & Pattern Cards

### Framework Guides Retrieved
1. `kb/frameworks/auth-lifecycle-and-multitenant-saas.md`
2. `kb/frameworks/github-actions-and-supply-chain.md`
3. `kb/frameworks/go-connectrpc-and-http-servers.md`
4. `kb/frameworks/llm-rag-and-mcp.md`
5. `kb/frameworks/terraform-k8s-and-containers.md`

### Top Matched Pattern Cards
- `PAT-SEC-AUTH-LIFECYCLE-AND-TOKEN-HYGIENE` (CWE-620 password changes, stale JWTs, session revocation)
- `PAT-SEC-PARSER-DIFFERENTIAL-AND-DESYNC` (SVG/MIME smuggling, `mime.ParseMediaType`, forwarding-header trust, SSRF leaks, MCP DNS rebinding)
- `PAT-BE-GO-GRPC-RPC-AND-RATE-LIMIT` (ConnectRPC interceptor scoping, unbounded `io.ReadAll`, SSRF IPv6/NAT64 gaps, PAT defaults)
- `PAT-FE-WEB-STORAGE-TOKENS` (`localStorage` token persistence vs `HttpOnly` cookies)
- `PAT-INF-GHA-AGENTIC-PWN-REQUEST` (`pull_request_target`, `env:` intermediary injection, SHA pinning)
- `PAT-AI-MCP-TOOL-BOUNDARY` (MCP tool schemas, auth context propagation, blast radius)
- `PAT-SEC-SSRF-DNS-REDIRECT-IMDS` (DNS rebinding, DialContext IP pinning, redirect validation)
- `PAT-SEC-AUTH-ABUSE-AND-SCHEMA-INTEGRITY` (rate limiting, bcrypt 72-byte/timing parity, uniqueness constraints)
- `PAT-INF-ADMIN-UI-AND-CI-BACKDOORS` (exposed DB UIs, `tmate`, self-hosted runners)
- `PAT-FE-CDN-SRI-AND-JINJA-AUTOESCAPE` (external CDN scripts SRI)

---

## 4. Live `search_web` Research (15 Queries) & Citations

Recorded into `.igotchu/research.json` (`RES-0001` through `RES-0014`) and verified `COMPLETE` by `igc.py research-verify`:

1. `"disintegration/imaging" v1.6.2 CVE vulnerability Go` -> **CVE-2023-36308** (TIFF panic DoS in `scan`/`Grayscale`). Source: https://github.com/disintegration/imaging/issues
2. `"golang-jwt/jwt/v5" v5.3.1 CVE GHSA vulnerability` -> **Patched** (newer than v5.2.2 fix for CVE-2025-30204 / GO-2025-3553). Source: https://pkg.go.dev/vuln/GO-2025-3553
3. `"golang.org/x/oauth2" OR "golang.org/x/crypto" CVE 2025 2026 Go vulnerability` -> **Patched / N/A** (`oauth2` v0.38.0 past CVE-2025-22868 fixed in v0.27.0; `crypto` SSH CVEs not applicable to bcrypt usage). Source: https://pkg.go.dev/vuln/GO-2025-3488
4. `"yuin/goldmark" v1.8.7 OR "connectrpc.com/connect" v1.21.1 CVE GHSA vulnerability` -> **Patched / Clean** (`goldmark` v1.8.7 past CVE-2026-5160 / GO-2026-5320 fixed in v1.7.17; no critical direct CVE for `connect` v1.21.1). Source: https://pkg.go.dev/vuln/GO-2026-5320
5. `"modelcontextprotocol/go-sdk" v1.8.0 CVE DNS rebinding security advisory` -> **Patched** (past v1.4.0 fix for CVE-2026-34742 / GHSA-xw59-hvm2-8pj6; prompted inspection of `DisableLocalhostProtection: true`). Source: https://nvd.nist.gov/vuln/detail/CVE-2026-34742
6. `"dompurify" 3.5.0 OR "maplibre-gl" 6.19.0 OR "exifr" 7.1.3 CVE GHSA vulnerability` -> **Patched / Clean** (`dompurify` 3.5.0 patches CVE-2026-144292; `maplibre-gl` 6.19.0 past CVE-2026-85061 fixed in 6.4.1; `exifr` 7.1.3 no direct CVEs). Source: https://www.cve.org/CVERecord?id=CVE-2026-144292
7. `"grpc-ecosystem/grpc-gateway/v2" v2.34.0 OR "moby/go-archive" v0.3.3 OR "go.yaml.in/yaml/v3" v3.0.5 CVE security advisory` -> **Patched / Clean** (`moby/go-archive` v0.3.3 past v0.3.0 fix for CVE-2026-17106). Source: https://github.com/advisories/GHSA-hfg8-hc9c-6c3h
8. `ConnectRPC Go unary interceptor auth PublicMethods OptionalAuthMethods security bypass` -> Source: https://connectrpc.com/docs/go/interceptors/
9. `Go SSRF protection netip private IP ranges CGNAT 100.64.0.0/10 IPv4-mapped IPv6 redirect io.ReadAll` -> Source: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
10. `Go file upload SVG XSS mime.ParseMediaType Content-Security-Policy sandbox nosniff` -> Source: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
11. `OWASP password change session revocation CWE-620 JWT refresh token rotation security` -> Source: https://cwe.mitre.org/data/definitions/620.html
12. `site:securitylab.github.com github actions pull_request_target env intermediary script injection SHA pinning` -> Source: https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/
13. `site:genai.owasp.org OWASP LLM Top 10 2025 2026 prompt injection excessive agency vector RAG` -> Source: https://genai.owasp.org/llm-top-10/
14. `site:cheatsheetseries.owasp.org HTML5 Security Cheat Sheet Local Storage sessionStorage tokens HttpOnly` -> Source: https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html
15. `Go database/sql SQLite PostgreSQL MySQL connection pool migration locking parameterized query security` -> Source: https://go.dev/doc/database/sql-injection

---

## 5. Blind Adversarial Verification (`igc-verifier`) Summary

All 35 challenged claims in `challenge.md` were independently re-derived from source code via `igc.py record --verify --by igc-verifier`.

- **Confirmed `PASS`:** `AI-PI-001`, `AI-OUT-001`, `AI-TOOL-001`, `AI-TOOL-002`, `BE-AUTH-001`, `BE-AUTHZ-001`, `BE-AUTHZ-002`, `BE-ACT-001`, `FE-SEC-002`, `FE-FORM-001`, `FE-CACHE-001`, `OPS-LOG-002`, `SEC-SECRETS-001`, `SEC-TLS-001`, `SEC-CRYPTO-001`, `SEC-CFG-001`, `SEC-PROTO-001`, `SEC-JWT-002`, `SEC-TIME-001`, `SC-DEP-005`, `UNI-VAL-001` (21 claims)
- **Confirmed `NOT APPLICABLE`:** `AI-LOOP-001`, `BE-WEBHOOK-001`, `CONTENT-001`, `FS-AUTH-001` (strengthened with explicit SPA absence evidence), `INF-IMDS-001`, `PAY-TIME-001`, `SEC-MT-001`, `SEC-MT-002`, `LIB-API-001` (9 claims)
- **Confirmed `ISSUE FOUND`:** `BE-VAL-001` (major), `SEC-AUTH-001` (major), `SEC-SSRF-001` (major), `SEC-UPLOAD-001` (major), `SC-CI-001` (major) (5 claims)
- **Overturns / Refinements vs Raw Deterministic Scanner:**
  - `BE-AUTH-001` (26 hits): Overturned from provisional `ISSUE FOUND` to verified `PASS`. Detector mistook `r.Header.Get(...)` calls for unauthenticated HTTP routes; ConnectRPC/gRPC-Gateway auth is centralized in `AuthInterceptor` + `PublicMethods`.
  - `BE-WEBHOOK-001` (5 hits): Overturned from provisional `ISSUE FOUND` to verified `NA`. All 5 hits are outbound webhook CRUD/dispatch (`whsec_` HMAC-SHA256 signing), not inbound receivers.
  - `SEC-SECRETS-001` (38 hits): Overturned from provisional `ISSUE FOUND` to verified `PASS`. 35 hits are in `*_test.go`, 2 are `passwordAutoComplete` UI constants, and 1 is a Playwright test fixture.
  - `INF-CTR-001` (1 hit): Overturned from provisional `ISSUE FOUND` to verified `PASS`. `scripts/Dockerfile:44` runs as `root` solely to `chown /var/opt/memos`, then `scripts/entrypoint.sh:19` drops to `nonroot` (`10001:10001`) via `su-exec`.
  - `SEC-TLS-001` (1 hit): Overturned from provisional `ISSUE FOUND` to verified `PASS`. `InsecureSkipVerify` is strictly gated behind explicit admin opt-in `s3Config.InsecureSkipTlsVerify`.
  - `FE-XSS-001` (hit #3 dismissed): `uploadAnchors.ts:59` inserts static constant `ALERT_ICON_SVG`, not user input; remaining 2 sinks confirmed minor `ISSUE`.
  - `SEC-UPLOAD-001` (hit #1 dismissed): `attachment_media_metadata.go:33` only validates numeric metadata dimensions; real SVG/MIME/fail-open EXIF issues confirmed major `ISSUE` with CSP mitigation noted.

---

## 6. Verified Findings (`ISSUE FOUND`)

### Major Confirmed Issues (5 Checks)

1. **`SEC-AUTH-001` (major, high confidence): Auth lifecycle hardening gaps (CWE-620, spoofable Secure cookie check, SSO redirect bypass, `localStorage` token, never-expiring PAT)**
   - `server/api/user_service.go:412`: `UpdateUser` allows authenticated self-service password change without verifying the current password (CWE-620).
   - `server/api/auth_service_session.go:217`: `isSecureRequest` blindly trusts unauthenticated `x-forwarded-proto`, `forwarded`, and `origin` headers when setting the `Secure` attribute on the refresh cookie.
   - `server/api/auth_service_sso.go:238`: `validateSSORedirectURI` returns `nil` when `Profile.InstanceURL` is empty, bypassing redirect URI origin validation on default self-hosted setups.
   - `web/src/auth-state.ts:84`: Stores `memos_access_token` in `localStorage` (accessible to any XSS on the origin).
   - `server/api/user_service_access_tokens.go:90`: `CreatePersonalAccessToken` allows `expires_in_days=0` (`expiresAt == nil`), creating never-expiring PATs by default.
   - *Positive controls verified:* `AccessTokenV2` binds `AuthHash` HMAC to `user.PasswordHash`, and `UpdateUser` revokes other refresh tokens on password change.

2. **`SEC-SSRF-001` (major, high confidence): IPv6 SSRF range gaps, internal IP error disclosure, and MCP `DisableLocalhostProtection`**
   - `internal/linkmeta/html_meta.go:142`: `isInternalIP` blocks RFC1918, loopback, link-local, `0.0.0.0/8`, and CGNAT (`100.64.0.0/10`), but returns `false` for non-IPv4-mapped IPv6 transition/special ranges such as NAT64 (`64:ff9b::/96`), Teredo (`2001::/32`), and 6to4 (`2002::/16`).
   - `internal/linkmeta/html_meta.go:121`: Wraps `ErrInternalIP` with `host=%s, ip=%s`, leaking resolved internal IP addresses and hostnames back to callers via `server/api/memo_service_link_metadata.go:67`.
   - `internal/webhook/validate.go:20`: `reservedNetworks` omits NAT64 (`64:ff9b::/96`) and limited broadcast (`255.255.255.255/32`).
   - `server/mcp/service.go:91`: Explicitly sets `DisableLocalhostProtection: true` on `StreamableHTTPOptions`, relying on custom `isAllowedMCPOrigin` (`server/mcp/origin.go:10`), which allows empty `Origin` and falls back to matching `r.Host`.
   - *Positive controls verified:* Both `linkmeta` and `webhook` pin resolved IPs inside `DialContext` to defeat DNS rebinding; webhook redirects also traverse `safeDialContext`.

3. **`SEC-UPLOAD-001` (major, high confidence): Inline SVG serving, missing `mime.ParseMediaType` in fileserver, fail-open EXIF stripping, and imaging CVE**
   - `server/fileserver/fileserver.go:68`: `xssUnsafeTypes` omits `image/svg+xml`.
   - `server/fileserver/fileserver.go:323`: `!strings.HasPrefix(contentType, "image/")` serves SVGs inline without `Content-Disposition: attachment`.
   - `server/fileserver/fileserver.go:840`: `sanitizeContentType` compares raw `strings.ToLower(mimeType)` without calling `mime.ParseMediaType` (mitigated on new uploads by `server/api/attachment_service_storage.go:433`, brittle for legacy rows).
   - `server/api/attachment_service.go:223`: `stripImageExif` fails open on error, logging a warning and persisting the original image with EXIF/GPS metadata intact.
   - `go.mod:15`: Pins `github.com/disintegration/imaging v1.6.2` (CVE-2023-36308 TIFF DoS panic).
   - *Positive controls verified:* `setSecurityHeaders` (`server/fileserver/fileserver.go:871`) sends `X-Content-Type-Options: nosniff` and `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline';` (lacks `sandbox` directive).

4. **`BE-VAL-001` (major, high confidence): Missing HTTP timeout and unbounded `io.ReadAll` in OAuth2 provider**
   - `provider/idp/oauth2/oauth2.go:88`: `ExchangeToken` creates `&http.Client{Transport: userAgentTransport{}}` with no `Timeout`.
   - `provider/idp/oauth2/oauth2.go:126`: `UserInfo` reads `resp.Body` with unbounded `io.ReadAll(resp.Body)` instead of `io.LimitReader`.

5. **`SC-CI-001` (major, high confidence): Unpinned third-party GitHub Actions**
   - 22 third-party action references across `.github/workflows/*.yml` use mutable version tags (e.g., `docker/setup-qemu-action@v3`, `docker/build-push-action@v6`, `golangci/golangci-lint-action@v9`) instead of immutable 40-character commit SHAs.

### Minor Confirmed Issues (6 Checks)

6. **`FE-XSS-001` (minor, medium confidence):** `web/src/lib/memo-markdown.ts:105` assigns `pele/lazy` rendered diagram SVG directly to `element.innerHTML` without `DOMPurify`; `web/src/App.tsx:48` injects admin-configured `additionalScript` via `scriptEl.innerHTML`.
7. **`SEC-PWD-001` (minor, high confidence):** `server/api/auth_service.go:88` returns immediately when a username does not exist without a dummy `bcrypt.CompareHashAndPassword`, enabling timing-based username enumeration.
8. **`SEC-CORS-001` (minor, high confidence):** `server/cors.go:30` reflects any non-null `Origin` in `Access-Control-Allow-Origin` (`Access-Control-Allow-Credentials` is properly restricted to `isAllowedCORSOrigin`).
9. **`SEC-ERR-001` (minor, high confidence):** `internal/linkmeta/html_meta.go:121` and `server/api/memo_service_link_metadata.go:67` return internal resolved hostnames and IP addresses inside API error strings.
10. **`SC-DEP-002` (minor, high confidence):** `go.mod:15` pins `github.com/disintegration/imaging v1.6.2` (CVE-2023-36308 TIFF panic DoS, reachable at `server/api/attachment_service_image.go:111` and `server/fileserver/fileserver.go:639`; mitigated from full crash by panic recovery middleware).
11. **`SC-CI-003` (minor, high confidence):** Five workflows (`backend-tests.yml`, `demo-deploy.yml`, `frontend-tests.yml`, `proto-linter.yml`, `upgrade-smoke.yml`) omit an explicit least-privilege `permissions:` block.

### Production-Readiness Improvements (2 Checks)

12. **`SC-DEP-004` (minor, medium confidence, improvement):** No `.github/dependabot.yml` or Renovate config in repository for automated Go/pnpm vulnerability update PRs.
13. **`SC-PROV-002` (minor, high confidence, improvement):** `.github/workflows/build-canary-image.yml:82` pushes multi-arch Docker images without SLSA/Sigstore build provenance attestation (`actions/attest-build-provenance` or BuildKit `--provenance`).

---

## 7. Artifacts Generated

- Ledger: `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3\ledger.json`
- Challenge list: `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3\challenge.md`
- Markdown Report: `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3\report.md`
- Interactive HTML Dashboard: `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3\report.html`
- SARIF 2.1.0 Export: `<isolated-sec-eval>/igotchu\memos\.igotchu\audits\sec-v3\report.sarif`
- Benchmark Report: `<benchmark-results>/memos\igotchu.md`
