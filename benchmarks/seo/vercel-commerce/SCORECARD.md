# SEO Benchmark Scorecard: `vercel-commerce` (`f7521d5`)

Side-by-side verified comparison of **Igotchu v2 (`/seo-audit`)**, **Claude SEO (`AgriciDaniel/claude-seo` v3.0.0)**, and **MarketingSkills (`coreyhaines31/marketingskills` v2.3.1)** on an unseen e-commerce repository.

Raw reports:
- [igotchu-v2.md](igotchu-v2.md)
- [claude-seo.md](claude-seo.md)
- [marketingskills-seo-audit.md](marketingskills-seo-audit.md)

All key findings below were independently verified against `<isolated-seo-eval>/igotchu\vercel-commerce`.

---

## 1. Headline Numbers

| Metric | Igotchu v2 | Claude SEO v3.0.0 | MarketingSkills v2.3.1 |
|---|---|---|---|
| Findings reported | 17 (4 Major, 12 Minor, 1 Info) | 22 (6 High, 11 Medium, 5 Low) | 16 (4 High, 7 Medium, 5 Low) |
| Live `search_web` queries run | **8** (`RES-0001` to `RES-0008`) | 0 | 0 |
| Passed / N/A documented | 14 PASS + 4 N/A | 12 PASS | 13 PASS |
| Honest on blocked live Shopify / CWV checks? | Yes (3 `BLOCKED`) | Yes (unverified list) | Yes (unverified list) |
| Raw detector false positives caught & dropped | **2** (`next.config.ts` `images.formats`, product `<h1>` in child) | N/A | N/A |

---

## 2. Verified Finding-by-Finding Matrix

| Verified Issue (Confirmed in Source) | Igotchu v2 | Claude SEO | MarketingSkills |
|---|---|---|---|
| Missing `alternates.canonical` across all routes (`?q=`, `?sort=`, `?image=`, variants) | Major (`SEO-CANON-001`) | High (F-02) | High (#1) |
| `/search` (`?q=`, `?sort=`) indexable without `noindex` | Minor (`SEO-CRAWL-004`) | High (F-03) | High (#2) |
| `app/sitemap.ts` `first: 100` truncation, `force-dynamic`, `new Date()`, synthetic `/search`, raw JSON throw | Major (`SEO-CRAWL-002`) | High (F-04, F-08) | High (#3) |
| `Product` JSON-LD unescaped `<` (`</script>` XSS risk) | Major (`SEO-SD-002`) | High (F-01) | Low (#12) |
| `Product` JSON-LD `AggregateOffer` without `offerCount`, unguarded `featuredImage.url`, missing `url`/`sku`/`brand` | Minor (`SEO-SD-001`) | High (F-01) | High (#4) |
| `lib/utils.ts:3-5` `http://localhost:3000` fallback | Major (`SEO-INDEX-002`) | Low (F-19) | Medium (#5) |
| Missing staging `X-Robots-Tag: noindex` | Major (`SEO-INDEX-002`) | **MISSED** | **MISSED** |
| Missing `<h1>` on homepage, `/search`, `/search/[collection]` (and product `<h1>` verified in child component) | Minor (`SEO-ONPAGE-001`) | High (F-05) | Medium (#6, #7) |
| **`<ProductDescription>` (`<h1>`, price, HTML) inside `<Suspense fallback={null}>` with `experimental.ppr: true`** | **Minor (`SEO-RENDER-001`)** | **MISSED** | **MISSED** |
| **`getProduct` passes `filterHiddenProducts=false`; `revalidate` `?secret=` returns HTTP 200 `{status:401}`** | **Minor (`CONTENT-001`)** | **MISSED** | **MISSED** |
| Empty collection route returns HTTP 200 without `noindex` / `notFound` | Minor (`SEO-INDEX-001`) | **MISSED** | **MISSED** |
| Incomplete `openGraph` + sync `params` + unguarded `page.seo` in `opengraph-image.tsx` | Minor (`SEO-OG-001`) | Medium (F-09, F-15) | Medium (#9), Low (#15) |
| Missing `app/not-found.tsx` & `SITE_NAME!` without fallback | Minor (`SEO-INDEX-001`, `SEO-META-001`) | Medium (F-09, F-15) | Medium (#10), Low (#16) |
| `components/carousel.tsx:14` triples DOM links/images without `aria-hidden` | Minor (`SEO-CONTENT-001`) | Medium (F-13) | Medium (#8) |
| Missing breadcrumbs + `BreadcrumbList` / `Organization` / `WebSite` schema | Minor (`SEO-ARCH-001`, `SEO-SD-001`) | Medium (F-07, F-11) | Low (#13) |
| Footer Vercel boilerplate & missing trust/policy links | Minor (`SEO-EEAT-001`) | Medium (F-12) | **MISSED** |
| **Hardcoded retired Shopify Storefront API `2023-01` (`lib/constants.ts:51`)** | **MISSED** | **Medium (F-16)** | **Medium (#11)** |
| **`reshapeImages` filename alt fallback + duplicate thumbnail `aria-label`** | **MISSED** | **Medium (F-13)** | **Low (#14)** |
| **Selected variant vs `maxVariantPrice` UI/schema price mismatch** | **MISSED** | **Medium (F-10)** | **MISSED** |
| **Filter sidebar jumps straight to `<h3>Sort by</h3>`** | **MISSED** | **Medium (F-05)** | **MISSED** |
| **`WelcomeToast` overlay & unlabeled search input** | **MISSED** | **Low (F-20)** | **MISSED** |
| Missing `next.config.ts` security headers | Out of `--focus seo` scope (`SEC-HDR-*`) | High (F-06) | **MISSED** |

---

## 3. Summary Across All 3 Benchmark Repositories

1. **Igotchu v2 (`RAG + Guided Research`) matched or outperformed competitors across 3 completely different architectures** (`nextjs-boilerplate` i18n/hybrid SaaS, `astro-paper` static Astro blog, `vercel-commerce` Next.js 15 + Shopify storefront).
2. **Unique Igotchu v2 strengths on `vercel-commerce`:** Caught the `PPR` + `<Suspense fallback={null}>` wrapping `<ProductDescription>` risk (`SEO-RENDER-001`), caught `filterHiddenProducts = false` + webhook HTTP 200 `{ status: 401 }` (`CONTENT-001`), caught empty collection soft-200 (`SEO-INDEX-001`), and caught `SEO-INDEX-002` staging `X-Robots-Tag`, while running **8 targeted `search_web` queries** (`RES-0001`..`RES-0008`) and executing full `--verify --by verifier` + `coverage` + `report`.
3. **Remaining high-ROI opportunities surfaced by `vercel-commerce`:**
   - Check `next.config.ts` `images.formats` exclusion in `seo_detectors.py` (fixed!).
   - Add e-commerce pattern probes for **GraphQL/CMS API version deprecation** (`2023-01`), **selected-variant vs `priceRange` UI/schema parity**, and **thumbnail/search-input `aria-label` checks**.
