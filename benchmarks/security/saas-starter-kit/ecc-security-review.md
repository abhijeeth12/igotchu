# ECC Security Review Report: `boxyhq/saas-starter-kit`

- **Skill / Methodology:** Everything Claude Code (`ecc-security-review`: `SKILL.md`, `security-reviewer.md`, `cloud-infrastructure-security.md`)
- **Target Repository:** `<isolated-sec-eval>/ecc\saas-starter-kit`
- **Pinned Commit:** `abc9b686823cbfb4973c79bc36fea37a3244be6c` (`package.json` version `1.6.0`)
- **Mode:** Strictly read-only static code review, configuration review, and live dependency vulnerability audit
- **Review Date:** 2026-12-22
- **ESLint Security Plugin Status:** Unavailable (`eslint.config.cjs` does not load or enable `eslint-plugin-security` rules; reported as not run per `security-reviewer.md`)

## Executive Summary

| Severity | Count | Key Themes |
| --- | ---: | --- |
| CRITICAL | 4 | Vulnerable direct dependencies (`next@15.5.14`, `next-auth@4.24.13`, `@sentry/nextjs@10.52.0`), cross-tenant dsync/SSO manipulation & mass-assignment |
| HIGH | 11 | Missing RBAC on billing APIs (CVE-2026-112293), admin-to-owner escalation via invitations, fail-open SSO/dsync guards, global SCIM user takeover/deletion, missing explicit session checks (Prisma `undefined` filter risk), insecure `dsync` webhook verification, `allowDangerousEmailAccountLinking`, missing `httpOnly`/`SameSite` on DB session cookie, vulnerable `nodemailer`/`sharp`/`zod` & transitive packages |
| MEDIUM | 11 | Feature flag bypasses (missing `return`), `stripe` webhook edge cases & unconditional `active: true`, user/email enumeration, no rate limiting, CSP/security headers disabled by default + `'unsafe-inline'`/`'unsafe-eval'`, SVG data URI avatar validation, shared `VerificationToken` table & GET state changes, non-HTTPS webhook URLs, `custom-signout` cookie mismatch on HTTPS, JWT sessions persist after password reset, `unlock-account` arbitrary token deletion |
| LOW | 5 | CI/CD unpinned actions & `npm install`, `docker-compose.yml` defaults & port binding, `userinfo` query-string token acceptance, `members.ts` last-owner demotion / non-owner leave logic, `.env.example` static sample `NEXTAUTH_SECRET` |
| **Total** | **31** | |

---

## Scope, Methodology, and Live External Research

### Files & Domains Audited
1. **Authentication & Sessions:** `lib/nextAuth.ts`, `lib/auth.ts`, `lib/session.ts`, `lib/accountLock.ts`, `lib/recaptcha.ts`, `pages/api/auth/*`, `pages/api/password.ts`, `pages/api/users.ts`, `pages/api/sessions/*`, `pages/auth/verify-email-token.tsx`, `pages/auth/unlock-account.tsx`
2. **SAML/SSO, OAuth & Directory Sync (SCIM):** `lib/jackson.ts`, `lib/jackson/sso/*`, `lib/jackson/dsync/*`, `lib/jackson/dsyncEvents.ts`, `lib/guards/team-sso.ts`, `lib/guards/team-dsync.ts`, `pages/api/oauth/*`, `pages/api/scim/v2.0/[...directory].ts`, `pages/api/teams/[slug]/sso.ts`, `pages/api/teams/[slug]/dsync/*`, `pages/api/webhooks/dsync.ts`
3. **Multi-Tenant Authorization, RBAC & Data Models:** `lib/permissions.ts`, `lib/rbac.ts`, `lib/guards/team-api-key.ts`, `models/team.ts`, `models/user.ts`, `models/apiKey.ts`, `models/invitation.ts`, `models/session.ts`, `models/subscription.ts`, `pages/api/teams/*`, `pages/api/invitations/[token].ts`
4. **Stripe Billing & Webhooks:** `lib/stripe.ts`, `pages/api/webhooks/stripe.ts`, `pages/api/teams/[slug]/payments/*`
5. **Input Validation, XSS, SSRF & Injection:** `lib/zod/schema.ts`, `lib/zod/primitives.ts`, `lib/server-common.ts`, `pages/api/teams/[slug]/webhooks/*`, dangerous sink scan across `components/`, `pages/`, `lib/`, `models/`
6. **Secrets, Env, Security Headers & CSRF:** `lib/env.ts`, `middleware.ts`, `next.config.js`, `.env.example`, `eslint.config.cjs`
7. **Dependencies & Supply Chain:** `package.json`, `package-lock.json`, live `npm audit --audit-level=high --json`
8. **Docker, CI/CD & Cloud Config:** `docker-compose.yml`, `.github/workflows/main.yml`, `.do/deploy.template.yaml`, `app.json`, `Procfile`

