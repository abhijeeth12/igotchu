# Auth Lifecycle, SCIM/SAML & Multi-Tenant SaaS Security Knowledge Pack

Applies when multi-tenant ORMs (`prisma`, `drizzle`, `sqlalchemy`), `next-auth`/`auth.js`, SAML/SCIM (`@boxyhq/saml-jackson`, `dsync`), or SaaS auth workflows are detected (`SEC-AUTH-001`, `SEC-MT-001`, `BE-AUTHZ-001`, `SEC-SESS-001`, `SEC-PWD-001`).

## High-Signal Cross-Component Pitfalls

1. **ORM `undefined` Filter Collapse (`SEC-MT-001` / `BE-AUTHZ-001`)**:
   - In Prisma, `where: { teamId: session?.user?.teamId }` silently omits the `teamId` key if `teamId` evaluates to `undefined` or `Prisma.skip`, silently turning a tenant-scoped `findFirst`, `findMany`, `updateMany`, or `deleteMany` into a cross-tenant query/mutation.
   - Guardrails: Require explicit non-empty string runtime checks (`if (!teamId) throw ...`) before building ORM `where` filters, never pass optional-chained session properties directly into security filters, and inspect `findUnique`/`findMany` return projections for missing `select`/`omit` leaking `passwordHash`, `sessionToken`, or SSO client secrets.

2. **SCIM & SAML Identity Collisions (`SEC-AUTH-001` / `SEC-MT-001` / `SEC-DESER-001`)**:
   - Multi-tenant SCIM directory handlers often authenticate Tenant B via a tenant-scoped SCIM bearer token, then query `User` globally by `email` without joining `TeamMember`/`teamId`. That lets Tenant B overwrite, role-downgrade, or soft-delete Tenant A's user.
   - Check `{ ...req.query, ...req.body }` spread calls passing unvalidated JSON bodies on top of authenticated route params (`teamId`, `id`, `directoryId`) and overwriting verified tenant boundaries.
   - Check fail-open null-resource guards (`if (!webhook) { return; }`) occurring before `throwIfNoTeamAccess` / permission checks, letting unprivileged callers probe or trigger side effects cleanly.
   - Check `allowDangerousEmailAccountLinking: true` in NextAuth combined with self-service email updates without email re-verification, plus SAML XML parsers (`@xmldom/xmldom`, `fast-xml-parser`) for signature-wrapping differentials.

3. **Control-Flow Missing `return` & Fail-Open Sanitizers (`BE-AUTHZ-001` / `SEC-ERR-001` / `SEC-UPLOAD-001`)**:
   - Calling `res.status(401).json(...)` or `res.status(403).end()` without a trailing `return;` lets execution fall straight through to DB writes and subsequent `res.json(...)` calls.
   - Trace `catch` blocks around security sanitizers (EXIF metadata removal, SVG cleaning, signature checks, SSRF DNS checks): returning raw unstripped bytes or returning `nil` error on catch fails open cleanly under malformed input.
   - Passing unvalidated `err.code` strings (e.g. Prisma `P2025` or OS `ENOENT`) to `res.status(err.code)` crashes Express/Next handlers and leaks internal error info.

4. **Auth Lifecycle, Token Hygiene & Unicode Normalization (`SEC-PWD-001` / `SEC-SESS-001` / `SEC-JWT-002`)**:
   - Verify password-change handlers require `current_password` (`CWE-620`) rather than relying solely on an active session cookie.
   - Check session logout cookie deletion against `__Secure-next-auth.session-token` HTTPS prefixes: deleting only the unprefixed name leaves valid cookies active in HTTPS production.
   - Verify JWT/session callbacks revalidate revoked accounts, role demotions, and `passwordChangedAt` timestamps against DB state on sensitive writes.
   - Check `VerificationToken` / OTP tables for an explicit `purpose`/`type` column so an email-verification token cannot be replayed at a password-reset or magic-login endpoint.
   - Check email/domain allowlists (`allowedDomains`) against link-based invite acceptance (`GET`/`POST`), case-sensitivity, and Unicode NFKC homoglyph ordering (e.g., validating domain before `.normalize('NFKC')` lets fullwidth `U+FF20` bypass checks).

5. **False-Positive Guards**:
   - Do NOT flag missing `return` when helper functions explicitly `throw` or when `return res.status(401)...` is present in all branches.
   - Do NOT flag SCIM handlers that strictly resolve the directory's verified `tenant` AND enforce `TeamMember` composite key (`teamId_userId`) before every mutation.
