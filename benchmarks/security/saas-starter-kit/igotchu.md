# Igotchu v3 Security Audit Report: `saas-starter-kit`

- **Target Repository:** `<isolated-sec-eval>/igotchu\saas-starter-kit` (`main@abc9b686`, `saas-starter-kit@1.6.0`)
- **Audit Profile:** `/security-audit --focus security --online` (read-only)
- **Disposition:** **NOT READY** (8 confirmed blocker issues, 13 high-impact/major or minor issues)
- **Repository Integrity:** Verified clean via `git status --short` (only `?? .igotchu/` written; zero source modifications)
- **Artifacts:**
  - Ledger: `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\audits\sec-v3\ledger.json`
  - Challenge List: `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\audits\sec-v3\challenge.md`
  - Markdown Report: `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\audits\sec-v3\report.md`
  - HTML Dashboard: `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\report.html`
  - SARIF 2.1.0 Export: `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\audits\sec-v3\report.sarif`

## 1. Headline Metrics

| Metric | Value |
|---|---|
| Checks Evaluated (Total) | 91 |
| `ISSUE FOUND` | **21** (8 blockers, 8 major, 5 minor) |
| `PASS` | **28** |
| `NOT APPLICABLE` | **33** |
| `BLOCKED` | **9** (external/runtime Part B & Part C evidence unavailable) |
| Verification Notes | 16 |
| Blind Verifier Checks Reviewed | 18 |
| Research Completeness | `COMPLETE` (7 recorded entries, `RES-0001` through `RES-0007`) |
| OSV Online Advisories | 84 advisories in `package-lock.json` |
| SARIF 2.1.0 Results | 52 total (`error`: 41, `warning`: 11) |
| Review Queue Size | 33 checks (32 Security & Safety, 1 Testing/Maintainability/Ops) |

## 2. Retrieved Local RAG Knowledge (`kb-retrieve`)

- **Retrieved Pattern Cards (10):**
  - `PAT-SEC-SCIM-SAML-IDENTITY-COLLISION` (blocker)
  - `PAT-BE-WEBHOOK-RAWBODY-FAILOPEN` (blocker)
  - `PAT-SEC-ORM-UNDEFINED-FILTER-AND-LEAK` (blocker)
  - `PAT-SEC-AUTH-LIFECYCLE-AND-TOKEN-HYGIENE` (major)
  - `PAT-FE-WEB-STORAGE-TOKENS` (major)
  - `PAT-SEC-JWT-LIFECYCLE-AND-AUTH-FAILOPEN` (major)
  - `PAT-INF-ADMIN-UI-AND-CI-BACKDOORS` (major)
  - `PAT-PAY-WEBHOOK-ASYNC-AND-RAWBODY` (blocker)
  - `PAT-SEC-SERVER-ACTION-AUTH` (blocker)
  - `PAT-FE-CDN-SRI-AND-JINJA-AUTOESCAPE` (major)
- **Retrieved Framework Guides (5):**
  - `kb/frameworks/auth-lifecycle-and-multitenant-saas.md`
  - `kb/frameworks/github-actions-and-supply-chain.md`
  - `kb/frameworks/postgres-rls-and-locking.md`
  - `kb/frameworks/stripe-webhooks-and-checkout.md`
  - `kb/frameworks/terraform-k8s-and-containers.md`
- **Dated Standards Guardrails Applied:** `NEXTJS-15-16-ASYNC-AND-PROXY`, `REACT-19-NO-FORWARDREF`, `POSTGRES-15-NULLS-NOT-DISTINCT-AND-RLS`, `OWASP-TOP10-2025`, `STRIPE-GLOBAL-APIKEY-AND-PMT-DEPRECATED`, `GHA-RUNNER-NODE-DEPRECATION`, `PYTHON-TARFILE-AND-TORCH-DEFAULTS`, `ORM-AND-PARSER-DIFFERENTIAL-2025`.

## 3. Live `search_web` Research & Locked Dependency Verification

