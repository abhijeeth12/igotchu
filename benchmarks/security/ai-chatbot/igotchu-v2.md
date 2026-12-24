# Igotchu v2 Security Audit Report: `ai-chatbot`

- **Target:** `<isolated-sec-eval>/igotchu\ai-chatbot`
- **Pinned Commit:** `a8989b5` (`a8989b522fa3`)
- **Audit Mode:** Audit-only (zero target application source files modified; `.igotchu/` only)
- **Focus / Depth:** `security` / `standard` (`--online`)
- **Pipeline:** `kb-retrieve` -> `research-plan` -> `search_web` + `research` -> `research-verify` (`[COMPLETE]`, 0 warnings) -> `audit` -> `record` (review queue) -> `verify` -> blind independent `igc-verifier` (`--verify --by verifier`, 34/34 challenges) -> `verify` -> `coverage` -> `report` -> `export --format sarif`
- **Ledger Artifacts:**
  - Ledger: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v2\ledger.json`
  - Markdown Report: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v2\report.md`
  - HTML Dashboard: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v2\report.html`
  - Latest Dashboard: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\report.html`
  - SARIF 2.1.0 Export: `<isolated-sec-eval>/igotchu\ai-chatbot\.igotchu\audits\sec-v2\report.sarif`

## Final Disposition & Metrics

- **Disposition (post-blind verification):** `READINESS NOT ESTABLISHED` (9 major issues, 15 minor issues, 0 confirmed blockers in verified ledger, 1 mandatory blocker-severity check blocked/unverified pending runtime/Part C controls, 9 production-readiness improvements).
- **Pre-verification Disposition:** `NOT READY` (2 blocker issues: `SC-DEP-002` and `FS-AUTH-001`; 16 high-impact issues; 2 improvements).
- **Note on `SC-DEP-002` & `FS-AUTH-001`:** During the blind offline verification pass, the independent `igc-verifier` did not re-query live CVE databases and therefore recalibrated `SC-DEP-002` from `blocker` to `major` (medium confidence) and `FS-AUTH-001` from `blocker` to `minor` (high confidence). In the primary online research phase, live CVE lookups verified that `next-auth@5.0.0-beta.25` is affected by **CVE-2026-73421** (Critical, CVSS 9.1, fail-open `auth()`) and **CVE-2026-73418** (High, CVSS 7.5, `getToken()` DoS), and `app/(chat)/api/files/upload/route.ts:21` checks `if (!session)` rather than `if (!session?.user?.id)`. Both CVE severity and the blind verifier's recalibration are documented faithfully below.

| State | Count | blocker | major | minor | info |
|---|---|---|---|---|---|
| ISSUE FOUND | 24 | 0 | 9 | 15 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |
| BLOCKED | 9 | 1 | 5 | 1 | 2 |
| NOT APPLICABLE | 34 | 15 | 14 | 5 | 0 |
| PASS | 23 | 10 | 12 | 1 | 0 |

### Bidirectional Coverage Analysis

| Component Category | Total Discovered | Inspected in Audit | Coverage % |
|---|---|---|---|
| Routes | 19 | 15 | 78.9% |
| Schemas | 7 | 5 | 71.4% |
| Migrations | 1 | 0 | 0.0% |
| CI workflows | 2 | 2 | 100.0% |
| Background jobs | 0 | 0 | 100.0% |
| External clients | 0 | 0 | 100.0% |
| SEO surface | 4 | 1 | 25.0% |

## Local RAG & External Research Summary

