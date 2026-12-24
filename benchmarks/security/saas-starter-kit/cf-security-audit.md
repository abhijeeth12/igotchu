# Security Audit Report: `saas-starter-kit` (`cf-security-audit`)

**Target Repository:** `<isolated-sec-eval>/cf\saas-starter-kit` (pinned at commit `abc9b68`, version `1.6.0`)  
**Audit Mode:** Independent Cloudflare `cf-security-audit` (read-only source review + live external CVE research + second-check validation pass)  
**Scope:** Full repository (`29` planned units, `286` files) plus `package-lock.json` dependency advisory verification via `search_web`.

---

## 1. Planner Output Summary (`advise.cjs` & `plan-units.cjs`)

Planner artifacts written strictly to `<benchmark-results>/saas-starter-kit\cf-out\plan\`:

- **Units planned:** `29` units (`u001` through `u029`), `286` files reviewed in plan.
- **Threat model file present in repo:** No.
- **Code can run offline:** No (`node_modules` absent).
- **Checkout status:** Shallow clone (1 commit), so git history lens had nothing to inspect.
- **Skipped files:** 1 generated file, 1 large data file.
- **High-signal security files flagged by `advise.cjs`:** 19 files with session/token/grant code, 23 trust words, security dependencies `@boxyhq/saml-jackson@26.2.0`, `bcryptjs@3.0.3`, `@boxyhq/saml20@1.13.2`, `@xmldom/is-dom-node@1.0.1`, `@xmldom/xmldom@0.9.8`, `jose@6.2.2`, parser dependency `sharp` (image).

### Locked Dependency Versions Verified in `package-lock.json`

| Package | Locked Version |
| :--- | :--- |
| `next` | `15.5.14` |
| `next-auth` | `4.24.13` |
| `@boxyhq/saml-jackson` | `26.2.0` |
| `@boxyhq/saml20` | `1.13.2` |
| `@xmldom/xmldom` | `0.9.8` |
| `sharp` | `0.34.5` |
| `nodemailer` | `7.0.11` |
| `stripe` | `17.7.0` |
| `svix` | `1.89.0` |
| `jose` | `6.2.2` |
| `micromatch` | `4.0.8` |
| `zod` | `3.25.64` |
| `bcryptjs` | `3.0.3` |
| `@prisma/client` | `6.10.0` |

---

## 2. Live External Research (`search_web` Queries & Sources)

1. Query: `"next" "15.5.14" CVE OR vulnerability OR security advisory`
   - Sources: https://github.com/vercel/next.js/security/advisories (referenced via grounding), https://nextjs.org, https://www.npmjs.com/package/next
2. Query: `"next-auth" "4.24.13" CVE OR vulnerability OR security advisory`
   - Sources: https://nvd.nist.gov (CVE-2026-73420), https://www.sentinelone.com (CVE-2026-73419), https://npmscan.io (CVE-2026-73418, CVE-2026-73419, CVE-2026-73420)
3. Query: `"@boxyhq/saml-jackson" "26.2.0" OR "saml20" "1.13.2" OR "@xmldom/xmldom" "0.9.8" CVE vulnerability`
   - Sources: https://nvd.nist.gov (CVE-2026-33506, CVE-2026-34601), https://www.cve.org (CVE-2026-41673), https://snyk.io
4. Query: `"nodemailer" "7.0.11" OR "sharp" "0.34.5" OR "stripe" "17.7.0" OR "svix" "1.89.0" CVE vulnerability`
   - Sources: https://nvd.nist.gov (CVE-2025-14874), https://snyk.io (`sharp` CVEs CVE-2026-33327, CVE-2026-33328, CVE-2026-35590, CVE-2026-35591), https://github.com
5. Query: `"Next.js" "15.5.14" OR "15.5.15" OR "15.5.16" security release CVE 2026`
   - Sources: https://github.com (CVE-2026-27980), https://www.netlify.com (CVE-2026-23869), https://www.runzero.com (CVE-2026-44578), https://www.sentinelone.com (CVE-2026-44580), https://adyog.com (CVE-2026-44574)
6. Query: `"boxyhq" "saas-starter-kit" OR "saml-jackson" "26.2.0" vulnerability CVE 2026`
   - Sources: https://www.vulncheck.com (CVE-2026-112293), https://vuldb.com (CWE-285), https://nvd.nist.gov (CVE-2026-33506)

---

## 3. Finding Summary

| Severity | Count |
| :--- | :---: |
| Critical | 1 |
| High | 6 |
| Medium | 10 |
| Low | 4 |
| **Total Validated Findings** | **21** |

Rejected / Unverified candidates recorded in Section 5: **6**.

---

## 4. Validated Security Findings

### [CRITICAL-01] `next-auth@4.24.13` Vulnerable to Magic-Link Normalizer Bypass, DoS, and OAuth Cookie Confusion
- **Severity:** Critical
- **Attack Class / CWE:** Known Vulnerable Dependency / Authentication Bypass (CWE-287, CWE-179, CWE-1395)
- **Location:** `package-lock.json` (`node_modules/next-auth`: `4.24.13`), `lib/nextAuth.ts:218-235`, `middleware.ts:90-92`
- **Evidence:** Locked version is `4.24.13`. Advisories affecting this version (fixed in `4.24.15`):
  - **CVE-2026-73420 (Critical / GHSA-7rqj-j65f-68wh):** Default email normalizer validates addresses before Unicode normalization, allowing special Unicode characters (such as `U+FF20`) that canonicalize to ASCII `@` downstream to hijack magic-link sign-in tokens.
  - **CVE-2026-73418 (High / GHSA-xmf8-cvqr-rfgj):** `getToken()` throws an uncaught exception on malformed `Bearer` authorization headers. `middleware.ts:90` calls `getToken({ req })` on every non-exempt request under the default `jwt` strategy.
  - **CVE-2026-73419 (Medium / GHSA-x445-f3h2-j279):** OAuth state, nonce, and PKCE check cookies are insufficiently bound to the provider that created them.
- **Exploit Path:** With the `email` provider enabled, an unauthenticated attacker requests a magic-link sign-in using a visually equivalent Unicode `@` variant to target a victim account. Under the default `jwt` strategy, an unauthenticated attacker sending a malformed `Authorization: Bearer` header triggers an uncaught exception in middleware.
- **Remediation:** Upgrade `next-auth` to `4.24.15` or later and enforce explicit email normalization (NFKC + lowercase) prior to validation.

---

### [HIGH-01] Cross-Tenant Directory Connection Overwrite & Wrong Permission Check in SCIM `PATCH`
- **Severity:** High
- **Attack Class / CWE:** Broken Access Control / Cross-Tenant IDOR (CWE-639, CWE-863)
- **Location:** `pages/api/teams/[slug]/dsync/[directoryId].ts:66-81`
- **Evidence:**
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
  ```
