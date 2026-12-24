# Igotchu SEO Audit Summary: `vercel-commerce` (v3)

- **Target Repository:** `<isolated-seo-eval>/igotchu\vercel-commerce` (`f7521d57d29f`)
- **Audit Workspace:** `<isolated-seo-eval>/igotchu\vercel-commerce\.igotchu\audits\seo-v3`
- **Focus / Depth:** `seo` / `standard` (audit-only, no source files modified)
- **Disposition:** **CONDITIONALLY READY** (0 blockers, 4 unaccepted high-impact/verified issues, 6 production-readiness improvements)

---

## Phase 1 & 2: KB Retrieval & Research Completeness

### `kb-retrieve` Matched Pattern IDs & Framework Guides
- **Pattern Cards:**
  - `PAT-THIRD-PARTY-API-VERSION` (Hardcoded retired or dated third-party API version endpoints)
  - `PAT-SHARED-HEADER-H1-INVERSION` (Shared layout or navbar brand logo rendered as `<h1>`)
  - `PAT-ECOMM-PRODUCT-SCHEMA-PRICE` (Storefront Product JSON-LD `AggregateOffer` completeness and active variant price mismatch)
  - `PAT-A11Y-ALT-AND-CONTROLS` (Placeholder/filename image alt fallbacks, repeated thumbnail labels, unlabeled inputs, and missing `aria-expanded`)
  - `PAT-DEAD-PUBLIC-ASSET-LINK` (Head icon, OG image, or manifest links reference files absent from `public/`)
- **Framework Guides:**
  - `kb/frameworks/ecommerce-and-i18n.md` (Multilingual & E-commerce SEO Knowledge Pack)
  - `kb/frameworks/nextjs-app-router.md` (Next.js App Router SEO Knowledge Pack)
  - `kb/frameworks/waf-and-ai-crawlers.md` (WAF, Bot Protection & AI Crawler Governance Knowledge Pack)
- **Dated Standards & Guardrails:** `CWV-INP-REPLACES-FID`, `SCHEMA-RETIRED-RICH-RESULTS`, `JS-SEO-2025-CLARIFICATIONS`, `LLMS-TXT-NO-RANKING-WEIGHT`, `GOOGLEBOT-FETCH-CAP-AND-CRAWL-RATE`

### `research-verify` Final Status
- **Status:** `COMPLETE`
- **Warning Count:** `0`
- **Recorded Research Entries:** `5` (`RES-0001` through `RES-0005`) covering `crawl_indexability`, `structured_data`, `rendering_metadata`, `canonical_urls`, and `ecommerce_catalog` with official vendor/spec URLs (`shopify.dev`, `developers.google.com`, `nextjs.org`, `www.w3.org`).

---

## Phase 3 & 4: Audit Counts

| State | Count | Notes |
|---|---|---|
| **PASS** | 21 | Verified against source files and Next.js App Router conventions |
| **ISSUE FOUND** | 10 | 4 confirmed issues (3 major, 1 minor) + 6 production-readiness improvements (6 minor) |
| **UNVERIFIED** | 0 | All review-queue and provisional items resolved |
| **BLOCKED** | 3 | Part B runtime/browser checks (`FE-PERF-002`, `SEO-B-001`, `SEO-B-002`) |
| **NOT APPLICABLE** | 4 | `SEO-I18N-001`, `SEO-LOCAL-001`, `SEO-MEDIA-002`, `SEO-REDIR-001` |

---

## Confirmed Issues & Improvements (`ISSUE FOUND`: 10)

### 1. Confirmed Issues (4)

1. **`SEO-RENDER-001` (major, high confidence): Retired Shopify Storefront API version `2023-01`**
   - **Location:** `lib/constants.ts:51`
   - **Evidence:** `export const SHOPIFY_GRAPHQL_API_ENDPOINT = "/api/2023-01/graphql.json";`
   - **Impact:** Shopify quarterly Storefront API versions are supported for 12 months. `2023-01` is past end-of-life (released Jan 2023), risking SSR/ISR rendering and sitemap fetch failures or forced fall-forward behavior.

2. **`SEO-SD-002` (major, high confidence): Unescaped JSON-LD `dangerouslySetInnerHTML` XSS risk and `AggregateOffer` schema gaps**
   - **Location:** `app/product/[handle]/page.tsx:79`, `app/product/[handle]/page.tsx:65`
   - **Evidence:** `dangerouslySetInnerHTML={{ __html: JSON.stringify(productJsonLd) }}` serializes product strings without escaping `<` as `\u003c` (enabling `</script>` breakout XSS), and `AggregateOffer` at lines 60-71 omits `offerCount` while `ProductDescription` renders `maxVariantPrice`.

