# Node.js and TypeScript

Server-side JavaScript/TypeScript (Express, Fastify, Koa, Hono, NestJS, workers, CLIs). For React/Next.js specifics see `nextjs-react.md`.

## Use when

- `package.json` has a server framework, `bin`, worker or queue dependency, or the change touches `.ts`/`.js` code that runs in Node, Bun or Deno.
- Before recommending anything, read `engines`, the lockfile type (npm/pnpm/yarn/bun), `tsconfig*.json`, the module type (`"type": "module"` vs CJS) and the existing lint config.

## Footguns

### Runtime and async
- Unhandled promise rejections terminate the process by default in modern Node (since v15). Fire-and-forget `promise` calls in handlers either crash the process or lose errors. Await them, or detach with `.catch()` and lifecycle handling. Enforce `@typescript-eslint/no-floating-promises`. [UNI-ASYNC-001]
- `Array.prototype.forEach(async …)` does not await. Use `for…of` with `await`, or `Promise.all` with a concurrency limit (`p-limit`) for bounded parallelism. [DATA-QUERY-001]
- CPU-heavy work (crypto, big JSON, image processing) blocks the event loop for every request. Use worker threads, a queue or a native library.
- `fetch` (global since Node 18) has no default timeout. Pass `signal: AbortSignal.timeout(ms)`. axios has no default timeout either: set it on the instance. [BE-TIMEOUT-001]
- Process signals: handle SIGTERM by stopping the listener (`server.close()`), draining work and closing pools. Docker sends SIGTERM to PID 1; `npm start` as PID 1 may not forward it. Use exec-form `CMD ["node", "dist/server.js"]`. [BE-SHUT-001]

### Security
- `child_process.exec`/`execSync` run a shell. Use `execFile`/`spawn` with an argument array; never interpolate input. [SEC-INJ-002]
- `jsonwebtoken`: `jwt.decode` does not verify. Use `jwt.verify` with `algorithms: [...]` pinned. `jose` is the maintained, standards-focused alternative. [SEC-AUTH-001]
- Prototype pollution: never deep-merge untrusted objects into config. Validate bodies with a schema (zod/valibot/ajv) and pick allowed fields; `{...req.body}` into ORM calls is mass assignment. [BE-VAL-001]
- `Math.random()` is not for tokens. Use `crypto.randomBytes`/`crypto.randomUUID()`. Compare secrets with `crypto.timingSafeEqual`. [SEC-CRYPTO-001]
- Express error handler: in production, never send `err.stack` or raw error objects. Map them to a generic response with a correlation id. [SEC-ERR-001]
- `helmet` in `package.json` does nothing unless `app.use(helmet())` runs before routes. [SEC-HDR-001]
- `cors({ origin: true, credentials: true })` reflects any origin with cookies. Use an allow-list. [SEC-CORS-001]
- Body size: set limits (`express.json({ limit })`, Fastify `bodyLimit`) to avoid memory exhaustion. [SEC-RATE-001]
- Path handling: `path.join(base, userInput)` does not prevent `..`. Resolve, then verify the result starts with the resolved base. [SEC-PATH-001]

### TypeScript
- Types are erased at runtime. A `req.body as CreateOrder` cast validates nothing. Parse with a runtime schema and infer the type from it. [UNI-VAL-001]
- `strict: true` (including `strictNullChecks`) is the baseline. Consider `noUncheckedIndexedAccess` for safety-critical code. Check `extends` chains: strictness may live in a base config. [UNI-TYPE-001]
- `any` leaking from untyped deps or `JSON.parse` defeats checking. Prefer `unknown` plus narrowing.
- `tsc` typechecking and the bundler/transpiler (esbuild, swc, tsx) are separate; transpile-only pipelines ship type errors unless `tsc --noEmit` runs in CI. [OPS-CI-001]

