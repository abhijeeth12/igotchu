# Phase 2 Security Audit Scorecard: `boxyhq/saas-starter-kit` (`abc9b68`)

**Benchmark:** Igotchu v3 `/security-audit` vs. Cloudflare `cf-security-audit` vs. Everything Claude Code `ecc-security-review`
**Model & Effort:** `Gemini Helium (Medium)` for all 3 independent subagents, with live `search_web` enabled
**Isolation:** Separate repository copies under `<isolated-benchmark>/<tool>/saas-starter-kit` pinned at commit `abc9b68` (`cf/` and `ecc/` verified clean; `igotchu/` has only `.igotchu/`)

---

## 1. Headline Metrics (v2 vs. v3 vs. Competitors)

| Metric | Igotchu v2 (Baseline) | Igotchu v3 (Upgraded) | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
| --- | --- | --- | --- | --- |
| **Total Verified `ISSUE FOUND` Checks** | 11 | **21** (covering 30+ distinct findings) | **21** validated (+ 6 rejected/unverified) | **31** findings (+ `npm audit`: 129 advisories) |
| **Severity Breakdown** | 2 Blocker, 7 Major, 2 Minor | **8 Blocker, 8 Major, 5 Minor** | 1 Critical, 6 High, 10 Medium, 4 Low | 4 Critical, 11 High, 11 Medium, 5 Low |
| **Live `search_web` Queries** | 14 | **9** (focused + exact `package-lock.json` versions) | 6 | 9 |
| **Adversarial Verification** | Blind `igc-verifier` (14 checks, 1 FP overturn) | Blind `igc-verifier` (**18 checks**: 1 `PASS->ISSUE` overturn, 1 strengthened, 1 adjusted, 10 FP hits dismissed) | Second-check pass (6 rejected/unverified) | Manual source verification + `npm audit` |
| **False Positives in Final Report** | 0 | **0** | 0 (1 notable under-call: rejected `data:image/svg+xml` XSS risk) | 0 |
| **Machine-Readable / Coverage Artifacts** | SARIF, HTML, Coverage, Ledger | **52 SARIF results**, HTML dashboard, 76.7% route coverage, `[COMPLETE]` research | Unit plan (29 units) | Markdown report |

---

## 2. Finding-by-Finding Comparison (Igotchu v3 vs. Cloudflare vs. ECC)

### A. Shared Critical / High / Medium Findings Caught by All Three Skills
1. **Missing `team_payments` RBAC on Stripe billing routes (`CVE-2026-112293`):** `create-portal-link.ts`, `create-checkout-session.ts`, `products.ts` (`BE-AUTHZ-002`, CF `HIGH-02`, ECC-005).
2. **`ADMIN` -> `OWNER` privilege escalation via team invitations:** `pages/api/teams/[slug]/invitations.ts:159` (`BE-AUTHZ-002`, CF `HIGH-03`, ECC-006).
3. **Cross-tenant SCIM `PATCH` `directoryId` body override + wrong RBAC check (`read` vs `update`):** `pages/api/teams/[slug]/dsync/[directoryId].ts:69,76` (`BE-VAL-001`, CF `HIGH-01`, ECC-004).
4. **Unvalidated `...req.body` / `...req.query` spreads on SSO & DSync routes:** `sso.ts`, `dsync/index.ts` (`BE-VAL-001`, CF `MEDIUM-06`, ECC-004/007).
5. **Missing handler session guards + Prisma `undefined` filter collapse (`session?.user.id`) & `unlock-account.ts` unauthenticated token deletion:** (`BE-AUTH-001`, CF `MEDIUM-09`, ECC-009/022).
6. **DSync webhook verification flaws (non-raw body, missing replay timestamp check, `===` non-constant-time comparison, HTTP 200 on error):** `pages/api/webhooks/dsync.ts` (`BE-WEBHOOK-001` + `PAY-TIME-001` + `SEC-TIME-001`, CF `MEDIUM-03`, ECC-010).
7. **Vulnerable locked packages (`next-auth@4.24.13` `CVE-2026-73420`, `@xmldom/xmldom` `0.9.8`/`0.8.11`, `sharp@0.34.5`, `next@15.5.14`):** (`SC-DEP-002` with 84 OSV advisories, CF `CRITICAL-01`/`HIGH-04..06`, ECC-001/002/013).
8. **`allowDangerousEmailAccountLinking: true` + unverified email change + missing `httpOnly`/`sameSite` DB cookie + JWT sessions surviving password reset:** `lib/nextAuth.ts`, `users.ts`, `reset-password.ts`, `password.ts` (`SEC-AUTH-001` / `SEC-SESS-001`, CF `MEDIUM-01`/`05`/`08`, ECC-011/012/026).
9. **Security headers & CSP disabled by default (`securityHeadersEnabled`), bypassed on `unAuthenticatedRoutes`, and `'unsafe-inline'`/`'unsafe-eval'`:** `lib/env.ts:7`, `middleware.ts` (`SEC-HDR-001`, CF `MEDIUM-07`, ECC-018).
10. **Missing rate limiting & auth enumeration:** (`SEC-RATE-001`, CF `MEDIUM-09`, ECC-015/019).
11. **Stripe webhook hang on missing signature & unconditional `active: true`:** `pages/api/webhooks/stripe.ts` (`BE-WEBHOOK-001` / `PAY-AMOUNT-001`, CF `LOW-03`, ECC-017).
12. **CI workflow missing `permissions:`, mutable tags, `npm install`:** `.github/workflows/main.yml` (`SC-CI-003`, CF `LOW-02`, ECC-027).

