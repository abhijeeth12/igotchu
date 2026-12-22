# Next.js Server Actions, RSC & React Knowledge Pack

Applies when `next` or `react` is detected in a web application (`BE-ACT-001`, `FS-AUTH-001`, `FE-CACHE-001`, `FE-HYDR-001`, `FE-PERF-001`).

## High-Signal Pitfalls
1. **Server Actions are public POST endpoints**: Every exported `'use server'` function can be invoked directly with arbitrary JSON/FormData. Always authenticate (`verifySession()` / `auth()`), authorize ownership/role, and parse inputs with Zod/Valibot inside the action itself, never relying only on UI conditionals or layout guards.
2. **RSC -> Client prop over-serialization & shared module state**: Passing entire Prisma/ORM records from Server Components to `'use client'` props leaks extra fields (tokens, password hashes, internal flags) in serialized flight HTML. Storing user/session state in module-scope variables during concurrent SSR awaits leaks data across overlapping requests.
3. **Cache poisoning & Next 15/16 defaults**: In Next 15+, `fetch` and `GET` route handlers default to uncached, while `unstable_cache` / `use cache` or static segments sharing user/tenant queries leak cross-tenant responses unless tenant/user keys segment cache entries.
4. **Waterfall awaits & bundle bloat**: Avoid awaiting auth checks or independent DB calls sequentially before `Promise.all()`; avoid coarse `'use client'` wrappers above large trees and watch for hydration mismatches (`window`, `Date.now()`, `localStorage` during render).
5. **False-positive guard**: In Next 15/16 check `proxy.ts` alongside `middleware.ts`, and verify whether routes/actions delegate auth to a central verified wrapper (`authedAction`) before flagging.
