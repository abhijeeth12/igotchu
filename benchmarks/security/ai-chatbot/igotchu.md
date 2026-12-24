# Igotchu Security Audit Report: `ai-chatbot`

- **Target:** `<isolated-sec-eval>/igotchu\ai-chatbot` (pinned commit `a8989b522fa3`)
- **Tool:** Igotchu v1.1.0 (`/security-audit`, `--focus security`, `--depth standard`, `--online`)
- **Mode:** Audit-only (no target application source files modified)
- **Disposition:** `READINESS NOT ESTABLISHED` (0 confirmed blockers, 1 mandatory blocker-severity check `SC-DEP-002` blocked pending live OSV/npm scanner, 19 `ISSUE FOUND` including 6 production-readiness improvements, 1 `UNVERIFIED`, 10 `BLOCKED`, 27 `PASS`, 33 `NOT APPLICABLE`)
- **Generated Artifacts:**
  - Ledger: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v1\ledger.json`
  - Report (Markdown): `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v1\report.md`
  - Dashboard (HTML): `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v1\report.html`
  - SARIF 2.1.0: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v1\report.sarif`

## 1. Local RAG Context (`kb-retrieve --focus security`)

Matched **8 patterns**:
- `PAT-SEC-SERVER-ACTION-AUTH`
- `PAT-FE-RSC-CACHE-AND-SERIALIZATION`
- `PAT-FE-WEB-STORAGE-TOKENS`
- `PAT-DATA-POSTGRES-RLS-PERF`
- `PAT-INF-GHA-AGENTIC-PWN-REQUEST`
- `PAT-AI-UNBOUNDED-LOOP-AND-OUTPUT`
- `PAT-INF-GHA-SHA-AND-PROVENANCE`
- `PAT-AI-MCP-TOOL-BOUNDARY`

Matched **6 framework guides**:
- `GUIDE-GITHUB-ACTIONS-AND-SUPPLY-CHAIN`
- `GUIDE-LLM-RAG-AND-MCP`
- `GUIDE-MOBILE-EXPO-REACT-NATIVE`
- `GUIDE-NEXTJS-SERVER-ACTIONS-RSC`
- `GUIDE-POSTGRES-RLS-AND-LOCKING`
- `GUIDE-WAF-AND-AI-CRAWLERS`

## 2. External Web Research & `research-verify` Status

- **`research-verify` Status:** `GAPS_IDENTIFIED` (13 researched components, 14 recorded entries in `.igotchu/research.json`). All security/CVE pillars passed; `research-verify` flagged 2 SEO keyword pillars (`rendering_metadata`, `canonical_urls`) as remaining gaps because this is a security-focused audit without live Part B CWV/browser probing.
- **Exact `search_web` queries executed and verified:**
  1. `"next" "16.2" OR "16.2.10" CVE security advisory middleware proxy bypass`
     - Verified **CVE-2026-64642** (`GHSA-6gpp-xcg3-4w24`, CVSS ~8.3, fixed in `16.2.11`). Requires App Router + Turbopack + single entry under `config.i18n.locales`. `next.config.ts` does not define `i18n.locales`, so the bypass condition is not currently met, but upgrading `next` from `16.2.10` to `>=16.2.11` is recommended.
  2. `"next-auth" "5.0.0-beta.25" CVE security advisory OAuth CSRF session`
     - Verified **CVE-2026-73419** (`GHSA-x445-f3h2-j279`, unbound OAuth state/nonce/PKCE cookies), **CVE-2026-73421** (`GHSA-8fpg-xm3f-6cx3`, fail-open auth response on non-OK session), **CVE-2026-73418** (`GHSA-xmf8-cvqr-rfgj`, uncaught DoS in `getToken()` directly called at `proxy.ts:16`), and **GHSA-7rqj-j65f-68wh**. Fixed in `>=5.0.0-beta.32` (repo pins `5.0.0-beta.25` in `package.json:58`).
  3. `"papaparse" OR "@vercel/blob" OR "drizzle-orm" CVE security advisory`
     - Verified **papaparse CVE-2026-127056** (quadratic DoS on delimiter-free quoted CSV input, fixed in `5.7.1`; repo pins `^5.5.4` in `package.json:61`, directly called in `components/chat/sheet-editor.tsx:28`).
     - Verified **drizzle-orm CVE-2026-39356** (`GHSA-gpj5-g38j-94v9`) is already fixed in `0.45.2`.
     - Verified **@vercel/blob** has no direct standalone CVE advisory.
  4. `"ai" "7.0.15" OR "streamdown" OR "katex" "0.17" CVE security advisory`
     - Verified **katex CVE-2025-23207** and **CVE-2026-103923** (`GHSA-238p-pmpm-9mq7`, XSS via `\htmlData` and trust bypass; repo pins `^0.17.0` in `package.json:51`, fixed in `>=0.18.2`).
     - Verified **ai@7.0.15** has no direct critical CVE advisory.
  5. `site:nextjs.org/docs/app/guides/authentication server actions authorization verifySession`
     - Verified Next.js Data Access Layer / per-action session and ownership verification guidance (`https://nextjs.org/docs/app/guides/authentication`).
  6. `site:genai.owasp.org OWASP LLM Top 10 2025 prompt injection excessive agency unbounded consumption`
     - Verified OWASP LLM Top 10 2025 (`LLM01:2025`, `LLM06:2025`, `LLM10:2025`, `https://genai.owasp.org/llm-top-10/`).
  7. `site:securitylab.github.com github actions pull_request_target script injection SHA pinning`
     - Verified GitHub Security Lab hardening requirements (40-char SHA pinning, least-privilege `permissions:`, `env:` intermediary).
  8. `site:nextjs.org/docs/app/api-reference/file-conventions/metadata/robots metadataBase canonical`
     - Verified `metadataBase` and `alternates.canonical` behavior (`app/layout.tsx:11` sets `metadataBase`).