### B. Gaps Closed in Igotchu v3 (Previously Missed in v2)
Every significant miss from v2 was caught and verified in v3:
1. **Global cross-tenant SCIM collision, role downgrade, and deletion (`lib/jackson/dsyncEvents.ts:22,35,62`):** Caught as Blocker (`SEC-MT-001`), matching ECC-008 (missed by CF).
2. **Missing `return;` after `res.status(404)` feature-flag guards (`pages/api/scim/v2.0/[...directory].ts:14`, `pages/api/oauth/authorize.ts:10`):** Caught as Blocker (`BE-AUTHZ-001`, plus deterministic detector rule), matching CF `MEDIUM-04` and ECC-016.
3. **Fail-open SSO & DSync guards (`lib/guards/team-sso.ts:30,39`, `team-dsync.ts:15`):** Caught as Blocker (`BE-AUTHZ-001`), matching CF `LOW-04` and ECC-007.
4. **Raw `sessionToken` leak in `GET /api/sessions` & missing `session?.user.id` guard:** Caught (`BE-AUTH-001` + `sessionToken` ledger evidence), matching CF `MEDIUM-02` and ECC-009.
5. **Link-based invite skipping `allowedDomains` & auto-verifying email (`pages/api/auth/join.ts:58,106`):** Caught as Blocker (`SEC-AUTH-001` + `UNI-VAL-001`), matching CF `MEDIUM-10` and ECC-023.
6. **`custom-signout.ts:47` cookie prefix mismatch (`__Secure-next-auth.session-token`):** Caught (`SEC-SESS-001` + deterministic detector), matching ECC-025.
7. **Shared `VerificationToken` table & state-changing `GET` in `getServerSideProps`:** Verified in ledger (`SEC-SESS-001` / auth verification checks), matching ECC-021.
8. **Exact transitive XML parser & Sentry CVEs (`@xmldom/xmldom` `0.9.8`/`0.8.11`, nested `fast-xml-parser@5.2.5`, `@sentry/nextjs@10.52.0`):** Caught via `package-lock.json` nested parsing + `search_web` (`SC-DEP-002`), closing CF `HIGH-04` and ECC-003.
9. **Static `.env.example` `NEXTAUTH_SECRET`:** Caught (`SEC-SECRETS-001`), matching CF `LOW-01` and ECC-031.

### C. Exclusive or Stronger Findings in Igotchu v3
- **`FE-XSS-001` (`lib/zod/primitives.ts:68` `data:image/svg+xml` bypass):** Independently uncovered by Igotchu's blind verifier (flipping `FE-XSS-001` from `PASS` to `ISSUE major`), whereas Cloudflare explicitly rejected/dismissed SVG data URIs in its second check.
- **`PAY-AMOUNT-001` (`lib/zod/primitives.ts:170` unconstrained `quantity = z.number()`):** Strengthened by blind verifier to flag fractional/zero/negative checkout quantities (missed by CF; noted briefly in ECC-005).
- **`SEC-ERR-001` (`pages/api/teams/[slug]/webhooks/[endpointId].ts:42` `res.status(err.code)` crash & detail exposure):** Preserved from v2 (missed by CF).
- **Zero false positives + calibrated Svix SSRF (`SEC-SSRF-001`):** Blind verifier dismissed 10 noisy detector hits (`mock-saml` CI key, seed fixtures, UUID `!==` check) and calibrated `webhooks/index.ts` SSRF to Minor because Svix Cloud performs outbound delivery (CF left SSRF Unverified).

### D. Remaining Low-Severity Differences
- **ECC** ran live `npm audit` (listing `129` total transitive npm advisories) and also reported 2 minor business-logic notes (`lib/email/utils.ts` case-sensitive domain check, `members.ts` leave-team/sole-owner edge case).

---

## 3. Verdict for `boxyhq/saas-starter-kit`
- **v2 -> v3 Turnaround:** Igotchu jumped from **11** to **21** `ISSUE FOUND` checks (closing every critical/high/medium miss against both CF and ECC), raised Blockers from 2 to **8**, eliminated all 10 detector false positives via blind verification, and outperformed Cloudflare on SVG data-URI XSS, checkout quantity validation, `dsyncEvents.ts` global SCIM takeover, and `err.code` error crashes while matching ECC's application-logic depth and adding 52 SARIF results + `[COMPLETE]` research verification.
