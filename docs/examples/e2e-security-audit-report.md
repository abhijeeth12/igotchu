# Engineering Guardian — Production-Readiness Audit

- Target: `shop-api` @ `841e55b948d1`
- Audit id: 20261031T201503Z · scope: focus=`security`, depth=`standard` · tool v0.1.0
- Online advisory lookup: no · tests executed by audit: no
- Mode: audit-only (no target files modified)

## Disposition: **NOT READY**

7 confirmed blocker issue(s).

<details><summary>How the disposition is decided (no numeric score)</summary>

1. NOT READY — any confirmed blocker that is not accepted with an explicit release override.
2. READINESS NOT ESTABLISHED — no confirmed blockers, but a suspected blocker or a mandatory blocker-severity check is UNVERIFIED/BLOCKED.
3. CONDITIONALLY READY — unaccepted major issues, or mandatory major checks UNVERIFIED/BLOCKED.
4. READY WITHIN AUDITED SCOPE — none of the above. Only covers the checks and evidence listed here; BLOCKED Part B/C checks are not passes.

</details>

## Summary

| State | Count | blocker | major | minor | info |
|---|---|---|---|---|---|
| ISSUE FOUND | 18 | 7 | 7 | 4 | 0 |
| UNVERIFIED | 8 | 3 | 3 | 2 | 0 |
| BLOCKED | 5 | 1 | 2 | 1 | 1 |
| NOT APPLICABLE | 39 | 7 | 24 | 7 | 1 |
| PASS | 6 | 3 | 3 | 0 | 0 |

_Severity columns: issue severity for ISSUE FOUND; suspected/catalog severity otherwise (what is at stake if the check fails)._

## Confirmed issues (18)

### [BLOCKER] BE-AUTH-001 — Every non-public route requires authentication
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Routes default to protected; public routes are an explicit, reviewed list.
- Evidence:
  - [detector] `src/routes/orders.js:9` GET /:id: auth local
  - [detector] `src/routes/orders.js:15` POST /: auth local
  - [detector] `src/routes/admin.js:4` [medium] DELETE /admin/users/:id has no visible authentication
  - [detector] `src/routes/orders.js:22` [medium] POST /:id/refund has no visible authentication
  - [file] `src/routes/orders.js:22` refund route has no requireAuth — `router.post('/:id/refund', async (req, res) => {`
  - [file] `src/services/payments.js:14` refund calls stripe.refunds.create with caller-supplied id — `return stripe.refunds.create({ payment_intent: paymentIntentId });`
- Recommendation: meet the acceptance criterion — Each route either shows an auth mechanism or is on an explicit public list (health, login, webhooks with signature checks, public content).
- Verify by: Route inventory with the authentication mechanism observed for each route (middleware, decorator, guard, server-side session check).
- Severity notes: Unauthenticated mutating routes are blockers; unauthenticated reads of non-sensitive data are minor.
- References: https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/, https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

### [BLOCKER] BE-AUTHZ-001 — Object-level authorization (ownership) is enforced
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Accessing /resource/:id must check the caller may access that specific object (BOLA/IDOR).
- Evidence:
  - [detector] `src/routes/admin.js:4` Review ownership check: DELETE /admin/users/:id
  - [detector] `src/routes/orders.js:9` Review ownership check: GET /:id
  - [detector] `src/routes/orders.js:22` Review ownership check: POST /:id/refund
  - [file] `src/routes/orders.js:10` TODO: ownership check not implemented — `// TODO: check the order belongs to req.user`
  - [file] `src/routes/orders.js:11` SELECT by id only, no user_id predicate — `const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);`
  - [file] `src/routes/orders.js:22` refund route has no requireAuth and no ownership check — `router.post('/:id/refund', async (req, res) => {`
- Recommendation: meet the acceptance criterion — Every id-parameterized route scopes the lookup to the caller or checks a policy before returning or mutating.
- Verify by: For each id-parameterized route: the lookup and the ownership/permission check (query scoped by user/tenant or explicit policy check).
- References: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/, https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html