- **Total `search_web` Queries Executed:** **9**
  1. `"next" "15.5.14" CVE security advisory GHSA`
  2. `"next-auth" "4.24.13" OR "@boxyhq/saml-jackson" "26.2.0" CVE security advisory GHSA`
  3. `"nodemailer" "7.0.11" OR "micromatch" "4.0.8" OR "sharp" "0.34.5" CVE security advisory`
  4. `"xmldom" OR "@xmldom/xmldom" CVE SAML XML Signature Wrapping 2025 2026`
  5. `NextAuth allowDangerousEmailAccountLinking account takeover unverified email security`
  6. `site:prisma.io/docs/orm/prisma-client/special-fields-and-types/null-and-undefined Prisma undefined filter silently omitted`
  7. `"xml-crypto" OR "fast-xml-parser" OR "@boxyhq/saml-jackson" SAML CVE 2025 2026`
  8. `site:docs.stripe.com/webhooks/signature raw body constructEvent replay timestamp tolerance`
  9. `"prisma" "6.10.0" OR "@sentry/nextjs" "10.52.0" OR "stripe" "17.7.0" CVE security advisory`
  (Note: 9 unique `search_web` tool calls recorded above; cross-checked directly against exact `package-lock.json` versions via Python.)

### Exact Locked Versions Verified (`package-lock.json`)

| Package | Locked Version | Status / Key Advisory |
|---|---|---|
| `@xmldom/xmldom` (top-level) | `0.9.8` | Vulnerable (`< 0.9.12`: `CVE-2026-41672`, `CVE-2026-41675`, `CVE-2026-83605`, `CVE-2026-83608`) |
| `@xmldom/xmldom` (under `xml-crypto` & `xml-encryption`) | `0.8.11` | Vulnerable nested 0.8.x copy |
| `fast-xml-parser` (under `@aws-sdk/xml-builder`) | `5.2.5` | Vulnerable (`< 5.3.6` / `5.5.6`: `CVE-2026-25896`, `CVE-2026-26278`, `CVE-2026-33036`) |
| `fast-xml-parser` (top-level) | `5.5.8` | Patched top-level copy |
| `next-auth` | `4.24.13` | Vulnerable (`< 4.24.15`: `CVE-2026-73420` email normalizer bypass) |
| `preact` (transitive) | `10.26.4` | Flagged (`CVE-2026-22028`) |
| `sharp` | `0.34.5` | Vulnerable (`< 0.35.0`: bundled libvips CVEs including `CVE-2026-33327`, `CVE-2026-35590`, `CVE-2026-69242`) |
| `next` | `15.5.14` | Patches `GHSA-3x4c-7xq6-9pq8` (check newer 15.5.x patch releases) |
| `nodemailer` | `7.0.11` | Patches `CVE-2025-14874` |
| `micromatch` | `4.0.8` | Patches `CVE-2024-4067` |
| `@boxyhq/saml-jackson` | `26.2.0` | Patches `CVE-2026-33506` |
| `xml-crypto` | `6.1.2` | Patches `CVE-2025-29774` / `CVE-2025-29775` (though nested `@xmldom/xmldom` is `0.8.11`) |
| `prisma` / `@prisma/client` | `6.10.0` | No direct CVE; default `undefined` filter omission applies |
| `@sentry/nextjs` | `10.52.0` | Flagged in OSV range (`10.0.0-alpha.0 - 10.75.1`) |
| `stripe` | `17.7.0` | No direct CVE |

### Research Citations
- `https://github.com/vercel/next.js/security/advisories/GHSA-3x4c-7xq6-9pq8`
- `https://nist.gov/vuln/detail/CVE-2026-73420`
- `https://github.com/xmldom/xmldom/security/advisories`
- `https://nvd.nist.gov/vuln/detail/CVE-2026-25896`
- `https://nvd.nist.gov/vuln/detail/CVE-2025-29774`
- `https://nvd.nist.gov/vuln/detail/CVE-2026-33506`
- `https://www.prisma.io/docs/orm/prisma-client/special-fields-and-types/null-and-undefined`
- `https://docs.stripe.com/webhooks/signature`
- `https://snyk.io/vuln/npm:sharp`

## 4. Blind Adversarial Verifier (`igc-verifier`) Actions & Overturns

18 challenged checks were independently re-derived from source code and recorded with `--verify --by igc-verifier`.