3. **`SEO-INDEX-002` (major, high confidence): Unguarded `http://localhost:3000` fallback for `baseUrl` and missing preview `noindex`**
   - **Location:** `lib/utils.ts:3`, `app/layout.tsx:14`
   - **Evidence:** `baseUrl` falls back to `"http://localhost:3000"` when `VERCEL_PROJECT_PRODUCTION_URL` is unset, and `app/layout.tsx:14` passes `new URL(baseUrl)` to `metadataBase` (also used by `app/robots.ts` and `app/sitemap.ts`). No `X-Robots-Tag: noindex` guard exists in app code for staging/preview hosts.

4. **`FE-A11Y-001` (minor, high confidence): Missing `alt` fallback in `Gallery`, repeated thumbnail `aria-label`, and unlabeled search input**
   - **Location:** `components/product/gallery.tsx:44`, `components/product/gallery.tsx:78`, `components/layout/navbar/search.tsx:15`
   - **Evidence:** `Gallery` passes `alt={images[imageIndex]?.altText as string}` (and `alt={image.altText}` at line 81) without a `product.title` fallback when Shopify `altText` is null/empty; thumbnail buttons inside `images.map()` repeat identical `aria-label="Select product image"`; `<input placeholder="Search for products...">` in `Search` lacks `<label>` or `aria-label`.

### 2. Production-Readiness Improvements (6)

5. **`SEO-CANON-001` (minor, high confidence): Public templates omit `alternates.canonical`**
   - **Location:** `app/page.tsx:5`, `app/product/[handle]/page.tsx:24`, `app/search/[collection]/page.tsx:17`
   - **Evidence:** Although `metadataBase` is set in `app/layout.tsx:14`, none of the public route metadata exports declare `alternates: { canonical: ... }`.

6. **`SEO-CRAWL-002` (minor, medium confidence): Dynamic sitemap uses `new Date().toISOString()` for homepage `lastModified`**
   - **Location:** `app/sitemap.ts:17`
   - **Evidence:** With `export const dynamic = "force-dynamic"`, `routesMap` sets `lastModified: new Date().toISOString()` on every request, which search engines discount.

7. **`SEO-CRAWL-004` (minor, medium confidence): Internal `/search` route lacks `noindex` and filter links are crawlable**
   - **Location:** `app/search/page.tsx:1` (and `components/layout/search/filter/item.tsx:41-55`)
   - **Evidence:** `app/search/page.tsx` does not export `robots: { index: false, follow: true }`, allowing `/search?q=...&sort=...` URLs to be indexed.

8. **`SEO-INDEX-001` (minor, high confidence): Missing custom `app/not-found.tsx`**
   - **Location:** `app/layout.tsx:1`
   - **Evidence:** Root `app/` directory contains `error.tsx` but no `not-found.tsx`, so unknown routes render the unbranded Next.js default 404 without store recovery links.

9. **`SEO-ONPAGE-001` (minor, high confidence): Homepage, search, and collection templates lack an `<h1>` heading**
   - **Location:** `app/page.tsx:13`, `app/search/page.tsx:1`, `app/search/[collection]/page.tsx:26`
   - **Evidence:** `HomePage`, `SearchPage`, and `CategoryPage` render no `<h1>` heading. (Counterevidence: `app/product/[handle]/page.tsx` does render `<h1>` via `components/product/product-description.tsx:11`, and `app/[page]/page.tsx:31` renders `<h1>{page.title}</h1>`.)

10. **`SEO-SD-001` (minor, high confidence): `AggregateOffer` completeness and initial variant price parity**
    - **Location:** `app/product/[handle]/page.tsx:60`, `components/product/product-description.tsx:14`
    - **Evidence:** `AggregateOffer` omits `offerCount` and places `availability` on `AggregateOffer`, while `ProductDescription` renders `product.priceRange.maxVariantPrice.amount` on initial load alongside a `minVariantPrice..maxVariantPrice` JSON-LD range.

---

## Blocked Part B Checks (3)
- `FE-PERF-002`: Core Web Vitals measured for key pages (requires Lighthouse/CrUX runtime evidence).
- `SEO-B-001`: Live HTTP probe (`igc.py probe seo --base-url ...`) for `robots.txt`, `sitemap.xml`, redirects, headers, and 404 status codes.
- `SEO-B-002`: Browser verification (`igc.py probe browser --base-url ...`) for raw-vs-rendered DOM parity and CWV.