- **Exploit Path:** First, line 69 checks `'read'` permission instead of `'update'`. Second, line 76 spreads untrusted `req.body` over `req.query` *after* `throwIfNoAccessToDirectory` validated `req.query.directoryId`. An attacker in Team A passes their own `directoryId` in the URL path to pass the guard, and puts Team B's `directoryId` (and optionally `tenant`) inside `req.body` to overwrite Team B's directory sync connection.
- **Remediation:** Check `throwIfNotAllowed(teamMember, 'team_dsync', 'update')`, validate `req.body` against a strict Zod allowlist schema that excludes `directoryId` and `tenant`, and pass `{ ...validatedBody, directoryId: req.query.directoryId as string, tenant: teamMember.team.id }` so server-verified identifiers always win.

---

### [HIGH-02] Missing `team_payments` Authorization on Stripe Billing API Routes (CVE-2026-112293)
- **Severity:** High
- **Attack Class / CWE:** Missing Authorization (CWE-285, CWE-862)
- **Location:**
  - `pages/api/teams/[slug]/payments/create-checkout-session.ts:32-42`
  - `pages/api/teams/[slug]/payments/create-portal-link.ts:32-39`
  - `pages/api/teams/[slug]/payments/products.ts:33-44`
- **Evidence:** `lib/permissions.ts:62-64` explicitly grants `team_payments` only to `OWNER` (`ADMIN` and `MEMBER` have no `team_payments` entry). However, all three routes only call `throwIfNoTeamAccess(req, res)` and omit `throwIfNotAllowed(teamMember, 'team_payments', ...)`:
  ```ts
  // create-portal-link.ts:32-39
  const teamMember = await throwIfNoTeamAccess(req, res);
  const session = await getSession(req, res);
  const customerId = await getStripeCustomerId(teamMember, session);

  const { url } = await stripe.billingPortal.sessions.create({
    customer: customerId,
    return_url: `${env.appUrl}/teams/${teamMember.team.slug}/billing`,
  });
  ```
