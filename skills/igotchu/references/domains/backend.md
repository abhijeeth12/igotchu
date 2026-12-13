# Backend engineering

Server-side services that expose HTTP/RPC APIs, process background work, and own data consistency at the boundary between untrusted clients and trusted state.

## When this applies

- Discovery signals `http_server` or `service` are **strong** (framework imported and a server is constructed, route files exist), or `background_jobs` / `webhooks` are observed.
- Route files (`app/**/route.ts`, `pages/api/**`), controllers, `@app.get`, `router.post`, NestJS decorators, Go `HandleFunc`.
- Serverless functions count: each handler is an endpoint with the same obligations.
- Does NOT apply just because `express`/`fastapi` is in a manifest with no import (weak signal → confirm first). A pure library, CLI, or static site is not a backend.

## Commonly overlooked — by task

### New API endpoint
- Who may call it? Default-deny; is it on an explicit public list or behind auth? [BE-AUTH-001]
- Does it take an object id? Is the lookup scoped to the caller/tenant, not just "logged in"? [BE-AUTHZ-001]
- Is it privileged (admin, billing, export, impersonation)? Role/permission checked server-side? [BE-AUTHZ-002]
- Body/query/params validated with a schema; only allow-listed fields persisted (no `create(req.body)`)? [BE-VAL-001, UNI-VAL-001]
- Returns a list? Enforced limit + max page size, stable sort, cursor for large sets? [BE-PAGE-001]
- Could the response leak fields (password hash, internal ids, other users' PII)? Use an explicit response DTO.
- Errors: consistent status codes and body shape; no stack traces or SQL text to clients. [BE-ERR-001, SEC-ERR-001]
- Expensive or abusable (login, OTP, search, export, LLM)? Rate limit keyed by IP and account. [SEC-RATE-001]
- Will clients retry it (mobile, flaky networks, double-click)? Idempotency for create/charge/send. [BE-IDEMP-001]
- Tests for 401, 403 (other user's object), 400 (invalid), 404, and the happy path. [TEST-004]

### Changing an existing API contract
- Who consumes it outside this repo (mobile apps that can't be force-updated, partners)? [BE-API-001]
- Additive change only (new optional fields); never rename/remove/retype in place — add, migrate, deprecate. [BE-API-001, FS-COMPAT-001]
- Enum values added: will old clients crash on unknown values?

### Database write path
- More than one write? Wrap in a transaction; no network calls inside long transactions. [BE-TXN-001]
- Read-then-write on counters/balances/stock/quotas/uniqueness? Atomic `UPDATE … WHERE`, `SELECT … FOR UPDATE`, optimistic version, or unique constraint. [BE-CONC-001, DATA-SCHEMA-001]
- Side effect after commit (email, event, webhook)? Transactional outbox or tolerate duplicates; never "write DB, then publish, hope both succeed". [BE-TXN-001]
- Queries parameterized, including ORM raw escapes. [SEC-INJ-001]
- Queries inside loops (N+1)? [DATA-QUERY-001]

### Background job / queue consumer
- Delivery is at-least-once: is the handler idempotent (dedupe key, natural idempotency, state check)? [BE-JOB-001]
- Retry limit, exponential backoff with jitter, and only for transient errors. [BE-RETRY-001]
- Where do exhausted jobs go, who is alerted, how are they replayed? [BE-JOB-002]
- Partial failure mid-job: can it resume or compensate? Poison messages isolated?
- Job carries tenant/user context and re-checks authorization at execution time. [SEC-MT-001]
- Worker drains on SIGTERM; visibility timeout > max job duration. [BE-SHUT-001]

### Calling a third-party service
- Connect + read timeout below your own request deadline. [BE-TIMEOUT-001]
- Retries bounded and only for idempotent operations (or with the provider's idempotency key). [BE-RETRY-001]
- Defined behaviour when it is down: fail fast, degrade, queue? Ask product if unclear. 
- Outbound URL influenced by the user? SSRF allow-list. [SEC-SSRF-001]
- TLS verification on; credentials from env/secret store. [SEC-TLS-001, SEC-SECRETS-001]
- Response validated before use — third parties are untrusted input. [UNI-VAL-001]

### Webhook receiver
- Signature verified on the raw body before any action. [BE-WEBHOOK-001]
- Duplicate/replayed/out-of-order events: dedupe by event id, timestamp tolerance, guarded state transitions. [BE-WEBHOOK-002]
- Return 2xx fast; process asynchronously if slow (providers time out and retry).
- Endpoint excluded from CSRF/session auth but NOT from signature checks.

### Caching
- Key includes everything that varies the response (user, tenant, locale, permissions). [BE-CACHE-001]
- Invalidation on write path, or TTL matching tolerated staleness; stampede protection for hot keys.
- Never cache authorization decisions longer than role changes may take effect.

### File upload / download
- Size limit, content-type sniffing, generated names, storage outside web root, presigned URLs scoped and short-lived. [SEC-UPLOAD-001]
- Download path built from ids, not user-supplied paths. [SEC-PATH-001]

### Multi-tenant feature
- Central enforcement (RLS, scoped repository, middleware), not per-query discipline. [SEC-MT-001]
- Cache keys, search indexes, background jobs, exports and logs carry tenant scope. [BE-CACHE-001]
- Cross-tenant test with two tenants' credentials. [SEC-MT-002]

### Deployable service
- Health/readiness endpoints; readiness checks critical dependencies. [BE-HEALTH-001]
- Graceful shutdown and connection draining. [BE-SHUT-001]
- Config validated at startup; env vars documented. [OPS-ENV-002, OPS-ENV-001]
- Structured logs with request id; no secrets/PII in logs; errors tracked. [OPS-LOG-001, OPS-LOG-002, OPS-OBS-001]

## Standards

**Mandatory**
- Authentication on every non-public route; public routes are an explicit list. [BE-AUTH-001]
- Object-level and function-level authorization server-side. [BE-AUTHZ-001, BE-AUTHZ-002]
- Server-side schema validation and allow-listed persistence. [BE-VAL-001]
- Parameterized queries; no shell/eval with request data. [SEC-INJ-001, SEC-INJ-002, SEC-INJ-003]
- Bounded list queries. [BE-PAGE-001]
- Timeouts on every outbound call. [BE-TIMEOUT-001]
- Atomic multi-write operations. [BE-TXN-001]
- Generic client errors, details in logs. [SEC-ERR-001]
- Webhooks verify signatures and dedupe events (when webhooks exist). [BE-WEBHOOK-001, BE-WEBHOOK-002]
- Background jobs idempotent with bounded retries (when jobs exist). [BE-JOB-001]

**Conditionally mandatory**
- Idempotency for create/charge/send endpoints that clients or queues may repeat. [BE-IDEMP-001]
- Concurrency control where balances, stock, quotas or uniqueness are checked then written. [BE-CONC-001]
- Tenant isolation enforced centrally when data belongs to tenants. [SEC-MT-001]
- Versioning/deprecation when consumers outside the repo exist. [BE-API-001]
- CSRF defence when browsers authenticate with cookies. [SEC-CSRF-001]

**Strongly recommended**
- RFC 9457 problem-details error contract via a central handler. [BE-ERR-001]
- Rate limiting on auth and expensive endpoints. [SEC-RATE-001]
- Health/readiness endpoints; graceful shutdown. [BE-HEALTH-001, BE-SHUT-001]
- DLQ/failed-job store with alerting and replay. [BE-JOB-002]
- Retries with exponential backoff + jitter. [BE-RETRY-001]

**Optional / later**
- Load tests against expected peak. [BE-LOAD-001]
- Circuit breakers, bulkheads — only after a dependency has caused cascading failure.

## Decisions and trade-offs

- **Sync vs async processing.** Default: synchronous request/response. Go async (queue) when work exceeds ~a few seconds, must survive caller disconnect, or needs retries. Cost: at-least-once semantics, idempotency, DLQ, monitoring, eventual-consistency UX.
- **Offset vs cursor pagination.** Default: offset with a max page size for small/admin lists. Cursor (keyset) when tables are large, sorted by time, or written concurrently. Cost: no random page access, sort must be on a unique key.
- **Optimistic vs pessimistic concurrency.** Default: atomic conditional `UPDATE` or unique constraint. Optimistic version column for user-edited records with low contention; `SELECT … FOR UPDATE` for short hot-row critical sections. Cost: retries vs lock contention.
- **Where authorization lives.** Default: a policy function per resource called from the service layer, plus query scoping. Avoid scattering checks in controllers. Central RLS when multi-tenant and the DB supports it.
- **REST vs RPC/GraphQL.** Default: follow the existing style in the repo. GraphQL adds query-cost limits, per-field authz and N+1 batching obligations.
- **Monolith vs services.** Default: modular monolith. Split only for independent scaling, deployment cadence, team ownership or isolation requirements — each split adds network failure modes, distributed transactions and ops cost.

## Don't overengineer

- No distributed lock until more than one process writes the same resource and a DB constraint or row lock cannot express the invariant.
- No message broker for work that completes in under a second and needs no retries; a DB-backed job table is enough before high throughput.
- No cache until a measured hot path exists; caching adds invalidation bugs.
- No circuit breaker library until timeouts + bounded retries have proven insufficient.
- No API versioning scheme for an API with a single in-repo consumer deployed atomically.
- No microservice split to "organize code" — use modules.

## How to verify

- Authn/authz tests: unauthenticated (401), other user's object (403/404), insufficient role (403), cross-tenant. `igc.py probe auth --base-url http://localhost:PORT --ledger <ledger>` for parameter-free GET routes.
- Validation: invalid types, missing fields, extra fields (mass assignment), oversize payloads → 400 and no persistence.
- Idempotency/concurrency: send the same request twice and N in parallel; assert one effect and correct totals.
- Timeouts: stub the dependency to hang; assert the request fails within budget with a defined error.
- Partial failure: fail the second write / the publish; assert rollback or compensating state.
- Jobs: run the handler twice with the same message; poison message lands in DLQ.
- Static: `igc.py triage` on the change; `igc.py audit --focus security` for route inventory, injection, secrets; review-queue items BE-AUTHZ-001 lists id-parameterized routes.

## References

- https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/
- https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
- https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/
- https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- https://www.rfc-editor.org/rfc/rfc9457
- https://docs.stripe.com/api/idempotent_requests
- https://microservices.io/patterns/data/transactional-outbox.html
- https://www.postgresql.org/docs/current/explicit-locking.html
- https://sre.google/sre-book/addressing-cascading-failures/
- https://12factor.net/disposability
- https://docs.stripe.com/webhooks#verify-events