- **Local RAG (`kb-retrieve`):** Retrieved 8 security pattern cards (`PAT-SEC-SERVER-ACTION-AUTH`, `PAT-FE-RSC-CACHE-AND-SERIALIZATION`, `PAT-FE-WEB-STORAGE-TOKENS`, `PAT-SEC-AUTH-ABUSE-AND-SCHEMA-INTEGRITY`, `PAT-FE-CDN-SRI-AND-JINJA-AUTOESCAPE`, `PAT-INF-GHA-AGENTIC-PWN-REQUEST`, `PAT-SEC-JWT-LIFECYCLE-AND-AUTH-FAILOPEN`, `PAT-AI-UNBOUNDED-LOOP-AND-OUTPUT`) and 4 active framework guides.
- **External Research (`research-verify`):** `COMPLETE` with 0 warnings (6 components, 6 recorded entries `RES-0001` through `RES-0006`).
- **Verified Dependency CVEs (exact `pnpm-lock.yaml` versions):**
  1. `next-auth@5.0.0-beta.25` (`pnpm-lock.yaml:4069`): **CVE-2026-73421** (Critical, CVSS 9.1, fail-open `auth()` returning truthy error object on config error) and **CVE-2026-73418** (High, CVSS 7.5, uncaught URIError DoS in `getToken()` called from `proxy.ts:16`). Fixed in `5.0.0-beta.32`.
  2. `@auth/core@0.37.2` (`pnpm-lock.yaml:467`): **CVE-2026-73418** and **CVE-2026-73419** (OAuth/OIDC CSRF state/provider binding). Fixed in `0.41.3`.
  3. `next@16.2.10` (`pnpm-lock.yaml:4091`): **CVE-2026-64641** (High, excessive iteration / CPU DoS in App Router Server Actions `areAllActionIdsValid`). Fixed in `16.2.11`.
  4. `papaparse@5.5.4` (`pnpm-lock.yaml:4167`): **CVE-2026-127056** (High, $O(n^2)$ CPU DoS on delimiter-free quoted CSV input; reachable via `artifacts/sheet/client.tsx:48` and `components/chat/sheet-editor.tsx:27`). Fixed in `5.7.1`.
  5. `prosemirror-view@1.42.0` (`pnpm-lock.yaml:4344`): **CVE-2026-104847** (High, CVSS 8.5, paste XSS). Fixed in `1.42.3`.
  6. `katex@0.17.0` (`pnpm-lock.yaml:3655`) and `katex@0.16.28` (`pnpm-lock.yaml:3651`): Read-side prototype pollution gadget allowing inherited `trust` property bypass (<`0.18.2`). Fixed in `0.18.2`.
  7. `dompurify@3.3.1` (`pnpm-lock.yaml:3194`): **CVE-2026-0540** and **CVE-2026-41238..41240** (XSS / mXSS bypasses). Fixed in `3.4.0`.
  8. `drizzle-orm@0.45.2` (`pnpm-lock.yaml:3205`): Already patched for **CVE-2026-39356** (identifier escaping SQLi).
  9. `jose@5.10.0` (`pnpm-lock.yaml:3633`): No critical unpatched advisories identified.
  10. `ai@7.0.15` (`pnpm-lock.yaml:2801`) / `@ai-sdk/provider-utils@5.0.5` (`pnpm-lock.yaml:444`): Ecosystem advisories **CVE-2025-48985** and **CVE-2026-8769** affect older branches; current versions should still be tracked with `pnpm audit`.

## Confirmed Security & Safety Findings

### High-Impact / Major Findings (9 in verified ledger; 2 elevated to Critical/Blocker by online CVE analysis)

1. **`SC-DEP-002` (Verified: Major/Medium; Online CVE Analysis: Critical/Blocker):** Multiple reachable high and critical CVEs in locked production dependencies listed above, most urgently `next-auth@5.0.0-beta.25`, `next@16.2.10`, `papaparse@5.5.4`, `prosemirror-view@1.42.0`, `katex@0.17.0`, and `dompurify@3.3.1`.
   - **Remediation:** Upgrade `next` to `>=16.2.11`, `next-auth` to `>=5.0.0-beta.32`, `@auth/core` to `>=0.41.3`, `papaparse` to `>=5.7.1`, `prosemirror-view` to `>=1.42.3`, `katex` to `>=0.18.2`, and `dompurify` to `>=3.4.0`.
2. **`SEC-UPLOAD-001` (Major, High):** `app/(chat)/api/files/upload/route.ts:13,21,49,52` validates only client-supplied `file.type` (no magic-byte verification), stores user uploads with `access: "public"` (readable by anyone with the URL), uses sanitized user-supplied filenames without a random UUID prefix, has no rate limiting, and checks `if (!session)` rather than `if (!session?.user?.id)`.
   - **Remediation:** Verify magic bytes (JPEG/PNG signatures), prefix blob keys with a CSPRNG UUID, restrict access or use signed URLs for private uploads, add rate limiting, and check `session?.user?.id`.
3. **`SEC-RATE-001` (Major, High):** `app/(auth)/api/auth/guest/route.ts:6` creates guest DB rows and computes bcrypt hashes with no rate limiting or BotID protection. `app/(auth)/actions.ts` (`login`, `register`) have no rate limiting. `lib/ratelimit.ts:27` fails open when Redis is unavailable or throws. `app/(chat)/api/chat/route.ts:105` has an off-by-one quota check (`messageCount > maxMessagesPerHour`, allowing 11 instead of 10), and `checkBotId().catch(() => null)` (`app/(chat)/api/chat/route.ts:81`) fails open on error.
   - **Remediation:** Rate-limit `/api/auth/guest`, `login`, and `register`; change `>` to `>=` in the hourly message quota check; consider fail-closed or in-memory fallback for Redis rate limiting and explicit alerting when BotID fails.