- **Exploit Path:** Any authenticated low-privilege team `MEMBER` (or `ADMIN`) sends a `POST` request to `/api/teams/{slug}/payments/create-portal-link` to obtain a live Stripe Billing Portal session URL for the team, allowing them to view invoices, modify/cancel subscriptions, or change payment methods. They can likewise initiate checkout sessions and enumerate team subscriptions.
- **Remediation:** Call `throwIfNotAllowed(teamMember, 'team_payments', 'create')` on `create-checkout-session.ts` and `create-portal-link.ts`, and `throwIfNotAllowed(teamMember, 'team_payments', 'read')` on `products.ts`.

---

### [HIGH-03] Privilege Escalation: Team `ADMIN` Can Invite Users as `OWNER`
- **Severity:** High
- **Attack Class / CWE:** Improper Privilege Management (CWE-269, CWE-863)
- **Location:** `pages/api/teams/[slug]/invitations.ts:64-174`, `lib/zod/primitives.ts:122-125`
- **Evidence:**
  ```ts
  // lib/zod/primitives.ts:122-125
  export const role = z.nativeEnum(Role, {
    required_error: 'Role is required',
    invalid_type_error: 'Role must be a string',
  });
  ```
  ```ts
  // pages/api/teams/[slug]/invitations.ts:64-75
  const teamMember = await throwIfNoTeamAccess(req, res);
  throwIfNotAllowed(teamMember, 'team_invitation', 'create');

  const { email, role, sentViaEmail, domains } = validateWithSchema(
    inviteViaEmailSchema,
    req.body
  )
  ```
- **Exploit Path:** An `ADMIN` holds `team_invitation: create` (`lib/permissions.ts:87-89`). Unlike `members.ts` (which calls `validateMembershipOperation`), `invitations.ts` never checks whether the caller is allowed to assign the requested `role`. An `ADMIN` creates an email or link invitation with `role: "OWNER"`, accepts it with a second account, and gains `OWNER` privileges (billing control and team deletion).
- **Remediation:** Enforce role hierarchy in `pages/api/teams/[slug]/invitations.ts` `handlePOST`: reject `role === Role.OWNER` when `teamMember.role !== Role.OWNER`.

---

### [HIGH-04] `@xmldom/xmldom@0.9.8` XML/CDATA Injection & Stack Overflow DoS
- **Severity:** High
- **Attack Class / CWE:** Known Vulnerable Dependency / XML Injection & Uncontrolled Recursion (CWE-91, CWE-674)
- **Location:** `package-lock.json` (`node_modules/@xmldom/xmldom`: `0.9.8`)
- **Evidence:** Locked transitive dependency `@xmldom/xmldom@0.9.8` (used in the SAML XML parsing stack alongside `@boxyhq/saml-jackson@26.2.0` and `@boxyhq/saml20@1.13.2`) is affected by:
  - **CVE-2026-34601:** Improper validation of `]]>` in `CDATASection` nodes allows active XML markup injection upon serialization (fixed in `0.9.9+`).
  - **CVE-2026-41673:** Missing depth limits during recursive DOM traversal in `lib/dom.js` allow deeply nested XML documents to trigger `RangeError: Maximum call stack size exceeded` DoS (fixed in `0.9.10+`).
