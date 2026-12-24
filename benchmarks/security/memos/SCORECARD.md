# Phase 2 Security Audit Scorecard: `usememos/memos` (`bb72806`)

**Benchmark:** Igotchu v3 `/security-audit` vs. Cloudflare `cf-security-audit` vs. Everything Claude Code `ecc-security-review`
**Model & Effort:** `Gemini Helium (Medium)` for all 3 independent subagents, with live `search_web` enabled
**Isolation:** Separate repository copies under `<isolated-benchmark>/<tool>/memos` pinned at commit `bb72806` (`cf/` and `ecc/` verified clean; `igotchu/` has only `.igotchu/`)

---

## 1. Headline Metrics (v2 vs. v3 vs. Competitors)

| Metric | Igotchu v2 (Baseline) | Igotchu v3 (Upgraded) | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
| --- | --- | --- | --- | --- |
| **Total Verified `ISSUE FOUND` Checks** | 12 | **13** (11 genuine issues + 2 improvements, covering 20+ distinct locations) | **11** validated (+ 15 rejected/mitigated) | **16** findings |
| **Severity Breakdown** | 0 Blocker, 4 Major, 7 Minor, 1 Info | **0 Blocker, 5 Major, 6 Minor + 2 Improvements** | 0 Critical, 0 High, 1 Medium, 7 Low, 3 Info | 0 Critical, 0 High, 8 Medium, 8 Low |
| **Route Coverage (`coverage.py`)** | 20.7% (HTTP only; missed ConnectRPC) | **80.0%** (60/75 HTTP + ConnectRPC routes) | Unit plan (88 units, 863 files) | Manual module sweep |
| **Live `search_web` Queries** | 9 | **15** (`research-verify`: `[COMPLETE]`, 14 components) | 4 | 5 |
| **Adversarial Verification** | Blind `igc-verifier` (rejected 4 FP) | Blind `igc-verifier` (**35 challenged claims**, **73 FP hits dismissed** cleanly) | Second-check pass (15 rejected/mitigated) | Manual source verification |
| **False Positives in Final Report** | 0 | **0** | 0 | 0 |
| **Machine-Readable / Coverage Artifacts** | SARIF, HTML, Coverage, Ledger | **50 SARIF results**, HTML dashboard, 80% route coverage, `[COMPLETE]` | Unit plan JSON/Markdown | Markdown report |

---

## 2. Finding-by-Finding Comparison (Igotchu v3 vs. Cloudflare vs. ECC)

### A. Shared Findings Caught Across All Three Skills
1. **Self-service password change without `current_password` (`server/api/user_service.go:412`, `CWE-620`):** Caught in **Igotchu v3 (`SEC-AUTH-001` Major)** + **CF (`CF-01` Medium)** (missed in Igotchu v2 and missed by ECC).
2. **Unsanitized `innerHTML` for Mermaid SVG (`web/src/lib/memo-markdown.ts:105`):** Caught (`FE-XSS-001`, CF-06, ECC M-07).
3. **Permissive CORS origin reflection & scheme-agnostic `Host` fallback (`server/cors.go:29-35,57-79`):** Caught (`SEC-CORS-001`, CF-05, ECC M-03).
4. **`image/svg+xml` omitted from `xssUnsafeTypes` & inline serving (`server/fileserver/fileserver.go:68,323`):** Caught (`SEC-UPLOAD-001`, CF-02, ECC M-01).
5. **`isSecureRequest` trusting unvalidated `x-forwarded-proto`/`forwarded`/`origin` headers (`server/api/auth_service_session.go:217`):** Caught (`SEC-AUTH-001`, CF-04, ECC L-08).
6. **OAuth2 `ExchangeToken` missing HTTP timeout & `UserInfo` unbounded `io.ReadAll` (`provider/idp/oauth2/oauth2.go:88,126`):** Caught (`BE-VAL-001`, CF-11, ECC L-03).
7. **Special-use IPv6 / NAT64 / Teredo / 6to4 SSRF blocklist gaps (`internal/linkmeta/html_meta.go:142`, `internal/webhook/validate.go:20`):** Caught (`SEC-SSRF-001`, CF-10, ECC L-04).
8. **Empty `InstanceURL` bypassing SSO `redirect_uri` check (`server/api/auth_service_sso.go:238`):** Caught (`SEC-AUTH-001`, CF-07).
9. **Unpinned third-party GitHub Actions tags (22 references in `.github/workflows/*.yml`):** Caught (`SC-CI-001`, CF-11, ECC M-08).

