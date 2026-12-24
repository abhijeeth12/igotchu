# Igotchu SEO Audit Report: `vercel-commerce` (v2)

- **Target repository:** `<isolated-seo-eval>/igotchu\vercel-commerce` @ `f7521d57`
- **Audit mode:** Audit-only (no target application files modified; audit artifacts stored in `.igotchu/audits/seo-v2/`)
- **Pipeline:** `igc.py init` -> `kb-retrieve --focus seo` -> `research-plan --init-audit-dir` -> 8 targeted `search_web` queries + `igc.py research` -> `research-verify` -> `audit --focus seo --online` -> `record` -> `verify` -> fresh source-first verifier challenge on 4 major claims -> `coverage` -> `report`
- **Disposition:** **CONDITIONALLY READY** (0 blockers, 4 major issues, 12 minor issues/improvements, 1 info recommendation, 14 passed, 4 not applicable, 3 blocked)
- **Web research executed:** 8 `search_web` queries (all recorded as `RES-0001` through `RES-0008` in `.igotchu/research.json`)
- **Coverage:** SEO surface 8/8 (100.0%); Routes 5/7 (71.4%)

---

## Summary Counts by Severity

| State | Total | Blocker | Major | Minor | Info |
|---|---|---|---|---|---|
| ISSUE FOUND | 17 | 0 | 4 | 12 | 1 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |
| BLOCKED | 3 | 0 | 0 | 3 | 0 |
| NOT APPLICABLE | 4 | 0 | 1 | 2 | 1 |
| PASS | 14 | 0 | 1 | 13 | 0 |

Breakdown of the 17 `ISSUE FOUND` items by category:
- **Confirmed Issues (12):** 4 `major` (all independently verified via `--verify --by verifier`), 8 `minor`
- **Production-Readiness Improvements (4):** 4 `minor` (`SEO-ARCH-001`, `SEO-EEAT-001`, `SEO-RENDER-001`, `SEO-SD-001`)
- **Optional Recommendations (1):** 1 `info` (`SEO-AI-001`)

---

## Top 5 Findings

### 1. [MAJOR] `SEO-SD-002`: Unescaped JSON-LD `dangerouslySetInnerHTML` (`</script>` breakout XSS)
- **Location:** `app/product/[handle]/page.tsx:79`
- **Evidence:** Passes raw `JSON.stringify(productJsonLd)` directly into `dangerouslySetInnerHTML` without replacing `<` with `\u003c`.
- **Impact:** If any Shopify product title or description contains `</script>`, it breaks out of the `<script type="application/ld+json">` tag and enables stored XSS.
- **Fix:** Replace `JSON.stringify(productJsonLd)` with `JSON.stringify(productJsonLd).replace(/</g, "\\u003c")`, per Next.js official JSON-LD guidance.
- **Verification:** Independently verified by verifier pass.

### 2. [MAJOR] `SEO-INDEX-002`: Unguarded `http://localhost:3000` `baseUrl` fallback and missing staging `noindex`
- **Location:** `lib/utils.ts:3-5`, `app/layout.tsx:14`, `app/robots.ts:10-11`, `app/sitemap.ts:16`
- **Evidence:** `baseUrl` falls back to `"http://localhost:3000"` whenever `VERCEL_PROJECT_PRODUCTION_URL` is unset. This propagates `http://localhost:3000` into `metadataBase`, `robots.txt` (`sitemap` and `host`), and all `sitemap.xml` URLs on non-Vercel or custom deployments. No app-level `X-Robots-Tag: noindex` header exists for staging/preview hosts.
- **Impact:** Corrupts canonical origins, sitemap `<loc>` URLs, and Open Graph URL resolution outside Vercel production environments.
- **Fix:** Require an explicit production origin environment variable (e.g. `SITE_URL` with build/runtime validation) and emit `X-Robots-Tag: noindex` on non-production hosts.
- **Verification:** Independently verified by verifier pass.

### 3. [MAJOR] `SEO-CANON-001`: Zero `rel="canonical"` / `alternates.canonical` declarations across all public templates
- **Location:** `app/page.tsx:5`, `app/product/[handle]/page.tsx:24`, `app/search/[collection]/page.tsx:17`, `app/[page]/page.tsx:15`
- **Evidence:** No template in `app/` declares `alternates.canonical` despite parameterized URLs (`?q=`, `?sort=`, `?image=`, and product variant query params).
- **Impact:** Search engines lack explicit consolidation hints across sorted collection views, product variant query strings, and gallery image query params.
- **Fix:** Add resolved per-route `alternates.canonical` on home, product, collection, and CMS page metadata.
- **Verification:** Independently verified by verifier pass.