- **Exploit Path:** An attacker submits crafted SAML XML assertions or metadata documents containing deeply nested elements or CDATA terminators to the SAML ACS/configuration parsing endpoints.
- **Remediation:** Add an npm `overrides` entry (or upgrade upstream SAML packages) to pin `@xmldom/xmldom` to `>=0.9.12`.

---

### [HIGH-05] `sharp@0.34.5` Bundled `libvips` Image Decoder Vulnerabilities
- **Severity:** High
- **Attack Class / CWE:** Known Vulnerable Dependency / Memory Safety & Decoder Flaws (CWE-1395)
- **Location:** `package-lock.json` (`node_modules/sharp`: `0.34.5`), `package.json:47`
- **Evidence:** Direct dependency `sharp` is locked at `0.34.5`. Versions below `0.35.0` bundle vulnerable `libvips` decoders (GIF, TIFF, VIPS) tracked under **CVE-2026-33327, CVE-2026-33328, CVE-2026-35590, and CVE-2026-35591**.
- **Exploit Path:** Crafted image inputs processed by Next.js image optimization (`/_next/image`) or any server-side `sharp` pipeline can trigger decoder memory-safety or availability failures.
- **Remediation:** Upgrade `sharp` to `>=0.35.5` (which also resolves subsequent `librsvg` use-after-free advisories).

---

### [HIGH-06] `next@15.5.14` Affected by Subsequent 15.5.x Security Advisories
- **Severity:** High
- **Attack Class / CWE:** Known Vulnerable Dependency (CWE-1395)
- **Location:** `package-lock.json` (`node_modules/next`: `15.5.14`), `package.json:36`
- **Evidence:** `next@15.5.14` includes the fix for CVE-2026-27980 (`next/image` unbounded disk cache), but predates subsequent 15.5.x security patches:
  - **CVE-2026-23869 (High, fixed in `15.5.15`):** React Server Components payload DoS via excessive CPU/memory consumption.
  - **CVE-2026-44574, CVE-2026-44578, CVE-2026-44580 (fixed in `15.5.16`):** Authorization bypass, WebSocket SSRF, and XSS via `beforeInteractive` scripts.
- **Exploit Path:** Depending on enabled Next.js features, unauthenticated remote requests can trigger resource exhaustion, authorization bypass, or SSRF/XSS issues fixed in newer `15.5.x` releases.
- **Remediation:** Upgrade `next` and `eslint-config-next` to the latest patched `15.5.x` release (or current active major line).

---

### [MEDIUM-01] `allowDangerousEmailAccountLinking: true` Enabled on All OAuth & SAML Providers
- **Severity:** Medium
- **Attack Class / CWE:** Account Takeover / Improper Authentication Linking (CWE-287, CWE-290)
- **Location:** `lib/nextAuth.ts:113, 123, 134`
- **Evidence:** `GitHubProvider`, `GoogleProvider`, and `BoxyHQSAMLProvider` all set `allowDangerousEmailAccountLinking: true`. Meanwhile `pages/api/users.ts:39-58` allows users to change their email without re-authentication or verification when `CONFIRM_EMAIL=false` (the default).
- **Exploit Path:** If an identity provider or attacker-controlled SAML tenant returns an unverified or attacker-asserted email matching an existing victim account, NextAuth silently links the attacker's provider account to the victim's user ID.
- **Remediation:** Remove `allowDangerousEmailAccountLinking: true` unless the user is already authenticated and explicitly links providers inside account settings, and require email verification before allowing account linking or email changes.

---

### [MEDIUM-02] Active Session Token Disclosure in `GET /api/sessions`
- **Severity:** Medium
- **Attack Class / CWE:** Exposure of Sensitive Information / Session Token Leak (CWE-200, CWE-524)
- **Location:** `pages/api/sessions/index.ts:31-50`, `models/session.ts:15-19`
- **Evidence:**
  ```ts
  // models/session.ts:15-19
  export const findManySessions = async ({ where }) => {
    return await prisma.session.findMany({
      where,
    });
  };
  ```
  `pages/api/sessions/index.ts:49` returns `res.json({ data: sessions })` directly without stripping `sessionToken`.