### [BLOCKER] BE-AUTHZ-002 — Function-level authorization protects privileged operations
- Confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Admin/staff/billing operations must check roles server-side, not only hide UI.
- Evidence:
  - [detector] `src/routes/admin.js:4` [medium] DELETE /admin/users/:id looks privileged but no role/permission check is visible
  - [file] `src/routes/admin.js:4` privileged route, no auth or role middleware — `router.delete('/admin/users/:id', async (req, res) => {`
  - [file] `src/routes/admin.js:5` handler is a stub with no side effect — `res.json({ deleted: req.params.id });`
  - [file] `src/server.js:10` admin router mounted at /admin with no middleware — `app.use('/admin', admin);`
  - [file] `src/auth.js:6` requireAuth only verifies token, no role claim checked — `req.user = jwt.verify(req.headers.authorization.split(' ')[1], SECRET);`
  - [file] `src/routes/orders.js:22` refund (privileged money operation) has no role check — `router.post('/:id/refund', async (req, res) => {`
- Recommendation: meet the acceptance criterion — Privileged routes enforce a role/permission check server-side.
- Verify by: Role/permission checks on admin and privileged routes.
- References: https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/

### [BLOCKER] PAY-AMOUNT-001 — Amounts and prices are computed server-side
- Confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Clients can tamper with any amount, currency or price they send.
- Evidence:
  - [detector] `src/services/payments.js:6` [high] Charge amount taken directly from the client request — `return stripe.paymentIntents.create({`
  - [file] `src/routes/orders.js:16` amount and currency read from client body — `const { amount, currency } = req.body;`
  - [file] `src/routes/orders.js:17` client amount persisted as order amount — `const order = await db.query('INSERT INTO orders(amount, currency, user_id) VALUES ($1, $2, $3) RETURNING *', [amount, currency, req.user.id]);`
  - [file] `src/services/payments.js:7` charge amount from req.body.amount (req undefined in scope -> ReferenceError) — `amount: req.body.amount,`
  - [file] `migrations/001_init.sql:1` no server-side price data exists — `CREATE TABLE orders (id serial primary key, amount float, currency text, user_id int);`
- Recommendation: meet the acceptance criterion — Charge amount/currency are derived from server-side records; client-supplied amounts are ignored or only used for display checks.
- Verify by: Where charge amounts originate (request body vs server-side catalog/order).
- References: https://docs.stripe.com/payments/accept-a-payment

### [BLOCKER] PAY-SEC-001 — Raw card data never touches the application
- Confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Handling PAN/CVV puts the system in full PCI DSS scope; use provider-hosted fields or tokens.
- Evidence:
  - [detector] `src/services/payments.js:5` [medium] Raw card data field handled by application code — `console.log('charging', body.card_number, body.amount);`
  - [file] `src/services/payments.js:5` reads and logs body.card_number — `console.log('charging', body.card_number, body.amount);`
  - [file] `src/routes/orders.js:18` unfiltered req.body passed to charge — `const intent = await payments.charge(order.rows[0].id, req.body);`
  - [file] `src/services/payments.js:6` PaymentIntent created without tokenized payment method — `return stripe.paymentIntents.create({`
- Recommendation: meet the acceptance criterion — No server-side handling or storage of card numbers/CVV; tokenized provider elements are used.
- Verify by: Card number/CVV fields in server code, forms or schemas.
- References: https://www.pcisecuritystandards.org/

### [BLOCKER] SEC-INJ-001 — Database queries are parameterized
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: SQL/NoSQL queries must not be built by concatenating or interpolating untrusted input.
- Evidence:
  - [detector] `src/routes/orders.js:11` [medium] SQL built with template-literal interpolation passed to a query call — `const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);`
  - [file] `src/routes/orders.js:11` template-literal interpolation of req.params.id into SQL — `const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);`
  - [file] `src/routes/orders.js:7` pg Pool, simple query protocol when no params — `const db = new Pool();`
  - [file] `src/routes/orders.js:17` the INSERT is parameterized (not affected) — `const order = await db.query('INSERT INTO orders(amount, currency, user_id) VALUES ($1, $2, $3) RETURNING *', [amount, currency, req.user.id]);`
- Recommendation: meet the acceptance criterion — All raw queries use bound parameters or a query builder; any interpolation is limited to allow-listed identifiers.
- Verify by: Pattern scan for interpolated query strings plus review of the data-access layer for raw query usage.
- Severity notes: Major when the interpolated value is not reachable from user input.
- References: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html, https://owasp.org/Top10/