### 4. [MAJOR] `SEO-CRAWL-002`: Sitemap defects (request-time `lastmod`, `/search` inclusion, `force-dynamic`, and `first: 100` cap)
- **Location:** `app/sitemap.ts:10,17,48`, `lib/shopify/index.ts:389`, `lib/shopify/queries/product.ts:18`, `lib/shopify/queries/collection.ts:27`, `lib/shopify/queries/page.ts:32`
- **Evidence:**
  1. `app/sitemap.ts:10` sets `export const dynamic = "force-dynamic"`, invoking Shopify on every crawl with no caching/ISR.
  2. `app/sitemap.ts:17` sets homepage `lastModified` to `new Date().toISOString()` on every request.
  3. `lib/shopify/index.ts:389` injects synthetic `"All"` collection (`path: "/search"`) with `updatedAt: new Date().toISOString()` into the sitemap.
  4. All three Shopify GraphQL list queries hardcode `first: 100` with no cursor pagination (`pageInfo.hasNextPage` / `endCursor`), silently truncating catalogs over 100 items.
  5. `app/sitemap.ts:48` throws `JSON.stringify(error, null, 2)` instead of an `Error` instance on failure.
- **Impact:** Untrustworthy `lastmod` signals, indexable `/search` in sitemap, uncached API load, and silent omission of catalog URLs beyond 100 products/collections/pages.
- **Fix:** Remove `force-dynamic` in favor of tag/ISR revalidation, omit synthetic `/search` from sitemap, use real `updatedAt` timestamps, and paginate GraphQL queries.
- **Verification:** Independently verified by verifier pass.

### 5. [MINOR] `SEO-ONPAGE-001` & `SEO-OG-001` (Template heading hierarchy & incomplete Open Graph / Next.js 15 async `params`)
- **Locations:**
  - `app/page.tsx:13`, `app/search/page.tsx:22`, `app/search/[collection]/page.tsx:40` (missing `<h1>`)
  - `app/search/[collection]/page.tsx:17`, `app/product/[handle]/page.tsx:35`, `app/[page]/opengraph-image.tsx:4`, `app/search/[collection]/opengraph-image.tsx:4` (incomplete OG tags and synchronous `params` typing)
- **Evidence:** Homepage, search, and collection routes jump straight to `<h3>` card labels with no `<h1>`. (`app/product/[handle]/page.tsx` does have `<h1>` inside `components/product/product-description.tsx:11`.) Collection metadata omits `openGraph` entirely, and both dynamic `opengraph-image.tsx` routes type `params` synchronously instead of `Promise<...>` in Next.js 15 (`[page]/opengraph-image.tsx:6` also dereferences `page.seo` without a null check).
- **Fix:** Add descriptive `<h1>` headings on home, search, and collection templates; complete `openGraph` fields (`title`, `description`, `url`, `type`); await `params` and guard `if (!page)` in `opengraph-image.tsx` routes.

---

## All Remaining Findings

### Confirmed Minor Issues
- **`CONTENT-001` (minor):** No `draftMode`/preview routes exist, and hidden products (`HIDDEN_PRODUCT_TAG`) are marked `noindex`. However, `app/api/revalidate/route.ts` / `lib/shopify/index.ts:520` checks a query-string `?secret=` instead of Shopify HMAC (`x-shopify-hmac-sha256`) and returns HTTP 200 with JSON body `{ status: 401 }` on invalid secrets. Also `lib/shopify/index.ts:459` passes `filterHiddenProducts = false` on direct `/product/<handle>` lookup.
- **`SEO-CRAWL-004` (minor):** `app/search/page.tsx:6,15` accepts arbitrary `?q=` and `?sort=` without `robots: { index: false, follow: true }`. Collection pages (`app/search/[collection]/page.tsx:31`) accept `?sort=` without canonical consolidation.
- **`SEO-INDEX-001` (minor):** Missing custom `app/not-found.tsx` (default unbranded Next.js 404). Empty collection routes (`app/search/[collection]/page.tsx:42`) return HTTP 200 `"No products found in this collection"` without `noindex` or `notFound()`.
- **`SEO-META-001` (minor):** `app/layout.tsx:15-18` uses `SITE_NAME!` with no fallback, emitting `undefined` / `"%s | undefined"` when unset. `app/page.tsx:6` retains starter boilerplate description.
- **`SEO-CONTENT-001` (minor):** Empty collections render thin HTTP 200 shells; `components/carousel.tsx:14` duplicates products 3x in the DOM for infinite visual marquee.
- **`SEO-SEC-001` (minor):** `lib/utils.ts:5` falls back to insecure `http://localhost:3000` (Shopify CDN `remotePatterns` properly enforces `https` at `next.config.ts:11`).

