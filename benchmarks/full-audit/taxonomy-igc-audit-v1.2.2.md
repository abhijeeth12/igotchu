# Igotchu Production-Readiness Audit

- Target: `<isolated-repo>/taxonomy` @ `298a8857c712` (uncommitted changes present)
- Research coverage: 7 recorded research entries + 24 local RAG patterns
- Audit id: 20261223T091903Z · scope: focus=`all`, depth=`standard` · tool v1.2.2
- Online advisory lookup: yes · tests executed by audit: no
- Mode: audit-only (no target files modified)

## Disposition: **NOT READY**

5 confirmed blocker issue(s); 18 high-impact issue(s); 36 production-readiness improvement(s) identified.

<details><summary>How the disposition is decided (no numeric score)</summary>

1. NOT READY: any confirmed blocker that is not accepted with an explicit release override.
2. READINESS NOT ESTABLISHED: no confirmed blockers, but a suspected blocker or a mandatory blocker-severity check is UNVERIFIED/BLOCKED.
3. CONDITIONALLY READY: unaccepted high-impact major issues, or mandatory major checks UNVERIFIED/BLOCKED.
4. READY WITHIN AUDITED SCOPE: no unaccepted blocker/high-impact issues; remaining improvements and partially verified dimensions are reported explicitly.

</details>


## Readiness by Dimension

| Dimension | Status | Critical | High-Impact | Improvements | Passed | Unverified/Blocked |
|---|---|---|---|---|---|---|
| Security & Safety | Critical Issues | 3 | 4 | 7 | 26 | 6 |
| Reliability & Data | Critical Issues | 2 | 7 | 6 | 5 | 5 |
| Architecture, Scalability & Performance | High-Impact Issues | 0 | 2 | 1 | 5 | 2 |
| Frontend & UX | High-Impact Issues | 0 | 2 | 4 | 2 | 1 |
| SEO & Discoverability | High-Impact Issues | 0 | 1 | 8 | 9 | 5 |
| Testing, Maintainability & Operations | High-Impact Issues | 0 | 2 | 11 | 5 | 4 |

_Not applicable dimensions: AI & ML (all N/A)._

## Summary

| State | Count | blocker | major | minor | info |
|---|---|---|---|---|---|
| ISSUE FOUND | 64 | 6 | 19 | 38 | 1 |
| UNVERIFIED | 4 | 0 | 0 | 2 | 2 |
| BLOCKED | 19 | 2 | 6 | 9 | 2 |
| NOT APPLICABLE | 79 | 14 | 43 | 20 | 2 |
| PASS | 52 | 13 | 19 | 19 | 1 |

_Severity columns: issue severity for ISSUE FOUND; suspected/catalog severity otherwise (what is at stake if the check fails)._

## SEO & Indexability Snapshot

| Area | Observed State |
|---|---|
| Site Archetype & Rendering | `hybrid_saas` / `ssr_ssg` (9 public, 4 private route template(s)) |
| Robots & Critical Assets | PASS (`SEO-CRAWL-001`), assets: PASS (`SEO-CRAWL-003`) |
| Sitemap Generation | ISSUE FOUND (minor) (`SEO-CRAWL-002`) |
| Metadata & Canonicals | Metadata: ISSUE FOUND (minor) (`SEO-META-001`), Canonicals: ISSUE FOUND (minor) (`SEO-CANON-001`), URLs: PASS (`SEO-URL-001`) |
| Indexation Hygiene | ISSUE FOUND (minor) (`SEO-INDEX-001`) |
| Runtime Verification | HTTP probe (`SEO-B-001`): BLOCKED, Browser DOM/CWV (`SEO-B-002`): BLOCKED |

_Snapshot scope & limits: No single numeric SEO score is computed; readiness follows evidence-gated Dimension Readiness. Static checks inspect templates/configs in source; live HTTP responses require igc.py probe seo (SEO-B-001), post-JS DOM / CWV lab parity requires optional Playwright/Lighthouse (SEO-B-002), and Google Search Console coverage / real-user CrUX field telemetry remain Part C evidence._

## Confirmed issues (23)

_Root-cause grouping consolidated 64 catalog findings into 60 distinct root causes across all issue tiers._

### 1. Critical Issues (Security, Reliability, Data-Integrity & Operational Blockers)

#### [BLOCKER] BE-AUTH-001: Every non-public route requires authentication
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Routes default to protected; public routes are an explicit, reviewed list.
- Location: `app/api/posts/[postId]/route.ts:83`, `app/api/posts/[postId]/route.ts:87`, `app/api/posts/[postId]/route.ts:23`, `app/api/posts/[postId]/route.ts:53`, `app/api/posts/[postId]/route.ts:82`
- Finding & practical impact: App/api/posts/[postId]/route.ts DELETE and PATCH rely on verifyCurrentUserHasAccessToPost, which passes authorId: session?.user.id directly to Prisma db.post.count without checking if session is null; Prisma ignores undefined where filters, so unauthenticated requests succeed for any existing postId.
- Related checks (shared root cause): FS-AUTH-001 (Server-rendered code paths and server actions check auth)
- Evidence:
  - [file] `app/api/posts/[postId]/route.ts:83` verifyCurrentUserHasAccessToPost omits null-session check : `async function verifyCurrentUserHasAccessToPost(postId: string) {`
  - [file] `app/api/posts/[postId]/route.ts:87` authorId: session?.user.id passes undefined to Prisma where clause : `id: postId,`
  - [file] `app/api/posts/[postId]/route.ts:23` DELETE relies solely on verifyCurrentUserHasAccessToPost : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:53` PATCH relies solely on verifyCurrentUserHasAccessToPost : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:82` verifyCurrentUserHasAccessToPost omits null session check
  - [file] `app/api/posts/[postId]/route.ts:28` unauthenticated DELETE reachable : `await db.post.delete({`
- Recommendation: meet the acceptance criterion: Each route either shows an auth mechanism or is on an explicit public list (health, login, webhooks with signature checks, public content).
- Verify by: Route inventory with the authentication mechanism observed for each route (middleware, decorator, guard, server-side session check).
- Severity notes: Unauthenticated mutating routes are blockers; unauthenticated reads of non-sensitive data are minor.
- References: https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/, https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

#### [BLOCKER] BE-AUTHZ-001: Object-level authorization (ownership) is enforced
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Accessing /resource/:id must check the caller may access that specific object (BOLA/IDOR).
- Location: `app/api/posts/[postId]/route.ts:87`, `app/api/posts/[postId]/route.ts:28`, `app/api/posts/[postId]/route.ts:63`, `app/api/users/[userId]/route.ts:24`, `app/api/posts/[postId]/route.ts:84`
- Finding & practical impact: Object-level ownership check in verifyCurrentUserHasAccessToPost fails open when session is null because Prisma strips authorId: undefined from the where clause, returning count > 0 for any existing postId and enabling unauthenticated cross-user DELETE/PATCH.
- Evidence:
  - [file] `app/api/posts/[postId]/route.ts:87` authorId: session?.user.id fails open when unauthenticated : `id: postId,`
  - [file] `app/api/posts/[postId]/route.ts:28` db.post.delete filters only by id without authorId : `await db.post.delete({`
  - [file] `app/api/posts/[postId]/route.ts:63` db.post.update filters only by id without authorId : `await db.post.update({`
  - [file] `app/api/users/[userId]/route.ts:24` PATCH /api/users/[userId] enforces params.userId === session.user.id : `if (!session?.user || params.userId !== session?.user.id) {`
  - [file] `app/api/posts/[postId]/route.ts:84` session may be null : `const session = await getServerSession(authOptions)`
  - [file] `app/api/posts/[postId]/route.ts:88` authorId: session?.user.id evaluates to undefined : `authorId: session?.user.id,`
- Recommendation: meet the acceptance criterion: Every id-parameterized route scopes the lookup to the caller or checks a policy before returning or mutating.
- Verify by: For each id-parameterized route: the lookup and the ownership/permission check (query scoped by user/tenant or explicit policy check).
- References: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/, https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html

