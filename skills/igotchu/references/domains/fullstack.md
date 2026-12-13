# Full-stack engineering

The seams between client and server that live in one repository: contracts, session boundaries, authorization across layers, caching across layers, error propagation and deploy-time compatibility. Load together with `backend.md` and `frontend.md`.

## When this applies

- Discovery shows both `frontend_web`/`spa` and `http_server` in the same unit (Next.js, Nuxt, Remix, SvelteKit, Rails+views) or in sibling monorepo units that talk to each other.
- Server actions (`'use server'`), loaders, `getServerSideProps`, tRPC routers, GraphQL resolvers consumed by in-repo UI.
- Does NOT apply when the client only consumes third-party APIs, or when the backend's consumers are all outside the repo (use backend.md versioning guidance instead).

## Commonly overlooked — by task

### Feature spanning UI and API
- One contract: shared types/schema (tRPC, OpenAPI codegen, GraphQL codegen, shared zod) or contract tests. [FS-CONTRACT-001]
- Validation defined once and enforced on the server; client reuses it for UX. [FE-FORM-001, BE-VAL-001]
- Authorization lives on the server path the UI calls; hidden buttons are not security. [FE-SEC-002, BE-AUTHZ-001]
- Every server-reachable entry point counted: route handlers, server actions, loaders, RPC procedures, resolvers. [FS-AUTH-001, BE-AUTH-001]
- Error shape the UI can render (field errors vs generic) and correlation id shown/logged. [BE-ERR-001]

### Server actions / loaders / RPC procedures
- Each is a public endpoint: authenticate and authorize inside it (middleware matchers often miss them). [FS-AUTH-001]
- Validate arguments — they are client-controlled even when typed. [BE-VAL-001]
- Return only what the UI needs; avoid serializing whole ORM objects into page props.
- Mutations followed by cache revalidation of the affected routes/queries.

### Sessions and auth boundaries
- Session read on the server for SSR; same session semantics in API routes and actions.
- Cookie flags and CSRF for cookie sessions (framework actions may include origin checks — confirm). [SEC-SESS-001, SEC-CSRF-001]
- Middleware-based protection: confirm matcher covers every protected path, including API and action endpoints.
- Logout/role change: revoke server sessions and clear cached per-user data.

### Caching across layers
- Layers: CDN, framework data/route cache, server cache, client query cache, browser HTTP cache.
- Per-user responses marked private/no-store; never cached at a shared layer. [BE-CACHE-001]
- Writes invalidate every layer that holds the data, or TTLs match the staleness the product tolerates.

### Data consistency end to end
- Optimistic UI rolls back on server rejection; server is source of truth.
- Concurrent edits: version field / last-write-wins decision made explicitly. [BE-CONC-001]
- Double submit guarded in UI and idempotent on server. [BE-IDEMP-001]

### Changing an API used by the UI
- Deploy skew: old client bundles call the new server for minutes–hours (and mobile for months). Make changes additive; remove after clients are gone. [FS-COMPAT-001, BE-API-001]
- Migrations compatible with both old and new server versions during rollout. [DATA-MIG-001]
- Feature flags for behaviour that needs coordinated release.

### Error propagation
- Map server errors to user-facing states deliberately: validation (400) → field messages; auth (401) → re-login; forbidden (403) → no-access view; conflict (409) → reload/merge prompt; 5xx/timeouts → retry with preserved input. [FE-STATE-001, BE-ERR-001]
- Never surface raw server messages, stack traces or SQL errors in the UI. [SEC-ERR-001]
- Propagate a correlation/request id from server responses into client error reports so UI errors can be traced to server logs. [OPS-LOG-001, OPS-OBS-001]
- Errors thrown in server components/actions reach an error boundary/route, not a blank page. [FE-ERR-001]

### Integration testing across the seam
- At least one test per critical journey exercises real UI → real server handler → test database (not mocks of your own API). [TEST-005]
- Include the failure path: unauthorized user, invalid submission, server error shown correctly. [TEST-004]
- Run against a production build when SSR/caching behaviour matters (dev servers skip caches).
- Seed data per test; never depend on shared mutable fixtures across parallel tests.

### Monorepo shared packages
- Shared package changes trigger tests of all dependents.
- No server-only code (secrets, DB clients) importable from client packages; enforce with package boundaries. [SEC-SECRETS-004]

## Standards

**Mandatory**
- Auth and authz on every server entry point including actions/loaders. [FS-AUTH-001, BE-AUTH-001, BE-AUTHZ-001]
- Server-side validation of all client-supplied data. [FE-FORM-001, BE-VAL-001]
- No secrets or server-only data in client bundles or serialized props. [SEC-SECRETS-004]

**Conditionally mandatory**
- CSRF defence with cookie sessions. [SEC-CSRF-001]
- Backward-compatible API changes when clients deploy independently (mobile, cached bundles, partners). [FS-COMPAT-001]

**Strongly recommended**
- Typed/schema-checked contract between UI and API. [FS-CONTRACT-001]
- Integration/e2e tests for top critical journeys. [TEST-005]
- Consistent error contract with correlation ids. [BE-ERR-001]
- Explicit cache scoping and invalidation. [BE-CACHE-001]

**Optional / later**
- Contract tests against a published schema for external consumers.
- Preview environments per PR.

## Decisions and trade-offs

- **Shared types vs generated client vs contract tests.** Default: shared schema (tRPC/zod) in a TS monorepo; OpenAPI codegen when other languages or external consumers exist; contract tests when teams/repos are separate.
- **Server actions vs API routes.** Default: follow framework convention; API routes when non-UI clients (mobile, partners, webhooks) need the endpoint. Actions still need the same authz and validation.
- **Middleware auth vs per-handler auth.** Default: both — middleware for coarse gating/redirects, per-handler checks for authorization. Middleware alone misses non-matched paths and object-level rules.
- **BFF vs direct client-to-service calls.** Default: BFF (the full-stack server) holds tokens and aggregates; direct calls only to public, token-scoped APIs.

## Don't overengineer

- No separate API service for an app with one web client — the framework's server is the backend.
- No GraphQL to serve a single UI with a handful of screens.
- No versioned API for an in-repo client deployed atomically and without long-lived caches.
- No state-sync framework when request/response with revalidation works.

## How to verify

- Call each server action/route directly (curl or test client) without a session and as another user → rejected. `igc.py audit` lists server-action files lacking auth checks (FS-AUTH-001) and routes (BE-AUTH-001).
- Contract: change a field type in the server schema; typecheck/contract tests fail.
- Skew: run previous client build against new server in CI or staging smoke test.
- Cache: log in as user A then B; B never sees A's data via SSR/CDN cache.
- E2E for the critical journeys from PROFILE.md, including failure paths.

## References

- https://nextjs.org/docs/app/guides/authentication
- https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- https://swagger.io/specification/
- https://martinfowler.com/bliki/ParallelChange.html
- https://www.rfc-editor.org/rfc/rfc9457
- https://playwright.dev/docs/intro