| Check | Original Verdict | Verifier Verdict | Action | Key Discovery |
|---|---|---|---|---|
| `FE-XSS-001` | `PASS` | `ISSUE (major)` | **Overturned** | `lib/zod/primitives.ts:68` checks only `startsWith('data:image/')`, permitting `data:image/svg+xml` data URIs. |
| `SEC-SSRF-001` | `ISSUE (major)` | `ISSUE (minor)` | **Severity Adjusted** | Outbound webhook HTTP delivery is delegated to Svix (`lib/svix.ts:10`), reducing direct app-server SSRF exposure when using Svix Cloud. |
| `PAY-AMOUNT-001` | `ISSUE (major, med)` | `ISSUE (major, high)` | **Strengthened** | Discovered `lib/zod/primitives.ts:170` defines `quantity` as `z.number()` without `.int().positive()`, allowing non-positive/fractional checkout quantities. |
| `INF-CTR-003` | `NA` (no evidence) | `NA` (evidenced) | **Evidence Added** | Confirmed no Dockerfile exists in repository (`docker-compose.yml:1` pulls `postgres:16.4`). |
| 14 remaining challenged checks | `ISSUE` | `ISSUE` | **Confirmed** | All independently verified against exact `file:line` references. |

### Detector False Positives Dismissed (10 total)
- `SEC-TIME-001 #1`: `lib/guards/team-api-key.ts:14` compares public UUIDs (`teamId !== apiKey.teamId`), not a secret token or HMAC signature.
- `SEC-CRYPTO-001 #1`: `prisma/seed.ts:132` uses `Math.random()` only in the dev DB seed script.
- `SEC-SECRETS-001 #1-#8`: Placeholder string in `.env.example:14`, ephemeral CI Postgres trust URL in `.github/workflows/main.yml:22`, `boxyhq/mock-saml` CI test fixture key in `.github/workflows/main.yml:66`, dev seed values in `prisma/seed.ts:10,12`, and Playwright e2e fixtures in `tests/e2e/settings/members.spec.ts:38,44,54`.

## 5. Verified Findings

### Blockers (8)

1. **`SEC-MT-001`: Cross-tenant SCIM account collision, global mutation, and role downgrade**
   - Evidence: `lib/jackson/dsyncEvents.ts:22,35,62`, `models/team.ts:64`, `pages/api/teams/[slug]/dsync/[directoryId].ts:76`
   - Detail: SCIM `user.created` and `user.updated` look up and mutate global `User` records solely by `email`, allowing one tenant's directory to overwrite another user's global `name`. Calling `addTeamMember(teamId, user.id, Role.MEMBER)` invokes `prisma.teamMember.upsert({ update: { role } })`, overwriting existing `OWNER`/`ADMIN` roles. `user.deleted` and `active === false` delete the global `User` if `otherTeamsCount === 0`.
   - Remediation: Scope SCIM mutations strictly to verified tenant memberships, preserve existing elevated roles on upsert, and avoid mutating global user profiles from tenant-scoped directory events.

2. **`SEC-AUTH-001`: Account linking takeover risk, unverified email updates, and `next-auth` CVE**
   - Evidence: `lib/nextAuth.ts:114,124,136`, `pages/api/users.ts:38`, `pages/api/auth/join.ts:58,106`
   - Detail: `allowDangerousEmailAccountLinking: true` is enabled on GitHub, Google, and BoxyHQ SAML providers. Combined with unverified self-service email updates (`CONFIRM_EMAIL` defaults to `false` in `lib/env.ts`) and link-based signup in `pages/api/auth/join.ts` setting `emailVerified: new Date()` without validating `allowedDomains`, accounts can be linked or pre-claimed across providers. `next-auth@4.24.13` is also affected by `CVE-2026-73420`.
   - Remediation: Upgrade `next-auth` to `>= 4.24.15`, require email re-verification before changing email addresses, enforce `allowedDomains` on link-invite signup, and disable `allowDangerousEmailAccountLinking` unless every provider strictly enforces verified emails.