## 3. Final Verdict Counts (90 In-Scope Checks)

| State | Count | Blocker | Major | Minor | Info |
|---|---:|---:|---:|---:|---:|
| `ISSUE FOUND` | 19 | 0 | 8 | 11 | 0 |
| `UNVERIFIED` | 1 | 0 | 1 | 0 | 0 |
| `BLOCKED` | 10 | 1 | 6 | 1 | 2 |
| `PASS` | 27 | 14 | 12 | 1 | 0 |
| `NOT APPLICABLE` | 33 | 14 | 14 | 5 | 0 |

**Bidirectional Coverage (`igc.py coverage`):** Routes `84.2%` (16/19), Schemas `71.4%` (5/7), CI workflows `100.0%` (2/2), SEO surface `50.0%` (2/4), Migrations `0.0%` (0/1).

## 4. Confirmed Issues (`ISSUE FOUND`: 19)

### Major Issues (8)

1. **`AI-OUT-001` (major, medium, verifier-confirmed):** `components/ai-elements/message.tsx:324` renders LLM Markdown via `<Streamdown>` without explicit `allowedLinkPrefixes` / `allowedImagePrefixes`, while `components/chat/diffview.tsx:70,73` and `lib/editor/functions.tsx:19` assign `renderToString(<MessageResponse>)` directly to `.innerHTML` without DOMPurify. Paired with `katex@^0.17.0` (`package.json:51`, `< 0.18.2`, CVE-2025-23207 / CVE-2026-103923).
2. **`BE-VAL-001` (major, high, verifier-confirmed):** Multiple boundary validation gaps: `app/(chat)/api/chat/schema.ts:12` allows any URL (`z.url()`) in `filePartSchema.url`; `app/(chat)/api/chat/schema.ts:25` accepts `z.record(z.string(), z.unknown())` in `toolApprovalMessageSchema`; `app/(chat)/api/history/route.ts:10` passes unguarded `Number.parseInt` (`NaN`) into Drizzle `.limit()`; `app/(chat)/actions.ts:40` `updateChatVisibility` lacks runtime Zod validation; `app/(chat)/api/document/route.ts:138` dereferences `document.userId` without checking existence (500 crash).
3. **`UNI-VAL-001` (major, high, verifier-confirmed):** Shared root cause with `BE-VAL-001` across trust boundaries (`app/(chat)/api/chat/schema.ts:12`, `app/(chat)/api/history/route.ts:10`, `app/(chat)/actions.ts:40`).
4. **`FE-XSS-001` (major, medium, verifier-confirmed):** `components/chat/diffview.tsx:70,73` and `lib/editor/functions.tsx:19` assign `renderToString(<MessageResponse>)` to `.innerHTML` without DOMPurify. (`app/layout.tsx:65` injects a static compile-time constant `THEME_COLOR_SCRIPT` and is not an XSS sink.)
5. **`SEC-CRYPTO-001` (major, high, verifier-confirmed):** `lib/utils.ts:51` implements `generateUUID()` using non-cryptographic `Math.random()`, and `lib/db/queries.ts:59-61` calls `generateHashedPassword(generateUUID())` to generate guest user passwords.
6. **`SEC-RATE-001` (major, high, verifier-confirmed):** `lib/ratelimit.ts:23,28` fails open when `REDIS_URL` is unset, disconnected, errors, or `ip` is undefined, and is only called in `app/(chat)/api/chat/route.ts:103`. `login`/`register` (`app/(auth)/actions.ts:18`), `/api/auth/guest` (`app/(auth)/api/auth/guest/route.ts:6`), and `/api/files/upload` (`app/(chat)/api/files/upload/route.ts:18`) have no rate limiting. Chat DB message count check is non-atomic before `saveMessages`.
7. **`SEC-SSRF-001` (major, high, verifier-confirmed):** `app/(chat)/api/chat/schema.ts:12` validates `filePartSchema.url` only with `z.url()` (no scheme/hostname allow-list or private-IP blocking), and `app/(chat)/api/chat/route.ts:207` passes those URLs into `convertToModelMessages(uiMessages)` for downstream model/gateway fetching.
8. **`SEC-UPLOAD-001` (major, high, verifier-confirmed):** `app/(chat)/api/files/upload/route.ts:13` validates only client-supplied `file.type` without magic-byte inspection; line `48` derives the storage key from client filename without a UUID/user prefix; line `53` uploads with `access: "public"`; line `21` checks `if (!session)` instead of `if (!session?.user)` (CVE-2026-73421 fail-open exposure).