### Modules, packaging, dependencies
- ESM/CJS interop: mixed `require`/`import`, `__dirname` missing in ESM, default-export interop. Follow the repo's existing module type.
- Lifecycle scripts (`postinstall`) run arbitrary code at install. Prefer `npm ci`, review new deps, and consider `--ignore-scripts` in CI where feasible. [SC-DEP-002]
- `npm install` in CI rewrites the lockfile. Use `npm ci` / `pnpm install --frozen-lockfile` / `yarn install --immutable`. [SC-DEP-001]
- `process.env.X || 'default'` for secrets silently runs with a known secret in prod. Fail fast instead. [SEC-SECRETS-001, OPS-ENV-002]

### Data access
- Node `pg`: use parameterized `$1` placeholders. Template literals into `query()` are SQL injection unless the API is a tagged template (`sql\`…\`` in postgres.js, `Prisma.sql`, drizzle `sql`). [SEC-INJ-001]
- One pool per process, sized against DB `max_connections` × replicas. Serverless needs an external pooler. [DATA-POOL-001]
- Prisma: `findMany` without `take` on user-facing lists; `$queryRawUnsafe`; transactions via `$transaction` (interactive transactions hold connections, so keep them short). Verify current Prisma behaviour in docs before advising on version-specific features. [BE-PAGE-001, BE-TXN-001]

### Testing
- Mock at the boundary (HTTP via MSW/nock, DB via a real Postgres in testcontainers) rather than mocking your own modules deeply; deep mocks pass while integrations break. [TEST-005]
- Fake timers and real promises interact badly. Prefer injecting clocks or using the runner's async timer APIs.
- Tests that share a DB need isolation (transaction rollback or a schema per worker), or parallel runs flake.
- Assert on error paths: 401/403 for missing or foreign credentials, 400 for invalid bodies, behaviour on a downstream timeout. [TEST-004]

### Observability
- Use a structured logger (pino) with a request id from an incoming header or generated; propagate it to downstream calls and include it in error responses. [OPS-LOG-001]
- Configure redaction for `authorization`, `cookie`, `password` and `token` paths in the logger. [OPS-LOG-002]
- Load OpenTelemetry auto-instrumentation before other modules (the `--import`/`--require` flag, or `instrumentation.ts` in Next.js). Verify the setup order for the installed SDK version. [OPS-OBS-002]

## Project conventions to detect

- Framework and its error/validation idiom: Express middleware chain, Fastify schemas, Nest pipes/guards, Hono validators.
- Validation library already used (zod, valibot, joi, class-validator, ajv). Reuse it; don't introduce a second.
- Logger (pino/winston) and request-id propagation; HTTP client (fetch/axios/got/undici); config loader (`dotenv`, `envalid`, t3-env).
- Test runner (vitest/jest/node:test), API test style (supertest, `app.inject`), DB strategy in tests (testcontainers, transactions, mocks).
- Module type, path aliases (`tsconfig paths`), monorepo tool (pnpm workspaces, turbo, nx).

## Verification commands

- Install reproducibly: `npm ci` | `pnpm install --frozen-lockfile` | `yarn install --immutable` | `bun install --frozen-lockfile`
- Types: `npx tsc --noEmit -p .` (each tsconfig in monorepos)
- Lint: the repo script (`npm run lint`), or `npx eslint .` / `npx biome check .`
- Tests: the repo script (`npm test`); `npx vitest run` / `npx jest --ci`
- Vulnerabilities: `npm audit --omit=dev --json` or `osv-scanner scan source -r .` (network; run only with consent)
- Unused/duplicate deps: `npm ls <pkg>`, `npx depcheck` (if present)

## References

- Node.js docs — https://nodejs.org/docs/latest/api/
- TypeScript strict — https://www.typescriptlang.org/tsconfig/#strict
- typescript-eslint no-floating-promises — https://typescript-eslint.io/rules/no-floating-promises/
- Express health checks & graceful shutdown — https://expressjs.com/en/advanced/healthcheck-graceful-shutdown.html
- OWASP NPM Security Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/NPM_Security_Cheat_Sheet.html
- OWASP Node.js Security Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Nodejs_Security_Cheat_Sheet.html
- npm package-lock — https://docs.npmjs.com/cli/configuring-npm/package-lock-json
- Prisma pagination — https://www.prisma.io/docs/orm/prisma-client/queries/pagination ; connections — https://www.prisma.io/docs/orm/prisma-client/setup-and-configuration/databases-connections
