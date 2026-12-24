# MarketingSkills SEO Audit: `vercel-commerce`

**Framework**: `coreyhaines31/marketingskills` (`marketingskills-seo-audit` v2.3.1, `marketingskills-schema` v2.0.5)
**Target Repository**: `<isolated-seo-eval>/competitors-ms\vercel-commerce` (Next.js `15.6.0-canary.60`, App Router, Shopify Storefront API)
**Audit Mode**: Static source-code audit (read-only; no repository files modified)
**Date**: 2026-12-22

---

## 1. Executive Summary & Scope

### Overall Health Assessment
`vercel-commerce` ships with solid foundational Next.js SEO primitives: server-rendered App Router pages, dynamic `generateMetadata`, `app/robots.ts`, `app/sitemap.ts`, `next/image` with AVIF/WebP formats, `html lang="en"`, hidden-product `noindex` tagging, and a basic `Product` JSON-LD block. However, as an e-commerce storefront template, it has **significant indexation, canonicalization, structured-data, and on-page content gaps** that would limit organic performance once deployed at scale.

### Finding Counts by Severity
| Severity | Count |
|---|---|
| Critical | 0 |
| High | 4 |
| Medium | 7 |
| Low | 5 |
| **Total** | **16** |

### Top 5 Priority Issues
1. **No canonical tags anywhere** (`alternates.canonical` absent on all routes, despite query parameters for variants, images, search, and sort).
2. **Indexable search and sort parameter URLs** (`/search?q=`, `?sort=`) create duplicate and faceted-navigation crawl bloat.
3. **XML sitemap truncates at 100 items per resource type** (products, collections, pages) due to missing GraphQL pagination, and emits volatile `new Date().toISOString()` `lastModified` values on every dynamic request.
4. **Incomplete and crash-prone `Product` JSON-LD** (`product.featuredImage.url` throws when absent, omits `offerCount`, `sku`, `brand`, `url`, and always uses `AggregateOffer` even for single-variant products).
5. **Missing `<h1>` headings and thin storefront/category content** on the homepage, collection pages, and search page.

### Runtime & Live Checks Not Performed (Unverified)
Because no live deployed URL, Search Console property, or Shopify Storefront API credentials are available, the following MarketingSkills checks could **not** be executed and are **not measured** (no scores invented):
- Live HTTP crawl, redirect chains/loops, trailing-slash behavior, HTTP to HTTPS and www/non-www canonical enforcement, HSTS/SSL headers.
- Live `robots.txt` and `sitemap.xml` URL sampling (HTTP 200/4xx/5xx verification per page template).
- Google Search Console coverage report, indexation vs. expected counts, query CTR, and position 8 to 20 opportunities.
- Core Web Vitals field data (LCP, INP, CLS), TTFB, and Lighthouse mobile/desktop lab audits.
- Back-button hijacking runtime test with third-party scripts active.
- Mobile-friendliness visual inspection (tap target sizes, horizontal scroll).
- Live JavaScript-rendered JSON-LD validation via Google Rich Results Test and Schema.org Validator.
- Live content evaluation of Shopify-hosted product descriptions (duplicate descriptions, E-E-A-T, copy depth, keyword targeting, cannibalization).

---

## 2. Findings Table (Grouped by Severity)