- **Exploit Path:** Any API response capture, browser extension, XSS, or proxy log for `GET /api/sessions` exposes valid bearer `sessionToken` values for *every* active session belonging to that user (including sessions on other devices).
- **Remediation:** Add an explicit Prisma `select` clause in `models/session.ts` or map the response in `pages/api/sessions/index.ts` to omit `sessionToken`, returning only `id`, `expires`, and `isCurrent`.

---

### [MEDIUM-03] Directory Sync Webhook Signature Verification Flaws
- **Severity:** Medium
- **Attack Class / CWE:** Weak Webhook Authentication / Timing Side-Channel / Replay (CWE-208, CWE-294, CWE-347)
- **Location:** `pages/api/webhooks/dsync.ts:17-49`
- **Evidence:**
  ```ts
  const verifyWebhookSignature = (req: NextApiRequest) => {
    const signatureHeader = req.headers['boxyhq-signature'] as string;
    if (!signatureHeader) return false;
    const [t, s] = signatureHeader.split(',');
    const timestamp = parseInt(t.split('=')[1]);
    const signature = s.split('=')[1];
    const expectedSignature = crypto
      .createHmac('sha256', env.jackson.dsync.webhook_secret as string)
      .update(`${timestamp}.${JSON.stringify(req.body)}`)
      .digest('hex');
    return signature === expectedSignature;
  };
  ```
- **Exploit Path:** Four issues exist: (1) non-constant-time `===` comparison enables timing side-channels; (2) `timestamp` freshness is never checked, allowing indefinite replay of captured events; (3) HMAC is computed over `JSON.stringify(req.body)` instead of raw request body bytes; (4) invalid signatures and errors return HTTP `200` via `res.end()`, masking forged webhook attempts and failing silently when `JACKSON_WEBHOOK_SECRET` is unset.
- **Remediation:** Disable `bodyParser` to verify HMAC against raw bytes, require non-empty `webhook_secret`, validate `timestamp` within a strict window (e.g., 5 minutes), compare digests with `crypto.timingSafeEqual`, and return HTTP `401` on verification failure.

---

### [MEDIUM-04] Feature-Flag Guards Missing `return` in SCIM and OAuth Authorize Routes
- **Severity:** Medium
- **Attack Class / CWE:** Improper Control Flow / Disabled Feature Still Reachable (CWE-863)
- **Location:** `pages/api/scim/v2.0/[...directory].ts:13-15`, `pages/api/oauth/authorize.ts:9-11`
- **Evidence:**
  ```ts
  // pages/api/scim/v2.0/[...directory].ts:13-15
  if (!env.teamFeatures.dsync) {
    res.status(404).json({ error: { message: 'Not Found' } });
  }
  const { directorySync } = await jackson();
  ```
- **Exploit Path:** Even when an operator disables Directory Sync (`FEATURE_TEAM_DSYNC=false`) or SSO (`FEATURE_TEAM_SSO=false`), both handlers omit `return;` after sending the `404` response, so execution continues directly into Jackson's SCIM provisioning and OAuth authorization logic.
- **Remediation:** Add `return;` immediately after `res.status(404).json(...)` in both handlers.

---

### [MEDIUM-05] Missing `httpOnly` and `sameSite` Attributes on Database Session Cookie
- **Severity:** Medium
- **Attack Class / CWE:** Insecure Cookie Configuration (CWE-1004, CWE-1275)
- **Location:** `lib/nextAuth.ts:251-256`
- **Evidence:**
  ```ts
  setCookie(sessionTokenCookieName, sessionToken, {
    req,
    res,
    expires,
    secure: useSecureCookie,
  });
  ```
- **Exploit Path:** When using the `database` session strategy with credentials or `boxyhq-idp`, the session token cookie is issued without explicit `httpOnly: true` or `sameSite: 'lax'`, increasing exposure to client-side script theft (`document.cookie`) and cross-site request forgery.
- **Remediation:** Set `httpOnly: true, sameSite: 'lax', path: '/'` explicitly in `createDatabaseSession`.