### Minor Verified Issues (5)

9. **`AI-PI-001` (minor, medium):** `lib/ai/prompts.ts:116` interpolates raw `currentContent` into `updateDocumentPrompt` without untrusted-data delimiters; `lib/ai/prompts.ts:57` interpolates geo hints into `systemPrompt`.
10. **`BE-AUTHZ-001` (minor, high):** Primary ownership checks exist, but `lib/db/queries.ts:171,187` look up `startingAfter`/`endingBefore` cursor chats without `eq(chat.userId, id)`; `app/(chat)/api/document/route.ts:138` dereferences `document.userId` without null check; `app/(chat)/api/files/upload/route.ts:21` checks `if (!session)`.
11. **`SC-DEP-005` (minor, high):** `app/(chat)/layout.tsx:16` loads external `https://cdn.jsdelivr.net/pyodide/v0.23.4/full/pyodide.js` without Subresource Integrity (`integrity`); `.github/workflows/lint.yml:12` and `.github/workflows/playwright.yml:20` use mutable `@v3`/`@v4` tags and omit `permissions:`.
12. **`SEC-CSRF-001` (minor, medium):** `app/(auth)/api/auth/guest/route.ts:9` validates `redirectUrl` with `startsWith("/") && !startsWith("//")`, missing `/\` backslash open-redirect handling; `package.json:58` pins `next-auth@5.0.0-beta.25` (CVE-2026-73419).
13. **`SEC-ERR-001` (minor, medium):** `lib/errors.ts:72` serializes raw `cause` in JSON responses for non-`database` surfaces; `app/(chat)/api/document/route.ts:62` returns `not_found:document` (404) instead of `unauthorized:document` (401) for unauthenticated `POST`.

### Production-Readiness Improvements (6)

14. **`SC-CI-001` (minor, high):** Third-party action `pnpm/setup@v3` is not pinned to a 40-char commit SHA (`.github/workflows/lint.yml:14`, `.github/workflows/playwright.yml:24`).
15. **`SC-CI-003` (minor, high):** Neither workflow declares a least-privilege `permissions:` block (`.github/workflows/lint.yml:1`, `.github/workflows/playwright.yml:1`).
16. **`SC-DEP-004` (minor, medium):** No Dependabot/Renovate configuration found at repository root.
17. **`SEC-AUDIT-001` (minor, high):** No structured audit logs emitted for login/register, `deleteAllChatsByUserId` (`app/(chat)/api/history/route.ts:45`), visibility changes, or uploads.
18. **`SEC-HDR-001` (minor, high):** `next.config.ts:6` defines no `headers()` block (no CSP, HSTS, X-Frame-Options/frame-ancestors, X-Content-Type-Options, Referrer-Policy).
19. **`SEO-INDEX-001` (minor, high):** `app/` lacks custom `not-found.tsx`, `robots.ts`, and `sitemap.ts`.

## 5. `UNVERIFIED` (1), `BLOCKED` (10), `PASS` (27), `NOT APPLICABLE` (33)

- **`UNVERIFIED` (1):** `SEC-SESS-001` (major). The independent blind verifier refined this from `ISSUE` to `UNVERIFIED` because `auth.config.ts` relies on `next-auth@5.0.0-beta.25` default cookie flags and `node_modules` is absent locally. (Note: `next-auth@5.0.0-beta.25` CVEs CVE-2026-73418/73419/73421 are verified via web research and tracked under `SC-DEP-002`, `SEC-CSRF-001`, and `BE-AUTHZ-001`.)
- **`BLOCKED` (10):** `SC-DEP-002` (blocker, mandatory; automated OSV/npm scanner unavailable, though manual CVE research identified vulnerable `next@16.2.10`, `next-auth@5.0.0-beta.25`, `papaparse@5.5.4`, `katex@0.17.0`), `BE-AUTH-002` (Part B runtime), `SEC-HDR-002` (Part B runtime), `SEC-SECRETS-003` (git history scanner unavailable), `AI-PRIV-001` (Part C), `DATA-RET-001` (Part C), `INF-CLOUD-001` (Part C), `SEC-PRIV-001` (Part C), `SEC-PENTEST-001` (Part C), `SC-BUILD-001` (Part C).
- **`PASS` (27):** `AI-LOOP-001`, `BE-ACT-001`, `BE-AUTH-001`, `FE-CACHE-001`, `FE-FORM-001`, `FE-SEC-002`, `FS-AUTH-001`, `OPS-LOG-002`, `SEC-CFG-001`, `SEC-CORS-001`, `SEC-INJ-001`, `SEC-PATH-001`, `SEC-PROTO-001`, `SEC-PWD-001` (verified `bcrypt-ts` with `DUMMY_PASSWORD` timing mitigation), `SEC-TIME-001`, plus 12 deterministic baseline security checks.
- **`NOT APPLICABLE` (33):** Includes `BE-AUTHZ-002`, `CONTENT-001`, `INF-IMDS-001`, `LIB-API-001`, `PAY-TIME-001`, `SEC-JWT-002`, `SEC-MT-001`, `SEC-MT-002`, and 25 out-of-scope domain checks (payments, mobile, IaC, Kubernetes, etc.).

## 6. Dismissed False Positives

- **`BE-AUTH-001` Finding #1 (`app/(chat)/api/chat/[id]/stream/route.ts:1`):** Dismissed as false positive. Route is an empty stub returning `new Response(null, { status: 204 })` with no DB access or data exposure.
- **`BE-AUTH-001` Finding #2 (`app/(chat)/api/models/route.ts:3`):** Dismissed as false positive. Route serves an intentionally public, cached (`public, max-age=86400, s-maxage=86400`) read-only model capability catalog with no user data.
- **`FE-XSS-001` Partial (`app/layout.tsx:65`):** Confirmed by independent blind verifier to be a static compile-time constant (`THEME_COLOR_SCRIPT`) containing only two hardcoded HSL strings, not an attacker-controlled XSS sink.

## 7. Independent Blind Verification (`igc-verifier`) Summary

A fresh `self` subagent (`Gemini Helium (Medium)`) independently re-derived and recorded all 31 challenged claims in `challenge.md` via `igc.py record --verify --by verifier` (31/31 succeeded, 0 failed):
- **Refined `SEC-SESS-001`:** `ISSUE (major)` to `UNVERIFIED` due to missing `node_modules` to inspect `next-auth` default cookie flags directly.
- **Refined `FE-XSS-001` & `AI-OUT-001`:** Confirmed real `innerHTML` sinks in `diffview.tsx:70,73` and `lib/editor/functions.tsx:19`, excluded `app/layout.tsx:65` static constant, and noted `medium` confidence pending Streamdown 2.3.0 inspection.
- **Added caveats on `PASS` checks:** `AI-LOOP-001` lacks cycle detection, `BE-AUTH-001` noted `POST /api/document` 404-instead-of-401 and `GET /api/messages` pre-auth fetch, and `BE-ACT-001`/`FS-AUTH-001` noted `saveChatModelAsCookie` lacks auth/model allow-list.

## 8. Prioritized Remediation Summary

1. Upgrade vulnerable packages: `next` to `>=16.2.11`, `next-auth` to `>=5.0.0-beta.32`, `papaparse` to `>=5.7.1`, and `katex` to `>=0.18.2`.
2. Fix `BE-VAL-001` / `SEC-SSRF-001`: restrict `filePartSchema.url` to `https://` Vercel Blob origins, guard `Number.parseInt` against `NaN`, validate `updateChatVisibility` with Zod, and null-check `document` in `DELETE /api/document`.
3. Fix `SEC-UPLOAD-001`: inspect magic bytes for JPEG/PNG, prefix blob keys with server-generated UUID/user ID, change `if (!session)` to `if (!session?.user)`, and evaluate private blob access.
4. Fix `SEC-CRYPTO-001`: replace `Math.random()` in `generateUUID()` with `crypto.randomUUID()`.
5. Fix `SEC-RATE-001`: add rate limiting to `login`, `register`, `/api/auth/guest`, and `/api/files/upload`; make chat quota enforcement atomic; configure fail-closed behavior or explicit fallback strategy.
6. Fix `FE-XSS-001` / `AI-OUT-001`: sanitize `renderToString(<MessageResponse>)` with DOMPurify before `.innerHTML` and explicitly configure Streamdown `allowedLinkPrefixes` / `allowedImagePrefixes`.
7. Fix CI/supply chain/headers (`SC-CI-001`, `SC-CI-003`, `SC-DEP-004`, `SC-DEP-005`, `SEC-HDR-001`): pin all GitHub Actions to 40-char commit SHAs, declare `permissions: contents: read`, add Dependabot/Renovate, add SRI hash to `pyodide.js`, and configure security headers in `next.config.ts`.