| # | Severity | Category | Title | Exact `file:line` | Evidence | Concrete Fix |
|---|---|---|---|---|---|---|
| 1 | **High** | Indexation / Canonicalization | Missing `alternates.canonical` across all routes | `app/layout.tsx:13-23`, `app/page.tsx:5-11`, `app/product/[handle]/page.tsx:24-46`, `app/search/page.tsx:6-9`, `app/search/[collection]/page.tsx:17-23`, `app/[page]/page.tsx:15-23` | `metadataBase` is configured in `app/layout.tsx:14`, but no route defines `alternates.canonical`. Meanwhile, `VariantSelector` (`components/product/variant-selector.tsx:41-46`), `Gallery` (`components/product/gallery.tsx:19-23`), and `SortFilterItem` (`components/layout/search/filter/item.tsx:41-47`) mutate URL query parameters (`?color=`, `?image=`, `?sort=`, `?q=`), creating duplicate URL variants with no canonical consolidation signal. | Set self-referencing `alternates: { canonical: ... }` on every route: `/` (`app/page.tsx`), `/product/${params.handle}` (`app/product/[handle]/page.tsx`), `/search` (`app/search/page.tsx`), `/search/${params.collection}` (`app/search/[collection]/page.tsx`), and `/${params.page}` (`app/[page]/page.tsx`). |
| 2 | **High** | Crawlability / Faceted Navigation | Internal search (`?q=`) and sort (`?sort=`) URLs are indexable and crawlable | `app/search/page.tsx:6-9`, `app/search/[collection]/page.tsx:17-23`, `components/layout/search/filter/item.tsx:36-65`, `app/robots.ts:3-13` | `SearchPage` and `CategoryPage` inherit `robots: { index: true, follow: true }` from `app/layout.tsx:19-22`. `SortFilterItem` renders crawlable `<Link>` elements for every sort parameter (`?sort=trending-desc`, `price-asc`, etc.) without `nofollow` or canonical suppression. `app/robots.ts` allows all paths. | Convert `metadata` on `/search` and `/search/[collection]` to `generateMetadata` reading `searchParams`. Emit `robots: { index: false, follow: true }` whenever `q` or `sort` is present, and keep `alternates.canonical` pointing to the clean base path. Prefer `noindex` + canonical over `robots.txt` blocking so crawlers can read the `noindex` directive. |
| 3 | **High** | Crawlability / XML Sitemap | Sitemap caps at 100 items per entity type and emits volatile `lastModified` timestamps | `app/sitemap.ts:10-39`, `lib/shopify/queries/product.ts:18`, `lib/shopify/queries/collection.ts:28`, `lib/shopify/queries/page.ts:32`, `lib/shopify/index.ts:336-346` | `getProductsQuery`, `getCollectionsQuery`, and `getPagesQuery` hardcode `first: 100` with no `pageInfo`/`endCursor` pagination, so any store with >100 products, collections, or pages silently drops URLs from `/sitemap.xml`. `app/sitemap.ts:10` uses `force-dynamic` and stamps the homepage (line 17) and the synthetic `/search` collection entry (`lib/shopify/index.ts:345`) with `new Date().toISOString()` on every request (date-only freshness noise). | Implement cursor-based pagination in dedicated sitemap fetchers using `pageInfo { hasNextPage endCursor }`. Remove volatile `new Date().toISOString()` values for `/` and `/search` (omit `lastModified` or use a real content update timestamp). |
| 4 | **High** | Structured Data / Schema | `Product` JSON-LD is crash-prone and omits key e-commerce properties | `app/product/[handle]/page.tsx:58-72`, `lib/shopify/fragments/product.ts:4-61` | Line 63 accesses `product.featuredImage.url` without null-checking (unlike line 21 which guards `product.featuredImage \|\| {}`), causing a runtime crash if a product lacks a featured image. Always emits `AggregateOffer` without `offerCount` even for single-variant products. Omits `url`, `sku`, `brand` (Shopify `vendor` is not queried), and full `images` array. | Guard `product.featuredImage?.url` (and include `product.images.map((i) => i.url)`). Query `vendor` and variant `sku` in `lib/shopify/fragments/product.ts`. Emit `Offer` (with `price`, `url`, `sku`, `availability`) for single-price products, or `AggregateOffer` with `offerCount` and `offers` array for multi-variant products. Add `brand` and `url`. |
| 5 | **Medium** | Technical Foundations / Config | `baseUrl` relies solely on `VERCEL_PROJECT_PRODUCTION_URL` with `localhost` fallback | `lib/utils.ts:3-5`, `app/robots.ts:10-11`, `app/sitemap.ts:16,22,29,36`, `app/layout.tsx:14` | `baseUrl` checks only `process.env.VERCEL_PROJECT_PRODUCTION_URL`, otherwise falling back to `"http://localhost:3000"`. Non-Vercel deployments or environments missing that variable emit `localhost` URLs in `metadataBase`, `robots.txt` (`sitemap` and `host`), and every `<loc>` entry in `sitemap.xml`. | Support a standard `SITE_URL` / `NEXT_PUBLIC_SITE_URL` env var first, fall back to `VERCEL_PROJECT_PRODUCTION_URL`, and fail or warn loudly in production builds if neither is configured. |
| 6 | **Medium** | On-Page SEO / Headings & Content | Homepage has no `<h1>` heading or descriptive storefront copy | `app/page.tsx:13-21`, `components/grid/three-items.tsx:50-66`, `components/carousel.tsx:5-44`, `components/layout/navbar/index.tsx:28-30` | `HomePage` renders only `ThreeItemGrid`, `Carousel`, and `Footer`. None render an `<h1>`, `<h2>`, or introductory copy. The site name in the navbar is rendered in a `<div>`. | Add a single descriptive `<h1>` on `HomePage` aligned with the store's primary keyword and title, plus concise supporting copy describing the store catalog and value proposition. |
| 7 | **Medium** | On-Page SEO / E-commerce Thin Content | Collection and Search pages lack `<h1>` headings and collection description copy | `app/search/[collection]/page.tsx:26-51`, `app/search/page.tsx:11-38` | `CategoryPage` fetches `collection` only in `generateMetadata` and renders only the product grid (or `"No products found in this collection"`). Neither `collection.title` (`<h1>`) nor `collection.description` is rendered in the page body. `SearchPage` also omits an `<h1>`. | Fetch `getCollection(params.collection)` in `CategoryPage` and render `<h1>{collection.title}</h1>` plus `collection.description` (when present). Render an `<h1>` on `/search` (e.g., `Search Products` or results for query). |
| 8 | **Medium** | On-Page SEO / Internal Linking & DOM | Homepage carousel duplicates product links and images 3x without `aria-hidden` | `components/carousel.tsx:13-41` | `const carouselProducts = [...products, ...products, ...products];` renders every carousel product 3 times as crawlable `<Link href="/product/...">` elements with identical images and alt text, inflating DOM nodes and duplicate internal links on the homepage. | Mark cloned loop items with `aria-hidden="true"` and set `tabIndex={-1}` on their nested `<Link>` elements (or use a non-duplicated semantic list paired with visual cloning). |
| 9 | **Medium** | On-Page SEO / Open Graph & Twitter | Incomplete and inconsistent `openGraph` and `twitter` metadata across routes | `app/page.tsx:5-11`, `app/product/[handle]/page.tsx:35-45`, `app/search/[collection]/page.tsx:17-23`, `app/[page]/page.tsx:15-23` | `app/page.tsx` sets `openGraph: { type: "website" }` without `title`, `description`, or `url`. `app/product/[handle]/page.tsx` overrides `openGraph.images` without `title`, `description`, or `url`. `app/search/[collection]/page.tsx` defines no `openGraph` or `twitter` fields. `app/[page]/page.tsx` sets `openGraph.type: "article"` without `title`, `description`, or `url`. | Standardize `openGraph` (`title`, `description`, `url`, `type`, `images`) and `twitter` (`card: "summary_large_image"`) metadata across all page templates so social previews remain consistent. |
| 10 | **Medium** | On-Page SEO / Title Tags & Meta Descriptions | Generic boilerplate homepage description and unguarded `SITE_NAME!` assertion | `app/layout.tsx:15-18`, `app/page.tsx:6-7`, `app/search/page.tsx:6-9`, `.env.example:1-2` | `app/layout.tsx:16` uses `SITE_NAME!` with no fallback if unset. `app/page.tsx:6-7` ships `"High-performance ecommerce store built with Next.js, Vercel, and Shopify."`, which describes the tech stack rather than shopper value. `app/search/page.tsx` uses generic `"Search"` / `"Search for products in the store."`. | Provide a safe fallback for `SITE_NAME`, replace the homepage meta description with store-specific copy (~150 to 160 characters) targeting the brand/catalog, and improve `/search` metadata. |
| 11 | **Medium** | Technical Foundations / Platform API | Shopify Storefront API pinned to deprecated version `2023-01` | `lib/constants.ts:51` | `SHOPIFY_GRAPHQL_API_ENDPOINT = "/api/2023-01/graphql.json"`. Shopify deprecates Storefront API versions after roughly 12 months. Using a retired version risks failing SSR fetches, metadata generation, and sitemap generation. | Upgrade `SHOPIFY_GRAPHQL_API_ENDPOINT` to a currently supported Shopify Storefront API version and verify all GraphQL queries and mutations against it. |
| 12 | **Low** | Technical / Markup Integrity | JSON-LD script injection does not escape `<` characters | `app/product/[handle]/page.tsx:76-81` | `__html: JSON.stringify(productJsonLd)` can break out of `<script type="application/ld+json">` if a product title or description contains `</script>`, corrupting structured data and creating an XSS vector. | Escape `<` before injecting: `JSON.stringify(productJsonLd).replace(/</g, "\\u003c")`. |
| 13 | **Low** | Structured Data / Internal Linking | Missing `Organization`, `WebSite`, and `BreadcrumbList` schema + visible breadcrumbs | `app/page.tsx`, `app/product/[handle]/page.tsx:83-108`, `app/search/[collection]/page.tsx:41-50` | Only `Product` schema is implemented. Homepage lacks `Organization`/`WebSite` identity schema, and product/collection/CMS pages lack visible breadcrumbs and `BreadcrumbList` schema. (Note per `marketingskills-schema`: do not add `WebSite/SearchAction` for sitelinks search box, retired Nov 2024, or `FAQPage` solely for Google rich results, retired May 2026.) | Add `Organization` and `WebSite` (for site name) JSON-LD on the homepage, and add visible breadcrumbs paired with `BreadcrumbList` JSON-LD on product, collection, and CMS pages. |
| 14 | **Low** | On-Page SEO / Image Optimization | Fallback alt text uses raw filenames and thumbnails share identical `aria-label` | `lib/shopify/index.ts:171-178`, `components/product/gallery.tsx:75-86` | `reshapeImages` falls back to `` `${productTitle} - ${filename}` ``, which yields opaque CDN filenames or hashes when Shopify alt text is empty. Every thumbnail button in `Gallery` uses the identical `aria-label="Select product image"`. | Use readable fallback alt text (e.g., `${productTitle} image ${index + 1}`) when `altText` is empty, and include the image number or alt description in thumbnail button `aria-label`. |
| 15 | **Low** | Technical Foundations / Next.js 15 & Null Safety | Open Graph image routes use sync `params` and lack null guard on `page` | `app/search/[collection]/opengraph-image.tsx:4-13`, `app/[page]/opengraph-image.tsx:4-9` | Both files type `params` synchronously instead of `Promise<{...}>` as required by Next.js 15 async request APIs (unlike `page.tsx`). `app/[page]/opengraph-image.tsx:6` accesses `page.seo?.title \|\| page.title` without checking if `page` is null/undefined, which can throw on missing pages. | Await `params` as a `Promise` in both OG image route handlers and guard `if (!page)` before reading `page.seo` / `page.title`. |
| 16 | **Low** | Technical Foundations / UX & Date Consistency | Missing `app/not-found.tsx` and locale-dependent `Intl.DateTimeFormat` | `app/` (absent `not-found.tsx`), `app/[page]/page.tsx:39-47` | No custom `app/not-found.tsx` exists to guide crawlers and shoppers back to collections on 404s. `app/[page]/page.tsx:39-47` calls `Intl.DateTimeFormat(undefined, ...)` which varies by server runtime locale. | Add `app/not-found.tsx` with helpful links to `/` and `/search`. Pass an explicit locale (e.g., `"en-US"`) to `Intl.DateTimeFormat`. |