---

### [MEDIUM-06] Unvalidated Request Spreads and Wrong Permission Check in SSO & DSync Endpoints
- **Severity:** Medium
- **Attack Class / CWE:** Mass Assignment / Missing Input Validation / Wrong Permission Check (CWE-915, CWE-863)
- **Location:** `pages/api/teams/[slug]/sso.ts:106, 113, 139`, `pages/api/teams/[slug]/dsync/index.ts:66-69`
- **Evidence:**
  - `sso.ts:106`: `handlePATCH` checks `'create'` permission instead of `'update'`.
  - `sso.ts:113`: spreads unvalidated `req.body` directly into `sso.updateConnection({ ...req.body, tenant: teamMember.teamId, product: env.jackson.productId })`.
  - `sso.ts:139`: spreads unvalidated `req.query` directly into `sso.deleteConnection({ ...(req.query as any) })`.
  - `dsync/index.ts:66-69`: spreads unvalidated `req.body` directly into `dsync.createConnection({ ...body, tenant: teamMember.teamId })`.
- **Exploit Path:** An authenticated admin can pass arbitrary unexpected Jackson API fields (e.g., overriding `clientID`, `product`, or `redirectUrl` depending on Jackson version behavior) because no Zod allowlist filters `req.body` or `req.query`.
- **Remediation:** Define explicit Zod schemas for SSO create/update/delete and DSync create requests, and check `'update'` on `sso.ts` `handlePATCH`.

---

### [MEDIUM-07] Security Headers Disabled by Default & Bypassed on Unauthenticated Routes
- **Severity:** Medium
- **Attack Class / CWE:** Security Misconfiguration (CWE-16, CWE-693)
- **Location:** `lib/env.ts:7`, `middleware.ts:28-33, 79-82, 126-132`
- **Evidence:**
  - `lib/env.ts:7`: `securityHeadersEnabled: process.env.SECURITY_HEADERS_ENABLED ?? false` (off by default, and not even documented in `.env.example`).
  - `middleware.ts:79-82`: returns `NextResponse.next()` early for all `unAuthenticatedRoutes` (`/auth/**`, `/invitations/*`, `/api/auth/**`, etc.), skipping `CSP`, `Referrer-Policy`, `Permissions-Policy`, `COEP`, `COOP`, and `CORP`.
  - `middleware.ts:28-33`: `script-src` includes `'unsafe-inline'` and `'unsafe-eval'`.
- **Exploit Path:** Default deployments serve pages without Content Security Policy or cross-origin isolation headers. Even when operators discover and enable `SECURITY_HEADERS_ENABLED`, login and invitation pages remain unprotected.
- **Remediation:** Default `securityHeadersEnabled` to `true` (opt-out), apply security headers uniformly across unauthenticated routes, and replace `'unsafe-inline'`/`'unsafe-eval'` with nonce-based CSP where feasible.

---

### [MEDIUM-08] Password Change & Password Reset Do Not Revoke JWT Sessions
- **Severity:** Medium
- **Attack Class / CWE:** Insufficient Session Expiration / Revocation (CWE-613)
- **Location:** `pages/api/password.ts:60-71`, `pages/api/auth/reset-password.ts:76-80`, `lib/nextAuth.ts:40`
- **Evidence:** Both endpoints only delete sessions inside `if (env.nextAuth.sessionStrategy === 'database')`. The default strategy in `lib/env.ts:21-22` is `jwt` with a 14-day `maxAge` (`lib/nextAuth.ts:40`).
- **Exploit Path:** If an attacker steals a user's JWT session cookie, the victim resetting or changing their password does not revoke the attacker's access for up to 14 days.
- **Remediation:** Store a `passwordChangedAt` or `tokenVersion` field on `User` and reject JWTs issued before that timestamp in the NextAuth `jwt`/`session` callbacks (or document `database` sessions as required for revocation).

---

