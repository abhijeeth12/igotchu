# SEO Technical Crawlability, Indexing & URL Architecture

Technical SEO failures in web applications usually span multiple configuration, layout, and routing files rather than a single broken tag. Use this guide when auditing public `content_site` or `hybrid_saas` applications (`SEO-CRAWL-001` through `SEO-CRAWL-004`, `SEO-INDEX-001`, `SEO-INDEX-002`, `SEO-CANON-001`, `SEO-URL-001`, `SEO-REDIR-001`, `SEO-RENDER-001`, `SEO-NAV-001`, `SEO-ONPAGE-001`, `SEO-LINK-001`, `SEO-ARCH-001`, `SEO-CONTENT-001`).

---

## 1. Indexability Matrix (Code-to-Runtime Alignment)

Crawling and indexing are distinct mechanisms (Google Search Central / RFC 9309):

| Signal | Controls | Common Failure Mode | Verification |
|---|---|---|---|
| `robots.txt` / `robots.ts` | **Crawling** | Staging `Disallow: /` shipped to prod (`SEO-CRAWL-001`); blocking `/_next/static/` or CSS/JS bundles (`SEO-CRAWL-003`); combining `Disallow:` with `<meta name="robots" content="noindex">` (prevents bots from reading `noindex`). | Inspect `robots.txt` & `robots.ts` production branch; run `igc.py probe seo`. |
| `<meta name="robots">` / `X-Robots-Tag` | **Indexing** | Pre-hydration `noindex` tag removed later by client JS (`SEO-RENDER-001`); staging preview host without `noindex` (`SEO-INDEX-002`). | Check SSR initial HTML and `next.config`/`vercel.json`/`middleware` headers. |
| `<link rel="canonical">` / `Link: canonical` | **URL Consolidation Hint** | Strong hint (not a strict directive). Static root layout canonical collapsing all child routes onto `/` (`SEO-CANON-001`); missing `metadataBase` emitting `http://localhost` (`SEO-INDEX-002`). | Inspect `layout.*` + child `page.*` overrides and live HTML `canonical`. |
| HTTP Status Codes | **Existence / permanence** | Dynamic `[slug]` routes invoking `notFound()` inside `<Suspense>`/`loading.tsx` boundaries flush HTTP `200` headers before rejecting (`SEO-INDEX-001`). Note: Next.js 15+ blocks streaming for `htmlLimitedBots` and injects `<meta name="robots" content="noindex">`, yet browsers and non-listed bots/probes still receive HTTP `200`. | Call `notFound()` in `generateMetadata()` when existence can be checked early; run 404 canary in `probe seo`. |

---

## 2. Framework Implementation Patterns & Cross-File Traps

1. **Sitemaps (`SEO-CRAWL-002`):**
   - Never assume an installed package (`next-sitemap`, `@astrojs/sitemap`) produces a sitemap without verifying its config or generated output.
   - Dynamic `app/sitemap.ts` reading CMS/database tables can freeze at build time unless `export const dynamic = 'force-dynamic'` or `export const revalidate` is declared.
   - Setting `lastModified: new Date()` dynamically on every build/request causes search engines to discount `lastmod`; derive dates from real content update timestamps.
   - Filter out `draft`/`unpublished`/`archived` records and shard sitemaps cleanly if URL counts exceed 50,000 URLs or 50 MB uncompressed.

2. **Trailing Slash, Host & Redirect Synchronization (`SEO-URL-001`, `SEO-REDIR-001`):**
   - Correlate framework router config (`next.config.*` `trailingSlash`, host redirects) against canonical builders and `sitemap.ts` emitters so sitemaps never list URLs that immediately `301`/`308` redirect.
   - Prefer permanent `301`/`308` codes for retired/moved URLs (`permanent: true` in Next.js); trace multi-file redirect maps for `A -> B -> C` chains (exclude intentional auth/login `302` flows).

3. **JavaScript Rendering & Pre-Hydration Directives (`SEO-RENDER-001`):**
   - While Googlebot runs a two-wave Chromium rendering pass, Bingbot has stricter JS budgets and AI search fetchers (`OAI-SearchBot`, `ClaudeBot`, `PerplexityBot`) generally inspect raw initial HTML only.
   - Check public routes for top-level `'use client'` directives paired with `useEffect` data fetching, empty `<div id="root"></div>` SPA shells without prerendering, or `useEffect` mutating `<title>` / `<meta name="robots">`.

4. **Faceted URLs, Programmatic Templates & Navigation (`SEO-CRAWL-004`, `SEO-NAV-001`, `SEO-ARCH-001`, `SEO-CONTENT-001`):**
   - Distinguish client-state filter controls (safe) from multi-parameter `<Link href="?sort=&color=&size=">` builders or un-noindexed `/search` routes (`SEO-CRAWL-004`).
   - Verify primary navigation and pagination render standard `<a href>` elements rather than `<div onClick={router.push}>` (`SEO-NAV-001`).
   - On dynamic `[slug]` / programmatic pages, confirm empty query results trigger `notFound()` or `noindex` rather than thin HTTP `200` doorway shells (`SEO-CONTENT-001`).

---

## 3. Severity Calibration & False-Positive Avoidances

- **High/Blocker (`--kind issue`):** Production `Disallow: /`, production `metadataBase`/canonicals resolving to `localhost` or staging URLs, CSR blank shells on organic-search pages, CSS/JS blocked in `robots.txt`.
- **Minor / Do Not Over-Flag:** Platforms like Vercel/Netlify add `X-Robots-Tag: noindex` automatically on default preview URLs (`SEO-INDEX-002`: confirm hosting defaults before calling missing repo headers a bug). Do not penalize missing `<h1>` on `page.tsx` when `<h1>` is rendered by a child `<Hero>` component (`SEO-ONPAGE-001`). Never apply arbitrary title/description character-count cutoffs (`SEO-META-001`).

## Authoritative References

- Google Search Central (Crawling & Indexing): https://developers.google.com/search/docs/crawling-indexing
- RFC 9309 (Robots Exclusion Protocol): https://www.rfc-editor.org/rfc/rfc9309.html
- JavaScript SEO Basics: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
- Bing Webmaster Guidelines: https://www.bing.com/webmasters/help/webmasters-guidelines-30fba23a
- Search Essentials Spam Policies: https://developers.google.com/search/docs/essentials/spam-policies
