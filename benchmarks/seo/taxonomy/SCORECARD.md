# SEO Benchmark Scorecard: `taxonomy` (`298a885`)

Side-by-side verified comparison of **Igotchu v2 (`/seo-audit`)**, **Claude SEO (`AgriciDaniel/claude-seo` v3.0.0)**, and **MarketingSkills (`coreyhaines31/marketingskills` v2.3.1)**.

Raw reports:
- [igotchu-v2.md](igotchu-v2.md)
- [claude-seo.md](claude-seo.md)
- [marketingskills-seo-audit.md](marketingskills-seo-audit.md)

All key unique findings below were independently verified directly against `<isolated-seo-eval>/igotchu\taxonomy`.

---

## 1. Headline Numbers

| Metric | Igotchu v2 | Claude SEO v3.0.0 | MarketingSkills v2.3.1 |
|---|---|---|---|
| Findings reported | 13 (4 Major, 8 Minor, 1 Info) | 24 (2 Critical, 7 High, 9 Medium, 6 Low) | 21 (3 Critical, 7 High, 7 Medium, 4 Low) |
| Live `search_web` queries run | **7** (9 research entries) | 0 | 0 |
| Passed / N/A documented | 16 PASS + 6 N/A | 12 PASS | 15 PASS |
| Honest on blocked runtime / DB checks? | Yes (3 `BLOCKED`) | Yes (table, no score) | Yes (list, no score) |
| Dismissed false positives | `components/header.tsx` (`DashboardHeader` auth-only), `editor` metadata | N/A | N/A |

---

## 2. Verified Finding-by-Finding Matrix

| Verified Issue (Confirmed in Source) | Igotchu v2 | Claude SEO | MarketingSkills |
|---|---|---|---|
| **Unpublished `published: false` MDX accessible via detail routes & `generateStaticParams` (`blog`, `docs`, `guides`)** | **Major (`CONTENT-001`)** | **MISSED** | **MISSED** |
| Missing `app/sitemap.ts` & `sitemap:` in `app/robots.ts` | Major (`SEO-CRAWL-002`) | High (H-1) | Critical (C1) |
| Missing `metadataBase` & `alternates.canonical` across all routes | Major (`SEO-CANON-001`) | High (H-3) | Critical (C3) |
| Auth/private routes (`/login`, `/register`, `/dashboard`, `/editor`) lack `noindex` & `robots.ts` `Disallow` | Major (`SEO-INDEX-001`) | Medium (M-8), High (H-2) | High (H1) |
| **`editor/[postId]/page.tsx:32` `notFound()` with `loading.tsx` & no `generateMetadata` guard** | **Major (`SEO-INDEX-001`)** | **MISSED** | **MISSED** |
| Missing root `app/not-found.tsx` | Major (`SEO-INDEX-001`) | Medium (M-9) | Medium (M6) |
| **`env.mjs:23` `z.string().min(1)` vs `url()` + missing staging `X-Robots-Tag`** | **Minor (`SEO-INDEX-002`)** | **MISSED** | **MISSED** |
| Missing `<h1>` on `/pricing` (`<h2>` top heading) | Minor (`SEO-ONPAGE-001`) | High (H-6) | High (H3) |
| Missing descriptions on `/pricing` & `/blog` + missing route-specific `openGraph` | Minor (`SEO-META-001`, `SEO-OG-001`) | Medium (M-1, M-6) | High (H6), Medium (M5) |
| Zero JSON-LD structured data (`BlogPosting`, `Organization`, `WebSite`, `BreadcrumbList`) | Info (`SEO-SD-001`) | High (H-4) | High (H5) |
| Indexable stub `/docs/in-progress` | Minor (`SEO-CONTENT-001`) | Medium (M-3) | Medium (M1) |
| Weak internal linking (`/privacy`, `/terms` only in `/register`; `/guides` isolated from marketing nav) | Minor (`SEO-ARCH-001`, `SEO-EEAT-001`) | **MISSED** | Medium (M3) |
| Generic `sr-only` card anchor text (`View Article` / `View`) | Minor (`SEO-LINK-001`) | Low (L-1) | Medium (M4) |
| **Identical 1,908-word / 1,939-word placeholder body across all 4 blog posts & 2 guides** | **MISSED** | **Critical (C-1)** | **Critical (C2)** |
| **Lorem ipsum legal pages (`content/pages/privacy.mdx`, `terms.mdx`)** | **MISSED** | **Critical (C-2)** | **High (H4)** |
| **Broken `/docs/documentation/contentlayer` link (`content/docs/index.mdx:8`) & misdirected cards (`content/docs/documentation/index.mdx:44,52`)** | **MISSED** | **High (H-5)** | **High (H2)** |
| **Duplicate `"Documentation"` `<title>` on `/docs` and `/docs/documentation`** | **MISSED** | **Medium (M-2)** | **MISSED** |
| **`DocsPager` includes `disabled: true` `/docs/in-progress` link (`components/pager.tsx:45-58`)** | **MISSED** | **Medium (M-3)** | **MISSED** |
| **Generic `alt="Image"` on 7 MDX `<Image>` embeds** | **MISSED** | **Medium (M-4)** | **Medium (M2)** |
| Duplicate `public/og.jpg` & `app/opengraph-image.jpg` (112.1 KB) | **MISSED** | Medium (M-5) | Low (L3) |
| `DocsSearch` missing `aria-label` & `MainNav` missing `aria-expanded` | **MISSED** | Low (L-2) | **MISSED** |
| Missing security headers in `next.config.mjs` | Out of `--focus seo` scope (`SEC-HDR-*`) | High (H-7) | High (H7) |

---

## 3. Clear Pattern Across All 4 Benchmarks

- **Igotchu v2 dominates on code-logic, rendering, security-adjacent SEO, and evidence discipline:** Across `nextjs-boilerplate`, `astro-paper`, `vercel-commerce`, and `taxonomy`, Igotchu v2 caught real framework/architecture bugs both competitors missed (`CONTENT-001` unpublished MDX bypass, PPR+Suspense hiding `<ProductDescription>`, `tags/index.astro` `postFilter` bypass, staging `X-Robots-Tag`, streaming `notFound()` soft-200) while running live `search_web` verification and avoiding SEO myth bloat.
- **Competitors' remaining advantage is pure content-corpus & markdown QA:** Across `taxonomy` (and `astro-paper`), `claude-seo` and `marketingskills` consistently excelled at inspecting **the content inside `.md`/`.mdx` files** (duplicate SHA256 body copy across posts, Lorem Ipsum legal pages, broken internal MDX `<Card href>` / `[link](/docs/...)` targets, duplicate MDX frontmatter titles, and generic `alt="Image"` inside MDX). Adding a lightweight content-corpus & MDX link/duplicate scanner to `seo_detectors.py` / RAG patterns would close that final gap cleanly.