### [MEDIUM-09] Unauthenticated Token Deletion, Account Enumeration, and Missing Rate Limits
- **Severity:** Medium
- **Attack Class / CWE:** User Enumeration / Missing Rate Limiting / Improper Authorization (CWE-204, CWE-307, CWE-639)
- **Location:** `pages/api/auth/unlock-account.ts:34-55`, `pages/api/auth/forgot-password.ts:48-50`, `pages/api/auth/resend-email-token.ts:33-49`, `pages/api/auth/sso/verify.ts:39-118`, `lib/recaptcha.ts:5-7`
- **Evidence:**
  - `unlock-account.ts:52` executes `await deleteVerificationToken(expiredToken)` without verifying that the token belongs to `user.email` or is expired.
  - `forgot-password.ts:49` and `resend-email-token.ts:37` return distinct 422 messages for non-existent emails.
  - `sso/verify.ts:45-115` returns `"User not found."`, `"User does not belong to any team."`, `"No SSO connections found for any team."`, or the internal `teamId` UUID.
  - `lib/recaptcha.ts:5-7` silently returns when reCAPTCHA env vars are unset, leaving auth endpoints unthrottled.
- **Exploit Path:** Unauthenticated attackers enumerate valid user emails and team SSO configurations, trigger email flooding on `forgot-password`/`resend-email-token`/`unlock-account`, or delete another user's verification token via `unlock-account`.
- **Remediation:** Return generic responses on auth lookup endpoints, validate token ownership and expiry before deletion in `unlock-account.ts`, and add server-side rate limiting across all unauthenticated auth routes.

---

### [MEDIUM-10] Link-Based Invitation Signup Sets `emailVerified` Without Checking `allowedDomains`
- **Severity:** Medium
- **Attack Class / CWE:** Authentication / Verification Bypass (CWE-287, CWE-863)
- **Location:** `pages/api/auth/join.ts:59-68, 101-106`
- **Evidence:**
  ```ts
  const user = await createUser({
    name,
    email,
    password: await hashPassword(password),
    emailVerified: invitation ? new Date() : null,
  });
  ```
- **Exploit Path:** For link-based invitations (`invitation.sentViaEmail === false`), `join.ts` never checks `invitation.allowedDomains` and unconditionally marks the attacker-supplied `email` as verified (`new Date()`), bypassing `CONFIRM_EMAIL=true` and invitation domain restrictions.
- **Remediation:** Only auto-verify `emailVerified` when `invitation?.sentViaEmail === true`. For link-based invitations, validate `email` domain against `invitation.allowedDomains` (case-insensitively) and send a standard verification email when `env.confirmEmail` is enabled.

---

### [LOW-01] Committed Realistic `NEXTAUTH_SECRET` Value in `.env.example`
- **Severity:** Low
- **Attack Class / CWE:** Weak Default Secret (CWE-798, CWE-1188)
- **Location:** `.env.example:4`
- **Evidence:** `NEXTAUTH_SECRET=rZTFtfNuSMajLnfFrWT2PZ3lX8WZv7W/Xs2H8hkEY6g=` is a valid 32-byte base64 key rather than a placeholder.
- **Exploit Path:** Operators copying `.env.example` directly into production without rotating `NEXTAUTH_SECRET` share a publicly known signing secret, enabling JWT forgery.
- **Remediation:** Replace with an obvious empty/placeholder string (e.g., `NEXTAUTH_SECRET=`) and fail startup if missing in production.

---

### [LOW-02] CI Workflow Lacks Least-Privilege `permissions` and Uses `npm install`
- **Severity:** Low
- **Attack Class / CWE:** CI/CD Supply-Chain Hardening (CWE-250, CWE-1104)
- **Location:** `.github/workflows/main.yml:14-72`
- **Evidence:** No top-level or job-level `permissions:` block is declared; step uses `npm install` instead of `npm ci`.
- **Exploit Path:** Default workflow token permissions may be broader than necessary, and `npm install` can drift from `package-lock.json` during CI runs.
- **Remediation:** Add `permissions: { contents: read }` and replace `npm install` with `npm ci`.

---

