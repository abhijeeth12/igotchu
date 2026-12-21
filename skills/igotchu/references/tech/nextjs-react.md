# Next.js and React

React SPAs (Vite, CRA-era apps) and Next.js (App Router and Pages Router), including server components, server actions and route handlers.

## Use when

- `next`, `react`, `@remix-run/*` or `@tanstack/react-start` is present, or the change touches `.tsx`/`.jsx` components, `app/`, `pages/`, `middleware.ts` or `next.config.*`.
- First read: Next.js and React major versions in the lockfile, App Router vs Pages Router (`app/` vs `pages/`), the auth library (Auth.js/NextAuth, Clerk, Supabase, custom), the data-fetching library (TanStack Query, SWR, server components) and the deployment target. Next.js caching and request APIs change between majors: verify behaviour in the docs for the installed version before advising.

## Footguns

### Server/client boundary (Next.js App Router)
- Server actions (`'use server'`) are public POST endpoints callable with any arguments. Each one must authenticate, authorize the specific object and validate input, exactly like an API route. A page that only renders the form for admins does not protect the action. [FS-AUTH-001, BE-AUTHZ-001, BE-VAL-001]
- Route handlers (`app/**/route.ts`) and `pages/api/*` are API endpoints: same rules. [BE-AUTH-001]
- `middleware.ts` auth only covers paths its `matcher` includes, and middleware should not be the only authorization layer. Check data access close to the data too. Verify current Next.js guidance on middleware-based auth for the installed version. [BE-AUTH-001, FS-AUTH-001]
- Anything passed from a server component to a client component is serialized to the browser. Do not pass full DB rows with private fields; select explicit fields. [FE-SEC-002]
- Only `NEXT_PUBLIC_*` vars reach the browser, and they are fully public; never put secrets there. Import server-only modules with `import 'server-only'` to fail the build if they leak into client bundles. [SEC-SECRETS-004]
- Caching: fetch/data caching defaults have changed across majors (verify the installed version). Personalized data must never be cached in a shared cache; check `cookies()`/`headers()` usage, `revalidate` and route segment config. [BE-CACHE-001]

### Rendering and data
- `dangerouslySetInnerHTML` with CMS/user/markdown HTML needs sanitization (DOMPurify / isomorphic-dompurify) or structured rendering. [FE-XSS-001]
- `href={userInput}` allows `javascript:` URLs. Validate the URL scheme. [FE-XSS-001]
- Every async UI needs loading, empty, error and success states; App Router uses `loading.tsx`/`error.tsx`/`not-found.tsx` per segment, SPAs use error boundaries plus query states. [FE-STATE-001, FE-ERR-001]
- `useEffect` data fetching races: ignore stale responses (AbortController or a query library); avoid fetch waterfalls.
- Hydration mismatches from `Date.now()`, `Math.random()`, locale formatting or `window` access during render.
- Keys from array index on reorderable lists cause state bugs.

### Auth tokens and sessions
- Do not keep long-lived tokens in `localStorage` (XSS-readable). Prefer HttpOnly, Secure, SameSite cookies set by the server. [FE-SEC-001, SEC-SESS-001]
- Cookie-authenticated mutations need CSRF protection. Server actions have built-in origin checks in recent Next.js versions (verify for the installed version and any custom route handlers). [SEC-CSRF-001]

### Performance and accessibility
- `next/image` needs `width`/`height` (or `fill` plus a sized container) and `alt`; mark the LCP image `priority`. [FE-A11Y-001, FE-PERF-002]
- Don't mark large trees `'use client'`; client boundaries pull dependencies into the bundle. Lazy-load heavy, below-the-fold components (`next/dynamic`, `React.lazy`). [FE-PERF-001]
- Use `next/font` or self-hosted fonts to avoid layout shift; keep third-party scripts on `next/script` with an appropriate strategy.
- Interactive elements are `<button>`/`<a>`, not clickable `<div>`s; forms have labels; `<html lang>` is set in the root layout. [FE-A11Y-003, FE-A11Y-002]