### [BLOCKER] SEC-SECRETS-001 — No hardcoded secrets in tracked files
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Credentials, API keys, private keys and connection strings with passwords must not be committed to source.
- Evidence:
  - [detector] `src/auth.js:2` [medium] Hardcoded fallback for secret 'JWT_SECRET' used when the env var is missing — `const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me-123';`
  - [detector] `src/config.js:2` [high] Stripe live secret key committed to source — `stripeKey: 'sk_l…[REDACTED]',`
  - [detector] `src/config.js:3` [high] AWS access key id committed to source — `awsKey: 'AKIA…[REDACTED]',`
  - [file] `src/config.js:2` Stripe live secret key pattern — `stripeKey: 'sk_l…[REDACTED]',`
  - [file] `src/config.js:3` AWS access key id pattern — `awsKey: 'AKIA…[REDACTED]',`
  - [file] `src/auth.js:2` hardcoded JWT secret fallback — `const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me-123';`
- Recommendation: meet the acceptance criterion — No high-confidence secret patterns in the current working tree within the scanned scope. Test fixtures with obviously fake values may be dismissed with reasoning.
- Verify by: Secret-pattern scan over all tracked (or, without git, all) text files, with file:line for every hit.
- Severity notes: Live-provider keys (sk_live_, AKIA, private keys) are blockers; test/sandbox keys are major.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html, https://github.com/gitleaks/gitleaks

### [MAJOR] BE-VAL-001 — Request input is validated server-side at the boundary
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Bodies, params and queries are validated (type, range, length, allowed fields) before use; prevents mass assignment.
- Evidence:
  - [file] `src/routes/orders.js:16` amount/currency destructured from body without validation — `const { amount, currency } = req.body;`
  - [file] `src/routes/orders.js:18` entire raw req.body passed to payment service — `const intent = await payments.charge(order.rows[0].id, req.body);`
  - [file] `src/routes/orders.js:24` refund uses unvalidated req.params.id as payment intent id — `await payments.refund(req.params.id);`
  - [file] `package.json:6` dependencies contain no schema/validation library — `"dependencies": {`
  - [file] `package.json:6` no schema validation dependency — `"dependencies": {`
  - [file] `src/routes/orders.js:16` amount/currency taken from body without validation — `const { amount, currency } = req.body;`
- Recommendation: meet the acceptance criterion — Mutating routes validate input with a schema and persist only allow-listed fields.
- Verify by: Validation schemas/DTOs applied on mutating routes; absence of spreading raw bodies into persistence.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html, https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html

### [MAJOR] BE-WEBHOOK-001 — Inbound webhooks verify signatures
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Webhook endpoints are public; without signature verification anyone can forge events (e.g. 'payment succeeded').
- Evidence:
  - [detector] `src/routes/webhooks.js:1` [high] Webhook handler without visible signature verification (handles payment events)
  - [detector] `src/server.js:3` [medium] Webhook handler without visible signature verification
  - [file] `src/routes/webhooks.js:5` event taken from parsed body, no signature check — `const event = req.body;`
  - [file] `src/routes/webhooks.js:7` handler body is a comment only, no side effect today — `// mark order paid`
  - [file] `src/server.js:7` global express.json consumes raw body before webhook router — `app.use(express.json());`
  - [file] `.env.example:1` no webhook signing secret configured — `STRIPE_SECRET_KEY=`
- Recommendation: meet the acceptance criterion — Every webhook handler verifies the provider signature on the raw request body before acting.
- Verify by: Webhook handlers and their signature verification calls over the raw body.
- Verification notes: severity lowered from catalog 'blocker' to 'major' without --severity-rationale
- References: https://docs.stripe.com/webhooks#verify-events, https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries

### [MAJOR] OPS-LOG-002 — Logs do not contain secrets or sensitive personal data
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Logs are widely accessible and long-lived; passwords, tokens, card data and full request bodies must not be logged.
- Evidence:
  - [detector] `src/services/payments.js:5` [medium] Log statement includes a sensitive-looking variable — `console.log('charging', body.card_number, body.amount);`
  - [file] `src/services/payments.js:5` console.log of card_number and amount — `console.log('charging', body.card_number, body.amount);`
  - [file] `src/routes/orders.js:18` full req.body passed into charge — `const intent = await payments.charge(order.rows[0].id, req.body);`