### [LOW-03] Stripe Webhook Hangs on Missing Signature/Secret & Hardcodes `active: true`
- **Severity:** Low
- **Attack Class / CWE:** Error Handling / Business Logic (CWE-755, CWE-840)
- **Location:** `pages/api/webhooks/stripe.ts:35-46, 116-127`
- **Evidence:** Line 42-44 does `if (!sig || !webhookSecret) { return; }` without sending an HTTP status code, has no `req.method !== 'POST'` check, and line 123 sets `active: true` unconditionally on `customer.subscription.created` regardless of `event.data.object.status`.
- **Exploit Path:** Requests missing `stripe-signature` hold server connections open until timeout. Subscriptions created in `incomplete` or `unpaid` states are temporarily marked `active: true`.
- **Remediation:** Return HTTP `400`/`405` cleanly, and compute `active: status === 'active'` in `handleSubscriptionCreated`.

---

### [LOW-04] Case-Sensitive Email Domain Checks & Fail-Open SSO Connection Guard
- **Severity:** Low
- **Attack Class / CWE:** Input Normalization / Guard Bypass (CWE-178, CWE-754)
- **Location:** `lib/email/utils.ts:4-10, 20-22`, `lib/guards/team-sso.ts:29-31, 39-41`
- **Evidence:** `extractEmailDomain` and `isBusinessEmail` do not call `.toLowerCase()`, allowing uppercase domains like `GMAIL.COM` to bypass `freeEmailService.json` and causing inconsistent `allowedDomains` comparisons in `invitations.ts:281-285`. In `lib/guards/team-sso.ts`, `throwIfNoAccessToConnection` silently returns if `!clientId`.
- **Exploit Path:** Users bypass `DISABLE_NON_BUSINESS_EMAIL_SIGNUP=true` by registering with uppercase email domains.
- **Remediation:** Normalize domains via `.trim().toLowerCase()` in `lib/email/utils.ts`, and reject missing `clientID` explicitly on `PATCH`/`DELETE` routes in `lib/guards/team-sso.ts`.

---

## 5. Rejected & Unverified Candidates (Second-Check Pass)

| Candidate | Verdict | Rationale |
| :--- | :--- | :--- |
| SVG Data URI Avatar Upload XSS (`lib/zod/primitives.ts:62-78`) | **Rejected** | Server Zod schema accepts any `data:image/` prefix (bypassing `UploadAvatar.tsx:51` PNG/JPEG check), but the avatar renders inside `<img src={image} />` (`UploadAvatar.tsx:140`), where modern browsers do not execute inline scripts. Keep as a minor allowlist hardening note (`data:image/png;base64,` / `data:image/jpeg;base64,`). |
| Embedded RSA Private Key in `.github/workflows/main.yml` | **Rejected** | Configures the ephemeral `boxyhq/mock-saml:1.3.9` CI test container on `http://localhost:4000`, not a production credential. |
| Missing `throwIfNoTeamAccess` on `PUT /api/teams/[slug]/invitations` | **Rejected** | Intentional design because invited users do not yet belong to the team. Recommend adding an explicit `if (!session?.user?.id)` guard for defense-in-depth rather than relying solely on `middleware.ts`. |
| Prisma SQL Injection in `models/*` | **Rejected** | All inspected database calls use parameterized Prisma ORM methods; no raw SQL concatenation was identified. |
| SSRF via Webhook Endpoint URL (`pages/api/teams/[slug]/webhooks/index.ts:73`) | **Unverified** | `lib/zod/primitives.ts:227-241` allows `http://` and arbitrary hosts (with a `TODO: The endpoint URL must be HTTPS` comment), but outbound delivery is performed by Svix (`SVIX_URL`). Actual SSRF reachability depends on Svix's deployment configuration. |
| Direct Critical CVEs in `stripe@17.7.0`, `svix@1.89.0`, `nodemailer@7.0.11`, `@boxyhq/saml-jackson@26.2.0` | **Rejected** | `nodemailer@7.0.11` patches CVE-2025-14874; `@boxyhq/saml-jackson@26.2.0` patches CVE-2026-33506; no critical core CVEs found for `stripe@17.7.0` or `svix@1.89.0`. |