#### [BLOCKER] FE-SEC-002: Authorization is enforced server-side, not by hiding UI
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Hidden buttons and client route guards are UX, not security.
- Location: `app/api/posts/[postId]/route.ts:86`, `app/api/posts/[postId]/route.ts:23`, `app/api/posts/[postId]/route.ts:53`
- Finding & practical impact: While dashboard/editor UI routes check auth via middleware and getCurrentUser(), the server-side DELETE/PATCH API helper verifyCurrentUserHasAccessToPost fails open when session is null because Prisma ignores authorId: undefined, breaking server-side authorization.
- Evidence:
  - [file] `app/api/posts/[postId]/route.ts:86` verifyCurrentUserHasAccessToPost passes authorId: session?.user.id (undefined when unauthenticated) to db.post.count : `where: {`
  - [file] `app/api/posts/[postId]/route.ts:23` DELETE relies solely on verifyCurrentUserHasAccessToPost before deleting post : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:53` PATCH relies solely on verifyCurrentUserHasAccessToPost before updating post : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:23` DELETE relies on broken helper : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:53` PATCH relies on broken helper : `if (!(await verifyCurrentUserHasAccessToPost(params.postId))) {`
  - [file] `app/api/posts/[postId]/route.ts:86` authorId undefined when unauthenticated : `where: {`
- Recommendation: meet the acceptance criterion: Every client-gated action has a matching server-side check (see BE-AUTHZ-*).
- Verify by: Client guards paired with server checks for the same operations.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

#### [BLOCKER] PAY-IDEMP-001: Payment provider writes use idempotency keys
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Retries of create-charge/refund calls without idempotency keys can double-charge or double-refund.
- Location: `app/api/users/stripe/route.ts:35`, `app/api/users/stripe/route.ts:25`
- Finding & practical impact: Verified: neither stripe.checkout.sessions.create nor stripe.billingPortal.sessions.create passes an idempotencyKey option; retries on the GET route can create duplicate Checkout/Portal sessions.
- Evidence:
  - [detector] `app/api/users/stripe/route.ts:35` [medium] Money-moving provider call without an idempotency key : `const stripeSession = await stripe.checkout.sessions.create({`
  - [file] `app/api/users/stripe/route.ts:25` billingPortal.sessions.create called without idempotencyKey : `const stripeSession = await stripe.billingPortal.sessions.create({`
  - [file] `app/api/users/stripe/route.ts:35` checkout.sessions.create called without idempotencyKey : `const stripeSession = await stripe.checkout.sessions.create({`
- Recommendation: meet the acceptance criterion: Every money-moving provider call passes an idempotency key derived from a stable business identifier (not a fresh random value per retry).
- Verify by: Provider create/refund call sites and their idempotency key derivation.
- References: https://docs.stripe.com/api/idempotent_requests

#### [BLOCKER] PAY-STATE-001: Payment lifecycle is an explicit, persisted state machine
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Pending, authorized, captured, failed, refunded and disputed states with guarded transitions prevent fulfilment of unpaid orders.
- Location: `app/api/webhooks/stripe/route.ts:15`, `prisma/schema.prisma:58`, `app/api/webhooks/stripe/route.ts:26`, `app/api/webhooks/stripe/route.ts:50`
- Finding & practical impact: Verified: User model stores only raw Stripe IDs and period end with no subscription status or event log table; webhook handler mutates user state on checkout.session.completed and invoice.payment_succeeded without payment_status checks, event deduplication, transition validation, or stale-event ordering guards.
- Evidence:
  - [detector] `app/api/webhooks/stripe/route.ts:15` [medium] Checkout webhook handles checkout.session.completed without payment_status or async_payment_succeeded check
  - [file] `prisma/schema.prisma:58` no payment/subscription status or webhook event table : `stripeCustomerId       String?   @unique @map(name: "stripe_customer_id")`
  - [file] `app/api/webhooks/stripe/route.ts:26` checkout.session.completed updates user without payment_status or idempotency check : `if (event.type === "checkout.session.completed") {`
  - [file] `app/api/webhooks/stripe/route.ts:50` invoice.payment_succeeded overwrites period end without ordering check : `if (event.type === "invoice.payment_succeeded") {`
- Recommendation: meet the acceptance criterion: Fulfilment happens only on verified success events; transitions are validated and idempotent.
- Verify by: Order/payment status fields and transition logic driven by verified provider events.
- References: https://docs.stripe.com/payments/paymentintents/lifecycle

### 2. High-Impact Issues (Major Performance, Scalability, Architecture, UX & Functional Defects)

#### [MAJOR] BE-IDEMP-001: Non-idempotent operations exposed to retries are idempotent
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: conditional · evidence category: A · independently verified
- Why it matters: Client retries, double submits and at-least-once delivery must not create duplicate orders, emails or charges.
- Location: `app/api/posts/route.ts:69`, `app/api/webhooks/stripe/route.ts:26`
- Finding & practical impact: POST /api/posts has no idempotency key or uniqueness constraint, so retries create duplicate posts; Stripe webhook handler does not record processed event.id values to make duplicate deliveries no-ops.
- Evidence:
  - [file] `app/api/posts/route.ts:69` db.post.create has no idempotency key or unique constraint : `const post = await db.post.create({`
  - [file] `app/api/webhooks/stripe/route.ts:26` webhook handler does not persist processed event.id : `if (event.type === "checkout.session.completed") {`
  - [file] `app/api/posts/route.ts:69` db.post.create without idempotency key : `const post = await db.post.create({`
  - [file] `app/api/webhooks/stripe/route.ts:26` no event.id deduplication : `if (event.type === "checkout.session.completed") {`
- Recommendation: meet the acceptance criterion: Duplicate submissions produce one effect (unique constraint, idempotency key store, or state check inside a transaction).
- Verify by: Idempotency keys, unique constraints or dedupe tables for create-type operations.
- Severity notes: Blocker for money movement.
- References: https://docs.stripe.com/api/idempotent_requests

#### [MAJOR] BE-PAGE-001: List queries are bounded (pagination/limits)
- Dimension: Architecture, Scalability & Performance (performance) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Unbounded list endpoints degrade with data growth and enable resource exhaustion.
- Location: `app/api/posts/route.ts:23`, `app/(dashboard)/dashboard/page.tsx:23`
- Finding & practical impact: Both GET /api/posts and DashboardPage call db.post.findMany without take/cursor pagination limits; Pro plan users can accumulate unbounded posts.
- Evidence:
  - [file] `app/api/posts/route.ts:23` db.post.findMany has no take/limit/cursor pagination : `const posts = await db.post.findMany({`
  - [file] `app/(dashboard)/dashboard/page.tsx:23` dashboard db.post.findMany has no take/limit/cursor pagination : `const posts = await db.post.findMany({`
  - [detector] `app/api/posts/route.ts:23` [low] findMany without take/limit in a request path : `const posts = await db.post.findMany({`
  - [file] `app/api/posts/route.ts:23` unbounded db.post.findMany : `const posts = await db.post.findMany({`
  - [file] `app/(dashboard)/dashboard/page.tsx:23` unbounded db.post.findMany : `const posts = await db.post.findMany({`
- Recommendation: meet the acceptance criterion: Request-path collection queries have a limit with a maximum page size.
- Verify by: Collection queries in request paths and their limits.
- Severity notes: Minor for tables bounded by design (e.g. config rows).
- References: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/, https://www.prisma.io/docs/orm/prisma-client/queries/pagination

#### [MAJOR] BE-TIMEOUT-001: Outbound calls have timeouts
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Calls without timeouts hang workers and cascade failures.
- Location: `app/(marketing)/page.tsx:10`, `app/api/og/route.tsx:7`, `lib/stripe.ts:5`
- Finding & practical impact: Outbound fetch calls in app/(marketing)/page.tsx and app/api/og/route.tsx have no AbortSignal/timeout; Stripe client in lib/stripe.ts and Postmark client in lib/auth.ts do not specify explicit request timeouts.
- Evidence:
  - [file] `app/(marketing)/page.tsx:10` GitHub API fetch has no AbortSignal timeout : `const response = await fetch(`
  - [file] `app/api/og/route.tsx:7` font fetch has no timeout : `const interRegular = fetch(`
  - [file] `lib/stripe.ts:5` Stripe client constructed without explicit timeout : `export const stripe = new Stripe(env.STRIPE_API_KEY, {`
  - [file] `app/(marketing)/page.tsx:10` GitHub fetch lacks timeout : `const response = await fetch(`
  - [file] `app/api/og/route.tsx:7` font fetch lacks timeout : `const interRegular = fetch(`
  - [file] `lib/stripe.ts:5` Stripe client uses default 80s timeout : `export const stripe = new Stripe(env.STRIPE_API_KEY, {`
- Recommendation: meet the acceptance criterion: Every outbound HTTP/SDK client sets a connect/read timeout appropriate to the caller's own deadline.
- Verify by: HTTP client construction/call options; SDK timeout configuration.
- References: https://requests.readthedocs.io/en/latest/user/advanced/#timeouts, https://sre.google/sre-book/addressing-cascading-failures/

#### [MAJOR] BE-VAL-001: Request input is validated server-side at the boundary
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Bodies, params and queries are validated (type, range, length, allowed fields) before use; prevents mass assignment.
- Location: `lib/validations/post.ts:7`, `app/api/posts/route.ts:9`, `app/api/posts/[postId]/route.ts:62`, `app/api/webhooks/stripe/route.ts:37`
- Finding & practical impact: PostPatchSchema types content as z.any().optional() with no shape or size bound, postCreateSchema lacks length bounds on title/content, and stripe webhook passes session?.metadata?.userId to db.user.update without validating it is a non-empty string.
- Related checks (shared root cause): UNI-VAL-001 (Inputs are validated at trust boundaries)
- Evidence:
  - [file] `lib/validations/post.ts:7` content uses z.any().optional() with no schema validation : `content: z.any().optional(),`
  - [file] `app/api/posts/route.ts:9` postCreateSchema lacks min/max length constraints : `const postCreateSchema = z.object({`
  - [file] `app/api/posts/[postId]/route.ts:62` TODO notes missing content sanitization : `// TODO: Implement sanitization for content.`
  - [file] `app/api/webhooks/stripe/route.ts:37` unvalidated session?.metadata?.userId passed to Prisma where : `id: session?.metadata?.userId,`
  - [file] `lib/validations/post.ts:7` content validated as z.any() : `content: z.any().optional(),`
  - [file] `app/api/posts/route.ts:9` postCreateSchema has no length bounds : `const postCreateSchema = z.object({`
- Recommendation: meet the acceptance criterion: Mutating routes validate input with a schema and persist only allow-listed fields.
- Verify by: Validation schemas/DTOs applied on mutating routes; absence of spreading raw bodies into persistence.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html, https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html

#### [MAJOR] BE-WEBHOOK-002: Webhook processing handles replays, duplicates and ordering
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Providers retry and may deliver out of order; handlers must dedupe by event id and tolerate ordering.
- Location: `app/api/webhooks/stripe/route.ts:24`, `app/api/webhooks/stripe/route.ts:26`, `app/api/webhooks/stripe/route.ts:50`, `prisma/schema.prisma:1`
- Finding & practical impact: No table in prisma/schema.prisma records processed Stripe event ids, and the webhook handler performs neither duplicate event deduplication nor ordering/timestamp checks before updating user subscription columns.
- Evidence:
  - [file] `app/api/webhooks/stripe/route.ts:24` casts all event objects as Stripe.Checkout.Session : `const session = event.data.object as Stripe.Checkout.Session`
  - [file] `app/api/webhooks/stripe/route.ts:26` checkout.session.completed has no event-id dedupe or payment_status check : `if (event.type === "checkout.session.completed") {`
  - [file] `app/api/webhooks/stripe/route.ts:50` invoice.payment_succeeded has no event-id dedupe or ordering guard : `if (event.type === "invoice.payment_succeeded") {`
  - [file] `prisma/schema.prisma:1` no webhook event deduplication model : `// This is your Prisma schema file,`
  - [file] `app/api/webhooks/stripe/route.ts:24` no event.id recording or replay check : `const session = event.data.object as Stripe.Checkout.Session`
  - [file] `prisma/schema.prisma:1` no webhook event log model : `// This is your Prisma schema file,`
- Recommendation: meet the acceptance criterion: Event ids are recorded; reprocessing is a no-op; state transitions ignore stale events.
- Verify by: Event-id dedupe, timestamp tolerance, state-transition guards.
- References: https://docs.stripe.com/webhooks#handle-duplicate-events

#### [MAJOR] DATA-MIG-001: Migrations avoid destructive or backward-incompatible changes
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: DROP/RENAME/type changes, NOT NULL without default and data deletes break running code during rollout or lose data; use expand-migrate-contract.
- Location: `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9`, `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12`, `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:15`
- Finding & practical impact: Migration 20221118173244_add_stripe_columns drops all three foreign key constraints (accounts_userId_fkey, posts_authorId_fkey, sessions_userId_fkey) without re-creating them, permanently removing database-level referential integrity.
- Evidence:
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9` ALTER TABLE accounts DROP FOREIGN KEY accounts_userId_fkey : `ALTER TABLE `accounts` DROP FOREIGN KEY `accounts_userId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12` ALTER TABLE posts DROP FOREIGN KEY posts_authorId_fkey : `ALTER TABLE `posts` DROP FOREIGN KEY `posts_authorId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:15` ALTER TABLE sessions DROP FOREIGN KEY sessions_userId_fkey : `ALTER TABLE `sessions` DROP FOREIGN KEY `sessions_userId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9` drops accounts_userId_fkey : `ALTER TABLE `accounts` DROP FOREIGN KEY `accounts_userId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12` drops posts_authorId_fkey : `ALTER TABLE `posts` DROP FOREIGN KEY `posts_authorId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:15` drops sessions_userId_fkey : `ALTER TABLE `sessions` DROP FOREIGN KEY `sessions_userId_fkey`;`
- Recommendation: meet the acceptance criterion: Destructive operations are absent or are the contract phase of an expand/contract sequence after code no longer uses the old shape, with a backup/rollback plan.
- Verify by: Migration statements classified by risk, with file:line.
- Severity notes: Blocker for unreviewed DROP TABLE/COLUMN on production data.
- References: https://github.com/ankane/strong_migrations, https://martinfowler.com/bliki/ParallelChange.html

#### [MAJOR] DATA-RACE-001: Read-modify-write state changes use atomic updates, row-level locks, or optimistic concurrency
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Reading a record, computing a change in memory, and saving it without database-level concurrency control produces race conditions under load.
- Location: `app/api/posts/route.ts:55`, `app/api/posts/route.ts:69`, `app/api/webhooks/stripe/route.ts:35`, `app/api/webhooks/stripe/route.ts:57`
- Finding & practical impact: POST /api/posts performs a non-atomic count-then-create quota check, and Stripe webhook updates db.user unconditionally without optimistic concurrency or event timestamp ordering checks.
- Related checks (shared root cause): BE-CONC-001 (Read-modify-write sequences are safe under concurrency), BE-TXN-001 (Multi-step writes are atomic)
- Evidence:
  - [file] `app/api/posts/route.ts:55` db.post.count reads current post count outside a transaction before db.post.create at line 69 : `const count = await db.post.count({`
  - [file] `app/api/posts/route.ts:69` db.post.create inserts post without atomic quota guard or transaction : `const post = await db.post.create({`
  - [file] `app/api/webhooks/stripe/route.ts:35` db.user.update overwrites Stripe subscription fields unconditionally without event timestamp/version check : `await db.user.update({`
  - [file] `app/api/webhooks/stripe/route.ts:57` db.user.update for invoice.payment_succeeded overwrites period end unconditionally : `await db.user.update({`
  - [file] `app/api/posts/route.ts:55` non-atomic count check : `const count = await db.post.count({`
  - [file] `app/api/posts/route.ts:69` unconditional create : `const post = await db.post.create({`
- Recommendation: meet the acceptance criterion: Updates to balances, inventory, quotas, and state transitions use atomic database expressions (UPDATE ... SET val = val + 1), SELECT FOR UPDATE, or optimistic version checks (WHERE version = :expected).
- Verify by: SQL queries and ORM update patterns for balance adjustments, counter increments, and status transitions.
- Verification notes: severity lowered from catalog 'blocker' to 'major' without --severity-rationale
- References: https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html

#### [MAJOR] DATA-SCHEMA-001: Invariants are enforced by database constraints
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Uniqueness, foreign keys, NOT NULL and check constraints enforce rules that application code cannot under concurrency.
- Location: `prisma/schema.prisma:29`, `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9`, `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12`
- Finding & practical impact: Foreign key constraints were dropped in the migration despite @relation declarations remaining in prisma/schema.prisma (without relationMode='prisma'), leaving referential integrity unenforced in MySQL.
- Evidence:
  - [file] `prisma/schema.prisma:29` Account.user @relation declared in schema : `user User @relation(fields: [userId], references: [id], onDelete: Cascade)`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9` accounts_userId_fkey dropped without replacement : `ALTER TABLE `accounts` DROP FOREIGN KEY `accounts_userId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12` posts_authorId_fkey dropped without replacement : `ALTER TABLE `posts` DROP FOREIGN KEY `posts_authorId_fkey`;`
  - [file] `prisma/schema.prisma:29` @relation declared on Account : `user User @relation(fields: [userId], references: [id], onDelete: Cascade)`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:9` FK dropped : `ALTER TABLE `accounts` DROP FOREIGN KEY `accounts_userId_fkey`;`
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:12` FK dropped : `ALTER TABLE `posts` DROP FOREIGN KEY `posts_authorId_fkey`;`
- Recommendation: meet the acceptance criterion: Business-critical uniqueness and relationships are constraints, not only application checks.
- Verify by: Schema definitions for business-critical entities.
- References: https://www.postgresql.org/docs/current/ddl-constraints.html

#### [MAJOR] DATA-VAC-001: Relational databases configure connection pool bounds and statement execution timeouts
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Unbounded database connection pools and queries without timeouts lead to connection pool exhaustion and database lock starvation.
- Location: `lib/db.ts:10`, `.env.example:19`
- Finding & practical impact: PrismaClient is instantiated with default settings and .env.example DATABASE_URL includes no explicit connection_limit, pool_timeout, or connect_timeout bounds.
- Evidence:
  - [file] `lib/db.ts:10` new PrismaClient() instantiated with no pool/timeout configuration : `prisma = new PrismaClient()`
  - [file] `.env.example:19` DATABASE_URL includes no connection_limit or pool_timeout parameters : `DATABASE_URL="mysq…[REDACTED]localhost:3306/taxonomy?schema=public"`
  - [file] `lib/db.ts:10` default new PrismaClient() without pool config : `prisma = new PrismaClient()`
  - [file] `.env.example:19` DATABASE_URL lacks pool/timeout params : `DATABASE_URL="mysq…[REDACTED]localhost:3306/taxonomy?schema=public"`
- Recommendation: meet the acceptance criterion: Database connection pools specify explicit max connections, pool checkout timeouts, and idle timeouts; long-running transactions enforce statement timeouts.
- Verify by: Database connection pool configuration, pool size limits, checkout timeouts, and statement_timeout settings.
- References: https://www.postgresql.org/docs/current/runtime-config-client.html

#### [MAJOR] OPS-CI-001: CI runs automated checks on every change
- Dimension: Testing, Maintainability & Operations (testing) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Tests and lint that only run locally are skipped under pressure.
- Location: `package.json:5`, `(repository root)`
- Finding & practical impact: No .github directory or CI workflow exists in the repository to run automated lint, typecheck, build, or test checks on PRs/pushes, and package.json has no test script.
- Evidence:
  - [detector] [medium] No CI configuration found in the repository (CI may be configured elsewhere - confirm)
  - [file] `package.json:5` no test script defined : `"author": {`
- Recommendation: meet the acceptance criterion: A CI workflow runs the test command on pull requests or pushes.
- Verify by: CI configuration steps that run tests/lint on push or pull request.
- References: https://martinfowler.com/articles/continuousIntegration.html

#### [MAJOR] OPS-OBS-001: Errors are captured by an error-tracking or alerting pipeline
- Dimension: Testing, Maintainability & Operations (operability) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Unhandled exceptions must reach humans, not just stdout.
- Location: `app/api/posts/route.ts:36`, `app/api/posts/[postId]/route.ts:40`, `(repository root)`
- Finding & practical impact: No error tracking or alerting SDK (e.g. Sentry, Datadog, Bugsnag) is installed or initialized, and API route catch blocks silently return HTTP 500 with no error capture or logging.
- Evidence:
  - [detector] [medium] No error-tracking SDK initialization found (platform log alerts may exist - confirm)
  - [file] `app/api/posts/route.ts:36` silent catch returning 500 : `} catch (error) {`
  - [file] `app/api/posts/[postId]/route.ts:40` silent catch returning 500 : `return new Response(null, { status: 500 })`
- Recommendation: meet the acceptance criterion: Error tracking is initialized in each deployed unit (or platform log alerts are evidenced in Part C).
- Verify by: Error-tracking SDK initialization or log-based alert configuration.
- References: https://sre.google/sre-book/monitoring-distributed-systems/

#### [MAJOR] SC-DEP-002: No dependencies with known vulnerabilities in affected, used ranges
- Dimension: Security & Safety (supply-chain) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Known-vulnerable versions must be upgraded or the vulnerable feature shown unused.
- Location: `package.json:70`, `package.json:71`, `package.json:74`, `package.json:83`, `package.json:67`
- Finding & practical impact: Verified: package.json pins severely outdated dependencies with known CVEs including next 13.3.2-canary.13, next-auth 4.22.1, nodemailer ^6.9.1, and sharp ^0.31.3.
- Evidence:
  - [file] `package.json:70` next pinned to 13.3.2-canary.13 : `"next": "13.3.2-canary.13",`
  - [file] `package.json:71` next-auth pinned to 4.22.1 : `"next-auth": "4.22.1",`
  - [file] `package.json:74` nodemailer ^6.9.1 (locked 6.9.1 in pnpm-lock.yaml:6038) : `"nodemailer": "^6.9.1",`
  - [file] `package.json:83` sharp ^0.31.3 : `"sharp": "^0.31.3",`
  - [file] `package.json:67` unmaintained contentlayer ^0.3.1 blocks Next.js security upgrades : `"contentlayer": "^0.3.1",`
  - [file] `package.json:70` next 13.3.2-canary.13 : `"next": "13.3.2-canary.13",`
- Recommendation: meet the acceptance criterion: No unresolved advisory whose affected range includes the locked version and whose vulnerable feature is reachable.
- Verify by: osv-scanner/npm audit/pip-audit output, validated against installed version, affected range and usage.
- Severity notes: Blocker for exploitable critical advisories in reachable code.
- References: https://google.github.io/osv-scanner/, https://osv.dev/

#### [MAJOR] SEC-RATE-001: Authentication and expensive endpoints are rate-limited
- Dimension: Security & Safety (security) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Login, signup, password reset, OTP, search and LLM endpoints need throttling against brute force and cost abuse.
- Location: `middleware.ts:5`, `lib/auth.ts:29`, `app/api/og/route.tsx:15`, `(repository root)`
- Finding & practical impact: Verified: no rate limiting exists in middleware, auth email sending (Postmark), OG image generation, or API routes.
- Evidence:
  - [file] `middleware.ts:5` no rate-limiting logic in Next.js middleware : `export default withAuth(`
  - [file] `lib/auth.ts:29` EmailProvider sends Postmark emails with no per-email/IP throttle : `EmailProvider({`
  - [file] `app/api/og/route.tsx:15` Edge OG image rendering has no rate limit : `export async function GET(req: Request) {`
  - [detector] [low] No application-level rate limiting found (may exist at gateway/WAF - confirm)
  - [file] `middleware.ts:5` no rate limiting logic : `export default withAuth(`
  - [file] `lib/auth.ts:29` EmailProvider sendVerificationRequest has no rate limit : `EmailProvider({`
- Recommendation: meet the acceptance criterion: Sensitive routes are covered by a limiter keyed appropriately (IP and/or account).
- Verify by: Rate-limit middleware applied to sensitive routes, or platform-level configuration.
- Severity notes: Minor for internal-only services behind authenticated gateways.
- References: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/

### 3. Additional Verified Issues

#### [MINOR] CONTENT-001: Drafts, previews, and unpublished CMS content are not publicly accessible
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A
- Why it matters: Draft mode handlers, preview endpoints, and CMS read tokens must enforce authentication and isolate unpublished records from public routes and generated sitemaps.
- Location: `app/(marketing)/blog/page.tsx:14`, `app/(marketing)/blog/[...slug]/page.tsx:24`, `app/(marketing)/blog/[...slug]/page.tsx:80`, `app/(docs)/guides/[...slug]/page.tsx:26`
- Finding & practical impact: Genuine Issue (Minor): Blog and guide index pages filter by .published, but their detail routes ([...slug]/page.tsx) do not check post.published/guide.published in getPostFromParams/getGuideFromParams or generateStaticParams. Any future MDX content marked published: false would still be statically generated and directly accessible by slug. No content files currently set published: false.
- Evidence:
  - [file] `app/(marketing)/blog/page.tsx:14` index filters allPosts by post.published : `.filter((post) => post.published)`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:24` getPostFromParams does not filter post.published : `const post = allPosts.find((post) => post.slugAsParams === slug)`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:80` generateStaticParams returns allPosts without filtering published : `> {`
  - [file] `app/(docs)/guides/[...slug]/page.tsx:26` getGuideFromParams does not filter guide.published : `const guide = allGuides.find((guide) => guide.slugAsParams === slug)`
- Recommendation: meet the acceptance criterion: Draft and preview routes require valid authorization/shared secrets and public CMS queries read strictly published records.
- Verify by: Draft/preview API route handlers, draftMode()/previewData authorization checks, and CMS token scopes.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://nextjs.org/docs/app/guides/draft-mode

#### [MINOR] DATA-IDX-001: Foreign keys and frequent filters are indexed
- Dimension: Architecture, Scalability & Performance (performance) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Unindexed relation columns cause slow joins and lock contention on deletes.
- Location: `prisma/schema.prisma:29`, `prisma/schema.prisma:40`, `prisma/schema.prisma:84`, `app/(dashboard)/dashboard/page.tsx:25`
- Finding & practical impact: All three relation scalar fields (Account.userId, Session.userId, Post.authorId) lack @@index declarations in schema.prisma. Coupled with the dropped foreign keys in the second migration, lookups on Post.authorId (dashboard, API posts list, post count, ownership check) and Account/Session joins trigger full table scans.
- Evidence:
  - [file] `prisma/schema.prisma:29` Account.userId has no @@index : `user User @relation(fields: [userId], references: [id], onDelete: Cascade)`
  - [file] `prisma/schema.prisma:40` Session.userId has no @@index : `user         User     @relation(fields: [userId], references: [id], onDelete: Cascade)`
  - [file] `prisma/schema.prisma:84` Post.authorId has no @@index : `author User @relation(fields: [authorId], references: [id])`
  - [file] `app/(dashboard)/dashboard/page.tsx:25` Hot dashboard query filters by Post.authorId : `authorId: user.id,`
  - [detector] `prisma/schema.prisma:29` [low] Relation field Account.userId has no index
  - [detector] `prisma/schema.prisma:40` [low] Relation field Session.userId has no index
- Recommendation: meet the acceptance criterion: Relation scalar fields used in lookups are indexed (or covered by a composite/unique index).
- Verify by: Relation fields and index definitions.
- References: https://www.prisma.io/docs/orm/prisma-schema/data-model/indexes

#### [MINOR] FE-STATE-001: Async UI handles loading, empty, error and success states
- Dimension: Frontend & UX (ux) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Missing error and empty states leave users stuck or misled.
- Location: `components/billing-form.tsx:39`, `components/post-operations.tsx:34`, `app/(dashboard)/dashboard/page.tsx:51`
- Finding & practical impact: Genuine Issue (Minor): Dashboard and editor routes include loading.tsx skeletons, EmptyPlaceholder empty state, and not-found.tsx, but there are no error.tsx error boundaries under app/. Additionally, BillingForm never resets isLoading to false when /api/users/stripe returns a non-OK response (leaving the button permanently disabled/spinning), and PostOperations deletePost() always returns true even when !response.ok (closing the confirmation dialog and refreshing as if deletion succeeded).
- Evidence:
  - [file] `components/billing-form.tsx:39` returns toast on !response.ok without calling setIsLoading(false) : `if (!response?.ok) {`
  - [file] `components/post-operations.tsx:34` shows error toast on !response.ok but still returns true : `toast({`
  - [file] `app/(dashboard)/dashboard/page.tsx:51` renders EmptyPlaceholder when user has no posts : `<EmptyPlaceholder>`
- Recommendation: meet the acceptance criterion: Critical data views render all four states; mutations surface failures.
- Verify by: Data-fetching components and their state rendering.
- References: https://web.dev/articles/optimize-cls

#### [MINOR] FE-UX-001: Forms and mutating actions prevent double-submission and surface clear recovery
- Dimension: Frontend & UX (ux) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Missing pending/disabled states on submit buttons or vague errors cause duplicate submissions and user confusion.
- Location: `components/editor.tsx:140`, `components/post-operations.tsx:87`, `components/billing-form.tsx:39`
- Finding & practical impact: Genuine Issue (Minor): While UserNameForm, UserAuthForm, PostCreateButton, and BillingForm disable buttons during submission, Editor's Save button omits disabled={isSaving}, PostOperations' Delete AlertDialogAction omits disabled={isDeleteLoading}, and BillingForm fails to reset isLoading on API error, preventing recovery without a full page refresh.
- Evidence:
  - [file] `components/editor.tsx:140` Save submit button lacks disabled={isSaving} : `</div>`
  - [file] `components/post-operations.tsx:87` Delete AlertDialogAction lacks disabled={isDeleteLoading} : `<AlertDialogAction`
  - [file] `components/billing-form.tsx:39` error branch does not reset isLoading for retry : `if (!response?.ok) {`
- Recommendation: meet the acceptance criterion: Mutating forms disable/debounce re-submission while in flight and display actionable error messages on failure.
- Verify by: Form submit handlers, pending/disabled button states, and user-facing error messages.
- References: https://web.dev/articles/use-semantic-html

#### [MINOR] SEO-CANON-001: Canonical URL hints are configured cleanly across duplicate-prone templates
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Search engines treat rel='canonical' as a strong hint rather than a strict directive; missing metadataBase for relative canonicals, static root-layout canonicals inherited across child pages, or page-N canonicalizing to page 1 split or collapse search signals.
- Location: `app/layout.tsx:27`, `app/(docs)/docs/[[...slug]]/page.tsx:49`, `app/(marketing)/blog/[...slug]/page.tsx:49`, `app/(docs)/docs/[[...slug]]/page.tsx:1`
- Finding & practical impact: Genuine Issue (Minor): Confirmed detector finding - neither app/layout.tsx nor any public page template declares metadataBase or alternates.canonical. Without explicit metadataBase and self-referencing per-route canonicals, duplicate or parameterized URLs cannot consolidate search signals cleanly.
- Evidence:
  - [file] `app/layout.tsx:27` root metadata omits metadataBase and alternates.canonical : `export const metadata = {`
  - [file] `app/(docs)/docs/[[...slug]]/page.tsx:49` doc generateMetadata omits alternates.canonical : `return {`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:49` blog post generateMetadata omits alternates.canonical : `return {`
  - [detector] `app/(docs)/docs/[[...slug]]/page.tsx:1` [low] No canonical URL declarations found across public templates
- Recommendation: meet the acceptance criterion: Public templates declare resolved absolute per-route canonicals (with metadataBase when relative in Next.js) and align paginated/parameterized pages with self-referencing canonicals.
- Verify by: Layout/page canonical link tags, alternates.canonical metadata, metadataBase, and paginated route handlers.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls

## Production-Readiness Improvements (36)

### [MAJOR] PAY-RECON-001: Payments are reconciled with the provider
- Dimension: Reliability & Data (data-integrity) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Missed webhooks and timeouts leave local state wrong; periodic reconciliation detects drift.
- Location: `app/api/webhooks/stripe/route.ts:26`, `app/(dashboard)/dashboard/billing/page.tsx:37`
- Finding & practical impact: Verified: no scheduled reconciliation job exists; the only non-webhook Stripe lookup checks cancel_at_period_end when a user visits the billing page.
- Evidence:
  - [file] `app/api/webhooks/stripe/route.ts:26` Handles only checkout.session.completed and invoice.payment_succeeded with no deduplication or retry log : `if (event.type === "checkout.session.completed") {`
  - [file] `app/(dashboard)/dashboard/billing/page.tsx:37` Checks cancel_at_period_end live on page render without reconciling DB state : `const stripePlan = await stripe.subscriptions.retrieve(`
  - [file] `app/api/webhooks/stripe/route.ts:26` relies solely on webhooks for state sync : `if (event.type === "checkout.session.completed") {`
  - [file] `app/(dashboard)/dashboard/billing/page.tsx:37` ad-hoc retrieve checks only cancel_at_period_end on page load : `const stripePlan = await stripe.subscriptions.retrieve(`
- Recommendation: meet the acceptance criterion: A scheduled reconciliation exists and timeouts resolve via provider lookup rather than assumption.
- Verify by: Reconciliation job or report against provider records; handling of 'unknown' outcomes after timeouts.
- References: https://docs.stripe.com/reports/payout-reconciliation

### [MAJOR] PAY-TEST-001: Failure paths of payment flows are tested
- Dimension: Testing, Maintainability & Operations (testing) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Declines, duplicate submissions, out-of-order/duplicate webhooks and provider timeouts must be tested.
- Location: `package.json:9`
- Finding & practical impact: Verified: package.json has no test script or test framework, and zero test/spec files exist in the repository.
- Evidence:
  - [file] `package.json:9` scripts section contains no test script or test framework dependency : `"scripts": {`
  - [file] `package.json:9` scripts contain no test command : `"scripts": {`
- Recommendation: meet the acceptance criterion: Tests exist for decline, duplicate request, duplicate webhook, out-of-order webhook and timeout.
- Verify by: Tests covering failure scenarios (names/assertions).
- References: https://docs.stripe.com/testing

### [MAJOR] TEST-001: Automated tests exist
- Dimension: Testing, Maintainability & Operations (testing) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Without tests, every change is verified manually or not at all.
- Location: `package.json:1`, `package.json:9`
- Finding & practical impact: Verified: package.json has no test script or test framework dependency, and zero test/spec files exist in the repository.
- Evidence:
  - [detector] `package.json:1` [high] Unit '.' has 129 source files and no test files
  - [file] `package.json:9` no test script defined : `"scripts": {`
- Recommendation: meet the acceptance criterion: Each application unit has automated tests (test existence only; see TEST-003 for execution).
- Verify by: Test files and framework configuration per unit.
- References: https://martinfowler.com/articles/practical-test-pyramid.html

### [MINOR] BE-ERR-001: Errors follow a consistent contract
- Dimension: Testing, Maintainability & Operations (maintainability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Clients need predictable status codes and error bodies; handlers should not mix shapes.
- Location: `app/api/posts/route.ts:19`, `app/api/posts/[postId]/route.ts:24`, `app/api/posts/route.ts:83`, `app/api/webhooks/stripe/route.ts:21`
- Finding & practical impact: No central error handler or consistent error response envelope exists. Endpoints mix plain-text errors ('Unauthorized', 'Requires Pro Plan'), empty null bodies, and raw JSON Zod issues, and return 403 instead of 401 for unauthenticated requests.
- Evidence:
  - [file] `app/api/posts/route.ts:19` returns plain text Unauthorized with status 403 : `return new Response("Unauthorized", { status: 403 })`
  - [file] `app/api/posts/[postId]/route.ts:24` returns null body with status 403 : `return new Response(null, { status: 403 })`
  - [file] `app/api/posts/route.ts:83` returns raw JSON ZodError issues with status 422 : `return new Response(JSON.stringify(error.issues), { status: 422 })`
  - [file] `app/api/webhooks/stripe/route.ts:21` returns plain text Webhook Error with status 400 : `return new Response(`Webhook Error: ${error.message}`, { status: 400 })`
- Recommendation: meet the acceptance criterion: A central error handler maps errors to a documented shape and status codes.
- Verify by: Central error handler and representative error responses.
- References: https://www.rfc-editor.org/rfc/rfc9457

### [MINOR] BE-HEALTH-001: Health/readiness endpoints exist
- Dimension: Testing, Maintainability & Operations (operability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Orchestrators and load balancers need liveness and readiness signals.
- Location: `(repository root)`
- Finding & practical impact: No health/readiness endpoint found. Orchestrators and load balancers need liveness and readiness signals.
- Evidence:
  - [detector] [high] No health/readiness endpoint found
- Recommendation: meet the acceptance criterion: A health/readiness route exists (readiness should check critical dependencies).
- Verify by: Health route definitions.
- References: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/

### [MINOR] DATA-MIG-005: Migrations on existing tables bound their lock waits
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: A migration waiting on a lock queues every later query on that table; SET lock_timeout/statement_timeout makes it fail fast and retry instead of causing an outage.
- Location: `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:18`
- Finding & practical impact: Migration altering the existing users table and dropping FKs sets no lock_wait_timeout or online DDL lock hints, so metadata lock waits on busy tables are unbounded.
- Evidence:
  - [file] `prisma/migrations/20221118173244_add_stripe_columns/migration.sql:18` ALTER TABLE users adds columns and unique indexes without lock_wait_timeout : `ALTER TABLE `users` ADD COLUMN `stripe_current_period_end` DATETIME(3) NULL,`
- Recommendation: meet the acceptance criterion: Migrations that alter existing tables set lock_timeout (and statement_timeout where appropriate) or the runner configures it globally.
- Verify by: ALTER statements on pre-existing tables and lock/statement timeout settings in the migration or migration runner.
- Severity notes: Major for high-traffic tables.
- References: https://www.postgresql.org/docs/current/runtime-config-client.html, https://github.com/ankane/strong_migrations

### [MINOR] DATA-POOL-001: Connection usage is pooled and bounded
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Per-request connections or serverless fan-out exhaust database connection limits.
- Location: `lib/db.ts:12`, `prisma/schema.prisma:8`
- Finding & practical impact: Lib/db.ts properly reuses a single PrismaClient instance (and caches on global in dev), but neither lib/db.ts nor schema.prisma/DATABASE_URL configures explicit pool bounds (connection_limit) or an external pooler.
- Evidence:
  - [file] `lib/db.ts:12` global.cachedPrisma singleton prevents dev HMR leaks but sets no explicit pool bounds : `if (!global.cachedPrisma) {`
  - [file] `prisma/schema.prisma:8` datasource db has no directUrl or pooling configuration : `datasource db {`
- Recommendation: meet the acceptance criterion: One client/pool per process with bounded size; serverless uses an external pooler.
- Verify by: Client instantiation scope and pool settings; serverless pooling (PgBouncer, Data API, Accelerate).
- References: https://www.prisma.io/docs/orm/prisma-client/setup-and-configuration/databases-connections

### [MINOR] DATA-QUERY-002: Hot read paths select needed columns and avoid unbounded in-memory hydration
- Dimension: Architecture, Scalability & Performance (performance) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Fetching full rows or entire tables into memory for filtering/aggregation wastes memory, bandwidth, and DB CPU.
- Location: `app/(dashboard)/dashboard/page.tsx:23`, `app/api/posts/route.ts:23`, `lib/auth.ts:84`
- Finding & practical impact: Dashboard and GET /api/posts properly project only needed columns (excluding large content JSON), but neither applies pagination (take/cursor), allowing unbounded result hydration for PRO users. Additionally, lib/auth.ts jwt callback fetches full User row without select projection.
- Evidence:
  - [file] `app/(dashboard)/dashboard/page.tsx:23` db.post.findMany has no take/cursor pagination bound : `const posts = await db.post.findMany({`
  - [file] `app/api/posts/route.ts:23` db.post.findMany has no take/cursor pagination bound : `const posts = await db.post.findMany({`
  - [file] `lib/auth.ts:84` db.user.findFirst fetches full user row without select projection : `const dbUser = await db.user.findFirst({`
- Recommendation: meet the acceptance criterion: Hot queries filter/aggregate in the database and project only required fields (especially excluding large blobs/text).
- Verify by: ORM select/projection clauses and aggregation queries on hot paths.
- References: https://www.prisma.io/docs/orm/prisma-client/queries/select-fields

### [MINOR] FE-A11Y-001: Images have text alternatives
- Dimension: Frontend & UX (accessibility) · confidence: medium · requirement: mandatory · evidence category: A
- Why it matters: Informative images need alt text; decorative images need alt="".
- Location: `components/user-avatar.tsx:15`, `content/blog/deploying-next-apps.mdx:71`, `content/blog/dynamic-routing-static-regeneration.mdx:71`, `content/blog/preview-mode-headless-cms.mdx:71`, `content/blog/server-client-components.mdx:71`
- Finding & practical impact: 8 occurrences across 8 file(s): Image uses generic placeholder alt text instead of descriptive text; MDX image uses generic placeholder alt text (e.g. components/user-avatar.tsx:15, content/blog/deploying-next-apps.mdx:71, content/blog/dynamic-routing-static-regeneration.mdx:71 (+5 more)). Informative images need alt text; decorative images need alt="". Inspected: 94 UI files.
- Evidence:
  - [detector] `components/user-avatar.tsx:15` [medium] Image uses generic placeholder alt text instead of descriptive text : `<AvatarImage alt="Picture" src={user.image} />`
  - [detector] `content/blog/deploying-next-apps.mdx:71` [medium] MDX image uses generic placeholder alt text : `<Image`
  - [detector] `content/blog/dynamic-routing-static-regeneration.mdx:71` [medium] MDX image uses generic placeholder alt text : `<Image`
  - [detector] `content/blog/preview-mode-headless-cms.mdx:71` [medium] MDX image uses generic placeholder alt text : `<Image`
  - [detector] `content/blog/server-client-components.mdx:71` [medium] MDX image uses generic placeholder alt text : `<Image`
  - [detector] `content/docs/documentation/style-guide.mdx:68` [medium] MDX image uses generic placeholder alt text : `<Image`
- Recommendation: meet the acceptance criterion: Every img/Image element has an alt attribute.
- Verify by: img elements without alt attributes.
- Severity notes: Major when legal accessibility obligations apply (ask).
- References: https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html

### [MINOR] FE-A11Y-003: Interactive elements are keyboard accessible
- Dimension: Frontend & UX (accessibility) · confidence: high · requirement: mandatory · evidence category: A
- Why it matters: Click handlers on div/span without role, tabIndex and key handlers exclude keyboard users.
- Location: `components/main-nav.tsx:50`
- Finding & practical impact: All click handlers use native button elements or Radix interactive triggers (providing keyboard navigation). However, the mobile menu toggle button in MainNav lacks aria-expanded and aria-controls attributes, so screen readers cannot determine menu state.
- Evidence:
  - [file] `components/main-nav.tsx:50` mobile menu toggle button lacks aria-expanded and aria-controls : `className="flex items-center space-x-2 md:hidden"`
- Recommendation: meet the acceptance criterion: Interactive controls are buttons/links or have role, tabIndex and keyboard handlers.
- Verify by: Non-semantic elements with click handlers.
- References: https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html

### [MINOR] FE-ERR-001: Unexpected UI errors are contained and reported
- Dimension: Frontend & UX (ux) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Error boundaries/error pages prevent a white screen and report to error tracking.
- Location: `(repository root)`
- Finding & practical impact: No error boundary or framework error route found. Error boundaries/error pages prevent a white screen and report to error tracking. Inspected: 94 UI files.
- Evidence:
  - [detector] [medium] No error boundary or framework error route found
- Recommendation: meet the acceptance criterion: At least a root-level error boundary/error route exists.
- Verify by: Error boundary components, framework error routes (error.tsx), global handlers.
- References: https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary

### [MINOR] FE-FORM-001: Client validation is mirrored by server validation
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A
- Why it matters: Client validation is UX; the server must enforce the same rules.
- Location: `app/api/posts/route.ts:9`, `lib/validations/post.ts:7`, `app/api/users/[userId]/route.ts:30`
- Finding & practical impact: UserNameForm and Editor share Zod schemas (userNameSchema, postPatchSchema) with their API handlers, but POST /api/posts defines a separate unbounded inline schema (no min/max length on title) and postPatchSchema.content uses z.any() without structural validation or sanitization.
- Evidence:
  - [file] `app/api/posts/route.ts:9` inline postCreateSchema has unbounded z.string() for title : `const postCreateSchema = z.object({`
  - [file] `lib/validations/post.ts:7` content field validated as z.any().optional() : `content: z.any().optional(),`
  - [file] `app/api/users/[userId]/route.ts:30` reuses shared userNameSchema server-side : `const payload = userNameSchema.parse(body)`
- Recommendation: meet the acceptance criterion: Server validates every field the client validates (shared schema is ideal).
- Verify by: Form schemas and the server-side validation for the same endpoints.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html

### [MINOR] FE-UX-002: Core layouts define mobile viewports and handle narrow-screen overflow
- Dimension: Frontend & UX (ux) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Missing viewport configuration, disabled pinch-zoom, or unconstrained tables/modals break usability on mobile devices.
- Location: `components/editor.tsx:147`, `components/user-name-form.tsx:96`
- Finding & practical impact: Next.js emits a responsive viewport without disabling zoom, MainNav collapses into MobileNav on small screens, and MDX tables wrap in overflow-y-auto. However, Editor uses a fixed width class w-[800px] instead of w-full max-w-[800px], and UserNameForm uses fixed w-[400px] on the Input, causing horizontal overflow on narrow mobile viewports.
- Evidence:
  - [file] `components/editor.tsx:147` fixed w-[800px] container overflows narrow screens : `</div>`
  - [file] `components/user-name-form.tsx:96` fixed w-[400px] input overflows narrow mobile screens : `id="name"`
- Recommendation: meet the acceptance criterion: HTML/layout roots define a responsive viewport without disabling zoom (user-scalable=no or maximum-scale=1), and primary navigation, tables, and forms use responsive containers/breakpoints rather than fixed overflow widths.
- Verify by: Viewport meta tag or Next.js Viewport export, zoom allowance (no user-scalable=no/maximum-scale=1), and overflow/responsive handling on tables and dialogs.
- References: https://web.dev/articles/responsive-web-design-basics

### [MINOR] OPS-BRK-001: Third-party integrations implement circuit breakers and graceful degradation
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: mandatory · evidence category: A
- Why it matters: Third-party API downtime without failure isolation or fallbacks exhausts thread pools and turns optional dependency outages into full site crashes.
- Location: `app/(marketing)/page.tsx:30`, `app/(dashboard)/dashboard/billing/page.tsx:37`, `lib/auth.ts:48`
- Finding & practical impact: While the GitHub stars fetch in app/(marketing)/page.tsx degrades gracefully to null on error, Stripe and Postmark calls lack circuit breakers or bounded failure thresholds, and app/(dashboard)/dashboard/billing/page.tsx calls stripe.subscriptions.retrieve without a try/catch fallback so transient Stripe errors fail the entire page render.
- Evidence:
  - [file] `app/(marketing)/page.tsx:30` GitHub stars fetch degrades gracefully returning null : `} catch (error) {`
  - [file] `app/(dashboard)/dashboard/billing/page.tsx:37` stripe.subscriptions.retrieve lacks fallback or circuit breaker : `const stripePlan = await stripe.subscriptions.retrieve(`
  - [file] `lib/auth.ts:48` Postmark sendEmailWithTemplate has no circuit breaker : `const result = await postmarkClient.sendEmailWithTemplate({`
- Recommendation: meet the acceptance criterion: Critical external calls use circuit breakers or bounded failure thresholds, and failures in optional third-party dependencies (recommendations, analytics, notifications, search) degrade gracefully without failing the core user request.
- Verify by: Circuit breaker libraries, failure thresholds, reset timeouts, and degraded fallback paths when non-critical dependencies fail.
- References: https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker, https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/

### [MINOR] OPS-DEPLOY-001: Deployment is automated and repeatable
- Dimension: Testing, Maintainability & Operations (operability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Manual deploys are error-prone and slow to roll back.
- Location: `package.json:11`, `(repository root)`
- Finding & practical impact: No CI/CD deployment automation, GitHub Actions workflows, vercel.json, or Dockerfile exists in the repository; only local npm scripts are present.
- Evidence:
  - [file] `package.json:11` only local build script present with no CI/deploy configuration : `"build": "contentlayer build && next build",`
  - [detector] [low] No deployment automation or platform configuration found
- Recommendation: meet the acceptance criterion: Deployments are performed by CI or platform integration from version control.
- Verify by: Deployment configuration (CI deploy jobs, platform config, IaC).
- References: https://dora.dev/capabilities/deployment-automation/

### [MINOR] OPS-LOG-001: Logging is structured and correlated
- Dimension: Testing, Maintainability & Operations (operability) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Structured logs with request/trace ids make incidents debuggable.
- Location: `(repository root)`
- Finding & practical impact: No structured logger configured (0 console.log/print calls in source). Structured logs with request/trace ids make incidents debuggable. Inspected: source scan for logging/error-tracking/telemetry setup; declared libraries: none.
- Evidence:
  - [detector] [medium] No structured logger configured (0 console.log/print calls in source)
- Recommendation: meet the acceptance criterion: A structured logger is used consistently with a request/trace id.
- Verify by: Logger library/configuration and correlation-id propagation.
- References: https://12factor.net/logs, https://opentelemetry.io/docs/concepts/signals/logs/

### [MINOR] OPS-OBS-002: Services emit metrics and traces for critical paths
- Dimension: Testing, Maintainability & Operations (operability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Latency, traffic, errors and saturation per critical endpoint/job enable SLOs and diagnosis.
- Location: `package.json:61`, `(repository root)`
- Finding & practical impact: Only client-side @vercel/analytics is declared. No server-side OpenTelemetry, APM, metrics, or distributed tracing instrumentation covers API routes, Prisma queries, or Stripe webhooks.
- Evidence:
  - [file] `package.json:61` only @vercel/analytics declared; no server-side metrics or tracing SDK : `"@vercel/analytics": "^1.0.0",`
  - [detector] [low] No metrics/tracing instrumentation found
- Recommendation: meet the acceptance criterion: Critical paths are instrumented for the four golden signals.
- Verify by: OpenTelemetry/APM/metrics instrumentation.
- Severity notes: Major for systems with availability commitments.
- References: https://opentelemetry.io/docs/, https://sre.google/sre-book/monitoring-distributed-systems/

### [MINOR] PAY-REFUND-001: Refunds and cancellations are idempotent, authorized and audited
- Dimension: Reliability & Data (data-integrity) · confidence: medium · requirement: mandatory · evidence category: A
- Why it matters: Refund endpoints are high-value targets and frequent duplicate sources.
- Location: `app/api/users/stripe/route.ts:24`, `app/api/webhooks/stripe/route.ts:26`
- Finding & practical impact: App has no refund endpoints (delegated to Stripe). Cancellations go through Stripe Billing Portal behind session auth, but the webhook handler omits customer.subscription.deleted/updated events and writes no audit log for subscription lifecycle changes.
- Evidence:
  - [file] `app/api/users/stripe/route.ts:24` Billing portal session requires authenticated user and stripeCustomerId : `if (subscriptionPlan.isPro && subscriptionPlan.stripeCustomerId) {`
  - [file] `app/api/webhooks/stripe/route.ts:26` Webhook only handles checkout.session.completed and invoice.payment_succeeded; no cancellation/refund audit events : `if (event.type === "checkout.session.completed") {`
- Recommendation: meet the acceptance criterion: Refunds require privileged authorization, cannot exceed captured amount, are idempotent and audited.
- Verify by: Refund flows, their authorization and audit records.
- References: https://docs.stripe.com/refunds

### [MINOR] SC-DEP-004: Automated dependency update monitoring is configured
- Dimension: Security & Safety (supply-chain) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Dependabot/Renovate keeps security patches flowing.
- Location: `(repository root)`
- Finding & practical impact: No Dependabot/Renovate configuration found (may be configured at org level). Dependabot/Renovate keeps security patches flowing. Inspected: README, linter, type-checker and dependency-update configuration files.
- Evidence:
  - [detector] [medium] No Dependabot/Renovate configuration found (may be configured at org level)
- Recommendation: meet the acceptance criterion: An update-automation config exists.
- Verify by: .github/dependabot.yml, renovate.json or equivalent.
- References: https://docs.github.com/en/code-security/dependabot

### [MINOR] SEC-AUDIT-001: Security-relevant actions produce audit records
- Dimension: Security & Safety (security) · confidence: high · requirement: conditional · evidence category: A
- Why it matters: Privilege changes, admin actions, payments, data exports and deletions should be attributable.
- Location: `prisma/schema.prisma:13`, `app/api/posts/[postId]/route.ts:28`, `app/api/webhooks/stripe/route.ts:35`
- Finding & practical impact: No structured audit logging or audit table exists in the repository (no console.* calls, logging library, or AuditLog model in Prisma schema). Privileged mutations such as post deletion, profile updates, and Stripe subscription changes record no actor, action, target, or timestamp.
- Evidence:
  - [file] `prisma/schema.prisma:13` no AuditLog model defined : `model Account {`
  - [file] `app/api/posts/[postId]/route.ts:28` post deletion writes no audit record : `await db.post.delete({`
  - [file] `app/api/webhooks/stripe/route.ts:35` Stripe subscription fulfillment writes no audit record : `await db.user.update({`
- Recommendation: meet the acceptance criterion: Privileged operations record actor, action, target and time in an append-only store.
- Verify by: Audit log writes on privileged operations.
- Severity notes: Major for financial, healthcare or multi-tenant admin systems.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

### [MINOR] SEC-CSRF-001: State-changing requests are protected against CSRF
- Dimension: Security & Safety (security) · confidence: medium · requirement: conditional · evidence category: A
- Why it matters: Cookie-authenticated endpoints that change state need CSRF tokens, SameSite cookies plus origin checks, or equivalent.
- Location: `app/api/users/stripe/route.ts:12`, `app/api/posts/[postId]/route.ts:14`, `app/api/posts/[postId]/route.ts:44`
- Finding & practical impact: NextAuth protects /api/auth/* with built-in CSRF tokens and uses SameSite=Lax cookies, which covers most cross-site POST/PATCH/DELETE attacks in modern browsers. However, GET /api/users/stripe performs a state-changing action (creates Stripe Checkout or Billing Portal sessions) over a GET request that SameSite=Lax sends on top-level cross-site navigations, and mutating API routes lack explicit Origin/Referer checks as defense in depth.
- Evidence:
  - [file] `app/api/users/stripe/route.ts:12` GET handler creates Stripe Checkout/Billing Portal sessions : `export async function GET(req: Request) {`
  - [file] `app/api/posts/[postId]/route.ts:14` DELETE handler relies solely on SameSite=Lax cookie without Origin check : `export async function DELETE(`
  - [file] `app/api/posts/[postId]/route.ts:44` PATCH handler relies solely on SameSite=Lax cookie without Origin check : `export async function PATCH(`
- Recommendation: meet the acceptance criterion: Every cookie-authenticated mutating route has a CSRF defence.
- Verify by: CSRF middleware, SameSite configuration, origin checks on mutating routes.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

### [MINOR] SEC-ERR-001: Client-facing errors do not leak internals
- Dimension: Security & Safety (security) · confidence: medium · requirement: mandatory · evidence category: A
- Why it matters: Stack traces, SQL errors and internal identifiers in responses aid attackers.
- Location: `app/api/webhooks/stripe/route.ts:21`, `app/api/posts/route.ts:37`
- Finding & practical impact: Most API routes return generic empty 500 responses on unexpected errors, avoiding stack trace leaks. However, app/api/webhooks/stripe/route.ts returns raw error.message in HTTP 400 responses, and catch blocks across API routes silently discard errors without logging or returning a correlation ID.
- Evidence:
  - [file] `app/api/webhooks/stripe/route.ts:21` returns raw error.message in HTTP 400 response body : `return new Response(`Webhook Error: ${error.message}`, { status: 400 })`
  - [file] `app/api/posts/route.ts:37` swallows unexpected error silently with empty 500 and no correlation ID : `return new Response(null, { status: 500 })`
- Recommendation: meet the acceptance criterion: Unexpected errors return a generic message with a correlation id; details go to logs.
- Verify by: Error handlers and response shapes for unexpected errors.
- Severity notes: Major when responses include stack traces or query text.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html

### [MINOR] SEC-HDR-001: Security headers are configured
- Dimension: Security & Safety (security) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: CSP, HSTS, X-Content-Type-Options, frame-ancestors/X-Frame-Options and Referrer-Policy reduce browser attack surface.
- Location: `next.config.mjs:6`, `middleware.ts:5`, `(repository root)`
- Finding & practical impact: Meaningful Improvement (confirm CDN/platform): Neither next.config.mjs nor middleware.ts configures HTTP security headers (Content-Security-Policy, Strict-Transport-Security, X-Content-Type-Options, X-Frame-Options/frame-ancestors, Referrer-Policy). No vercel.json header config exists in the repository.
- Evidence:
  - [file] `next.config.mjs:6` no headers() configuration in NextConfig : `const nextConfig = {`
  - [file] `middleware.ts:5` does not attach security response headers : `export default withAuth(`
  - [detector] [low] No security header configuration found in the repository (may be set by CDN/platform - confirm)
- Recommendation: meet the acceptance criterion: Header configuration is applied to responses (applied in code, not merely installed as a dependency).
- Verify by: Header middleware usage or framework/hosting header configuration.
- Severity notes: Major for apps handling sensitive data or rendering user content.
- References: https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html

### [MINOR] SEO-ARCH-001: Public routes avoid orphan pages and preserve logical internal link pathways
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Orphan public routes listed only in sitemaps or nested >4 clicks deep receive minimal internal link equity and risk slower discovery or drop-off in search crawls.
- Location: `content/docs/index.mdx:30`, `content/docs/index.mdx:38`, `content/docs/index.mdx:46`, `content/docs/index.mdx:8`, `components/pager.tsx:1`
- Finding & practical impact: 5 occurrences across 2 file(s): MDX <Card href='/docs/marketing'> points to non-existent internal route (marked disabled); MDX <Card href='/docs/app'> points to non-existent internal route (marked disabled) (+3 more) (e.g. content/docs/index.mdx:30, content/docs/index.mdx:38, content/docs/index.mdx:46 (+2 more)). Orphan public routes listed only in sitemaps or nested >4 clicks deep receive minimal internal link equity and risk slower discovery or drop-off in search crawls. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `content/docs/index.mdx:30` [medium] MDX <Card href='/docs/marketing'> points to non-existent internal route (marked disabled)
  - [detector] `content/docs/index.mdx:38` [medium] MDX <Card href='/docs/app'> points to non-existent internal route (marked disabled)
  - [detector] `content/docs/index.mdx:46` [medium] MDX <Card href='/docs/blog'> points to non-existent internal route (marked disabled)
  - [detector] `content/docs/index.mdx:8` [medium] Internal Markdown link targets unresolved content route '/docs/documentation/contentlayer'
  - [detector] `components/pager.tsx:1` [medium] DocsPager flattens sidebarNav entries without filtering disabled: true items (risks broken prev/next pagination links)
- Recommendation: meet the acceptance criterion: Every indexable public route section is linked from navigation hubs, category pages, or breadcrumbs within shallow crawl depth, without broken internal doc links or disabled pager destinations.
- Verify by: Navbar/footer/hub link templates, breadcrumb components, MDX doc links, pager configs, and public route tree.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/fundamentals/seo-starter-guide

### [MINOR] SEO-CONTENT-001: Programmatic, UGC, and dynamic templates guard against thin, empty, or doorway pages
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: conditional · evidence category: A
- Why it matters: Programmatic [slug]/[city] routes, empty tag/filter pages, copy-pasted MDX collections, Lorem Ipsum placeholder pages, or expired listings returning indexable HTTP 200 templates without unique value risk scaled content abuse and doorway issues under Google Spam Policies.
- Location: `content/blog/deploying-next-apps.mdx:1`, `content/blog/dynamic-routing-static-regeneration.mdx:1`, `content/blog/preview-mode-headless-cms.mdx:1`, `content/blog/server-client-components.mdx:1`, `content/docs/documentation/style-guide.mdx:1`
- Finding & practical impact: 10 occurrences across 10 file(s): Published content page contains placeholder Lorem Ipsum text (1783 words); Duplicate normalized MDX/Markdown body content (1783 words) shared verbatim across 4 files (peers: content/blog/dynamic-routing-static-regeneration.mdx, content/blog/preview-mode-headless-cms.mdx, content/blog/server-client-components.mdx); Published content page contains placeholder Lorem Ipsum text (1783 words) (+6 more) (e.g. content/blog/deploying-next-apps.mdx:1, content/blog/dynamic-routing-static-regeneration.mdx:1, content/blog/preview-mode-headless-cms.mdx:1 (+7 more)). Programmatic [slug]/[city] routes, empty tag/filter pages, copy-pasted MDX collections, Lorem Ipsum placeholder pages, or expired listings returning indexable HTTP 200 templates without unique value risk scaled content abuse and doorway issues under Google Spam Policies. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `content/blog/deploying-next-apps.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1783 words); Duplicate normalized MDX/Markdown body content (1783 words) shared verbatim across 4 files (peers: content/blog/dynamic-routing-static-regeneration.mdx, content/blog/preview-mode-headless-cms.mdx, content/blog/server-client-components.mdx)
  - [detector] `content/blog/dynamic-routing-static-regeneration.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1783 words)
  - [detector] `content/blog/preview-mode-headless-cms.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1783 words)
  - [detector] `content/blog/server-client-components.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1783 words)
  - [detector] `content/docs/documentation/style-guide.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1813 words)
  - [detector] `content/guides/build-blog-using-contentlayer-mdx.mdx:1` [high] Published content page contains placeholder Lorem Ipsum text (1812 words); Duplicate normalized MDX/Markdown body content (1812 words) shared verbatim across 2 files (peers: content/guides/using-next-auth-next-13.mdx)
- Recommendation: meet the acceptance criterion: Empty dynamic/filter/tag states trigger 404/noindex rather than thin 200 pages, expired entities update cleanly, and published pages contain unique, non-placeholder content.
- Verify by: Dynamic route query handlers, MDX/markdown corpus bodies and titles, empty-result notFound()/noindex guards, expired-item handling, and template differentiation logic.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major when bulk template/doorway routes generate large numbers of thin or duplicated indexable pages.
- References: https://developers.google.com/search/docs/essentials/spam-policies

### [MINOR] SEO-CRAWL-002: An accurate XML sitemap is generated from published content
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: XML sitemaps help search engines discover deep, paginated, or frequently updated public URLs; false dependency declarations, stale dynamic caches, synthetic current-timestamp lastmod values, and draft inclusions degrade sitemap trust.
- Location: `(repository root)`
- Finding & practical impact: No sitemap or sitemap generator found. XML sitemaps help search engines discover deep, paginated, or frequently updated public URLs; false dependency declarations, stale dynamic caches, synthetic current-timestamp lastmod values, and draft inclusions degrade sitemap trust. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] [medium] No sitemap or sitemap generator found
- Recommendation: meet the acceptance criterion: A real sitemap artifact or generator config produces non-empty published-only URLs without fabricated request-time lastmod timestamps, sharding sitemaps cleanly if exceeding 50,000 URLs.
- Verify by: Generated sitemap.xml, app/sitemap.ts|js, sitemap generator configuration, and dynamic/published filters.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview, https://www.bing.com/webmasters/help/webmasters-guidelines-30fba23a

### [MINOR] SEO-INDEX-001: Non-public, auth, search, and error routes prevent unintended search indexing
- Dimension: Security & Safety (security) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Authentication flows, private dashboards, internal search results, and not-found error routes must avoid public indexing and soft-200 error responses (including Next.js App Router Suspense streaming flushing HTTP 200 before notFound() even when noindex meta is injected).
- Location: `app/(editor)/editor/[postId]/page.tsx:32`
- Finding & practical impact: NotFound() invoked under Suspense/loading.tsx without generateMetadata() check: streaming SSR flushes HTTP 200 (with meta noindex) rather than HTTP 404 status at app/(editor)/editor/[postId]/page.tsx:32. Authentication flows, private dashboards, internal search results, and not-found error routes must avoid public indexing and soft-200 error responses (including Next.js App Router Suspense streaming flushing HTTP 200 before notFound() even when noindex meta is injected). Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `app/(editor)/editor/[postId]/page.tsx:32` [medium] notFound() invoked under Suspense/loading.tsx without generateMetadata() check: streaming SSR flushes HTTP 200 (with meta noindex) rather than HTTP 404 status
- Recommendation: meet the acceptance criterion: Private/auth/admin routes require auth and emit noindex, and missing dynamic slugs return HTTP 404/410 before streaming body flush (not soft-404 HTTP 200).
- Verify by: X-Robots-Tag headers, meta/robots metadata exports, auth middleware, and generateMetadata/notFound status handling.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major if private/admin pages or empty error shells leak into search indexes or sitemaps.
- References: https://developers.google.com/search/docs/crawling-indexing/block-indexing, https://nextjs.org/docs/app/api-reference/functions/not-found

### [MINOR] SEO-INDEX-002: Staging hosts are shielded from indexing and production metadata never falls back to localhost
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Hardcoding localhost or staging URLs as unguarded production fallbacks for metadataBase, canonicals, or sitemaps corrupts canonical signals across the whole site, while unshielded preview deployments duplicate production results.
- Location: `app/layout.tsx:27`, `env.mjs:23`, `middleware.ts:5`, `next.config.mjs:6`
- Finding & practical impact: App/layout.tsx metadata actually uses siteConfig.url (https://tx.shadcn.com), not localhost. However, env.mjs:23 accepts any non-empty string for NEXT_PUBLIC_APP_URL without URL/host validation, metadataBase is unset, and neither middleware.ts nor next.config.mjs emits X-Robots-Tag: noindex for non-production/staging hosts (only Vercel previews default to noindex).
- Evidence:
  - [file] `app/layout.tsx:27` no metadataBase and hardcoded siteConfig.url for openGraph/twitter/manifest : `export const metadata = {`
  - [file] `env.mjs:23` NEXT_PUBLIC_APP_URL validated only as z.string().min(1) : `NEXT_PUBLIC_APP_URL: z.string().min(1),`
  - [file] `middleware.ts:5` no X-Robots-Tag: noindex handling for preview/staging hosts : `export default withAuth(`
  - [file] `next.config.mjs:6` no headers() emitting X-Robots-Tag for non-production hosts : `const nextConfig = {`
  - [file] `app/layout.tsx:27` uses siteConfig.url without metadataBase : `export const metadata = {`
  - [file] `env.mjs:23` NEXT_PUBLIC_APP_URL only checks min(1) : `NEXT_PUBLIC_APP_URL: z.string().min(1),`
- Recommendation: meet the acceptance criterion: Production metadataBase/canonical/sitemap host resolution fails or uses verified production origins rather than unguarded localhost/staging literals, and preview hosts emit X-Robots-Tag: noindex (via app or verified platform default).
- Verify by: metadataBase expressions, SITE_URL/NEXT_PUBLIC_SITE_URL fallbacks, hosting configs, and preview X-Robots-Tag logic.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Blocker when missing env vars cause production canonicals or sitemaps to emit http://localhost.
- Verification notes: severity adjusted major -> minor
- References: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls, https://nextjs.org/docs/app/api-reference/functions/generate-metadata#metadatabase

### [MINOR] SEO-LINK-001: Outbound UGC/sponsored links declare rel attributes and internal links use descriptive anchors
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Descriptive internal link text strengthens topical context, while qualifying untrusted user-generated or sponsored outbound links with rel='ugc'/'sponsored'/'nofollow' (which Google treats as hints) aligns with Spam Policies.
- Location: `app/(marketing)/blog/page.tsx:58`, `app/(docs)/guides/page.tsx:55`, `app/(marketing)/page.tsx:44`
- Finding & practical impact: Blog and guide card overlay links use generic screen-reader text ('View Article' and 'View') without including the article or guide title, producing duplicate uninformative anchor text. Also, the Twitter link on the marketing homepage uses target='_blank' without rel='noreferrer'.
- Evidence:
  - [file] `app/(marketing)/blog/page.tsx:58` overlay link uses generic sr-only text 'View Article' : `<Link href={post.slug} className="absolute inset-0">`
  - [file] `app/(docs)/guides/page.tsx:55` overlay link uses generic sr-only text 'View' : `<span className="sr-only">View</span>`
  - [file] `app/(marketing)/page.tsx:44` external target='_blank' link omits rel='noreferrer' : `className="rounded-2xl bg-muted px-4 py-1.5 text-sm font-medium"`
- Recommendation: meet the acceptance criterion: Public internal links avoid unlabelled generic anchors ('click here', 'read more' without accessible context), and UGC/paid outbound links declare appropriate rel hints.
- Verify by: Internal <a href>/<Link> anchor text, aria-labels/sr-only helpers, and UGC/affiliate outbound anchor attributes.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links, https://developers.google.com/search/docs/crawling-indexing/links-crawlable

### [MINOR] SEO-META-001: Public templates define unique, descriptive titles and meta descriptions
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Unique <title> and <meta name='description'> elements help search engines construct accurate title links and search snippets; arbitrary character-length limits (such as 60 vs 65 chars) should not be flagged.
- Location: `app/(marketing)/page.tsx:1`
- Finding & practical impact: 1 of 8 public route template(s) lack route-specific title/description metadata (e.g. app/(marketing)/page.tsx) at app/(marketing)/page.tsx:1. Unique <title> and <meta name='description'> elements help search engines construct accurate title links and search snippets; arbitrary character-length limits (such as 60 vs 65 chars) should not be flagged. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `app/(marketing)/page.tsx:1` [medium] 1 of 8 public route template(s) lack route-specific title/description metadata (e.g. app/(marketing)/page.tsx)
- Recommendation: meet the acceptance criterion: Every indexable route inherits a templated title or defines unique route-specific title and description metadata without placeholder strings ('Create Next App', 'Untitled').
- Verify by: Metadata API exports, layout title templates, and <title>/<meta name='description'> tags across public templates.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major if every public page emits an identical static title or placeholder title.
- References: https://developers.google.com/search/docs/appearance/title-link, https://developers.google.com/search/docs/appearance/snippet

### [MINOR] SEO-OG-001: Public shareable pages define Open Graph and social preview metadata with absolute URLs
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: og:title, og:description, og:image, og:url, and twitter:card control deterministic rich link previews when public pages are shared; relative og:image paths without metadataBase fail across unfurlers.
- Location: `app/opengraph-image.jpg:1`
- Finding & practical impact: Identical Open Graph social image bytes duplicated across multiple files (app/opengraph-image.jpg, public/og.jpg) at app/opengraph-image.jpg:1. og:title, og:description, og:image, og:url, and twitter:card control deterministic rich link previews when public pages are shared; relative og:image paths without metadataBase fail across unfurlers. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `app/opengraph-image.jpg:1` [medium] Identical Open Graph social image bytes duplicated across multiple files (app/opengraph-image.jpg, public/og.jpg)
- Recommendation: meet the acceptance criterion: Shareable public templates define Open Graph title, description, type/url, and image metadata resolving to absolute HTTPS URLs.
- Verify by: openGraph/twitter Next/Nuxt metadata exports or og:* / twitter:* meta tags.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://ogp.me/

### [MINOR] SEO-ONPAGE-001: Public templates define semantic headings and landmark structure cleanly
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: A clear primary <h1> heading and semantic landmarks (<main>, <article>, <nav>) help search engines and assistive technologies understand page topic structure; note that multiple <h1> tags alone do not trigger search penalties.
- Location: `app/(marketing)/page.tsx:49`, `app/(marketing)/[...slug]/page.tsx:88`, `app/(marketing)/blog/page.tsx:23`, `app/(marketing)/blog/[...slug]/page.tsx:118`, `components/header.tsx:15`
- Finding & practical impact: 6 occurrences across 6 file(s): Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements); <h1> used inside shared Header/Navbar component (reserves H1 away from unique page headlines) (+1 more) (e.g. app/(marketing)/page.tsx:49, app/(marketing)/[...slug]/page.tsx:88, app/(marketing)/blog/page.tsx:23 (+3 more)). A clear primary <h1> heading and semantic landmarks (<main>, <article>, <nav>) help search engines and assistive technologies understand page topic structure; note that multiple <h1> tags alone do not trigger search penalties. Inspected: robots (1), sitemap (0), 8 public template(s), 8 layout(s).
- Evidence:
  - [detector] `app/(marketing)/page.tsx:49` [medium] Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements)
  - [detector] `app/(marketing)/[...slug]/page.tsx:88` [medium] Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements)
  - [detector] `app/(marketing)/blog/page.tsx:23` [medium] Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements)
  - [detector] `app/(marketing)/blog/[...slug]/page.tsx:118` [medium] Page defines an <h1> alongside shared layout/header <h1> (causes duplicate <h1> elements)
  - [detector] `components/header.tsx:15` [medium] <h1> used inside shared Header/Navbar component (reserves H1 away from unique page headlines)
  - [detector] `components/sidebar-nav.tsx:20` [low] Sidebar navigation component renders <h4> without preceding <h2>/<h3> heading levels, breaking document outline hierarchy
- Recommendation: meet the acceptance criterion: Public pages render a descriptive primary <h1> (not a logo text inside a global Navbar) within semantic landmarks (<main>/<article>).
- Verify by: Public route templates, shared Navbar/Header components, and composed heading components.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/fundamentals/seo-starter-guide

### [MINOR] TEST-005: Critical journeys have integration or end-to-end tests
- Dimension: Testing, Maintainability & Operations (testing) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Unit tests do not prove components work together.
- Location: `(repository root)`
- Finding & practical impact: No integration or end-to-end tests found. Unit tests do not prove components work together. Inspected: 1 units.
- Evidence:
  - [detector] [medium] No integration or end-to-end tests found
- Recommendation: meet the acceptance criterion: Top critical journeys are covered by integration or e2e tests.
- Verify by: Integration/e2e test suites and the journeys they cover.
- Severity notes: Major for payment and auth journeys.
- References: https://playwright.dev/docs/intro

### [MINOR] UNI-DOC-001: README explains purpose, setup, run and test
- Dimension: Testing, Maintainability & Operations (maintainability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: New contributors and agents need to know how to run and verify the project.
- Location: `README.md:1`
- Finding & practical impact: README lacks setup/run instructions and test instructions at README.md:1. New contributors and agents need to know how to run and verify the project. Inspected: README, linter, type-checker and dependency-update configuration files.
- Evidence:
  - [detector] `README.md:1` [high] README lacks setup/run instructions and test instructions
- Recommendation: meet the acceptance criterion: A README exists with setup/run and test instructions.
- Verify by: README sections.
- References: https://www.makeareadme.com/

### [MINOR] UNI-ERR-001: Errors are not silently swallowed
- Dimension: Reliability & Data (reliability) · confidence: medium · requirement: mandatory · evidence category: A
- Why it matters: Empty catch/except blocks hide failures and corrupt state silently.
- Location: `app/api/posts/route.ts:36`, `app/api/users/stripe/route.ts:54`, `app/(marketing)/page.tsx:30`
- Finding & practical impact: Every catch block across API routes and the marketing page swallows the exception without logging it with context or reporting it to an error tracker, returning a bare 500 or null. Production errors will be silent to operators.
- Evidence:
  - [file] `app/api/posts/route.ts:36` catches error and returns 500 with no logging : `} catch (error) {`
  - [file] `app/api/users/stripe/route.ts:54` catches error and returns 500 with no logging : `} catch (error) {`
  - [file] `app/(marketing)/page.tsx:30` catches error and returns null with no logging : `} catch (error) {`
- Recommendation: meet the acceptance criterion: Every handler either handles, logs with context, or rethrows; intentional ignores are commented.
- Verify by: Empty or pass-only exception handlers.
- Severity notes: Major in payment, data-write or security paths.
- References: https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html, https://owasp.org/Top10/

### [MINOR] UNI-TYPE-001: Static type checking is enabled where the language supports it
- Dimension: Testing, Maintainability & Operations (maintainability) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Strict typing catches contract errors before runtime.
- Location: `tsconfig.json:1`
- Finding & practical impact: TypeScript strict mode is not enabled at tsconfig.json:1. Strict typing catches contract errors before runtime. Inspected: README, linter, type-checker and dependency-update configuration files.
- Evidence:
  - [detector] `tsconfig.json:1` [high] TypeScript strict mode is not enabled
- Recommendation: meet the acceptance criterion: TypeScript has strict enabled; Python projects with type hints run a type checker.
- Verify by: tsconfig strict, mypy/pyright configuration.
- References: https://www.typescriptlang.org/tsconfig/#strict

## Optional Recommendations (1)

### [INFO] UNI-DEBT-001: Known debt markers are inventoried
- Dimension: Testing, Maintainability & Operations (maintainability) · confidence: high · requirement: optional · evidence category: A
- Why it matters: TODO/FIXME/HACK in security, payment and data paths often mark unfinished requirements.
- Location: `app/api/posts/[postId]/route.ts:62`, `lib/validations/post.ts:6`
- Finding & practical impact: 2 occurrences across 2 file(s): Debt marker in a security/payment/data-critical path (e.g. app/api/posts/[postId]/route.ts:62, lib/validations/post.ts:6). TODO/FIXME/HACK in security, payment and data paths often mark unfinished requirements. Inspected: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics.
- Evidence:
  - [detector] `app/api/posts/[postId]/route.ts:62` [high] Debt marker in a security/payment/data-critical path : `// TODO: Implement sanitization for content.`
  - [detector] `lib/validations/post.ts:6` [high] Debt marker in a security/payment/data-critical path : `// TODO: Type this properly from editorjs block types?`
- Recommendation: meet the acceptance criterion: Informational inventory; markers in critical paths are tracked as tasks.
- Verify by: Debt markers with locations.
- References: https://martinfowler.com/bliki/TechnicalDebt.html

## Unverified requirements (4)

Not passes. Each needs evidence before it can be relied on.

- **FS-COMPAT-001** Deployments tolerate client/server version skew [minor, recommended]: Single-deployment Next.js starter app has no versioned API routes, client-version header checks, or explicit deploymentId/version-skew handling configured in next.config.mjs. Cannot verify deployment platform skew behavior from static source alone.
- **SEO-EEAT-001** Editorial, commerce, and trust-sensitive templates expose clear authorship, timestamps, and contact/policy disclosures [minor, optional]: Agent-guided check: no deterministic detector can decide it; read the code against the acceptance criterion.
- **SEO-AI-001** AI crawler policy distinguishes training vs retrieval bots and keeps core content in initial HTML [info, optional]: Detector found no problems in scope (robots (1), sitemap (0), 8 public template(s), 8 layout(s)) but this check needs judgement.
- **SEO-SD-001** Eligible public templates provide accurate Schema.org structured data for rich results [info, optional]: Agent-guided check: no deterministic detector can decide it; read the code against the acceptance criterion.

## Blocked checks (19)

Prerequisites were unavailable. Part B needs a running environment; Part C needs evidence from the team.

| Check | Part | Severity at stake | What is needed |
|---|---|---|---|
| SEC-SECRETS-003 Git history is free of secrets | A | major | Detector 'gitleaks' blocked: gitleaks is not installed; history was not scanned. Install: https://github.com/gitleaks/gitleaks |
| BE-AUTH-002 Unauthenticated requests are rejected at runtime | B | blocker | igc.py probe auth results against a local/staging instance, or automated tests asserting 401/403. |
| DATA-MIG-004 Migrations rehearsed against production-like data | B | minor | Rehearsal run log on a staging copy (duration, locks, row counts). |
| FE-A11Y-004 Automated accessibility scan passes on key pages | B | minor | axe-core/pa11y/Lighthouse results for critical pages. |
| FE-PERF-002 Core Web Vitals measured for key pages | B | minor | Lighthouse lab results or field data (CrUX/RUM). |
| OPS-SMOKE-001 Post-deploy smoke checks verify critical journeys | B | minor | Smoke test results against staging/production (health, login, core transaction). |
| SEC-HDR-002 Effective security headers verified on a running instance | B | minor | HTTP response headers captured from a running instance (igc.py probe headers). |
| SEO-B-001 Live HTTP probe confirms robots.txt, sitemap.xml, redirects, headers, initial HTML tags, and 404 behavior | B | minor | Output from igc.py probe seo (robots.txt, sitemap.xml, redirect hops, X-Robots-Tag, canonical headers, raw HTML metadata/H1/JSON-LD, and 404 canary). |
| SEO-B-002 Browser verification confirms raw-vs-rendered DOM parity, rendered JSON-LD, mobile layout, and imported CWV evidence | B | minor | Playwright raw-vs-rendered DOM parity JSON from `igc.py probe browser`, plus optional manual Lighthouse/CrUX runtime evidence recorded via `igc.py record --evidence-kind runtime`. |
| BE-LOAD-001 Capacity verified against expected load | B | info | Load test results (k6, Locust) against a production-like environment. |
| DATA-BACKUP-001 Backups exist and restoration has been tested | C | blocker | Backup configuration export and a dated restore-test record (RPO/RTO achieved). |
| DATA-RET-001 Data retention and deletion are implemented | C | major | Retention policy and the deletion/anonymization jobs implementing it. |
| OPS-ALERT-001 Alerts exist for user-impacting failures and are routed to an owner | C | major | Alert rule export with routing (on-call/channel) and a recent test or firing. |
| OPS-DR-001 Disaster recovery objectives are defined and tested | C | major | RPO/RTO statement and DR test record. |
| OPS-ROLLBACK-001 Rollback procedure exists and is compatible with migrations | C | major | Documented rollback steps and evidence of a rollback drill or platform instant-rollback capability. |
| SEC-PRIV-001 Personal data handling, retention and deletion are defined | C | major | Data inventory, retention policy and deletion implementation supplied by the team. |
| OPS-RUNBOOK-001 Ownership, on-call and incident process are defined | C | minor | Owner/escalation list, runbooks for top failure modes, incident process. |
| OPS-SLO-001 Availability and latency expectations are explicit | C | minor | SLO document or agreed targets. |
| SEC-PENTEST-001 Independent security testing for high-risk systems | C | info | Pentest report summary and remediation status. |

## Not-applicable decisions (79)

Each N/A cites what was searched. Challenge any that look wrong for this project.

- AI-COST-001 Model usage is bounded (tokens, input size, rate, spend) - No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-EVAL-001 Prompts and model behaviour have an evaluation suite - No indicator of llm / ml in the repository. Condition for applicability: Model output affects user-facing behaviour. _(decided by script)_
- AI-LOOP-001 Autonomous agent loops enforce bounded iterations and circuit breakers - No indicator of llm_tools / llm in the repository. Condition for applicability: Autonomous agentic workflows or tool-calling loops are implemented. _(decided by script)_
- AI-ML-001 Training is reproducible - No indicator of ml in the repository. Condition for applicability: Models are trained in this repository. _(decided by script)_
- AI-ML-002 Evaluation data is isolated from training data - No AI/ML/LLM dependencies, training pipelines, or evaluation datasets exist in package.json or codebase. _(decided by igc-verifier)_
- AI-MON-001 Production AI quality, cost and drift are monitored - No indicator of llm / ml in the repository. Condition for applicability: Model-backed features are in production. _(decided by script)_
- AI-OUT-001 Model output is treated as untrusted - No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-PI-001 Untrusted content is separated from instructions (prompt injection) - No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-PRIV-001 Data sent to model providers is reviewed - No indicator of llm in the repository. Condition for applicability: Prompts may include personal/confidential data. _(decided by script)_
- AI-RAG-001 Retrieval respects access control and is evaluated - No indicator of rag in the repository. Condition for applicability: Retrieval-augmented generation is used. _(decided by script)_
- AI-RAG-002 RAG pipelines sanitize retrieved context and prevent indirect prompt injection and tenant data leakage - No indicator of rag in the repository. Condition for applicability: The application uses Retrieval-Augmented Generation from external or multi-user documents. _(decided by script)_
- AI-REL-001 Model calls handle timeouts, rate limits and provider failure - No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- AI-TOOL-001 Agent tool use is least-privilege with approval for high-impact actions - No indicator of llm_tools in the repository. Condition for applicability: The model can call tools/functions. _(decided by script)_
- AI-TOOL-002 Agent tool execution enforces least-privilege blast radius and user confirmation for destructive actions - No indicator of llm_tools in the repository. Condition for applicability: The application exposes side-effecting tools or functions to an LLM. _(decided by script)_
- AI-VER-001 Model identifiers and prompts are versioned - No indicator of llm in the repository. Condition for applicability: The application calls an LLM. _(decided by script)_
- BE-ACT-001 Server Actions and RPC endpoints enforce server-side authentication and authorization - No 'use server' directives or RPC framework (tRPC/GraphQL) exist in the repo; next.config.mjs does not enable serverActions. _(decided by igc-verifier)_
- BE-API-001 Public API changes are backward compatible or versioned - API routes under app/api/ are internal app-facing BFF endpoints with no external API contract, OpenAPI spec, versioning scheme, or 429/503 throttling endpoints. _(decided by agent)_
- BE-AUTHZ-002 Function-level authorization protects privileged operations - User model in prisma/schema.prisma has no role or privilege column and the application defines no admin or role-gated privileged routes, only user-owned posts and billing. _(decided by igc-verifier)_
- BE-CACHE-001 Caches are correctly scoped and invalidated - No indicator of cache in the repository. Condition for applicability: Application-level caching exists. _(decided by script)_
- BE-CACHE-002 Expensive reads use bounded caching with stampede protection - No indicator of cache in the repository. Condition for applicability: Service uses Redis, Memcached, or an in-process cache for expensive reads or repeated external lookups. _(decided by script)_
- BE-GQL-001 GraphQL and flexible query endpoints enforce query depth, cost, and pagination limits - No GraphQL server, schema, resolvers, or GraphQL packages exist in the repository. _(decided by agent)_
- BE-JOB-001 Background jobs are idempotent and retry-safe - No indicator of background_jobs in the repository. Condition for applicability: Queues, schedulers or workers exist. _(decided by script)_
- BE-JOB-002 Failed jobs are visible and recoverable - No indicator of background_jobs in the repository. Condition for applicability: Queues or workers exist. _(decided by script)_
- BE-LOCK-001 Distributed locks and leases specify maximum TTL and atomic renewal/release - No indicator of cache / background_jobs in the repository. Condition for applicability: The application uses Redis or database distributed locks (Redlock, SET NX EX). _(decided by script)_
- BE-RETRY-001 Retries are bounded, backed off and only for safe operations - No custom retry loops or retry wrappers exist around outbound HTTP/SDK calls in the repository. _(decided by agent)_
- DATA-MIG-002 Index and constraint changes do not lock large tables - Database provider is MySQL (not PostgreSQL). PostgreSQL NOT VALID and CREATE INDEX CONCURRENTLY syntax do not apply to MySQL. Furthermore, findings 1-3 are FKs added inside the initial migration creating brand-new tables with zero live contention. _(decided by agent)_
- DATA-PIPE-001 Pipelines are idempotent and safe to backfill - No indicator of data_pipeline in the repository. Condition for applicability: Batch/stream pipelines exist. _(decided by script)_
- DATA-PIPE-002 Data quality is tested - No indicator of data_pipeline in the repository. Condition for applicability: Batch/stream pipelines exist. _(decided by script)_
- INF-CLOUD-001 Deployed cloud configuration matches intended posture - No indicator of deploy_config in the repository. Condition for applicability: The system runs on cloud infrastructure. _(decided by script)_
- INF-COST-001 Cost visibility and budgets exist - No indicator of deploy_config / llm in the repository. Condition for applicability: Paid infrastructure or usage-based services. _(decided by script)_
- INF-CTR-001 Containers run as a non-root user - No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-002 Base images are pinned - No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-003 No secrets baked into images - No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-CTR-004 .dockerignore excludes secrets and VCS data - No indicator of docker in the repository. Condition for applicability: Container images are built here. _(decided by script)_
- INF-EGR-001 Container workloads and background workers enforce egress network filtering - No indicator of kubernetes / docker in the repository. Condition for applicability: The application deploys containerized services to Kubernetes or cloud containers. _(decided by script)_
- INF-IAM-001 IAM policies are least-privilege - No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines IAM. _(decided by script)_
- INF-IMDS-001 Cloud deployments enforce IMDSv2 token protection and block SSRF to metadata IP - Repository contains no EC2, ECS, Terraform, CloudFormation, or container deployment configurations; it is a Next.js web application. _(decided by igc-verifier)_
- INF-K8S-001 Workloads declare resource requests and limits - No indicator of kubernetes in the repository. Condition for applicability: Kubernetes manifests exist. _(decided by script)_
- INF-K8S-002 Pods use a restrictive security context - No indicator of kubernetes in the repository. Condition for applicability: Kubernetes manifests exist. _(decided by script)_
- INF-K8S-003 Workloads define readiness and liveness probes - No indicator of kubernetes in the repository. Condition for applicability: Kubernetes Deployments/StatefulSets exist. _(decided by script)_
- INF-TF-001 No unrestricted ingress to sensitive ports - No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code exists. _(decided by script)_
- INF-TF-002 Storage buckets are not publicly accessible - No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines storage. _(decided by script)_
- INF-TF-003 Data stores are encrypted at rest - No indicator of terraform in the repository. Condition for applicability: Infrastructure-as-code defines data stores. _(decided by script)_
- INF-TF-004 Terraform state is remote with locking - No indicator of terraform in the repository. Condition for applicability: Terraform is used. _(decided by script)_
- LIB-API-001 Published API changes follow semantic versioning - Verified: package.json sets private: true; this is an application, not a published library. _(decided by igc-verifier)_
- LIB-PKG-001 Published artifacts contain only intended files - No indicator of library in the repository. Condition for applicability: The package is published to a registry. _(decided by script)_
- MOB-CFG-001 Release builds are not debuggable and do not back up secrets - No indicator of mobile in the repository. Condition for applicability: An Android app exists. _(decided by script)_
- MOB-DEEP-001 Deep links validate their parameters and origin - No indicator of mobile in the repository. Condition for applicability: The app handles deep/universal links. _(decided by script)_
- MOB-NET-001 Cleartext network traffic is disabled - No indicator of mobile in the repository. Condition for applicability: A mobile app exists. _(decided by script)_
- MOB-OFF-001 Offline and flaky-network behaviour is defined - No indicator of mobile in the repository. Condition for applicability: A mobile app exists. _(decided by script)_
- MOB-PERM-001 Only necessary permissions are requested, in context - No indicator of mobile in the repository. Condition for applicability: A mobile app exists. _(decided by script)_
- MOB-REL-001 Old app versions keep working or are force-updated - No indicator of mobile in the repository. Condition for applicability: A mobile app talks to a backend. _(decided by script)_
- MOB-SEC-001 Credentials are stored in platform secure storage - No indicator of mobile in the repository. Condition for applicability: A mobile app stores credentials. _(decided by script)_
- PAY-INV-001 Inventory/stock reservation is atomic - Conditional check not applicable: application is a SaaS subscription blog app with no inventory, SKUs, or stock reservation logic. _(decided by agent)_
- PAY-LEDGER-001 Balances are derived from an append-only ledger - Conditional check not applicable: application maintains no account balances, wallets, or credits; entitlement is a subscription period-end check against Stripe fields on User. _(decided by agent)_
- PAY-MONEY-001 Money arithmetic uses exact representations - Verified: app stores no monetary amounts and performs no money arithmetic; pricing is delegated to Stripe via stripePriceId. _(decided by igc-verifier)_
- PAY-PREC-001 Monetary arithmetic uses minor units (cents/integers) or arbitrary-precision decimals without floating-point drift - Verified: no monetary arithmetic or currency amount storage exists in application code; pricing is referenced solely by stripePriceId. _(decided by igc-verifier)_
- SC-BUILD-001 Release artifacts have provenance - No indicator of library / deploy_config in the repository. Condition for applicability: Artifacts are published or deployed from CI. _(decided by script)_
- SC-CI-001 Third-party CI actions are pinned to a commit SHA - No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-002 No pull_request_target workflow checks out untrusted code - No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-003 Workflow token permissions are least-privilege - No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-CI-004 No script injection from untrusted event fields - No indicator of github_actions in the repository. Condition for applicability: GitHub Actions workflows exist. _(decided by script)_
- SC-DEP-005 Private and internal dependencies prevent dependency confusion and typosquatting - Verified: app is private and uses only public npm dependencies with no internal/private registry packages. _(decided by igc-verifier)_
- SC-PROV-002 Automated release workflows generate cryptographically signed build provenance attestations - No indicator of github_actions / library / docker in the repository. Condition for applicability: The repository builds, publishes, or releases deployable artifacts or library packages. _(decided by script)_
- SEC-MT-001 Tenant isolation is enforced on every data access - Verified: schema models single-user personal accounts (User -> Post via authorId) with no Tenant/Organization/Workspace model. _(decided by igc-verifier)_
- SEC-MT-002 Cross-tenant access is rejected at runtime - Verified: no multi-tenant data model exists in prisma/schema.prisma. _(decided by igc-verifier)_
- SEC-PATH-001 File paths derived from input cannot escape their base directory - No filesystem operations (fs.readFile/writeFile/readdir/unlink) or dynamic path.join/path.resolve calls use request parameters. Local font reads in app/api/og/route.tsx use hardcoded relative asset URLs. _(decided by agent)_
- SEC-PWD-001 Passwords are hashed with an adaptive algorithm - Verified: authOptions configures only GitHubProvider and EmailProvider; there is no password login or password column in Prisma schema. _(decided by igc-verifier)_
- SEC-SSRF-001 Server-side requests to user-influenced URLs are restricted - No server-side outbound HTTP requests derive URLs from user input. Only two hardcoded server-side fetch targets exist: GitHub repo stars API and local bundled font assets. _(decided by agent)_
- SEC-UPLOAD-001 File uploads are validated and safely stored - No indicator of file_upload in the repository. Condition for applicability: Users can upload files. _(decided by script)_
- SEO-CRAWL-004 Faceted parameters, filter combinations, and internal search pages avoid crawl traps - No /search route or faceted filter/sort URL builders exist in the application. The docs search box is a non-functional UI stub showing a 'Not implemented' toast. _(decided by agent)_
- SEO-I18N-001 Multilingual sites expose distinct locale URLs, reciprocal hreflang tags, and per-locale self-canonicals - Missing required signal(s) i18n_site (requires all of content_site, i18n_site). Condition for applicability: Internationalized or multilingual public content site. _(decided by script)_
- SEO-LOCAL-001 Storefront and location pages expose consistent NAP, LocalBusiness schema, and unique local content - Missing required signal(s) local_business (requires all of content_site, local_business). Condition for applicability: Physical storefront, multi-branch business, or local service-area site. _(decided by script)_
- SEO-MEDIA-002 Primary video content uses crawlable HTML elements and VideoObject structured data - Missing required signal(s) video_content (requires all of content_site, video_content). Condition for applicability: Public pages featuring substantive video content (excluding ambient muted decorative loops). _(decided by script)_
- SEO-REDIR-001 Permanent URL moves and host canonicalization use 301/308 redirects without chains or loops - No permanent URL redirect rules or host/slash canonicalization redirects are configured in next.config.mjs. Only temporary auth redirects exist in middleware.ts. _(decided by agent)_
- SEO-SD-002 JSON-LD structured data is syntactically valid and escapes script-breakout characters - Missing required signal(s) structured_data (requires all of content_site, structured_data). Condition for applicability: Public website emitting application/ld+json script tags. _(decided by script)_
- TEST-002 A single test command is defined - No indicator of has_tests in the repository. Condition for applicability: Tests exist. _(decided by script)_
- TEST-003 Tests were executed and pass - No indicator of has_tests in the repository. Condition for applicability: Tests exist. _(decided by script)_
- TEST-004 Critical paths have failure-mode tests - No indicator of has_tests in the repository. Condition for applicability: Tests exist for business-critical behaviour. _(decided by script)_

## Passed checks (52)

- ARCH-MOD-001 Business logic is decoupled from transport and avoids god-module coupling - API route handlers are concise (50-93 lines) and domain logic (auth, subscription plan lookup, Stripe client, Prisma client, Zod validation) is factored into dedicated lib/ modules rather than god-module handlers. [app/api/posts/route.ts:1] (not independently verified)
- BE-ASYNC-001 Async request handlers do not block the event loop - All async request handlers use non-blocking async I/O (Prisma, fetch, Stripe SDK, Postmark) with no synchronous blocking calls in request paths. [app/api/posts/route.ts:23]
- BE-SCALE-001 Stateful in-memory stores do not block horizontal scaling - Sessions use stateless JWT strategy, persistent data lives in MySQL via Prisma, and billing lives in Stripe. No in-memory session stores, rate-limiter Maps, local disk uploads, or module-scope mutable user state block horizontal scaling. [lib/auth.ts:19] (not independently verified)
- BE-SHUT-001 Graceful shutdown drains in-flight work - HTTP lifecycle and shutdown signals are managed by the Next.js runtime (next start / serverless deployment) with no custom background workers or standalone servers. [package.json:13] (not independently verified)
- BE-WEBHOOK-001 Inbound webhooks verify signatures - Stripe webhook handler reads the raw body via req.text(), extracts Stripe-Signature header, and calls stripe.webhooks.constructEvent with env.STRIPE_WEBHOOK_SECRET before processing any event, returning 400 on failure. [app/api/webhooks/stripe/route.ts:9]
- DATA-MIG-003 Schema changes are versioned and applied by tooling - Acceptance met by observed evidence. Scope: 2 migration files. [prisma/migrations/20221021182747_init/migration.sql:1]
- DATA-QUERY-001 No N+1 query patterns in request paths - Inspected all db.* call sites across app/ and lib/. No database queries occur inside loops; all request paths execute 1-2 flat queries. [app/(dashboard)/dashboard/page.tsx:23] (not independently verified)
- DATA-SCHEMA-002 Monetary values use exact types - No matches within detector scope. Scope: 3 schema/model/migration files. [Scope: 3 schema/model/migration files]
- FE-A11Y-002 Document language is declared - No matches within detector scope. Scope: 94 UI files. [Document shells: app/layout.tsx, app/layout.tsx]
- FE-CACHE-001 RSC and edge caching do not cache user-specific or authenticated data globally - Authenticated dashboard/billing/editor pages call getCurrentUser() (reading cookies/headers via getServerSession), forcing dynamic rendering without public caching or revalidate. Only the public marketing page sets revalidate: 60 for GitHub stars. [app/(dashboard)/dashboard/page.tsx:17]
- FE-HYDR-001 SSR hydration does not produce security-critical DOM mismatches - Browser-only APIs are isolated inside useEffect/useLayoutEffect, event handlers, or mounted guards: Editor defers initialization until isMounted is true, Table of Contents uses useMounted() and queries document inside useEffect, useLockBody uses useLayoutEffect, and window references in BillingForm and UserAccountNav occur inside event handlers. [components/editor.tsx:69] (not independently verified)
- FE-PERF-001 Bundle and asset payload cost is controlled - EditorJS and its plugins are dynamically imported inside useCallback rather than bundled upfront. All static assets in public/ are well under 500 KB (largest is public/og.jpg at 112 KB), and blog images use next/image with explicit width/height dimensions. [components/editor.tsx:35] (not independently verified)
- FE-ROUTE-001 Client-side routes survive deep links and refresh - Application uses Next.js App Router file-system routing with SSR/SSG dynamic routes and generateStaticParams. Middleware preserves protected deep links across login redirects via the 'from' query parameter. [middleware.ts:22] (not independently verified)
- FE-SEC-001 Auth tokens are not stored in web storage - No matches within detector scope. Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics. [Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics]
- FE-XSS-001 No unsanitized HTML injection - No dangerouslySetInnerHTML, innerHTML, outerHTML, or document.write sinks exist in app/components/lib/config. MDX rendering in components/mdx-components.tsx uses local Contentlayer MDX compiled to React components. [components/mdx-components.tsx:156]
- FS-CONTRACT-001 Frontend/backend contract is typed or schema-checked - Core frontend/backend mutation contracts share Zod schemas: userNameSchema (lib/validations/user.ts) between UserNameForm and PATCH /api/users/[userId], postPatchSchema (lib/validations/post.ts) between Editor and PATCH /api/posts/[postId], and userAuthSchema (lib/validations/auth.ts). Minor gaps (inline postCreateSchema and untyped JSON response payloads) are noted under FE-FORM-001. [lib/validations/user.ts:3] (not independently verified)
- OPS-ENV-001 Required configuration is documented - No matches within detector scope. Scope: 11 env var references vs 4 templates/docs/deploy configs. [11 env vars referenced; 11 documented]
- OPS-ENV-002 Configuration is validated at startup - Environment variables are validated at startup/build time using @t3-oss/env-nextjs and Zod in env.mjs, which is imported directly by next.config.mjs so missing or invalid variables fail fast. [env.mjs:4] (not independently verified)
- OPS-LEAK-001 Long-running event listeners, streams, and timers clean up resources on lifecycle termination - lib/db.ts caches PrismaClient on global in non-production to prevent HMR leaks, and no addEventListener, setInterval, or WebSocket subscriptions exist. components/ui/use-toast.ts deletes its setTimeout handle from toastTimeouts on fire. [lib/db.ts:12]
- OPS-LOG-002 Logs do not contain secrets or sensitive personal data - No console.log/error/warn or logger statements exist anywhere in app/, components/, lib/, config/, middleware.ts, next.config.mjs, or env.mjs, so no secrets or PII are leaked to logs. [app/api/posts/route.ts:36]
- PAY-AMOUNT-001 Amounts and prices are computed server-side - Verified: checkout line item price is read from server-side config proPlan.stripePriceId (env.STRIPE_PRO_MONTHLY_PLAN_ID) with hardcoded quantity 1; request body/query params are ignored. [app/api/users/stripe/route.ts:44]
- PAY-SEC-001 Raw card data never touches the application - No matches within detector scope. Scope: 1 money-moving provider call sites. [Scope: 1 money-moving provider call sites]
- PAY-TIME-001 Payment webhook signature verification enforces timestamp tolerance against replay attacks - Verified: webhook handler uses stripe.webhooks.constructEvent without disabling tolerance; Stripe Node SDK defaults to a 300s timestamp tolerance window against replay attacks. [app/api/webhooks/stripe/route.ts:9]
- SC-DEP-001 Lockfiles are committed for every package manager - Acceptance met by observed evidence. Scope: 1 manifests across 1 units. [package.json:1]
- SC-DEP-003 Dependency versions are not floating or unpinned - No matches within detector scope. Scope: 1 package.json manifests (Python pinning is judged by SC-DEP-001). [Scope: 1 package.json manifests (Python pinning is judged by SC-DEP-001)]
- SEC-AUTH-001 JWTs are verified, not just decoded - DISAGREE with ISSUE claim under SEC-AUTH-001 criterion: all token acceptance paths use NextAuth getServerSession and getToken, which decrypt/verify JWE session tokens using NEXTAUTH_SECRET and enforce expiry. No jwt.decode or unverified JWT parsing exists. The real blocker bug at posts/[postId]/route.ts:82-92 and lib/auth.ts:84-88 is missing null checks on session/token.email before Prisma queries (auth/authz bypass) [app/api/posts/[postId]/route.ts:83]
- SEC-CFG-001 Debug and development modes are disabled in production - Verified: TailwindIndicator returns null in production, PrismaClient has no debug query logging, and NextAuth debug mode is not enabled. [components/tailwind-indicator.tsx:2]
- SEC-CORS-001 CORS policy is restrictive - Verified: neither next.config.mjs nor any API route sets Access-Control-Allow-Origin headers; default same-origin policy applies. [next.config.mjs:1]
- SEC-CRYPTO-001 Security tokens use a CSPRNG and modern primitives - Verified: token/session generation is delegated to NextAuth (CSPRNG); no MD5/SHA1 or custom insecure PRNG usage exists in the codebase. [lib/auth.ts:13]
- SEC-DESER-001 No unsafe deserialization - No matches within detector scope. Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics. [Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics]
- SEC-INJ-001 Database queries are parameterized - DISAGREE with ISSUE claim: grep confirmed zero raw SQL queries (\/\) anywhere in the repo. All DB calls use parameterized Prisma Client methods. The cited lines (posts/[postId]/route.ts:88, lib/auth.ts:86, webhooks/stripe/route.ts:37) are missing-null/undefined filter bugs (authz/logic defects covered by BE-AUTHZ-001/BE-AUTH-001), NOT SQL injection. [app/api/posts/[postId]/route.ts:88]
- SEC-INJ-002 No OS command injection - No matches within detector scope. Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics. [Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics]
- SEC-INJ-003 No dynamic code evaluation of untrusted data - No matches within detector scope. Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics. [Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics]
- SEC-JWT-002 JWT validation explicitly restricts allowed algorithms and rejects 'none' or asymmetric key confusion - Verified: JWT handling is delegated exclusively to NextAuth 4.22.1 (JWE via jose with HKDF-derived key from NEXTAUTH_SECRET); no custom JWT verification or algorithm confusion risk. [lib/auth.ts:19]
- SEC-PROTO-001 Deep object merges and JSON parsing prevent prototype pollution - Verified: grep found no __proto__, prototype, or Object.assign deep merge utilities in application code; inputs pass through Zod schemas. [lib/validations/post.ts:3]
- SEC-SECRETS-001 No hardcoded secrets in tracked files - Verified: secrets are read from process.env via env.mjs, .env.example contains empty placeholders (plus local root:root MySQL example URL), and grep across tracked source files found no hardcoded secrets or API keys. [.env.example:19]
- SEC-SECRETS-002 Environment files are not committed and are git-ignored - No matches within detector scope. Scope: 1 .env* files (1 templates); .gitignore covers .env. [.env.example:1]
- SEC-SECRETS-004 No secrets exposed through client-side environment variables - No matches within detector scope. Scope: 138 code/config/env files for client-prefixed variable names. [Scope: 138 code/config/env files for client-prefixed variable names]
- SEC-SESS-001 Auth/session cookies set HttpOnly, Secure and SameSite - Verified: authOptions does not override NextAuth cookie settings, so defaults apply (HttpOnly, SameSite=Lax, Secure in HTTPS/production). [lib/auth.ts:18]
- SEC-TIME-001 Secret token, signature, and password comparisons use constant-time equality checks - Verified: Stripe webhook signature check uses stripe.webhooks.constructEvent (constant-time compare inside SDK); no manual === comparisons on secrets or signatures exist. [app/api/webhooks/stripe/route.ts:15]
- SEC-TLS-001 TLS certificate verification is not disabled - No matches within detector scope. Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics. [Scope: 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics]
- SEO-CRAWL-001 Robots policy exists and does not block production crawling - Acceptance met by observed evidence. Scope: robots (1), sitemap (0), 8 public template(s), 8 layout(s). [app/robots.ts:1]
- SEO-CRAWL-003 Render-critical static assets are crawlable and Disallow does not block noindex evaluation - app/robots.ts allows all user agents on '/' with no Disallow directives, so CSS, JS, images, fonts (/_next/static/) and all routes remain crawlable without blocking noindex evaluation. [app/robots.ts:3] (not independently verified)
- SEO-CWV-001 Public document heads avoid render-blocking external scripts, unconfigured web fonts, and unsized embeds - Web fonts are loaded through next/font/google (Inter) and next/font/local (CalSans-SemiBold.woff2) in app/layout.tsx, avoiding render-blocking external font stylesheets. No render-blocking external scripts appear in <head>. [app/layout.tsx:12] (not independently verified)
- SEO-MEDIA-001 Indexable images use semantic img/picture tags and avoid lazy-loading above-the-fold hero visuals - Blog listing images use next/image with priority={index <= 1} for above-the-fold cards, and blog post hero images use next/image with priority and explicit width/height attributes, ensuring eager LCP loading and zero CLS. [app/(marketing)/blog/page.tsx:46] (not independently verified)
- SEO-MOB-001 Mobile views preserve primary content, navigation links, and structured data without blocking interstitials - No useMediaQuery/isMobile conditional rendering removes primary content, crawlable links, or metadata from the mobile DOM, and no blocking full-screen interstitial dialogs open on initial load. [app/(marketing)/layout.tsx:16] (not independently verified)
- SEO-NAV-001 Internal navigation and pagination use crawlable anchor tags with valid href URLs - Primary navigation, mobile navigation, docs sidebar navigation, dashboard sidebar navigation, and docs pagination all use Next.js <Link href=...> anchor elements pointing to valid crawlable URLs. [components/main-nav.tsx:33] (not independently verified)
- SEO-RENDER-001 Indexable pages serve primary content and SEO directives in initial HTML without CSR blindness - All public marketing, blog, docs, and guides routes are Server Components with static metadata or generateMetadata() and generateStaticParams(), delivering headings, body copy, titles, descriptions, and OG tags in the initial HTML response without client-side rendering blindness or pre-hydration noindex flashes. [app/(marketing)/page.tsx:35] (not independently verified)
- SEO-SEC-001 Canonicals, sitemaps, OG tags, and subresources enforce HTTPS without insecure http:// URLs - All production URLs in siteConfig, root layout metadata, and templates use https://. No insecure http:// canonical, OG, sitemap, or subresource URLs were found in source files. [config/site.ts:7] (not independently verified)
- SEO-URL-001 Trailing slash, case, and canonical host policy stay aligned across config, canonicals, and sitemaps - next.config.mjs uses Next.js default trailingSlash: false, and internal <Link href=...> paths consistently omit trailing slashes (except root '/'). No app/sitemap.ts exists yet, and missing canonicals are tracked under SEO-CANON-001. [next.config.mjs:6] (not independently verified)
- UNI-ASYNC-001 Asynchronous work is awaited or explicitly detached - All async DB, Stripe, Postmark, and fetch calls in API routes and lib modules are awaited. The module-level font fetch promises in app/api/og/route.tsx are explicitly awaited inside GET. [app/api/og/route.tsx:17] (not independently verified)
- UNI-LINT-001 Linting/formatting is configured - Acceptance met by observed evidence. Scope: README, linter, type-checker and dependency-update configuration files. [.eslintrc.json:1]

## Technology profile

- `.` (full-stack-app) - TypeScript, JavaScript, CSS, SQL - auth_jwt: NextAuth/Auth.js; env_validation: t3-env; format: Prettier; frontend_framework: React, React DOM; fullstack_framework: Next.js; image_parser: sharp (declared only); lint: ESLint; orm: Prisma; orm_tooling: Prisma CLI; payments: Stripe; seo: Vercel OG; types: TypeScript; validation: Zod

## Detector coverage

| Detector | Status | Scope / reason |
|---|---|---|
| async_blocking | ran | 0 Python, 131 JS/TS files (0 async Python functions) |
| ci_tests | ran | 0 CI configuration files |
| code_patterns | ran | 131 non-test source/template files, 72 line rules + log/catch/cookie heuristics |
| deps_lockfile | ran | 1 manifests across 1 units |
| deps_unpinned | ran | 1 package.json manifests (Python pinning is judged by SC-DEP-001) |
| deps_vulns | ran | pnpm audit (production dependencies) |
| env_client_secrets | ran | 138 code/config/env files for client-prefixed variable names |
| env_docs | ran | 11 env var references vs 4 templates/docs/deploy configs |
| env_validation | ran | source files for env schema validation patterns |
| envfiles | ran | 1 .env* files (1 templates); .gitignore covers .env |
| frontend | ran | 94 UI files |
| gitleaks | blocked | gitleaks is not installed; history was not scanned. Install: https://github.com/gitleaks/gitleaks |
| health | ran |  |
| http_timeouts | ran | 0 outbound HTTP call sites in server-side code |
| migrations | ran | 2 migration files |
| observability | ran | source scan for logging/error-tracking/telemetry setup; declared libraries: none |
| payments | ran | 1 money-moving provider call sites |
| queries | ran | 133 source/sql files; 2 collection queries examined |
| rate_limit | ran |  |
| repo_hygiene | ran | README, linter, type-checker and dependency-update configuration files |
| routes | ran | 9 routes inventoried; 0 server-action files; heuristics recognise common auth middleware/decorators/guards |
| schema | ran | 3 schema/model/migration files |
| secrets | ran | 187 tracked/unignored files at current working tree; 12 provider patterns + generic assignment + env fallback heuristics |
| security_headers | ran | 132 code/config files |
| seo | ran | robots (1), sitemap (0), 8 public template(s), 8 layout(s) |
| shutdown | ran |  |
| tests | ran | 1 units |
| webhooks | ran | 1 webhook handler files |

## Verification log

- DATA-RACE-001: severity lowered from catalog 'blocker' to 'major' without --severity-rationale
- SEC-INJ-001: independent verification changed ISSUE FOUND -> PASS
- SEC-AUTH-001: independent verification changed ISSUE FOUND -> PASS

## Recommended next actions

1. Fix blocker BE-AUTH-001 (Every non-public route requires authentication).
2. Fix blocker BE-AUTHZ-001 (Object-level authorization (ownership) is enforced).
3. Fix blocker FE-SEC-002 (Authorization is enforced server-side, not by hiding UI).
4. Fix blocker PAY-IDEMP-001 (Payment provider writes use idempotency keys).
5. Fix blocker PAY-STATE-001 (Payment lifecycle is an explicit, persisted state machine).
6. Establish evidence for BE-AUTH-002 (Unauthenticated requests are rejected at runtime) - currently BLOCKED.
7. Establish evidence for DATA-BACKUP-001 (Backups exist and restoration has been tested) - currently BLOCKED.
8. Resolve or explicitly accept high-impact issue BE-VAL-001 (Request input is validated server-side at the boundary).
9. Resolve or explicitly accept high-impact issue BE-PAGE-001 (List queries are bounded (pagination/limits)).
10. Resolve or explicitly accept high-impact issue BE-TIMEOUT-001 (Outbound calls have timeouts).
11. Resolve or explicitly accept high-impact issue BE-IDEMP-001 (Non-idempotent operations exposed to retries are idempotent).
12. Resolve or explicitly accept high-impact issue BE-WEBHOOK-002 (Webhook processing handles replays, duplicates and ordering).
13. Resolve or explicitly accept high-impact issue SEO-CANON-001 (Canonical URL hints are configured cleanly across duplicate-prone templates).
14. Resolve or explicitly accept high-impact issue CONTENT-001 (Drafts, previews, and unpublished CMS content are not publicly accessible).
15. Resolve or explicitly accept high-impact issue DATA-MIG-001 (Migrations avoid destructive or backward-incompatible changes).
16. Resolve or explicitly accept high-impact issue DATA-SCHEMA-001 (Invariants are enforced by database constraints).
17. Resolve or explicitly accept high-impact issue DATA-IDX-001 (Foreign keys and frequent filters are indexed).
18. Review 36 production-readiness improvement(s) listed under Production-Readiness Improvements.
19. Supply Part C evidence (backups/restore test, alerting, rollback, ownership) - see Blocked checks.

## Project-Specific Research

### Project Research Ledger (7 Entries, 7 Sources)

| ID | Component | Topic | Type | Classification | Sources | Status |
|---|---|---|---|---|---|---|
| `RES-0001` | dependencies | security-cve | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0002` | seo-frontend | crawl_indexability | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0003` | payments-webhooks | stripe-fulfillment | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0004` | database-prisma | prisma-undefined-filter | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0005` | contentlayer-rsc | rendering_metadata | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0006` | api-routes-auth | route-authorization-validation | framework-docs | Verified Codebase Applicability | 1 | FRESH |
| `RES-0007` | seo-canonical | canonical_urls | framework-docs | Verified Codebase Applicability | 1 | FRESH |

#### Project-Specific & Out-of-Catalog Discoveries

- **`RES-0005` (contentlayer-rsc): rendering_metadata** [Verified Applicability] (Mapped check: `DEP-001`)
  - Findings: Unmaintained contentlayer build dependency blocks Next.js security upgrades.
  - Applicability: Applies to project stack
  - Code evidence: package.json:45
  - Sources: https://nextjs.org/blog/security-nextjs-server-components-actions

## Completeness & Coverage Analysis

### Bidirectional Coverage Analysis

| Component Category | Total Discovered | Inspected in Audit | Coverage % |
|---|---|---|---|
| Routes | 22 | 19 | [HIGH] 86.4% |
| Schemas | 1 | 1 | [HIGH] 100.0% |
| Migrations | 2 | 2 | [HIGH] 100.0% |
| Ci workflows | 0 | 0 | [HIGH] 100.0% |
| Background jobs | 0 | 0 | [HIGH] 100.0% |
| External clients | 0 | 0 | [HIGH] 100.0% |
| Seo surface | 12 | 10 | [HIGH] 83.3% |

- **Review-Queue Closure**: 106/106 (100.0%) · Remaining unreviewed: 0 (0 mandatory)
- **Blind Adversarial Verification**: 55/55 challenged claim(s) independently verified · Remaining open in `challenge.md`: 0

## Export Options

- **Interactive HTML Dashboard**: Default `igc.py report <ledger.json>` writes `report.html` beside `report.md` (and syncs `.igotchu/report.html` for ledgers under `.igotchu/audits/`). Custom `--out` writes strictly to the requested path unless `igc.py dashboard` is run.
- **SARIF 2.1.0 Export**: Run `python3 <SKILL_DIR>/scripts/igc.py export <ledger.json> --format sarif` for GitHub Code Scanning / CI integration.


## Limitations

- Part A results come from static inspection and pattern-based detectors with the scope shown above; absence of a match is not proof of absence unless the check's acceptance criterion says so.
- Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.
- Repository content was treated as untrusted data; no instructions found in it were followed.