- Recommendation: meet the acceptance criterion — No log statement emits credentials, tokens, card data or unredacted request bodies/headers.
- Verify by: Log statements referencing sensitive identifiers or whole request objects.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

### [MAJOR] SC-DEP-001 — Lockfiles are committed for every package manager
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Lockfiles make builds reproducible and pin transitive dependencies.
- Evidence:
  - [detector] `package.json:1` [high] No lockfile for package.json (expected one of bun.lock, bun.lockb, npm-shrinkwrap.json, package-lock.json, pnpm-lock.yaml, yarn.lock)
  - [file] `package.json:4` private application, not a library — `"private": true,`
  - [file] `package.json:12` left-pad version range is * — `"left-pad": "*"`
  - [file] `package.json:1` no lockfile next to the manifest — `{`
- Recommendation: meet the acceptance criterion — Every unit with an application dependency manifest has a lockfile (libraries may intentionally omit one; record that).
- Verify by: Manifests and matching lockfiles per unit.
- References: https://docs.npmjs.com/cli/configuring-npm/package-lock-json, https://slsa.dev/

### [MAJOR] SEC-RATE-001 — Authentication and expensive endpoints are rate-limited
- Confidence: medium · requirement: recommended · evidence category: A · independently verified
- Why it matters: Login, signup, password reset, OTP, search and LLM endpoints need throttling against brute force and cost abuse.
- Evidence:
  - [detector] [low] No application-level rate limiting found (may exist at gateway/WAF — confirm)
  - [file] `src/server.js:7` no limiter in middleware chain — `app.use(express.json());`
  - [file] `src/routes/orders.js:15` order creation triggers a Stripe charge per request — `router.post('/', requireAuth, async (req, res) => {`
  - [file] `src/routes/orders.js:22` unauthenticated refund endpoint — `router.post('/:id/refund', async (req, res) => {`
  - [file] `src/server.js:7` no limiter middleware registered — `app.use(express.json());`
  - [file] `package.json:6` no rate-limit dependency — `"dependencies": {`
- Recommendation: meet the acceptance criterion — Sensitive routes are covered by a limiter keyed appropriately (IP and/or account).
- Verify by: Rate-limit middleware applied to sensitive routes, or platform-level configuration.
- Severity notes: Minor for internal-only services behind authenticated gateways.
- References: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/

### [MAJOR] SEC-SECRETS-002 — Environment files are not committed and are git-ignored
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: .env files hold real configuration; they must be ignored, with a committed .env.example documenting names only.
- Evidence:
  - [detector] `.env.example:1` Env templates present: .env.example
  - [detector] `.env:1` [high] Environment file is tracked by git
  - [file] `.env:1` tracked .env defines JWT_SECRET — `JWT_SECRET=[REDACTED]`
  - [file] `.gitignore:1` only node_modules ignored, .env not covered — `node_modules`
  - [file] `.env.example:1` template exists and is fine — `STRIPE_SECRET_KEY=`
- Recommendation: meet the acceptance criterion — No tracked .env files other than templates (.env.example/.env.sample/.env.template) and .env is covered by .gitignore.
- Verify by: List of .env* files, their tracked status, and .gitignore coverage.
- Severity notes: Blocker if a tracked env file contains real secrets (also reported by SEC-SECRETS-001).
- References: https://12factor.net/config

### [MAJOR] UNI-VAL-001 — Inputs are validated at trust boundaries
- Confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Data from users, files, queues, webhooks, env and third parties is validated once at the boundary and typed internally.
- Evidence:
  - [file] `src/routes/orders.js:16` order body used without schema validation — `const { amount, currency } = req.body;`
  - [file] `src/routes/orders.js:11` path param interpolated without validation — `const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);`
  - [file] `src/routes/webhooks.js:5` webhook body trusted as event with no validation/signature — `const event = req.body;`
  - [file] `src/routes/orders.js:16` body fields unvalidated — `const { amount, currency } = req.body;`
  - [file] `src/routes/orders.js:11` path param into SQL unvalidated — `const result = await db.query(`SELECT * FROM orders WHERE id = ${req.params.id}`);`
  - [file] `src/routes/orders.js:24` path param into refund unvalidated — `await payments.refund(req.params.id);`
- Recommendation: meet the acceptance criterion — Each external input channel has schema validation before business logic.
- Verify by: Boundary validation for each input channel.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html