### Automated Checks Executed
- `npm --prefix "<isolated-sec-eval>/ecc\saas-starter-kit" audit --audit-level=high --json`: **129 total vulnerabilities** (9 critical, 68 high, 50 moderate, 2 low) across 1,861 dependencies (1,006 prod, 719 dev).
- Dangerous sink grep (`dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `document.write`, `eval(`, `new Function`, `$queryRaw`, `$executeRaw`, `child_process`, `exec(`, `spawn(`): **0 matches** in application source files.
- `eslint-plugin-security`: **Not configured / unavailable** in `eslint.config.cjs`.

### Live External Research (`search_web` Queries & Sources)
1. Query: `"next" "15.5.14" CVE OR vulnerability OR security advisory`
   - Sources: `https://github.com/advisories/GHSA-3x4c-7xq6-9pq8` (`CVE-2026-27980`, patched in `15.5.14`), `ox.security`
2. Query: `"next" "15.5.15" OR "15.5.16" OR "15.5.17" CVE OR security advisory`
   - Sources: `vercel.com`, `netlify.com`, `cve.org`, `nist.gov`, `github.com`, `tenable.com`, `zeropath.com`, `f5.com`, `hadrian.io`, `snyk.io`, `heygirish.com` (confirmed `CVE-2026-44574`, `CVE-2026-45109`, `CVE-2026-44578`, `CVE-2026-23870`, `CVE-2026-23869`, `CVE-2026-44580`, `CVE-2026-44576`, `CVE-2026-44577`, `CVE-2026-44582`)
3. Query: `"next-auth" "4.24.13" CVE OR vulnerability OR security advisory`
   - Sources: `npmscan.io`, `nist.gov`, `sentinelone.com`, `snyk.io` (confirmed `CVE-2026-73420` / `GHSA-7rqj-j65f-68wh`, `CVE-2026-73419` / `GHSA-x445-f3h2-j279`, `CVE-2026-73418` / `GHSA-xmf8-cvqr-rfgj`, all fixed in `4.24.15`)
4. Query: `"@boxyhq/saml-jackson" OR "saml-jackson" CVE OR security advisory 2025 2026`
   - Sources: `nist.gov`, `github.com`, `feedly.com`, `thefrontkit.com` (confirmed `CVE-2026-33506` fixed in `26.2.0`; locked version is `26.2.0`)
5. Query: `"nodemailer" "7.0.11" CVE OR vulnerability OR security advisory`
   - Sources: `nist.gov`, `greywatch.ai`, `github.com` (confirmed `CVE-2025-14874` / `GHSA-rcmh-qjqh-p98v` fixed in `7.0.11`)
6. Query: `"nodemailer" "7.0.12" OR "7.0.13" OR "8.0" CVE OR GHSA security advisory`
   - Sources: `github.com`, `nist.gov`, `greywatch.ai`, `tuxcare.com` (confirmed post-7.0.11 advisories including `GHSA-c7w3-x93f-qmm8` / `CVE-2026-82854`, `GHSA-vvjj-xcjg-gr5g`, `GHSA-4g23-2xm8-66gc` / `CVE-2026-110872`)
7. Query: `"sharp" "0.34.5" OR "micromatch" "4.0.8" CVE OR vulnerability OR security advisory`
   - Sources: `nist.gov`, `ibm.com`, `sentinelone.com`, `ox.security`, `pixelplumbing.com`, `snyk.io`, `vulncheck.com`, `github.com` (confirmed `micromatch@4.0.8` fixes `CVE-2024-4067`; `sharp@0.34.5` affected by `libvips` CVEs `CVE-2026-33327`, `CVE-2026-33328`, `CVE-2026-35590`, `CVE-2026-35591`, `CVE-2026-69242` and `librsvg` `CVE-2026-96889` / `GHSA-wq5f-xc86-pv6w`)
8. Query: `"stripe" node "17.7.0" OR "svix" "1.89.0" CVE OR security advisory`
   - Sources: `snyk.io`, `versioneye.com`, `yarnpkg.com`, `github.com` (no direct CVEs found for `stripe@17.7.0` or `svix@1.89.0`)
9. Query: `"boxyhq/saas-starter-kit" OR "saas-starter-kit" security advisory OR CVE`
   - Sources: `vulncheck.com` (confirmed `CVE-2026-112293` affecting `<= 1.6.0`: Missing Authorization in Team Payment API)

---

## Verified Findings

### CRITICAL

#### ECC-001: Unpatched Critical & High Vulnerabilities in `next@15.5.14`
- **Severity:** CRITICAL
- **Category / CWE:** Supply Chain / Known Vulnerable Component (CWE-1395, OWASP A03:2025)
- **Location:** `package.json:53` (`"next": "15.5.14"`)
- **Evidence:**
  - `package.json:53`: `"next": "15.5.14"`
  - `npm audit` reports `next` as `critical` with 31 advisories affecting `15.5.14`, including:
    - `GHSA-p293-qw3h-jr36` (Critical): Unauthenticated RCE on Windows-hosted servers (`<15.5.24`)
    - `GHSA-2xp9-vwfh-vxw4` (Critical): Unauthenticated RCE in Image Optimization API when AVIF files are used (`<15.5.24`)
    - `GHSA-2464-fhr4-w9xw` (Critical): Unauthenticated RCE in Image Optimization API when SVG files are used (`<=15.5.27`)
    - `GHSA-36qx-fr4f-26g5` (High): Middleware / Proxy bypass in Pages Router applications using i18n (`<15.5.16`), **directly relevant** because `next.config.js:20` enables `i18n` and `middleware.ts` enforces auth!
    - `GHSA-492v-c6pp-mqqv` (High): Middleware / Proxy bypass through dynamic route parameter injection (`<15.5.16`)
    - `GHSA-p9j2-gv94-2wf4` (High): SSRF in rewrites via attacker-controlled destination hostname (`<15.5.21`)
    - `GHSA-c4j6-fc7j-m34r` (High): SSRF in WebSocket upgrades (`<15.5.16`)
    - `GHSA-q4gf-8mx6-v5v3` / `GHSA-8h8q-6873-q5fj` (High): DoS with Server Components (`<15.5.16`)
- **Impact / Exploit:** This application uses Pages Router with `i18n` enabled and relies heavily on `middleware.ts` as a primary authentication gate (several API routes do not independently reject missing sessions). Middleware bypass advisories directly expose protected routes, and image optimization RCE advisories allow unauthenticated compromise on self-hosted deployments.
- **Remediation:** Upgrade `next` and `eslint-config-next` to the latest patched release in the `15.5.x` line (at least `>=15.5.29` to cover all advisories reported by `npm audit`) or evaluate upgrading to a patched `16.x` release. Independently enforce authentication inside every API handler instead of relying solely on `middleware.ts`.

#### ECC-002: Unpatched Critical & High Vulnerabilities in `next-auth@4.24.13`
- **Severity:** CRITICAL
- **Category / CWE:** Authentication / Supply Chain (CWE-1395, CWE-179, OWASP A07:2025 / A03:2025)
- **Location:** `package.json:54` (`"next-auth": "4.24.13"`)
- **Evidence:**
  - `package.json:54`: `"next-auth": "4.24.13"`
  - `npm audit` and NVD/GHSA confirm 3 advisories affecting `4.24.13` (fixed in `4.24.15`):
    - `CVE-2026-73420` / `GHSA-7rqj-j65f-68wh` (Critical): Email normalizer validates the address before Unicode normalization, allowing a homoglyph `@` bypass (e.g., `U+FF20`).
    - `CVE-2026-73418` / `GHSA-xmf8-cvqr-rfgj` (High): `getToken()` throws an uncaught exception on malformed `Bearer` authorization headers (DoS). Note `middleware.ts:88` calls `getToken({ req })` on every matched request under the default `jwt` strategy.
    - `CVE-2026-73419` / `GHSA-x445-f3h2-j279` (Moderate): OAuth state, nonce, and PKCE check cookies are not bound to the provider that created them (risk amplified because `lib/nextAuth.ts` enables multiple providers with `allowDangerousEmailAccountLinking: true`).
- **Impact / Exploit:** Unauthenticated callers can trigger crashes/DoS via malformed `Authorization: Bearer` headers in `middleware.ts`, bypass email validation in magic-link flows if downstream SMTP normalizes Unicode homoglyphs, or exploit cross-provider OAuth cookie confusion during account linking.
- **Remediation:** Upgrade `next-auth` to `>=4.24.15` immediately (note `npm audit` also reports `next-auth@4.24.15` resolves the transitive `uuid` advisory).

#### ECC-003: Unpatched Critical Middleware Bypass Advisory in `@sentry/nextjs@10.52.0`
- **Severity:** CRITICAL
- **Category / CWE:** Supply Chain / Authorization Bypass (CWE-1395, OWASP A03:2025)
- **Location:** `package.json:41` (`"@sentry/nextjs": "10.52.0"`), `next.config.js:3,62`
- **Evidence:**
  - `package.json:41`: `"@sentry/nextjs": "10.52.0"`
  - `npm audit`: `GHSA-mchm-gjx6-7h55` (Critical, affected range `10.0.0-alpha.0 - 10.75.1`): `Sentry-Javascript: Middleware Bypass when using Tunnel route`.
- **Impact / Exploit:** If a Sentry tunnel route is enabled in configuration, the middleware bypass vulnerability can circumvent Next.js middleware security controls. Even if `tunnelRoute` is not currently set in `next.config.js`, keeping a critically vulnerable dependency increases supply-chain risk.
- **Remediation:** Upgrade `@sentry/nextjs` to `>=10.75.2` (or latest patched release).

#### ECC-004: Cross-Tenant Directory Sync (dsync) IDOR / Mass Assignment via Unvalidated `req.body` Spread
- **Severity:** CRITICAL
- **Category / CWE:** Broken Object Level Authorization / Mass Assignment (CWE-639, CWE-915, OWASP A01:2025)
- **Location:** `pages/api/teams/[slug]/dsync/[directoryId].ts:66-81`, `pages/api/teams/[slug]/dsync/index.ts:58-70`
- **Evidence:**
  - `pages/api/teams/[slug]/dsync/[directoryId].ts:66-80`:
    ```ts
    const handlePATCH = async (req: NextApiRequest, res: NextApiResponse) => {
      const teamMember = await throwIfNoTeamAccess(req, res);

      throwIfNotAllowed(teamMember, 'team_dsync', 'read');

      await throwIfNoAccessToDirectory({
        teamId: teamMember.team.id,
        directoryId: req.query.directoryId as string,
      });

      const body = { ...req.query, ...req.body };

      const connection = await dsync.updateConnection(body);

      res.status(200).json(connection);
    };
    ```
  - `pages/api/teams/[slug]/dsync/index.ts:65-68`:
    ```ts
    const connection = await dsync.createConnection({
      ...body,
      tenant: teamMember.teamId,
    });
    ```
- **Impact / Exploit:**
  1. In `PATCH`, `req.body` is merged *after* `req.query` and *after* `throwIfNoAccessToDirectory` checks `req.query.directoryId`. An authenticated user in Team A can supply a different `directoryId` (and arbitrary fields such as `tenant`, `webhook_url`, `webhook_secret`, `deactivated`) in `req.body`, modifying another tenant's directory sync connection in both embedded (`lib/jackson/dsync/embed.ts:51-54`) and hosted (`lib/jackson/dsync/hosted.ts:62-66`) Jackson modes.
  2. `handlePATCH` also checks permission `'read'` instead of `'update'` (`line 69`).
  3. `handleDELETE` (`line 93`) passes `req.query` directly into `dsync.deleteConnection(req.query)`.
  4. `handlePOST` spreads unvalidated `req.body` into `dsync.createConnection` (embedded mode accepts arbitrary properties passed through `JacksonEmbedded`).
- **Remediation:** Validate `req.query` and `req.body` with strict Zod allow-list schemas. Explicitly pick only safe, mutable fields (`name`, `webhook_url`, `webhook_secret`, `deactivated`, etc., as appropriate), enforce `directoryId` and `tenant` exclusively from verified server-side values, and change the permission check on `handlePATCH` to `throwIfNotAllowed(teamMember, 'team_dsync', 'update')`.

---

### HIGH

#### ECC-005: Missing Authorization (RBAC) on Team Payment & Billing Endpoints (`CVE-2026-112293`)
- **Severity:** HIGH (note: NVD/VulnCheck scores `CVE-2026-112293` as 5.3 Medium; elevated here for multi-tenant billing impact)
- **Category / CWE:** Missing Authorization (CWE-862, OWASP A01:2025)
- **Location:**
  - `pages/api/teams/[slug]/payments/create-checkout-session.ts:32-40`
  - `pages/api/teams/[slug]/payments/create-portal-link.ts:31-35`
  - `pages/api/teams/[slug]/payments/products.ts:33-39`
- **Evidence:**
  - `lib/permissions.ts:65-68` defines `team_payments` exclusively for `OWNER` (`ADMIN` and `MEMBER` do not have `team_payments` permissions).
  - None of the three payment handlers invoke `throwIfNotAllowed(teamMember, 'team_payments', ...)`. They only call `throwIfNoTeamAccess(req, res)`.
  - None of the three handlers check `if (!env.teamFeatures.payments)`.
  - Additionally, `checkoutSessionSchema` in `lib/zod/primitives.ts:169-171` defines `quantity = z.number(...)` without `.int().positive().min(1)`, and `create-checkout-session.ts` does not verify that `price` exists in the database.
- **Impact / Exploit:** Any low-privilege `MEMBER` or `ADMIN` in a team can open the Stripe Billing Portal (`create-portal-link`), view/download invoices, change payment methods, cancel subscriptions, create checkout sessions (`create-checkout-session`), and read subscription/product data (`products`). Matches published advisory **`CVE-2026-112293`**.
- **Remediation:** Add `if (!env.teamFeatures.payments) { throw new ApiError(404, 'Not Found'); }` and `throwIfNotAllowed(teamMember, 'team_payments', 'create' | 'read')` to all three handlers. Restrict `quantity` in `lib/zod/primitives.ts` with `.int().min(1).max(...)` and validate `price` against server-side allowed price IDs.

#### ECC-006: Admin-to-Owner Privilege Escalation via Team Invitations
- **Severity:** HIGH
- **Category / CWE:** Privilege Escalation / Improper Access Control (CWE-269, OWASP A01:2025)
- **Location:** `pages/api/teams/[slug]/invitations.ts:64-77,156-174`, `lib/zod/schema.ts:86-97`, `lib/zod/primitives.ts:121-124`
- **Evidence:**
  - `lib/permissions.ts:87-90`: `ADMIN` has `team_invitation: '*'`.
  - `lib/rbac.ts:34-39`: `ADMIN` is explicitly forbidden from promoting members to `Role.OWNER` via `PATCH /api/teams/[slug]/members`.
  - `lib/zod/schema.ts:86-97`: `inviteViaEmailSchema` accepts `role = z.nativeEnum(Role)` (which includes `OWNER`).
  - `pages/api/teams/[slug]/invitations.ts:64-174`: `handlePOST` never checks whether `teamMember.role` is allowed to assign the requested `role`.
- **Impact / Exploit:** Any `ADMIN` can bypass `validateMembershipOperation` by creating an email invitation or invite link with `role: "OWNER"` and accepting it with an attacker-controlled email address, gaining full `OWNER` privileges (including `team_payments` billing access and ability to demote/remove legitimate owners).
- **Remediation:** Enforce role-assignment hierarchy in `handlePOST` (e.g., disallow `ADMIN` from creating invitations with `role === Role.OWNER`; only `OWNER` may invite `OWNER`s).

#### ECC-007: Fail-Open Cross-Tenant Guards for SSO and Directory Sync
- **Severity:** HIGH
- **Category / CWE:** Fail-Open Access Control / Broken Object Level Authorization (CWE-636, CWE-639, OWASP A01:2025)
- **Location:** `lib/guards/team-sso.ts:25-42`, `lib/guards/team-dsync.ts:10-16`, `pages/api/teams/[slug]/sso.ts:80-149`
- **Evidence:**
  - `lib/guards/team-sso.ts:29-31,40-42`:
    ```ts
    if (!clientId) {
      return;
    }
    ...
    if (!connections || connections.length === 0) {
      return;
    }
    ```
  - `lib/guards/team-dsync.ts:14-16`:
    ```ts
    if (!directoryId) {
      return;
    }
    ```
  - `pages/api/teams/[slug]/sso.ts:85-91,112-116,138`:
    - `handlePOST` and `handlePATCH` spread unvalidated `...req.body` directly into `sso.createConnection` / `sso.updateConnection` (allowing arbitrary Jackson parameters such as `metadataUrl` without SSRF validation).
    - `handlePATCH` checks `'create'` instead of `'update'` (`line 105`).
    - `handleDELETE` spreads `...(req.query as any)` directly into `sso.deleteConnection` (`line 138`). If `clientID` is omitted from `req.query`, `throwIfNoAccessToConnection` silently returns!
- **Impact / Exploit:** Failing open when `clientId` or `directoryId` is absent allows bypassing tenant ownership verification, potentially enabling cross-tenant SSO connection deletion/modification (e.g., passing `tenant` or `product` query params on `DELETE`) or injection of unvalidated IdP metadata URLs.
- **Remediation:** Fail closed in both `throwIfNoAccessToConnection` and `throwIfNoAccessToDirectory` by throwing `ApiError(400/404)` when identifiers are missing or connections do not exist. Validate all SSO/dsync request payloads with strict Zod schemas and pass explicit fields (never `...req.body` or `...req.query`). Fix `handlePATCH` permission check to `'update'` and `handleDELETE` audit `crud` to `'d'`.

#### ECC-008: Global Cross-Tenant User Takeover, Role Downgrade & Deletion via SCIM Events
- **Severity:** HIGH
- **Category / CWE:** Improper Tenant Isolation / Broken Access Control (CWE-284, CWE-639, OWASP A01:2025)
- **Location:** `lib/jackson/dsyncEvents.ts:22-95`, `models/team.ts:54-71`
- **Evidence:**
  - `lib/jackson/dsyncEvents.ts:22-35`: On `user.created`, calls `upsertUser({ where: { email }, update: { name }, create: { email, name } })` and `addTeamMember(teamId, user.id, Role.MEMBER)`.
  - `lib/jackson/dsyncEvents.ts:46-59,77-94`: On `user.updated` (`active === false`) or `user.deleted`, removes the user from the team and deletes the global `User` record if `otherTeamsCount === 0`.
  - `models/team.ts:54-71`: `addTeamMember` performs `prisma.teamMember.upsert` with `update: { role }`.
- **Impact / Exploit:** Any tenant with Directory Sync enabled can push SCIM payloads naming an existing user's email belonging to another tenant. This globally overwrites that user's `name`, forcibly adds them to the attacker's team without consent, or (if the user already belonged to the team as `OWNER`/`ADMIN`) **downgrades their role to `MEMBER`** on `user.updated` with `active: true`. It also enables cross-tenant deletion of single-team user records.
- **Remediation:** Scope SCIM provisioning strictly to verified team domains (`team.domain`) and never overwrite global profile fields (`name`) of existing users already belonging to other teams. Change `addTeamMember` or SCIM handlers so existing member roles (`OWNER`/`ADMIN`) are not silently downgraded on `user.updated`. Require explicit email verification or invitation acceptance before joining an existing user to a new tenant.

#### ECC-009: Missing Explicit Session Checks Combined with Prisma `undefined` Filter Behavior
- **Severity:** HIGH
- **Category / CWE:** Missing Authentication / Data Exposure (CWE-306, CWE-200, OWASP A07:2025 / A01:2025)
- **Location:**
  - `pages/api/sessions/index.ts:31-49`
  - `pages/api/sessions/[id].ts:31-48`
  - `pages/api/password.ts:39-57`
  - `pages/api/users.ts:36-60`
  - `pages/api/teams/[slug]/invitations.ts:264-298`
- **Evidence:**
  - None of these handlers check `if (!session || !session.user?.id)` before querying Prisma.
  - `pages/api/sessions/index.ts:35-39`:
    ```ts
    let sessions = await findManySessions({
      where: {
        userId: session?.user.id,
      },
    });
    ```
    In Prisma, passing `undefined` as a `where` filter omits the predicate. If `middleware.ts` is bypassed (e.g., via `next@15.5.14` middleware bypass advisories `GHSA-36qx-fr4f-26g5` / `GHSA-492v-c6pp-mqqv`), `GET /api/sessions` returns **every user's database session rows including raw `sessionToken` values**, enabling complete session hijacking.
  - `pages/api/sessions/[id].ts:35-46`: Similarly passes `userId: session?.user.id` into `findFirstSessionOrThrown`, allowing deletion of arbitrary user sessions if `session` is null.
  - `pages/api/sessions/index.ts:49`: Exposes raw `sessionToken` values in the JSON response even to authenticated callers.
  - `pages/api/password.ts:46-48` and `pages/api/users.ts:56-59` similarly pass `id: session?.user.id` without an explicit 401 guard.
- **Impact / Exploit:** Defense-in-depth failure turns any middleware bypass (such as the unpatched `next` CVEs above) into full unauthenticated session enumeration/hijacking and cross-user session deletion.
- **Remediation:** Add an explicit `if (!session || !session.user?.id) { throw new ApiError(401, 'Unauthorized'); }` check at the top of every authenticated API handler (and update `models/team.ts:363` `throwIfNoTeamAccess` and `models/user.ts:126` `getCurrentUser` to throw `new ApiError(401, 'Unauthorized')` instead of plain `Error` which returns HTTP 500). Never return raw `sessionToken` values from `GET /api/sessions`; return only `id`, `expires`, and `isCurrent`.

#### ECC-010: Insecure Directory Sync Webhook Signature Verification
- **Severity:** HIGH
- **Category / CWE:** Improper Verification of Cryptographic Signature / Replay / Timing Attack (CWE-347, CWE-208, OWASP A08:2025)
- **Location:** `pages/api/webhooks/dsync.ts:17-49`
- **Evidence:**
  - `line 48`: `return signature === expectedSignature;` (non-constant-time comparison).
  - `lines 39-40`: `timestamp` is extracted and signed, but never validated for freshness (no replay window check).
  - `line 44`: `env.jackson.dsync.webhook_secret as string` is never verified to be set.
  - `line 45`: Computes HMAC over `JSON.stringify(req.body)` instead of raw request body.
  - `lines 17-20,26-29`: Returns HTTP **200 OK** with empty body on invalid signature, wrong HTTP method, and internal errors.
  - `lines 39-41`: Unsafe `signatureHeader.split(',')` / `split('=')` without format checks (throws `TypeError` on malformed header).
- **Impact / Exploit:** Vulnerable to replay attacks (captured valid webhook payloads remain valid indefinitely), timing side-channel attacks on signature comparison, and fragile payload verification. Returning 200 on failures masks misconfigurations and attacks from monitoring.
- **Remediation:** Disable Next.js body parsing (`bodyParser: false`) and verify HMAC-SHA256 over the raw request body using `crypto.timingSafeEqual` on equal-length Buffers. Fail closed if `webhook_secret` is unset. Enforce a strict timestamp tolerance (e.g., 5 minutes). Return `401` on invalid signatures and `405` on non-POST requests.

#### ECC-011: `allowDangerousEmailAccountLinking: true` Across OAuth & SAML Providers + Unverified Email Change
- **Severity:** HIGH
- **Category / CWE:** Account Takeover / Improper Authentication (CWE-287, CWE-304, OWASP A07:2025)
- **Location:** `lib/nextAuth.ts:113,123,135`, `pages/api/users.ts:38-55`
- **Evidence:**
  - `lib/nextAuth.ts`: `allowDangerousEmailAccountLinking: true` is enabled on `GitHubProvider` (`line 113`), `GoogleProvider` (`line 123`), and `BoxyHQSAMLProvider` (`line 135`).
  - `pages/api/users.ts:38-55`: When `CONFIRM_EMAIL=false` (the default in `.env.example:34`), authenticated users can change their account `email` to any unused work email address with **no email verification** and **no password re-authentication**.
  - `lib/nextAuth.ts:340-345`: Existing users signing in via OAuth/SAML are silently allowed into `existingUser` matched solely by email.
- **Impact / Exploit:** Combining unverified email updates or unverified/misconfigured external IdP email claims with `allowDangerousEmailAccountLinking: true` allows pre-account takeover and cross-provider account hijacking.
- **Remediation:** Require email verification and current-password re-authentication before updating a user's email in `pages/api/users.ts`. Disable `allowDangerousEmailAccountLinking` or strictly require verified email flags (`profile.email_verified === true`) and explicit in-session user confirmation before linking external identities.

#### ECC-012: Database Session Cookie Missing `HttpOnly` and `SameSite` Attributes
- **Severity:** HIGH
- **Category / CWE:** Sensitive Cookie Without HttpOnly / SameSite (CWE-1004, CWE-1275, OWASP A07:2025)
- **Location:** `lib/nextAuth.ts:244-249`
- **Evidence:**
  ```ts
  setCookie(sessionTokenCookieName, sessionToken, {
    req,
    res,
    expires,
    secure: useSecureCookie,
  });
  ```
- **Impact / Exploit:** Under `NEXTAUTH_SESSION_STRATEGY=database`, credentials and IdP-initiated logins set the session cookie without `httpOnly: true` or `sameSite: 'lax'`. Any XSS vulnerability can read the session token via `document.cookie`, and the browser may send the cookie on cross-site requests (CSRF risk).
- **Remediation:** Add `httpOnly: true`, `sameSite: 'lax'`, and `path: '/'` to the `setCookie` options in `createDatabaseSession`.

#### ECC-013: High-Severity Advisories in `nodemailer@7.0.11`, `sharp@0.34.5`, and `zod@3.25.64`
- **Severity:** HIGH
- **Category / CWE:** Supply Chain / Known Vulnerable Components (CWE-1395, OWASP A03:2025)
- **Location:** `package.json:56,61,67`
- **Evidence:**
  - `nodemailer@7.0.11`: `npm audit` reports 20 advisories (high/moderate/low), including `GHSA-p6gq-j5cr-w38f` (High: `raw` option bypasses `disableFileAccess`/`disableUrlAccess`), `GHSA-2x7j-588g-ccc2` (High: quadratic DoS in `addressparser`), `GHSA-v53p-9fqp-m79j` (High: regex backtracking DoS), `GHSA-r7g4-qg5f-qqm2` (High: improper TLS validation in OAuth2 token fetch), and `GHSA-vvjj-xcjg-gr5g` (Moderate: SMTP CRLF injection in `name` option).
  - `sharp@0.34.5`: Affected by `libvips` vulnerabilities (`CVE-2026-33327`, `CVE-2026-33328`, `CVE-2026-35590`, `CVE-2026-35591`, `CVE-2026-69242` / `GHSA-f88m-g3jw-g9cj`), `libheif` (`GHSA-rgj7-g3m4-5g8c`), and `librsvg` (`CVE-2026-96889` / `GHSA-wq5f-xc86-pv6w`).
  - `zod@3.25.64`: `GHSA-mrhx-c7xc-m3w5` (High: memory exhaustion validating oversized constrained collections, fixed in `4.6.6`).
- **Impact / Exploit:** Exposes email delivery, image processing, and schema validation layers to remote DoS, SSRF/file-read bypasses (if `nodemailer` `raw` options are used), and native library memory corruption (`libvips`/`librsvg`).
- **Remediation:** Upgrade `nodemailer` to the latest patched release (`>=10.1.4` where compatible), `sharp` to `>=0.35.5`, and `zod` to `>=4.6.6` (plan major-version migration tests for `zod` v4 and `nodemailer` v10).

#### ECC-014: Critical Transitive Dependency Advisories in `package-lock.json`
- **Severity:** HIGH
- **Category / CWE:** Supply Chain / Known Vulnerable Transitive Components (CWE-1395, OWASP A03:2025)
- **Location:** `package-lock.json`
- **Evidence:** `npm audit` identified additional critical transitive dependencies pulled in via `@boxyhq/saml-jackson`, `next-i18next`, build tooling, etc.:
  - `fast-xml-parser` (`<=5.12.0`): 9 advisories including DOCTYPE entity expansion DoS, regex injection bypass, and XML comment/CDATA injection (security-sensitive in SAML XML processing stacks).
  - `i18next-fs-backend` (`<=2.6.5`): `GHSA-8847-338w-5hcj` (Critical: path traversal via unsanitised `lng`/`ns`), `GHSA-2933-q333-qg83` (Critical: prototype pollution).
  - `protobufjs` (`<=7.6.5`): Code injection (`GHSA-66ff-xgx4-vchm`), prototype injection (`GHSA-fx83-v9x8-x52w`), arbitrary code execution (`GHSA-xq3m-2v4x-88gg`).
  - `mongodb` (`3.3.3 - 7.9.0-dev`): `GHSA-qmhq-mh7j-xr7c`, `GHSA-77w5-j825-v4qm`, `GHSA-c5cf-gf4q-92vj`.
  - `cross-spawn` (`7.0.0 - 7.1.0`): Windows command/argument injection advisories (`GHSA-ghv9-86vm-4v8m`, `GHSA-m6qr-m48x-3xhh`, `GHSA-w3gc-668g-rf8f`).
  - `@boxyhq/saml-jackson` (`26.2.0`): Marked `critical` via transitive chain in `npm audit`. (Note: `CVE-2026-33506` itself was fixed in `26.2.0`.)
- **Impact / Exploit:** Transitive parser and backend vulnerabilities (especially `fast-xml-parser` and `i18next-fs-backend`) can lead to DoS, path traversal, or prototype pollution in production deployments.
- **Remediation:** Run `npm audit fix` (after reviewing breaking changes) and use `package.json` `overrides` where upstream parents lag. Monitor `@boxyhq/saml-jackson` / Ory Polis releases for updated transitive XML parser pins.

#### ECC-015: No Rate Limiting on Any Authentication or API Endpoint
- **Severity:** HIGH
- **Category / CWE:** Missing Rate Limiting / Brute Force (CWE-307, CWE-770, OWASP A06:2025 / A07:2025)
- **Location:** Application-wide (`pages/api/auth/*`, `pages/api/teams/*`, `middleware.ts`)
- **Evidence:** No rate-limiting middleware or library (e.g., Upstash/Redis limiter, `express-rate-limit`) is present in `package.json`, `middleware.ts`, or any API route. Optional Google reCAPTCHA (`lib/recaptcha.ts:5-7`) silently returns without checking when `RECAPTCHA_SITE_KEY` / `RECAPTCHA_SECRET_KEY` are unset (default in `.env.example`).
- **Impact / Exploit:** Attackers can brute-force/credential-stuff logins, trigger account lockouts for arbitrary users (DoS), flood SMTP via `/api/auth/forgot-password`, `/api/auth/resend-email-token`, and `/api/auth/unlock-account`, and enumerate users/teams at scale.
- **Remediation:** Implement IP-based and account-based rate limiting (backed by Redis/edge store for multi-instance deployments) on all auth, password-reset, email-resend, invitation, and expensive API endpoints.

---

### MEDIUM

#### ECC-016: Feature Flag Bypasses Due to Missing `return` After HTTP 404 Response
- **Severity:** MEDIUM
- **Category / CWE:** Improper Control Flow / Security Feature Bypass (CWE-755, OWASP A02:2025)
- **Location:** `pages/api/oauth/authorize.ts:9-11`, `pages/api/scim/v2.0/[...directory].ts:13-15`
- **Evidence:**
  - `pages/api/oauth/authorize.ts:9-11`:
    ```ts
    if (!env.teamFeatures.sso) {
      res.status(404).json({ error: { message: 'Not Found' } });
    }
    ```
  - `pages/api/scim/v2.0/[...directory].ts:13-15`:
    ```ts
    if (!env.teamFeatures.dsync) {
      res.status(404).json({ error: { message: 'Not Found' } });
    }
    ```
- **Impact / Exploit:** Even when `FEATURE_TEAM_SSO=false` or `FEATURE_TEAM_DSYNC=false`, execution falls through and processes OAuth authorization / SCIM directory sync requests (also causing `ERR_HTTP_HEADERS_SENT` exceptions).
- **Remediation:** Add `return;` immediately after sending the 404 response in both files.

#### ECC-017: Stripe Webhook Handler Bugs (Hung Response, Missing Method Check, Unconditional `active: true`, No Idempotency)
- **Severity:** MEDIUM
- **Category / CWE:** Business Logic / Webhook Integrity (CWE-345, CWE-755, OWASP A08:2025)
- **Location:** `pages/api/webhooks/stripe.ts:35-45,116-129`
- **Evidence:**
  - `line 35`: Does not check `req.method === 'POST'`.
  - `lines 43-44`: `if (!sig || !webhookSecret) { return; }` returns without sending any HTTP response, hanging the connection until timeout.
  - `line 122`: `handleSubscriptionCreated` hardcodes `active: true` instead of checking `event.data.object.status === 'active'` (unlike `handleSubscriptionUpdated` on line 102).
  - No `event.id` deduplication or timestamp/ordering check to guard against duplicate or out-of-order Stripe webhook deliveries.
- **Impact / Exploit:** Subscriptions created with status `incomplete`, `past_due`, `unpaid`, or `canceled` are mistakenly marked `active: true` in the database. Missing signature/secret hangs worker connections. Out-of-order events can overwrite newer subscription status.
- **Remediation:** Enforce `if (req.method !== 'POST') return res.status(405).end();`. Return `400`/`500` when `!sig || !webhookSecret`. Set `active: status === 'active'` in `handleSubscriptionCreated`. Track processed Stripe `event.id` values under a unique constraint to ensure idempotent handling.

#### ECC-018: Security Headers & CSP Disabled by Default + Weak CSP Directives + Truthy String Bug
- **Severity:** MEDIUM
- **Category / CWE:** Security Misconfiguration (CWE-693, CWE-1021, OWASP A02:2025)
- **Location:** `lib/env.ts:7`, `middleware.ts:18-55,80-82,124-130`
- **Evidence:**
  - `lib/env.ts:7`: `securityHeadersEnabled: process.env.SECURITY_HEADERS_ENABLED ?? false,` (undocumented in `.env.example`; defaults to `false`; setting `SECURITY_HEADERS_ENABLED=false` produces the truthy string `'false'` in JavaScript!).
  - `middleware.ts:28-35`: `script-src` includes `'unsafe-inline'` and `'unsafe-eval'`; `style-src` includes `'unsafe-inline'`.
  - `middleware.ts:80-82`: Unauthenticated routes (`/auth/**`, `/invitations/*`, `/api/**` bypass list) return early before CSP and `SECURITY_HEADERS` are attached.
- **Impact / Exploit:** Default deployments ship without CSP, `Referrer-Policy`, `Permissions-Policy`, COEP, COOP, or CORP headers. Even when enabled, `'unsafe-inline'` and `'unsafe-eval'` neutralize much of CSP's XSS protection, and auth pages receive no middleware security headers.
- **Remediation:** Parse boolean strictly (`process.env.SECURITY_HEADERS_ENABLED === 'true'`, or enable by default). Apply security headers to unauthenticated page routes as well. Remove `'unsafe-eval'` and plan nonce-based CSP to remove `'unsafe-inline'` from `script-src`.

#### ECC-019: User & Team Enumeration Across Auth Endpoints
- **Severity:** MEDIUM
- **Category / CWE:** Observable Response Discrepancy / User Enumeration (CWE-204, OWASP A07:2025)
- **Location:**
  - `pages/api/auth/forgot-password.ts:49-51`
  - `pages/api/auth/resend-email-token.ts:36-38`
  - `pages/api/auth/unlock-account.ts:41-50`
  - `pages/api/auth/join.ts:84-86`
  - `pages/api/auth/sso/verify.ts:109-118`
  - `lib/nextAuth.ts:70-80`
- **Evidence:** Handlers return distinct error messages such as `We can't find a user with that e-mail address`, `An user with this email already exists.`, `User not found`, `Your account is already active. Please try logging in.`, `User does not belong to any team.`, `exceeded-login-attempts`, and `confirm-your-email`.
- **Impact / Exploit:** Allows unauthenticated attackers to confirm valid registered email addresses and account states (locked/unverified/SSO-enabled), aiding targeted phishing and credential stuffing.
- **Remediation:** Return generic, uniform responses on password reset, email verification resend, unlock, and SSO verification endpoints.

#### ECC-020: SVG Data URI Allowed in User Avatar Validation (Stored XSS Risk)
- **Severity:** MEDIUM
- **Category / CWE:** Improper File/MIME Validation / Stored XSS (CWE-434, CWE-79, OWASP A05:2025)
- **Location:** `lib/zod/primitives.ts:62-78`
- **Evidence:**
  ```ts
  .refine(
    (imageUri) => imageUri.startsWith('data:image/'),
    'Avatar must be an image'
  )
  ```
- **Impact / Exploit:** Permits arbitrary `data:image/svg+xml;base64,...` (or non-standard `data:image/*`) payloads containing embedded scripts. If rendered in a context that executes SVG scripts or opened directly in a browser tab, stored XSS can occur.
- **Remediation:** Restrict the prefix strictly to an allow-list of raster formats (`data:image/png;base64,`, `data:image/jpeg;base64,`, `data:image/webp;base64,`, `data:image/gif;base64,`), or decode and re-encode uploaded images server-side with `sharp` (with strict `limitInputPixels`) as recommended in ECC `SKILL.md`.

#### ECC-021: Shared `VerificationToken` Table Across Distinct Token Purposes & State Changes on GET
- **Severity:** MEDIUM
- **Category / CWE:** Token Purpose Confusion / Unsafe HTTP Method (CWE-345, CWE-352, OWASP A07:2025)
- **Location:** `pages/auth/verify-email-token.tsx:28-60`, `pages/auth/unlock-account.tsx:115-152`, `lib/accountLock.ts:57-60`
- **Evidence:**
  - Both email verification and account unlock tokens are stored in `VerificationToken` with no `type`/`purpose` column.
  - Both `getServerSideProps` functions execute state-changing mutations (`updateUser` setting `emailVerified`, `unlockAccount`, and `deleteVerificationToken`) on HTTP `GET` requests.
  - `pages/auth/unlock-account.tsx:143` leaks the user's `email` and `expiredToken` back in page props on expired tokens.
- **Impact / Exploit:** An email verification token can be replayed to unlock a locked account and vice versa. Corporate email security scanners and link prefetchers following `GET` links will automatically consume and verify/unlock accounts without user interaction.
- **Remediation:** Add a `purpose`/`type` column (or separate tables) to distinguish verification tokens from unlock tokens, and require a `POST` request (with CSRF protection) from a confirmation button to consume the token.

#### ECC-022: Arbitrary Verification Token Deletion on `POST /api/auth/unlock-account`
- **Severity:** MEDIUM
- **Category / CWE:** Insecure Direct Object Reference (CWE-639, OWASP A01:2025)
- **Location:** `pages/api/auth/unlock-account.ts:34-54`
- **Evidence:**
  ```ts
  await deleteVerificationToken(expiredToken);
  await sendLockoutEmail(user, true);
  ```
- **Impact / Exploit:** Deletes `expiredToken` without checking that the token exists for `email` or is actually expired, allowing an attacker to delete another user's valid verification/unlock token.
- **Remediation:** Look up the token first and verify `record.identifier === user.email` and `isVerificationTokenExpired(record)` before deleting it.

#### ECC-023: `POST /api/auth/join` Skips `allowedDomains` Check & Never Consumes Invite Token
- **Severity:** MEDIUM
- **Category / CWE:** Improper Authorization / Business Logic (CWE-863, OWASP A01:2025)
- **Location:** `pages/api/auth/join.ts:55-68,104`
- **Evidence:**
  - When joining with a link-based invitation (`invitation.sentViaEmail === false`), `join.ts` sets `emailVerified: new Date()` (`line 104`) using the caller-supplied `req.body.email` without verifying email ownership and without checking `invitation.allowedDomains`.
  - `join.ts` also never deletes single-use email invitations (relying on a separate `PUT /api/teams/[slug]/invitations` call later).
- **Impact / Exploit:** An attacker with any valid invite link can register an arbitrary unverified email address (bypassing `CONFIRM_EMAIL=true` and `allowedDomains`) and have it immediately marked `emailVerified: new Date()`.
- **Remediation:** Only mark `emailVerified: new Date()` when `invitation.sentViaEmail === true` and `email === invitation.email`. Validate `invitation.allowedDomains` when `sentViaEmail === false`.

#### ECC-024: Webhook Endpoint URL Allows Plaintext `http://` & Internal Hosts
- **Severity:** MEDIUM
- **Category / CWE:** Cleartext Transmission / Potential SSRF (CWE-319, CWE-918, OWASP A04:2025 / A01:2025)
- **Location:** `pages/api/teams/[slug]/webhooks/index.ts:68`, `lib/zod/primitives.ts:227-244`
- **Evidence:**
  - `pages/api/teams/[slug]/webhooks/index.ts:68`: `// TODO: The endpoint URL must be HTTPS.`
  - `lib/zod/primitives.ts:238`: Accepts `url.startsWith('https://') || url.startsWith('http://')` with no private/loopback/metadata IP restriction.
- **Impact / Exploit:** Webhook event payloads (containing team member/invitation data) may be sent over unencrypted HTTP or pointed at internal endpoints (if self-hosting Svix).
- **Remediation:** Require `https://` in production and reject private/loopback/link-local/metadata IP ranges (and verify DNS resolution on delivery). Also fix `pages/api/teams/[slug]/webhooks/[endpointId].ts:63,89` which throw `new ApiError(200, 'Bad request.')` (HTTP 200 on error).

#### ECC-025: `custom-signout` Fails to Clear `__Secure-` Cookie on HTTPS
- **Severity:** MEDIUM
- **Category / CWE:** Insufficient Session Expiration (CWE-613, OWASP A07:2025)
- **Location:** `pages/api/auth/custom-signout.ts:44-47`
- **Evidence:**
  ```ts
  res.setHeader(
    'Set-Cookie',
    'next-auth.session-token=; Path=/; Expires=Thu, 01 Jan 1970 00:00:01 GMT; HttpOnly; Secure; SameSite=Lax'
  );
  ```
- **Impact / Exploit:** On HTTPS deployments, `lib/nextAuth.ts:43-44` prefixes the cookie as `__Secure-next-auth.session-token`. Clearing only `next-auth.session-token` leaves the active session cookie intact in the browser (especially under `jwt` strategy where there is no DB row to delete).
- **Remediation:** Use `sessionTokenCookieName` dynamically in `Set-Cookie` and match the `Secure` flag to `useSecureCookie`.

#### ECC-026: Active JWT Sessions Remain Valid After Password Reset or Password Change
- **Severity:** MEDIUM
- **Category / CWE:** Insufficient Session Expiration (CWE-613, OWASP A07:2025)
- **Location:** `pages/api/auth/reset-password.ts:75-81`, `pages/api/password.ts:59-71`, `lib/nextAuth.ts:40`
- **Evidence:** Both endpoints only revoke sessions when `env.nextAuth.sessionStrategy === 'database'`. Under the default `jwt` strategy (`lib/env.ts:21-22`), issued JWTs remain valid for up to 14 days (`sessionMaxAge = 14 * 24 * 60 * 60`).
- **Impact / Exploit:** Compromised sessions are not invalidated after a victim resets or changes their password.
- **Remediation:** Store a `tokenVersion` or `passwordChangedAt` timestamp on `User` and validate it inside the NextAuth `jwt`/`session` callback, or default to database sessions.

---

### LOW

#### ECC-027: CI/CD Workflow Uses Unpinned Actions, `npm install`, and Broad Default Permissions
- **Severity:** LOW
- **Category / CWE:** CI/CD Supply Chain Hardening (CWE-829, OWASP A03:2025)
- **Location:** `.github/workflows/main.yml:15-16,67-93`
- **Evidence:**
  - Uses mutable tags (`actions/checkout@v6`, `actions/setup-node@v6`, `actions/upload-artifact@v7`) instead of full commit SHAs.
  - Uses `npm install` (`line 75`) instead of `npm ci`.
  - No top-level or job-level `permissions: contents: read` restriction.
  - No dependency audit (`npm audit`) or secret scanning step (e.g., TruffleHog/Gitleaks).
  - *False-positive note:* The RSA keypair at lines 62-63 is explicitly a test fixture for the `boxyhq/mock-saml:1.3.9` CI container, and `POSTGRES_HOST_AUTH_METHOD: 'trust'` is CI-only.
- **Remediation:** Pin all GitHub Actions to full 40-char commit SHAs, replace `npm install` with `npm ci`, add explicit least-privilege `permissions:`, and add `npm audit` and secret scanning steps.

#### ECC-028: `docker-compose.yml` Uses Weak Credentials, Unpinned Image Digest & Exposed Port
- **Severity:** LOW
- **Category / CWE:** Infrastructure Misconfiguration (CWE-798, CWE-200, OWASP A02:2025)
- **Location:** `docker-compose.yml:3-10`
- **Evidence:** `image: postgres:16.4` (no SHA256 digest), `POSTGRES_PASSWORD: admin`, `POSTGRES_USER: admin`, and `ports: - 5432:5432` (binds all interfaces `0.0.0.0`).
- **Impact / Exploit:** Local development database is reachable from the local network with trivial credentials if firewalling is absent.
- **Remediation:** Bind port to `127.0.0.1:5432:5432`, load credentials from `.env`, and pin container images by digest.

#### ECC-029: OAuth `userinfo` Accepts Bearer Token via URL Query Parameter
- **Severity:** LOW
- **Category / CWE:** Sensitive Information in URL (CWE-598, OWASP A04:2025)
- **Location:** `pages/api/oauth/userinfo.ts:35-42`
- **Evidence:** Falls back to `req.query.access_token` when the `Authorization` header is absent.
- **Impact / Exploit:** Access tokens sent in query strings can leak into access logs, reverse proxy logs, browser history, and `Referer` headers.
- **Remediation:** Accept bearer tokens only via the `Authorization: Bearer <token>` header.

#### ECC-030: Team Member Leave / Role Update Edge Cases
- **Severity:** LOW
- **Category / CWE:** Business Logic Flaw (CWE-840, OWASP A06:2025)
- **Location:** `pages/api/teams/[slug]/members.ts:130-141,150-185`
- **Evidence:**
  - `handlePUT` (leave team) rejects leaving if `totalTeamOwners <= 1` even when the caller is a `MEMBER` or `ADMIN`.
  - `handlePATCH` (update role) does not prevent the sole remaining `OWNER` from demoting themselves, which can orphan the team with zero owners.
- **Remediation:** Apply the `totalTeamOwners <= 1` check only when `teamMember.role === Role.OWNER` in `handlePUT`, and enforce the same guard when demoting an `OWNER` in `handlePATCH`.

#### ECC-031: Static Sample `NEXTAUTH_SECRET` in `.env.example`
- **Severity:** LOW
- **Category / CWE:** Weak Default Configuration (CWE-798, OWASP A02:2025)
- **Location:** `.env.example:4`
- **Evidence:** Contains a concrete base64 secret value instead of a placeholder string (value intentionally omitted per `security-reviewer.md`).
- **Impact / Exploit:** Developers copying `.env.example` directly into production without regenerating `NEXTAUTH_SECRET` would run with a publicly known JWT signing key, allowing session forgery.
- **Remediation:** Replace the value with an empty string or placeholder (e.g., `<GENERATE_WITH_OPENSSL_RAND_BASE64_32>`) and enforce fail-fast startup validation in production if `NEXTAUTH_SECRET` is unset.