### Production-Readiness Improvements (Minor)
- **`SEO-SD-001`:** Product JSON-LD (`app/product/[handle]/page.tsx:59-73`) uses `AggregateOffer` without `offerCount`, omits `url`, `brand`, `sku`, and `ProductGroup`/`hasVariant`, and accesses `product.featuredImage.url` without optional chaining (crash risk if missing). No `BreadcrumbList` or `Organization` schema exists.
- **`SEO-RENDER-001`:** `app/product/[handle]/page.tsx:99` wraps `<ProductDescription>` (which holds `<h1>`, price, and `descriptionHtml`) in `<Suspense fallback={null}>` with `experimental.ppr: true` (`next.config.ts:3`), risking deferred streaming of primary product content outside the initial static shell.
- **`SEO-ARCH-001`:** Product and collection routes lack breadcrumb navigation back to parent collections.
- **`SEO-EEAT-001`:** Footer (`components/layout/footer.tsx:45-74`) retains Vercel template links (`Deploy on Vercel`, `View the source`, `Created by Vercel`); no built-in policy/contact templates or `Organization` schema.

### Optional Recommendation (Info)
- **`SEO-AI-001`:** `app/robots.ts:6` uses a single wildcard `userAgent: "*"` rule without explicitly distinguishing AI training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`) from search retrieval bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`). Missing `llms.txt` is not a defect.

---

## Dismissed Detector False Positives

1. **`SEO-CWV-001` finding #1 (`next.config.ts:8`):** Detector flagged `images: { formats: ["image/avif", "image/webp"] }` as "Web font config specifies explicit formats without woff2". Dismissed after reading source; fonts use `geist/font/sans` (`next/font` optimizer).
2. **`SEO-ONPAGE-001` finding #2 (`app/product/[handle]/page.tsx:1`):** Detector reported missing `<h1>` on product page. Dismissed after reading composed child `components/product/product-description.tsx:11`, which renders `<h1>{product.title}</h1>`.

---

## Passed Checks (14) & Not Applicable (4)

- **Passed (14):** `SEO-CRAWL-001`, `SEO-CRAWL-003`, `SEO-URL-001`, `SEO-NAV-001`, `SEO-LINK-001`, `SEO-MEDIA-001`, `SEO-MOB-001`, `SEO-CWV-001`, `FE-A11Y-001`, `FE-A11Y-002`, `FE-PERF-001`, `FE-ROUTE-001`, `FE-HYDR-001`, `FE-UX-002`.
- **Not Applicable (4):** `SEO-I18N-001` (no i18n signal), `SEO-LOCAL-001` (no local business signal), `SEO-MEDIA-002` (no substantive video content), `SEO-REDIR-001` (no redirect rules/middleware in repo).

---

## Runtime Limitations (Honest `BLOCKED` Checks)

Because no live Shopify storefront server or `SHOPIFY_STORE_DOMAIN` / `SHOPIFY_STOREFRONT_ACCESS_TOKEN` credentials are available in this evaluation environment, all Part B runtime checks remain honestly **BLOCKED** (no fabricated measurements):

- **`SEO-B-001` (BLOCKED):** Live HTTP probe (`igc.py probe seo`) for `/robots.txt`, `/sitemap.xml`, redirect hops, `X-Robots-Tag`, initial SSR HTML tags, and actual HTTP 404 vs soft-200 status codes.
- **`SEO-B-002` (BLOCKED):** Playwright raw-vs-rendered DOM parity, rendered JSON-LD validation, and mobile overflow verification (`igc.py probe browser`).
- **`FE-PERF-002` (BLOCKED):** Core Web Vitals (LCP, INP, CLS) via Lighthouse lab run or CrUX field telemetry.

---

## External Web Research Summary (8 Queries Recorded)

1. `RES-0001`: Google Search `Product` and `ProductGroup` structured data for ecommerce variants (`developers.google.com/search/docs/appearance/structured-data/product-variants`).
2. `RES-0002`: Next.js 15 `metadataBase`, `sitemap.ts`, `robots.ts`, and `not-found.tsx` behavior (`nextjs.org/docs/app/api-reference/functions/generate-metadata`).
3. `RES-0003`: Next.js JSON-LD `<` to `\u003c` XSS escaping (`nextjs.org/docs/app/guides/json-ld`).
4. `RES-0004`: Google faceted navigation and search parameter canonicalization (`developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls`).
5. `RES-0005`: Google JS SEO HTTP 404 vs soft-404 and canonical consistency (`developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics`).
6. `RES-0006`: Google Product Snippet `Offer` vs `AggregateOffer` required fields (`developers.google.com/search/docs/appearance/structured-data/product-snippet`).
7. `RES-0007`: Google `robots.txt` `Disallow` vs `noindex` interaction and `Sitemap:` guidance (`developers.google.com/search/docs/crawling-indexing/robots/robots_txt`).
8. `RES-0008`: AI training vs live search retrieval bot policy (`GPTBot`/`ClaudeBot` vs `OAI-SearchBot`/`PerplexityBot`) for ecommerce (`platform.openai.com/docs/bots`).