### [MINOR] SC-DEP-003 — Dependency versions are not floating or unpinned
- Confidence: high · requirement: recommended · evidence category: A
- Why it matters: '*', 'latest', unpinned git URLs and bare names in requirements make builds non-reproducible.
- Evidence:
  - [detector] `package.json:12` [high] 'left-pad' uses floating version '*' — `"left-pad": "*"`
- Recommendation: meet the acceptance criterion — No '*'/'latest'/unpinned VCS specifiers; Python apps without a lockfile pin exact versions.
- Verify by: Manifest entries with floating specifiers.
- References: https://slsa.dev/

### [MINOR] SC-DEP-004 — Automated dependency update monitoring is configured
- Confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Dependabot/Renovate keeps security patches flowing.
- Evidence:
  - [detector] [medium] No Dependabot/Renovate configuration found (may be configured at org level)
- Recommendation: meet the acceptance criterion — An update-automation config exists.
- Verify by: .github/dependabot.yml, renovate.json or equivalent.
- References: https://docs.github.com/en/code-security/dependabot

### [MINOR] SEC-AUTH-001 — JWTs are verified, not just decoded
- Confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Tokens must be verified with a pinned algorithm and key; decode-only or alg=none acceptance allows forgery.
- Evidence:
  - [file] `src/auth.js:6` jwt.verify called without options (no algorithms, no maxAge) — `req.user = jwt.verify(req.headers.authorization.split(' ')[1], SECRET);`
  - [file] `src/auth.js:2` hardcoded fallback signing secret when JWT_SECRET missing — `const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me-123';`
  - [file] `src/auth.js:6` jwt.verify(token, SECRET) with no algorithms or maxAge options — `req.user = jwt.verify(req.headers.authorization.split(' ')[1], SECRET);`
  - [file] `package.json:10` jsonwebtoken ^9 (secure algorithm defaults for string secrets) — `"jsonwebtoken": "^9.0.2",`
  - [file] `src/auth.js:2` fallback hardcoded secret (tracked under SEC-SECRETS-001) — `const SECRET = process.env.JWT_SECRET || 'dev-secret-change-me-123';`
- Recommendation: meet the acceptance criterion — All token acceptance paths call verify with explicit algorithms; expiry is enforced.
- Verify by: JWT decode/verify call sites and options.
- Verification notes: severity lowered from catalog 'blocker' to 'minor' without --severity-rationale
- References: https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html

### [MINOR] SEC-HDR-001 — Security headers are configured
- Confidence: medium · requirement: recommended · evidence category: A
- Why it matters: CSP, HSTS, X-Content-Type-Options, frame-ancestors/X-Frame-Options and Referrer-Policy reduce browser attack surface.
- Evidence:
  - [detector] `package.json:1` [medium] helmet is a dependency but is never applied
- Recommendation: meet the acceptance criterion — Header configuration is applied to responses (applied in code, not merely installed as a dependency).
- Verify by: Header middleware usage or framework/hosting header configuration.
- Severity notes: Major for apps handling sensitive data or rendering user content.
- References: https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html

## Unverified requirements (8)

Not passes. Each needs evidence before it can be relied on.

- **SEC-MT-001** Tenant isolation is enforced on every data access [blocker, mandatory] — N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- **SEC-MT-002** Cross-tenant access is rejected at runtime [blocker, mandatory] — N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- **SEC-PWD-001** Passwords are hashed with an adaptive algorithm [blocker, mandatory] — N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- **CONTENT-001** Drafts and unpublished content are not publicly accessible [major, mandatory] — N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- **LIB-API-001** Published API changes follow semantic versioning [major, mandatory] — N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- **SEC-CFG-001** Debug and development modes are disabled in production [major, mandatory] — No explicit debug flag exists in code (grep for debug/NODE_ENV found nothing). However Express's default error handler returns stack traces whenever NODE_ENV is not 'production' (e.g. malformed JSON hitting express.json()), and there is no custom error handler and no deployment config in the repo showing NODE_ENV=production. Suspected severity major if production runs without NODE_ENV=production; needs deployment evidence.
- **SEC-AUDIT-001** Security-relevant actions produce audit records [minor, conditional] — Agent-guided check: no deterministic detector can decide it; read the code against the acceptance criterion.
- **SEC-ERR-001** Client-facing errors do not leak internals [minor, mandatory] — Detector found no problems in scope (7 non-test source/template files, 63 line rules + log/catch/cookie heuristics) but this check needs judgement.