3. **`BE-AUTH-001`: Missing explicit session guards and Prisma `undefined` filter risk**
   - Evidence: `pages/api/users.ts:36`, `pages/api/password.ts:39`, `pages/api/sessions/index.ts:32`, `pages/api/sessions/[id].ts:33`, `pages/api/teams/[slug]/invitations.ts:269`, `middleware.ts:91`
   - Detail: Multiple API handlers pass `session?.user.id` directly into Prisma without asserting `if (!session?.user?.id)`. By default, Prisma silently omits `undefined` filter keys. `middleware.ts` redirects unauthenticated API requests to `/auth/login` (307) rather than returning 401 JSON.
   - Remediation: Assert `if (!session?.user?.id) throw new ApiError(401, 'Unauthorized')` at the top of every authenticated API handler and return 401 JSON from middleware for `/api/*` routes. Consider enabling Prisma `strictUndefinedChecks`.

4. **`BE-AUTHZ-001`: Missing `return` after `res.status(404)` and fail-open SSO/dsync guards**
   - Evidence: `pages/api/scim/v2.0/[...directory].ts:14`, `pages/api/oauth/authorize.ts:10`, `lib/guards/team-sso.ts:30,39`, `lib/guards/team-dsync.ts:15`
   - Detail: Both `scim/v2.0/[...directory].ts` and `oauth/authorize.ts` omit `return;` after sending `404` when feature flags are disabled, so execution continues into Jackson handlers. `throwIfNoAccessToConnection` and `throwIfNoAccessToDirectory` return early without throwing when `clientId`, `directoryId`, or connection records are absent.
   - Remediation: Add `return;` immediately after error responses and make all resource access guards fail closed (`throw new ApiError(400/404, ...)`).

5. **`BE-VAL-001`: Body-over-query spread parameter override after authorization check**
   - Evidence: `pages/api/teams/[slug]/dsync/[directoryId].ts:76`, `pages/api/teams/[slug]/webhooks/[endpointId].ts:81`, `pages/api/teams/[slug]/dsync/index.ts:66`
   - Detail: `handlePATCH` in `dsync/[directoryId].ts` executes `const body = { ...req.query, ...req.body };` after checking `throwIfNoAccessToDirectory`, letting caller-supplied `req.body` overwrite `directoryId` and `slug`.
   - Remediation: Parse explicit allowlisted fields with Zod and always bind verified path/session identifiers (`directoryId`, `tenant`) last so user input cannot override them.

6. **`BE-WEBHOOK-001`: Broken `dsync` webhook verification and hanging Stripe handler**
   - Evidence: `pages/api/webhooks/dsync.ts:19,45,48`, `pages/api/webhooks/stripe.ts:42`
   - Detail: `dsync.ts` computes HMAC over `JSON.stringify(req.body)` instead of raw bytes, compares with `===`, lacks a `webhook_secret` guard, crashes on malformed signature headers, and returns HTTP `200` (`res.end()`) on signature failure. `stripe.ts` returns without sending an HTTP response when `sig` or `webhookSecret` is missing, and lacks `event.id` deduplication.
   - Remediation: Disable body parsing and verify HMAC over raw bytes using `crypto.timingSafeEqual`, return `400`/`401` on missing/invalid signatures, and deduplicate Stripe event IDs in persistent storage.

7. **`PAY-TIME-001`: Missing replay timestamp tolerance on `dsync` webhook**
   - Evidence: `pages/api/webhooks/dsync.ts:40` (vs `pages/api/webhooks/stripe.ts:46`)
   - Detail: `dsync.ts` extracts `timestamp` from `boxyhq-signature` but never checks its age against current server time, permitting indefinite replay of captured signed payloads.
   - Remediation: Reject webhook signatures whose timestamp deviates from current UTC time by more than 300 seconds.

8. **`SC-DEP-002`: Vulnerable locked dependencies (84 OSV advisories)**
   - Evidence: `package-lock.json:1`
   - Detail: Confirmed vulnerable versions include `@xmldom/xmldom` `0.9.8` (top-level) and `0.8.11` (nested under `xml-crypto` and `xml-encryption`), nested `fast-xml-parser` `5.2.5`, `next-auth` `4.24.13`, `preact` `10.26.4`, and `sharp` `0.34.5`.
   - Remediation: Upgrade `next-auth` (`>= 4.24.15`), `sharp` (`>= 0.35.0`), and override/upgrade `@xmldom/xmldom` (`>= 0.9.12`) and `fast-xml-parser` (`>= 5.5.8`), then re-run lockfile audit.