### SEO (public pages only)
- Configure explicit production `metadataBase` in the root `layout.tsx` (never unguarded `http://localhost:3000` fallbacks outside `NODE_ENV === 'development'`) so relative `alternates.canonical` and `openGraph.images` resolve properly (`SEO-CANON-001`, `SEO-OG-001`, `SEO-INDEX-002`).
- Use `title: { template: '%s | Brand', default: 'Brand' }` in root layouts plus per-route `metadata` / `generateMetadata` overrides rather than static root canonicals (`SEO-META-001`, `SEO-CANON-001`).
- Keep `trailingSlash` in `next.config.*` aligned with `sitemap.ts` URL builders and canonical paths (`SEO-URL-001`).
- App Router `robots.ts` and `sitemap.ts`: avoid shipping unconditional `disallow: '/'`; declare `export const dynamic = 'force-dynamic'` or `revalidate` on CMS-backed `sitemap.ts` so routes stay fresh; derive `lastModified` from content timestamps instead of `new Date()` (`SEO-CRAWL-001`, `SEO-CRAWL-002`).
- Streaming `notFound()` behavior: Next.js 15+ blocks streaming for `htmlLimitedBots` and automatically injects `<meta name="robots" content="noindex" />` during streaming `notFound()`, yet `notFound()` invoked inside `<Suspense>` or below `loading.tsx` still flushes HTTP `200` headers to browsers and custom/AI fetchers unless existence is validated inside `generateMetadata()` (`SEO-INDEX-001`).
- Never mark full public `page.tsx` routes `'use client'` when they fetch primary copy inside `useEffect`, and keep `<Image priority>` (never `loading="lazy"`) on above-the-fold hero visuals (`SEO-RENDER-001`, `SEO-MEDIA-001`).
- Escape `<` as `\u003c` inside `<script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema).replace(/</g, '\\u003c') }} />` (`SEO-SD-002`).
- Draft mode routes (`draftMode().enable()`) must verify a signed/secret token and user authorization (`CONTENT-001`).

### Forms and mutations
- Validate server-side in the action or route with the same schema the client uses (zod shared module); client validation is UX only. [FE-FORM-001]
- After a mutation, revalidate the affected paths/tags or update the query cache; stale UI after save is the most common report.
- Disable double-submit (pending state) *and* make the server operation idempotent. The button alone is not protection. [BE-IDEMP-001]
- Return typed error states from actions (field errors, generic failure) and render them accessibly (`aria-live`, associated with inputs). [FE-STATE-001]

### Testing
- Testing Library: query by role and label (mirrors accessibility), not by class or test id. [FE-A11Y-003]
- Server actions and route handlers are unit-testable as functions. Test unauthorized calls directly, not just through the UI. [FS-AUTH-001, TEST-004]
- Run e2e against a production build (`next build && next start`), not dev mode, because caching and rendering differ.

## Project conventions to detect

- Router type and directory conventions (route groups `(group)`, colocated components, `src/` prefix).
- Where auth is checked: a `lib/auth`/DAL helper, middleware, or each page. Reuse the existing helper in new actions and routes.
- Data layer: Prisma/Drizzle in server components, tRPC, REST via fetch, TanStack Query on the client.
- Form handling (react-hook-form + zod, server actions with `useActionState`), styling system, component library.
- Test setup: Vitest/Jest + Testing Library for components, Playwright/Cypress for e2e, MSW for API mocks.

## Verification commands

- Types: `npx tsc --noEmit`
- Lint: `npm run lint` (eslint with the Next.js config) / `npx biome check .`
- Build (catches server/client boundary and route config errors): `npm run build`
- Unit/component tests: `npm test` (`vitest run` / `jest`)
- E2E: `npx playwright test` (and `@axe-core/playwright` for accessibility checks) against `next start`
- Bundle review: build output route sizes; `@next/bundle-analyzer` if configured
- Lighthouse on key routes (Part B): performance, accessibility, SEO

## References

- Next.js authentication guide — https://nextjs.org/docs/app/guides/authentication
- Next.js environment variables — https://nextjs.org/docs/app/guides/environment-variables
- Next.js draft mode — https://nextjs.org/docs/app/guides/draft-mode
- React error boundaries — https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary
- Vite env and modes — https://vite.dev/guide/env-and-mode
- Web Vitals — https://web.dev/articles/vitals ; code splitting — https://web.dev/articles/reduce-javascript-payloads-with-code-splitting
- OWASP XSS Prevention Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- WCAG 2.2 — https://www.w3.org/TR/WCAG22/