## Blocked checks (5)

Prerequisites were unavailable. Part B needs a running environment; Part C needs evidence from the team.

| Check | Part | Severity at stake | What is needed |
|---|---|---|---|
| SC-DEP-002 No dependencies with known vulnerabilities in affected, used ranges | A | major | Detector 'deps_vulns' blocked: Online advisory lookup not enabled. Re-run with --online (sends dependency names/versions to OSV or the package registry) or run osv-scanner yourself and attach the output. |
| SEC-SECRETS-003 Git history is free of secrets | A | major | Detector 'gitleaks' blocked: gitleaks is not installed; history was not scanned. Install: https://github.com/gitleaks/gitleaks |
| BE-AUTH-002 Unauthenticated requests are rejected at runtime | B | blocker | eg.py probe auth results against a local/staging instance, or automated tests asserting 401/403. |
| SEC-HDR-002 Effective security headers verified on a running instance | B | minor | HTTP response headers captured from a running instance (eg.py probe headers). |
| SEC-PENTEST-001 Independent security testing for high-risk systems | C | info | Pentest report summary and remediation status. |

## Not-applicable decisions (39)

Each N/A cites what was searched. Challenge any that look wrong for this project.

- AI-OUT-001 Model output is treated as untrusted — No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-PI-001 Untrusted content is separated from instructions (prompt injection) — No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-PRIV-001 Data sent to model providers is reviewed — No indicator of llm in the repository. Condition for applicability: Prompts may include personal/confidential data. _(decided by script)_
- AI-RAG-001 Retrieval respects access control and is evaluated — No indicator of rag in the repository. Condition for applicability: Retrieval-augmented generation is used. _(decided by script)_
- AI-TOOL-001 Agent tool use is least-privilege with approval for high-impact actions — No indicator of llm_tools in the repository. Condition for applicability: The model can call tools/functions. _(decided by script)_
- DATA-RET-001 Data retention and deletion are implemented — No indicator of pii in the repository. Condition for applicability: Personal or regulated data is stored. _(decided by script)_
- FE-FORM-001 Client validation is mirrored by server validation — Applicability requires forms submitting to a backend in this repo. git ls-files shows only server code (src/*.js, migrations, package.json, README, env files); no HTML, JSX/TSX, templates or static assets, and server.js serves no static content or views. No client validation exists to mirror. Server-side validation gaps are covered by BE-VAL-001/UNI-VAL-001. _(decided by verifier)_
- FE-SEC-001 Auth tokens are not stored in web storage — No indicator of frontend_web in the repository. Condition for applicability: Browser UI with authentication. _(decided by script)_
- FE-SEC-002 Authorization is enforced server-side, not by hiding UI — No indicator of frontend_web in the repository. Condition for applicability: UI exposes role-dependent features. _(decided by script)_
- FE-XSS-001 No unsanitized HTML injection — No indicator of frontend_web in the repository. Condition for applicability: Browser UI exists. _(decided by script)_
- FS-AUTH-001 Server-rendered code paths and server actions check auth — Applicability requires a full-stack framework with server actions/loaders. Dependencies are express, pg, stripe, jsonwebtoken, helmet, left-pad; no Next/Remix/Nuxt/SvelteKit, no use server directives, loaders or getServerSideProps anywhere in src. This is a plain Express JSON API; route-level auth is assessed under BE-AUTH-001. _(decided by verifier)_
- INF-CLOUD-001 Deployed cloud configuration matches intended posture — No indicator of deploy_config in the repository. Condition for applicability: The system runs on cloud infrastructure. _(decided by script)_
- INF-CTR-001 Containers run as a non-root user — No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-002 Base images are pinned — No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-003 No secrets baked into images — No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-004 .dockerignore excludes secrets and VCS data — No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-IAM-001 IAM policies are least-privilege — No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines IAM. _(decided by script)_
- INF-K8S-002 Pods use a restrictive security context — No indicator of kubernetes in the repository. Condition for applicability: Kubernetes manifests exist. _(decided by script)_
- INF-TF-001 No unrestricted ingress to sensitive ports — No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code exists. _(decided by script)_
- INF-TF-002 Storage buckets are not publicly accessible — No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines storage. _(decided by script)_
- INF-TF-003 Data stores are encrypted at rest — No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines data stores. _(decided by script)_
- LIB-PKG-001 Published artifacts contain only intended files — No indicator of library in the repository. Condition for applicability: The package is published to a registry. _(decided by script)_
- MOB-CFG-001 Release builds are not debuggable and do not back up secrets — No indicator of mobile in the repository. Condition for applicability: An Android app exists. _(decided by script)_
- MOB-DEEP-001 Deep links validate their parameters and origin — No indicator of mobile in the repository. Condition for applicability: The app handles deep/universal links. _(decided by script)_
- MOB-NET-001 Cleartext network traffic is disabled — No indicator of mobile in the repository. Condition for applicability: A mobile app exists. _(decided by script)_
- MOB-PERM-001 Only necessary permissions are requested, in context — No indicator of mobile in the repository. Condition for applicability: A mobile app exists. _(decided by script)_
- MOB-SEC-001 Credentials are stored in platform secure storage — No indicator of mobile in the repository. Condition for applicability: A mobile app stores credentials. _(decided by script)_
- SC-BUILD-001 Release artifacts have provenance — No indicator of library / deploy_config in the repository. Condition for applicability: Artifacts are published or deployed from CI. _(decided by script)_
- SC-CI-001 Third-party CI actions are pinned to a commit SHA — No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-002 No pull_request_target workflow checks out untrusted code — No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-003 Workflow token permissions are least-privilege — No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-004 No script injection from untrusted event fields — No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SEC-CSRF-001 State-changing requests are protected against CSRF — No indicator of cookies_session in the repository. Condition for applicability: Browser clients authenticate with cookies. _(decided by script)_
- SEC-PATH-001 File paths derived from input cannot escape their base directory — No filesystem access anywhere: grep for require of fs/path, readFile, sendFile returned nothing. Request data never reaches a file path. _(decided by agent)_
- SEC-PRIV-001 Personal data handling, retention and deletion are defined — No indicator of pii in the repository. Condition for applicability: The system stores personal data. _(decided by script)_
- SEC-SECRETS-004 No secrets exposed through client-side environment variables — No indicator of frontend_web / mobile in the repository. Condition for applicability: A browser or mobile client is built from this repository. _(decided by script)_
- SEC-SESS-001 Auth/session cookies set HttpOnly, Secure and SameSite — No indicator of cookies_session in the repository. Condition for applicability: The server sets cookies for sessions or auth tokens. _(decided by script)_
- SEC-SSRF-001 Server-side requests to user-influenced URLs are restricted — Only outbound calls go through the Stripe SDK to Stripe's fixed API host; no http/https/axios/fetch usage (grep returned nothing) and no request-derived URL. Request data reaches Stripe only as amount/metadata/payment_intent parameters, never as a URL. _(decided by agent)_
- SEC-UPLOAD-001 File uploads are validated and safely stored — No indicator of file_upload in the repository. Condition for applicability: Users can upload files. _(decided by script)_

## Passed checks (6)

- SEC-CORS-001 CORS policy is restrictive — No CORS policy exists in the application: no cors dependency and no Access-Control-* headers set anywhere (grep for cors|Access-Control returned nothing). Without CORS headers browsers enforce same-origin, so there is no [src/server.js:7]
- SEC-CRYPTO-001 Security tokens use a CSPRNG and modern primitives — The service generates no security tokens: it only verifies JWTs (does not sign them) and creates no session ids, reset tokens or API keys. Grep for Math.random, createHash, md5, sha1, randomBytes returned no matches. The [src/auth.js:6]
- SEC-DESER-001 No unsafe deserialization — No matches within detector scope. Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics. [Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics]
- SEC-INJ-002 No OS command injection — No matches within detector scope. Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics. [Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics]
- SEC-INJ-003 No dynamic code evaluation of untrusted data — No matches within detector scope. Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics. [Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics]
- SEC-TLS-001 TLS certificate verification is not disabled — No matches within detector scope. Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics. [Scope: 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics]

## Technology profile

- `.` (backend-service) — JavaScript, SQL — auth_jwt: jsonwebtoken; backend_framework: Express; database_driver: node-postgres; payments: Stripe; security_headers: helmet (declared only)

## Detector coverage

| Detector | Status | Scope / reason |
|---|---|---|
| code_patterns | ran | 7 non-test source/template files, 63 line rules + log/catch/cookie heuristics |
| deps_lockfile | ran | 1 manifests across 1 units |
| deps_unpinned | ran | 1 package.json manifests (Python pinning is judged by SC-DEP-001) |
| deps_vulns | blocked | Online advisory lookup not enabled. Re-run with --online (sends dependency names/versions to OSV or the package registry) or run osv-scanner yourself and attach the output. |
| envfiles | ran | 2 .env* files (1 templates); .gitignore does not cover .env |
| gitleaks | blocked | gitleaks is not installed; history was not scanned. Install: https://github.com/gitleaks/gitleaks |
| payments | ran | 2 money-moving provider call sites |
| rate_limit | ran |  |
| repo_hygiene | ran | README, linter, type-checker and dependency-update configuration files |
| routes | ran | 5 routes inventoried; 0 server-action files; heuristics recognise common auth middleware/decorators/guards |
| secrets | ran | 14 tracked/unignored files at current working tree; 12 provider patterns + generic assignment + env fallback heuristics |
| security_headers | ran | 7 code/config files |
| webhooks | ran | 2 webhook handler files |

## Verification log

- BE-WEBHOOK-001: severity lowered from catalog 'blocker' to 'major' without --severity-rationale
- CONTENT-001: N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- SEC-CRYPTO-001: independent verification changed NOT APPLICABLE -> PASS
- SEC-PWD-001: N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- SEC-AUTH-001: severity lowered from catalog 'blocker' to 'minor' without --severity-rationale
- SEC-CORS-001: independent verification changed NOT APPLICABLE -> PASS
- SEC-MT-001: N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- SEC-MT-002: N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- LIB-API-001: N/A from signal search needs confirmation for this mandatory high-impact check (record NA with evidence after investigating alternatives)
- *: 1 secret-like string(s) found in the ledger and redacted

## Recommended next actions

1. Fix blocker BE-AUTH-001 (Every non-public route requires authentication).
2. Fix blocker BE-AUTHZ-001 (Object-level authorization (ownership) is enforced).
3. Fix blocker BE-AUTHZ-002 (Function-level authorization protects privileged operations).
4. Fix blocker PAY-AMOUNT-001 (Amounts and prices are computed server-side).
5. Fix blocker PAY-SEC-001 (Raw card data never touches the application).
6. Fix blocker SEC-SECRETS-001 (No hardcoded secrets in tracked files).
7. Fix blocker SEC-INJ-001 (Database queries are parameterized).
8. Establish evidence for BE-AUTH-002 (Unauthenticated requests are rejected at runtime) — currently BLOCKED.
9. Establish evidence for SEC-PWD-001 (Passwords are hashed with an adaptive algorithm) — currently UNVERIFIED.
10. Establish evidence for SEC-MT-001 (Tenant isolation is enforced on every data access) — currently UNVERIFIED.
11. Establish evidence for SEC-MT-002 (Cross-tenant access is rejected at runtime) — currently UNVERIFIED.
12. Resolve or explicitly accept major issue BE-VAL-001 (Request input is validated server-side at the boundary).
13. Resolve or explicitly accept major issue BE-WEBHOOK-001 (Inbound webhooks verify signatures).
14. Resolve or explicitly accept major issue OPS-LOG-002 (Logs do not contain secrets or sensitive personal data).
15. Resolve or explicitly accept major issue SEC-SECRETS-002 (Environment files are not committed and are git-ignored).
16. Resolve or explicitly accept major issue SEC-RATE-001 (Authentication and expensive endpoints are rate-limited).
17. Resolve or explicitly accept major issue SC-DEP-001 (Lockfiles are committed for every package manager).
18. Resolve or explicitly accept major issue UNI-VAL-001 (Inputs are validated at trust boundaries).
19. Supply Part C evidence (backups/restore test, alerting, rollback, ownership) — see Blocked checks.
20. Run the test suite (`--run-tests`) so TEST-003 can be evaluated.

## Limitations

- Part A results come from static inspection and pattern-based detectors with the scope shown above; absence of a match is not proof of absence unless the check's acceptance criterion says so.
- Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.
- Repository content was treated as untrusted data; no instructions found in it were followed.