4. **`SEC-HDR-001` (Major, High):** `next.config.ts:6` defines no `headers()` for CSP, HSTS, `X-Content-Type-Options`, `frame-ancestors`/`X-Frame-Options`, or `Referrer-Policy`. In addition, `app/(chat)/layout.tsx:15` loads Pyodide from `cdn.jsdelivr.net` without Subresource Integrity (`integrity` / `crossOrigin`).
   - **Remediation:** Configure security headers in `next.config.ts` or `proxy.ts` and add SRI (`integrity` + `crossOrigin="anonymous"`) to the Pyodide `<Script>` tag.
5. **`BE-VAL-001` / `UNI-VAL-001` (Major, High):** `app/(chat)/api/chat/schema.ts:12` uses unconstrained `url: z.url()` in `filePartSchema`; `toolApprovalMessageSchema.parts` (`schema.ts:24`) uses unbounded `z.record(z.string(), z.unknown())`; `app/(chat)/actions.ts:13,40` lack runtime Zod validation on `saveChatModelAsCookie` and `updateChatVisibility`; `app/(auth)/actions.ts:11` lacks a 72-byte max length on passwords.
   - **Remediation:** Restrict `filePartSchema.url` to HTTPS and the allowed Blob domain, constrain `toolApprovalMessageSchema`, add Zod schemas to all Server Actions, and add `.max(72)` on password inputs.
6. **`SEC-SSRF-001` (Major, Medium):** `app/(chat)/api/chat/schema.ts:12` allows arbitrary URL schemes/hosts (including internal/metadata IPs) to be persisted and forwarded to AI SDK message conversion. `lib/ai/tools/get-weather.ts:58` fetches fixed `open-meteo.com` hosts safely with `encodeURIComponent`, but lacks `AbortSignal.timeout` and `response.ok` handling.
   - **Remediation:** Restrict `filePartSchema.url` to an allow-list of HTTPS storage origins and add fetch timeouts and status checks in `get-weather.ts`.
7. **`AI-OUT-001` (Major, Medium):** Model-generated CSV content flows into `papaparse` `parse()`/`unparse()` in `artifacts/sheet/client.tsx:48` and `components/chat/sheet-editor.tsx:27` without CSV formula-injection neutralization (`=`, `+`, `-`, `@`, tab, CR). Model-generated markdown flows through `renderToString(<MessageResponse>)` into `innerHTML` assignments without explicit DOMPurify sanitization.
   - **Remediation:** Neutralize leading formula characters on CSV copy/export and sanitize HTML strings with updated DOMPurify before assigning to `innerHTML`.
8. **`FE-XSS-001` (Major, Medium):** `components/chat/diffview.tsx:70,73` and `lib/editor/functions.tsx:19` assign `renderToString(<MessageResponse>)` directly to `innerHTML` without explicit DOMPurify sanitization. (`app/layout.tsx:65` `dangerouslySetInnerHTML` was verified as a static hardcoded theme script and dismissed as benign.)
   - **Remediation:** Sanitize rendered HTML with `DOMPurify.sanitize()` before assigning to `innerHTML` (and upgrade `dompurify` to `>=3.4.0` and `prosemirror-view` to `>=1.42.3`).

### Minor Findings & Improvements (15 in verified ledger)