---

## 3. Checks & Areas That PASS (Static Code Evidence)

| Area | Status | Evidence |
|---|---|---|
| **Crawlable `robots.txt` route** | PASS | `app/robots.ts:3-13` serves a valid Next.js robots route allowing `userAgent: "*"` and referencing `${baseUrl}/sitemap.xml`. (Requires valid production `baseUrl`; see Finding #5.) |
| **Dynamic `sitemap.xml` structure** | PASS (partial) | `app/sitemap.ts:12-52` dynamically aggregates homepage, collections, products, and pages into valid `MetadataRoute.Sitemap` entries and excludes hidden products via `reshapeProducts`. (Pagination cap and volatile `lastModified` flagged in Finding #3.) |
| **Hidden product `noindex` handling** | PASS | `app/product/[handle]/page.tsx:22-34` checks `HIDDEN_PRODUCT_TAG` (`nextjs-frontend-hidden`) and sets `robots: { index: false, follow: false, googleBot: { index: false, follow: false } }` for hidden products. |
| **Global HTML language attribute** | PASS | `app/layout.tsx:35` explicitly sets `<html lang="en">`. |
| **Clean, descriptive URL structure** | PASS | Routes use lowercase, hyphen-separated Shopify handles: `/product/[handle]`, `/search/[collection]`, and `/[page]`. |
| **Product & CMS page `<h1>` presence** | PASS | Product pages render a single `<h1>{product.title}</h1>` (`components/product/product-description.tsx:11`); CMS pages render `<h1>{page.title}</h1>` (`app/[page]/page.tsx:36`). |
| **Dynamic metadata per product, collection, and page** | PASS | `generateMetadata` is implemented in `app/product/[handle]/page.tsx:13-47`, `app/search/[collection]/page.tsx:9-24`, and `app/[page]/page.tsx:7-24`, reading Shopify SEO title/description with sensible fallbacks. |
| **Modern image formats & responsive sizing** | PASS | `next.config.ts:7-16` enables `["image/avif", "image/webp"]` and restricts `remotePatterns` to `cdn.shopify.com`. Components consistently use `next/image` with `sizes` attributes, and above-the-fold hero/gallery images set `priority={true}` (`components/grid/three-items.tsx:62-63`, `components/product/gallery.tsx:42`). |
| **Font loading optimization** | PASS | `app/layout.tsx:4,35` uses `geist/font/sans` (`GeistSans.variable`) for self-hosted font loading via Next.js font optimization. |
| **Out-of-stock schema state & variant UX** | PASS | `app/product/[handle]/page.tsx:66-68` accurately maps `product.availableForSale` to `https://schema.org/InStock` or `https://schema.org/OutOfStock`. `components/product/variant-selector.tsx:83-85` disables out-of-stock combinations and marks them `(Out of Stock)` in `title`. |
| **No-JS-only schema rendering issue** | PASS | `app/product/[handle]/page.tsx:76-81` renders JSON-LD server-side directly in the initial HTML payload (no client-side JS injection required). |
| **Basic internal linking & related products** | PASS | `app/product/[handle]/page.tsx:112-148` links to `RelatedProducts` using `<Link prefetch={true}>`; navbar and footer render Shopify menus server-side (`components/layout/navbar/index.tsx`, `components/layout/footer.tsx`). |
| **Experimental SSR/caching performance setup** | PASS | `next.config.ts:2-6` enables `ppr`, `inlineCss`, and `useCache`, and `lib/shopify/index.ts` tags cache entries (`TAGS.collections`, `TAGS.products`) with webhook revalidation via `app/api/revalidate/route.ts`. |

---

## 4. Prioritized Action Plan

1. **Critical / Pre-Launch Blockers (Do First)**
   - Add self-referencing `alternates.canonical` across all routes (Finding #1).
   - Add `noindex, follow` for `?q=` and `?sort=` states on `/search` and `/search/[collection]` (Finding #2).
   - Paginate Shopify GraphQL sitemap queries past `first: 100` and remove volatile `new Date()` `lastModified` stamps (Finding #3).
   - Fix `product.featuredImage?.url` null crash and complete `Product` JSON-LD (`Offer`/`AggregateOffer`, `offerCount`, `sku`, `brand`, `url`) with `<` escaping (Findings #4, #12).
   - Add explicit `SITE_URL` support in `lib/utils.ts` before deploying off-Vercel (Finding #5).

2. **High-Impact Improvements**
   - Add `<h1>` and descriptive copy to Homepage, Collection pages, and Search page (Findings #6, #7).
   - Upgrade Shopify Storefront API version from `2023-01` (Finding #11).
   - Standardize `openGraph` and `twitter` metadata across all routes (Finding #9).
   - Replace boilerplate homepage meta description and add `SITE_NAME` fallback (Finding #10).

3. **Quick Wins**
   - Add `aria-hidden="true"` and `tabIndex={-1}` to cloned carousel links (Finding #8).
   - Fix async `params` and null guard in `opengraph-image.tsx` routes (Finding #15).
   - Pass explicit locale to `Intl.DateTimeFormat` and add `app/not-found.tsx` (Finding #16).
   - Improve image fallback `altText` and thumbnail `aria-label` (Finding #14).

4. **Long-Term / Post-Launch (Requires Live Store)**
   - Add visible breadcrumbs plus `Organization`, `WebSite`, and `BreadcrumbList` JSON-LD (Finding #13).
   - Connect Google Search Console and run live crawl, CWV/Lighthouse, Rich Results Test, and Shopify product copy depth audits listed in Section 1.
