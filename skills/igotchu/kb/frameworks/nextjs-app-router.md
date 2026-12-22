# Next.js App Router SEO Knowledge Pack

Applies when `next` is detected in a public or hybrid SaaS application.

## High-Signal Pitfalls
1. **Next.js 16 `proxy.ts` vs `middleware.ts`**: Next.js 16 renamed `middleware.ts` to `proxy.ts`. Check both filenames for i18n redirects, bot protection (Arcjet/Cloudflare), `X-Robots-Tag` headers, and auth rewrites.
2. **`metadataBase` & `localhost` fallback**: Without `metadataBase` in the root layout, relative Open Graph images and canonical URLs fail or resolve incorrectly. Guard `getBaseUrl()` so production builds fail or resolve a verified host rather than silently emitting `http://localhost:3000`.
3. **`sitemap.ts` + `alternates.languages`**: Next.js does NOT auto-include the `<loc>` URL's own language in `alternates.languages`. Filtering out `defaultLocale` omits the self-referencing `<xhtml:link>` and breaks hreflang reciprocity. Also avoid `lastModified: new Date()` and declare `dynamic` / `revalidate` when reading CMS/DB rows.
4. **Trailing Slash Alignment**: Next.js defaults to `trailingSlash: false` (stripping `/` via HTTP 308). Ensure `<Link href>`, `sitemap.ts`, and `alternates.canonical` follow the same trailing-slash policy.
5. **Streaming SSR & `notFound()`**: Inside `<Suspense>` or alongside `loading.tsx`, calling `notFound()` after headers flush emits HTTP 200 (with injected `noindex` for limited bots) instead of HTTP 404. Validate slug existence in `generateMetadata()` when possible, and ensure a localized `not-found.tsx` exists.
6. **Public vs Auth Boundary**: Never rely solely on `Disallow: /dashboard` in `robots.ts` (especially when `/fr/dashboard` exists). Add `robots: { index: false, follow: false }` on `(auth)` layouts/pages and enforce server-side session checks.