### B. Gaps Closed in Igotchu v3 (Previously Missed in v2)
1. **CWE-620 password change without verifying `current_password` (`server/api/user_service.go:412`):** Previously CF's highest-severity exclusive catch (`CF-01`); now caught directly by Igotchu v3 (`SEC-AUTH-001` Major).
2. **`github.com/disintegration/imaging v1.6.2` `CVE-2023-36308` (`go.mod:15`):** Caught via `go.mod` exact dependency extraction + `search_web` (`SC-DEP-002` + `SEC-UPLOAD-001`), closing ECC M-04.
3. **Unauthenticated internal IP/host disclosure in `GetLinkMetadata` errors (`internal/linkmeta/html_meta.go:121`, `server/api/memo_service_link_metadata.go:67`):** Caught (`SEC-SSRF-001` + `SEC-ERR-001`), closing ECC M-05.
4. **Silent fail-open in EXIF metadata stripping (`server/api/attachment_service.go:223`):** Caught (`SEC-UPLOAD-001` Major), closing ECC M-06.
5. **Username enumeration timing oracle in `SignIn` (`server/api/auth_service.go:88`):** Caught (`SEC-PWD-001` Minor), closing CF-08 and ECC L-02.
6. **`sanitizeContentType` exact string lookup without `mime.ParseMediaType` (`fileserver.go:840`):** Caught (`SEC-UPLOAD-001` + Go detector), closing ECC L-05.
7. **Never-expiring PAT default (`expires_in_days=0`) (`user_service_access_tokens.go:90`):** Caught (`SEC-AUTH-001`), closing ECC L-07.
8. **`GetIdentityProvider` non-admin read access (`idp_service.go:68`):** Checked and verified in ledger/evidence (`CF-09`).
9. **RAG precision cleanup:** Eliminated v2 false `mobile-expo-react-native.md` ("expo" substring on `MemoExport.tsx`) and Next.js Server Action threat spam completely.

### C. Exclusive Advantages of Igotchu v3
- **`/mcp` DNS-rebinding protection disabled (`server/mcp/service.go:91` `DisableLocalhostProtection: true` + `server/mcp/origin.go:10` empty/`Host`-fallback origin check) (`SEC-SSRF-001`):** Exclusive to Igotchu across both v2 and v3; missed by both Cloudflare (which marked `/mcp` mitigated) and ECC. Triggered by local MCP security RAG + `CVE-2026-34742` Go MCP SDK research + new Go detector.
- **UI `localStorage` access token persistence (`web/src/auth-state.ts:84`) & Admin `additionalScript` DOM context (`web/src/App.tsx:48`):** Tracked alongside Mermaid SVG (`SEC-AUTH-001`, `FE-XSS-001`).
- **Workflow & Supply-Chain depth:** Missing least-privilege `permissions:` across 5 workflows (`SC-CI-003`), Dependabot/Renovate gap (`SC-DEP-004`), and missing canary Docker image SLSA build provenance (`SC-PROV-002`).
- **Superior Go route & ConnectRPC awareness:** Route discovery improved from **20.7% -> 80.0%** while dismissing all **73** static false positives cleanly via `igc-verifier` (centralized `AuthInterceptor` + `PublicMethods`, outbound HMAC webhooks, `*_test.go` tokens, `su-exec` non-root drop, `InsecureSkipTlsVerify` opt-in).

### D. Minor Items Noted by Competitors Not Separately Elevated in v3
- **Stale `UserClaims.Role` / `Status` copied from JWT in `server/auth/authenticator.go:75` (CF-03 Low / ECC L-01 Low):** Mitigated on admin paths because `fetchCurrentUser` re-reads DB, leaving only `GetUserClaims` consumers exposed for the 15-minute access token lifetime.
- **`scripts/Dockerfile` unpinned base image tags + missing SPA HTML headers (ECC M-02/M-08):** Intentional note in `memos` single-binary SPA serving vs reverse proxy headers.

---

## 3. Verdict for `usememos/memos`
- **Clear Leader in Security Depth + Precision:** On `usememos/memos`, Igotchu v3 closed every high-signal gap from v2 (including Cloudflare's #1 `CWE-620` password change flaw and all 6 key Go/auth/SSRF/EXIF/imaging-CVE catches from ECC), kept **0 false positives** across 73 dismissed static alerts via blind verification, and maintained an exclusive catch on **MCP DNS-rebinding (`DisableLocalhostProtection: true`)** plus broader CI/supply-chain governance (`SC-CI-003`, `SC-PROV-002`).