### Major Issues (8)

9. **`BE-AUTHZ-002`**: Wrong RBAC action checks on PATCH (`pages/api/teams/[slug]/dsync/[directoryId].ts:69` checks `read` instead of `update`; `pages/api/teams/[slug]/sso.ts:108` checks `create` instead of `update`) and unconditional role overwrite in `models/team.ts:64`.
10. **`SEC-SESS-001`**: `createDatabaseSession` (`lib/nextAuth.ts:255`) omits `httpOnly: true` and `sameSite: 'lax'`; `pages/api/auth/custom-signout.ts:47` hardcodes clearing unprefixed `next-auth.session-token` instead of `sessionTokenCookieName`; `pages/api/auth/reset-password.ts:76` and `pages/api/password.ts:59` skip revocation under the default `jwt` strategy.
11. **`SEC-TIME-001`**: `pages/api/webhooks/dsync.ts:48` uses `signature === expectedSignature` instead of `crypto.timingSafeEqual`.
12. **`PAY-AMOUNT-001`**: `lib/zod/primitives.ts:170` allows negative/zero/fractional `quantity` in checkout requests; `pages/api/webhooks/stripe.ts:121` sets `active: true` unconditionally on `customer.subscription.created`.
13. **`FE-XSS-001`** *(blind verifier overturn)*: `lib/zod/primitives.ts:68` accepts `data:image/svg+xml` data URIs via `startsWith('data:image/')`.
14. **`UNI-VAL-001`**: Missing Zod schemas on `dsync`/`sso` handlers, missing `allowedDomains` check on link-invite signup (`pages/api/auth/join.ts:58`), and unverified `expiredToken` deletion in `pages/api/auth/unlock-account.ts:52`.
15. **`SEC-RATE-001`**: No application-level rate limiting on auth, password reset, account unlock, or email resend routes; user enumeration in `forgot-password.ts:49`, `unlock-account.ts:43`, and `resend-email-token.ts:37`.
16. **`SC-CI-003`**: `.github/workflows/main.yml` lacks explicit `permissions:` block, uses mutable action tags (`@v6`, `@v7`), and uses `npm install` instead of `npm ci`.

### Minor Issues (5)

17. **`SEC-HDR-001`**: `lib/env.ts:7` defaults `securityHeadersEnabled` to `false`; `middleware.ts:80` bypasses headers on `unAuthenticatedRoutes`; CSP includes `'unsafe-inline'` and `'unsafe-eval'`.
18. **`SEC-ERR-001`**: `pages/api/teams/[slug]/webhooks/[endpointId].ts:42` passes `err.code` directly to `res.status(status)`, and handlers expose raw `error.message`.
19. **`SEC-SECRETS-001`**: `.env.example:4` commits a concrete 32-byte base64 value for `NEXTAUTH_SECRET` instead of a placeholder.
20. **`SEC-SSRF-001`** *(downgraded from major to minor by blind verifier)*: `pages/api/teams/[slug]/webhooks/index.ts:67` lacks HTTPS enforcement and private-IP validation (mitigated when using Svix Cloud, relevant for self-hosted Svix).
21. **`FE-FORM-001`**: Server-side schema parity gaps on `pages/api/auth/join.ts:48` and `dsync`/`sso` endpoints.

*(Note: 21 total `ISSUE FOUND` checks in ledger; check IDs above cover all 21 findings.)*

## 6. Bidirectional Coverage & SARIF 2.1.0 Summary

| Component Category | Total Discovered | Inspected | Coverage % |
|---|---|---|---|
| Routes | 73 | 56 | `[MED]` 76.7% |
| Schemas | 15 | 4 | `[LOW]` 26.7% |
| Migrations | 11 | 0 | `[LOW]` 0.0% |
| CI Workflows | 1 | 1 | `[HIGH]` 100.0% |
| Background Jobs | 0 | 0 | `[HIGH]` 100.0% |
| External Clients | 0 | 0 | `[HIGH]` 100.0% |

- **SARIF 2.1.0 Output:** 52 results exported (`error`: 41, `warning`: 11) to `<isolated-sec-eval>/igotchu\saas-starter-kit\.igotchu\audits\sec-v3\report.sarif`.