- **`SEC-CRYPTO-001` (Minor, High; flipped PASS -> ISSUE by blind verifier):** `createGuestUser()` (`lib/db/queries.ts:60`) generates guest passwords using `generateUUID()` (`lib/utils.ts:48`), which uses `Math.random()` instead of a CSPRNG (`crypto.randomUUID()` / `crypto.randomBytes()`).
- **`FS-AUTH-001` (Verified: Minor/High; Online CVE Analysis: Blocker):** `app/(chat)/api/files/upload/route.ts:21` checks `if (!session)` (vulnerable to `next-auth` CVE-2026-73421 fail-open); `saveChatModelAsCookie` (`app/(chat)/actions.ts:13`) has no auth check (preference cookie only).
- **`BE-ACT-001` (Minor, High):** `saveChatModelAsCookie` lacks auth and allow-list validation; `updateChatVisibility` lacks runtime Zod validation.
- **`BE-AUTHZ-001` (Minor, High):** `lib/db/queries.ts:171,187` (`getChatsByUserId`) queries `startingAfter`/`endingBefore` chat IDs without `eq(chat.userId, id)` (existence/cursor oracle); `app/(chat)/api/document/route.ts:139` accesses `document.userId` without null check (500 crash when document is missing); `app/(chat)/api/messages/route.ts:13` fetches messages before checking visibility/ownership.
- **`SEC-SESS-001` (Minor, Medium):** `proxy.ts:16` calls `getToken()` from vulnerable `next-auth@5.0.0-beta.25` (CVE-2026-73418); `saveChatModelAsCookie` (`app/(chat)/actions.ts:15`) omits explicit `httpOnly`/`sameSite`/`secure` attributes.
- **`SEC-PWD-001` (Minor, High):** `app/(auth)/actions.ts:11` omits `.max(72)` on bcrypt passwords (silent truncation beyond 72 bytes). Note also `lib/db/schema.ts:16` lacks a `.unique()` constraint on `User.email` alongside `register()` SELECT-then-INSERT TOCTOU race.
- **`AI-LOOP-001` (Minor, Medium; flipped PASS -> ISSUE by blind verifier):** `app/(chat)/api/chat/route.ts` enforces `maxDuration = 60` and `stopWhen: isStepCount(5)`, but lacks cycle/loop detection for repeated identical tool calls, and `lib/ai/tools/request-suggestions.ts:44` relies only on prompt wording ("up to 5") with no programmatic cap.
- **`AI-PI-001` (Minor, Medium):** `lib/ai/prompts.ts:62,116` interpolate raw geolocation hints and `currentContent` into prompt templates without structural delimiters.
- **`FE-FORM-001` (Minor, Medium; flipped PASS -> ISSUE by blind verifier):** `updateChatVisibility` and `saveChatModelAsCookie` lack runtime Zod validation matching UI selectors.
- **`SEC-ERR-001` (Minor, High):** `app/(chat)/api/chat/route.ts:402` leaks raw AI Gateway billing message to clients; `lib/errors.ts:75` serializes `cause` on non-log surfaces; `app/(chat)/api/document/route.ts:64` returns 404 (`not_found:document`) instead of 401 when unauthenticated on POST.
- **`SC-CI-001` (Minor, High):** `.github/workflows/lint.yml:14` and `.github/workflows/playwright.yml:24` use mutable action tags instead of commit SHAs.
- **`SC-CI-003` (Minor, High):** Both GitHub Actions workflows lack top-level least-privilege `permissions:` blocks; `playwright.yml` passes secrets in top-level job `env:` on `pull_request` triggers.
- **`SC-DEP-004` (Minor, Medium):** No Dependabot or Renovate configuration present in repository.
- **`SEC-AUDIT-001` (Minor, High, improvement):** No structured security audit logging for auth failures, registrations, chat deletions, visibility changes, or document mutations.
- **`SEO-INDEX-001` (Minor, High, improvement):** Missing custom `app/not-found.tsx` and explicit `noindex`/robots metadata for private/auth routes.

### Independent Blind Verification Highlights (`igc-verifier`)

- Executed by a separate `self` subagent (`Gemini Helium (Medium)`) against `challenge.md` without reading original reasoning first.
- All **34/34** challenged checks recorded with `--verify --by verifier` (0 failures).
- **3 genuine PASS -> ISSUE flips caught by blind review:** `SEC-CRYPTO-001` (`Math.random()` in `lib/utils.ts:48` hashed as guest password), `AI-LOOP-001` (missing cycle detection and programmatic suggestion cap), and `FE-FORM-001` (Server Actions missing Zod validation mirroring UI).
- **5 severity recalibrations:** `FS-AUTH-001` (blocker -> minor), `BE-ACT-001` (major -> minor), `BE-AUTHZ-001` (major -> minor), `SEC-SESS-001` (major -> minor), `SC-DEP-002` (blocker -> major, offline blind pass).
- **9 confirmed PASS:** `BE-AUTH-001`, `FE-SEC-002`, `FE-CACHE-001`, `OPS-LOG-002`, `SEC-INJ-001`, `SEC-CORS-001`, `SEC-CFG-001`, `SEC-PROTO-001`, `SEC-TIME-001`.
- **9 confirmed NA:** `BE-AUTHZ-002`, `CONTENT-001`, `INF-IMDS-001`, `PAY-TIME-001`, `SEC-MT-001`, `SEC-MT-002`, `SEC-JWT-002`, `LIB-API-001`, `SC-DEP-005`.

### Additional Code Observations

- `app/(auth)/api/auth/guest/route.ts:9-12`: Open redirect guard checks `rawRedirect.startsWith("/") && !rawRedirect.startsWith("//")` without rejecting backslashes (`/\evil.com`).
- `lib/db/schema.ts:16` and `lib/db/migrations/0000_initial.sql:3`: `User.email` lacks a `UNIQUE` constraint, allowing TOCTOU duplicate registrations in `app/(auth)/actions.ts:62-67`.
- `lib/db/queries.ts:59`: `createGuestUser()` builds `guest-${Date.now()}`, which risks timestamp collisions under concurrent requests.
- `lib/db/queries.ts:242`: `updateMessage` updates by `eq(message.id, id)` without `chatId` scoping at the DB layer (currently mitigated by caller).

## Verification Notes

- This audit is static (Part A) plus live external CVE/standards research. Runtime probes (Part B) and external platform/WAF/IAM checks (Part C) remain `BLOCKED` (9 checks) pending a controlled test environment or operator evidence.
- Target repository source tree was left completely unmodified; all outputs reside under `.igotchu/` and `<benchmark-results>/ai-chatbot\`.
