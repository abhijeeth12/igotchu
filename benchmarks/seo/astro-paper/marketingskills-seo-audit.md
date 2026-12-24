# MarketingSkills SEO Audit: `astro-paper`

- **Audit Framework:** `coreyhaines31/marketingskills` (`marketingskills-seo-audit` v2.3.1, with `references/technical-seo.md`, `references/on-page-and-content.md`, and `references/title-tags.md`)
- **Target Repository:** `<isolated-seo-eval>/competitors-ms\astro-paper` (`astro-paper-v6` v7.2.1, Astro 7 blog theme)
- **Audit Mode:** Static source-code audit (read-only, no live deployed URL, no repo modifications)
- **Site Type:** Content / Blog theme (Astro static site generator with MDX, Pagefind search, `@astrojs/sitemap`, RSS)

---

## Executive Summary

AstroPaper has a strong technical baseline for a static Astro blog theme: clean semantic HTML, self-referencing canonical tags, dynamic `robots.txt` and sitemap integration, dynamic per-post Open Graph images, RSS autodiscovery, draft/future-post filtering, and XSS-safe `BlogPosting` JSON-LD.

However, the audit identified **16 concrete findings** (0 Critical, 5 High, 7 Medium, 4 Low) spanning crawlability/indexation, duplicate content, template-level metadata, structured data completeness, image optimization, and E-E-A-T defaults.

### Top 5 Priority Issues
1. **`/search` and `/404` lack `noindex` and are not excluded from sitemap / `robots.txt`** (`High`)
2. **Republished example posts lack `canonicalURL` overrides (duplicate content)** (`High`)
3. **Six core page templates reuse the identical fallback `site.description`** (`High`)
4. **Homepage `<title>` (`AstroPaper`) and `<h1>` (`Mingalaba`) are non-descriptive and misaligned** (`High`)
5. **Missing `public/favicon.ico` referenced on every page** (`High`)

### Quick Wins
- Add `<meta name="robots" content="noindex" />` to `src/pages/search.astro` and `src/pages/404.astro`, remove canonical from `404.astro`, and exclude `/search/` and `/404/` in `astro.config.ts` sitemap filter.
- Add `public/favicon.ico` or remove the dead `<link rel="icon" href=".../favicon.ico" />` in `src/layouts/Layout.astro:41`.
- Add `canonicalURL` to both republished example posts in `src/content/posts/examples/`.
- Pass unique `description` strings to `Layout` on `/posts`, `/tags`, `/tags/[tag]`, and `/archives`, and include page numbers in paginated `<title>` tags.

### Unverified / Runtime Checks (No Live URL)
Because this is a static source-code audit with no live deployed URL or Search Console access, the following checks from the MarketingSkills framework could not be run and are **unverified** (no scores or metrics invented):
- Live HTTP status codes, redirect chains/loops, HTTP to HTTPS redirects, and `www` vs non-`www` consistency
- Sitemap URL sampling against a deployed server (HTTP 200 vs 4xx/5xx per page template)
- Google Search Console index status, coverage report, queries, and CTR data
- Bing Webmaster Tools indexation status
- Core Web Vitals field data (LCP, INP, CLS) and PageSpeed Insights / Lighthouse lab scores (TTFB, payload size, font render timing)
- TLS/SSL certificate validity, mixed-content checks, and HTTP security headers (HSTS)
- Browser back-button hijacking test with active third-party tags
- Rendered DOM verification via Google Rich Results Test / Schema Markup Validator
- Built `dist/` artifact inspection (repository was kept strictly read-only)
- Backlink profile, domain authority, organic traffic baseline, and live SERP keyword cannibalization

---

## Findings Table

| # | Severity | Category | Title | File:Line | Evidence | Concrete Fix |
|---|----------|----------|-------|-----------|----------|--------------|
| 1 | High | Crawlability & Indexation | `/search` and `/404` lack `noindex` and are not excluded from sitemap / `robots.txt` | `src/pages/search.astro:30`, `src/pages/404.astro:14`, `src/pages/robots.txt.ts:3-8`, `astro.config.ts:29-32` | Neither `search.astro` nor `404.astro` renders `<meta name="robots" content="noindex" />`. `404.astro` inherits a self-referencing `<link rel="canonical">` from `Layout.astro:24,42`. `robots.txt.ts` outputs `Allow: /` with no `Disallow: /search`. Sitemap `filter` in `astro.config.ts` only checks `showArchives`. | Add an optional `noindex?: boolean` prop to `Layout.astro` (suppressing canonical when true and emitting `<meta name="robots" content="noindex, follow" />` or `noindex`). Enable it on `search.astro` and `404.astro`. Exclude `/search/` and `/404/` in the `@astrojs/sitemap` `filter`, and optionally add `Disallow: /search` in `robots.txt.ts`. |
| 2 | High | Indexation (Canonicalization) | Republished example posts lack `canonicalURL` (duplicate content) | `src/content/posts/examples/portfolio-website-development.md:1-19`, `src/content/posts/examples/terminal-development.md:1-19` | Both files state: `This article is originally from my blog post` on `satnaing.dev/blog/posts/...`, but neither sets `canonicalURL` in frontmatter, even though `src/content.config.ts:21` and `Layout.astro:24,42` support it. | Add `canonicalURL: "https://satnaing.dev/blog/posts/..."` to each republished post's frontmatter (or remove/draft example posts for production forks). |
| 3 | High | On-Page SEO (Meta Descriptions) | Six page templates reuse the identical fallback `site.description` | `src/pages/posts/[...page].astro:26`, `src/pages/tags/index.astro:19`, `src/pages/tags/[tag]/[...page].astro:38`, `src/pages/archives/index.astro:42`, `src/pages/search.astro:30`, `src/pages/404.astro:14` | None of these routes pass a `description` prop to `<Layout>`, so every listing, tag, archive, search, and error page emits the identical default: `"A minimal, responsive and SEO-friendly Astro blog theme."` | Pass unique, descriptive `description` props to `<Layout>` on each template (e.g., `t.pages.postsDesc`, tag-specific descriptions with tag name and page number, `t.pages.tagsDesc`, `t.pages.archivesDesc`). |
| 4 | High | On-Page SEO (Titles & Headings) | Homepage `<title>` and `<h1>` are non-descriptive and misaligned | `src/pages/index.astro:28,37-39`, `astro-paper.config.ts:6` | Homepage calls `<Layout>` with no `title` prop, yielding `<title>AstroPaper</title>` (10 chars, brand-only). The `<h1>` is `"Mingalaba"` (a greeting). Both violate `title-tags.md` guidance (50 to 60 chars, primary query first, aligned with `<h1>`). | Set a descriptive homepage title in `index.astro` (e.g., `AstroPaper: Minimal, Accessible Astro Blog Theme`, 48 chars) and align the `<h1>` with the site's primary topic or move `"Mingalaba"` to an introductory subtitle above/below a descriptive `<h1>`. |
| 5 | High | Technical Foundations | Missing `public/favicon.ico` referenced on every page | `src/layouts/Layout.astro:41` | `Layout.astro` renders `<link rel="icon" href={getAssetPath("favicon.ico")} />`, but `public/` only contains `default-og.jpg` and `favicon.svg`. Every browser/crawler requesting `/favicon.ico` gets a 404. | Add a valid `public/favicon.ico` file or remove the `<link rel="icon" href=".../favicon.ico" />` line if SVG favicon alone is intended. |
| 6 | Medium | On-Page SEO (Titles) | Paginated `/posts` and `/tags/[tag]` routes emit duplicate `<title>` tags | `src/pages/posts/[...page].astro:26`, `src/pages/tags/[tag]/[...page].astro:38` | Page 2, 3, etc. render identical `<title>` values (`Posts | AstroPaper` and `Tag: <tagName> | AstroPaper`) with no page indicator. | Append page number when `page.currentPage > 1` (e.g., `${t.pages.postsTitle} - Page ${page.currentPage} | ${config.site.title}`). Do the same for meta descriptions. |
| 7 | Medium | Technical Foundations (Schema) | Incomplete `BlogPosting` JSON-LD and missing `BreadcrumbList`, `WebSite`, and `Person` schema | `src/layouts/PostLayout.astro:19-33`, `src/components/Breadcrumb.astro:58-97`, `src/pages/index.astro` | `BlogPosting` emits only `headline`, `image`, `datePublished`, `dateModified`, and `author`. It omits `description`, `mainEntityOfPage`, `url`, and `publisher`. Visible breadcrumbs in `Breadcrumb.astro` have no `BreadcrumbList` JSON-LD. No `WebSite` or `Person` schema exists on homepage or about page. | Enrich `BlogPosting` with `description`, `mainEntityOfPage`, `url`, and `publisher` (referencing `site.title` and logo/image). Add `BreadcrumbList` JSON-LD inside `Breadcrumb.astro` and `WebSite` schema on `index.astro`. |
| 8 | Medium | On-Page SEO (Meta Descriptions) | All post meta descriptions are shorter than 150 to 160 characters | `src/content/posts/**/*.md{,x}` | All 12 markdown/mdx posts have descriptions between 51 and 102 characters (average ~76 chars). Two example posts start with `"EXAMPLE POST:"` boilerplate. | Expand high-priority post descriptions to ~140 to 160 characters with the primary keyword, clear value proposition, and reason to click. |
| 9 | Medium | Technical Foundations (Images) | Hotlinked external images bypass Astro image optimization | `src/content/posts/examples/portfolio-website-development.md:23`, `src/content/posts/examples/terminal-development.md:23`, `src/content/posts/how-to-configure-astropaper-theme.mdx:143,210,230`, `src/content/posts/dynamic-og-images.md:46` | Posts hotlink external `satnaing.dev/_ipx/...`, Cloudinary, and GitHub user-attachment URLs without local bundling, guaranteed dimensions (`width`/`height`), or WebP/AVIF conversion, risking broken links, CLS, and slower LCP. | Download and store post images under `src/assets/images/` (or colocate with posts) and reference them via local imports so Astro optimizes format, dimensions, and lazy loading automatically. |
| 10 | Medium | Technical Foundations (URL Structure) | No explicit `trailingSlash` config and inconsistent internal link slashes | `astro.config.ts:24-27`, `src/components/Tag.astro:19`, `src/components/Header.astro:77,85,93` | `astro.config.ts` does not set `trailingSlash`. `Tag.astro` constructs `tags/${tag}/` (trailing slash), whereas `Header.astro` links to `"posts"`, `"tags"`, `"about"` without trailing slashes. | Set `trailingSlash: "always"` (or `"never"`) explicitly in `astro.config.ts` and align internal link helpers and canonical generation with that policy. |
| 11 | Medium | Content Quality (E-E-A-T) | Placeholder social/contact links, thin About page, and markdown typo | `astro-paper.config.ts:31-35`, `src/content/pages/about.md:11,13,1-37`, `src/components/Footer.astro` | Default config ships `https://x.com/username`, `https://www.linkedin.com/in/username/`, and `mailto:yourmail@gmail.com`. `about.md` describes the theme instead of author credentials/experience and contains literal escaped underscores (`portfolios\_`, `articles\_`). Footer lacks privacy policy or terms links. | Replace placeholder social/contact URLs in `astro-paper.config.ts`, fix the `portfolios\_` and `articles\_` typos in `about.md`, and add author credentials, real contact info, and legal/policy links for production deployments. |
| 12 | Medium | Technical Foundations (Speed / JS) | Large ~470-line inline script runs on every post page | `src/pages/posts/[...slug]/index.astro:185-660` | Progress bar, heading links, copy buttons, and full lightbox code ship as `<script is:inline data-astro-rerun>`, preventing bundling, minification, separate caching, and deferred execution. The `scroll` listener in `updateScrollProgress()` lacks `{ passive: true }` or throttling. | Extract into a bundled module (`<script>` without `is:inline`) imported in `PostLayout` or `index.astro`, lazy-init the lightbox on first image interaction, and add `{ passive: true }` to the scroll listener. |
| 13 | Low | On-Page SEO (Images) | Placeholder and generic image alt text | `src/content/posts/adding-new-post.mdx:252,256,275`, `src/content/pages/about.md:8` | `adding-new-post.mdx` uses `alt="something"` on three image syntax examples. `about.md` uses generic `alt="Astro Paper"`. | Replace with descriptive alt text describing what each image depicts (even in documentation examples, to model good SEO/a11y habits). |
| 14 | Low | Crawlability & Thin Content | Tag taxonomy pages lack unique content context | `src/pages/tags/[tag]/[...page].astro:45-51` | Tag pages list post cards with only a generic line (`All the articles with the tag "<tagName>".`). On a small blog (~11 published posts), many single-post tag archives can read as thin pages. | Either add brief editorial intro copy per major tag, consolidate sparse tags, or consider `noindex, follow` on low-count tag archives. |
| 15 | Low | Technical Foundations (Meta Tags) | Redundant `<meta name="title">` and empty initial `<meta name="theme-color">` | `src/layouts/Layout.astro:53,82` | `<meta name="title" content={title} />` duplicates `<title>` (non-standard). `<meta name="theme-color" content="">` ships empty until `theme.ts` runs client-side. | Remove redundant `<meta name="title">` and set a sensible static fallback value for `theme-color` matching the default theme background. |
| 16 | Low | Technical Foundations (Fonts) | Single font family configured with 5 weights and no `woff2` format | `astro.config.ts:64-73` | `Google Sans Code` configures weights `[300, 400, 500, 600, 700]` (normal + italic) with `formats: ["woff", "ttf"]`, omitting `woff2`. | Prefer `woff2` format and trim unused weights/styles to reduce font payload and improve LCP. |

---

## Checks That PASS

- **Self-referencing canonical tags on all pages:** `src/layouts/Layout.astro:24,42` generates `<link rel="canonical" href={canonicalURL} />` using `Astro.site`, and supports per-post `canonicalURL` overrides via `src/content.config.ts:21`.
- **Dynamic `robots.txt` and XML sitemap:** `src/pages/robots.txt.ts` points `Sitemap:` to `sitemap-index.xml`; `astro.config.ts:29-32` enables `@astrojs/sitemap`; `src/layouts/Layout.astro:56` includes `<link rel="sitemap">`.
- **Open Graph, Twitter/X cards, and dynamic OG images:** `src/layouts/Layout.astro:58-72` and `src/layouts/PostLayout.astro:44-61` emit `og:type` (`website`/`article`), `article:published_time`, `article:modified_time`, `twitter:card: summary_large_image`, and `src/pages/posts/[...slug]/index.png.ts` creates per-post 1200x630 PNG social images via Satori + Sharp.
- **Draft and future-dated post filtering:** `src/utils/postFilter.ts` excludes drafts always and future-dated posts in production builds. Used consistently by `getSortedPosts`, `getUniqueTags`, `src/pages/archives/index.astro`, and `src/pages/rss.xml.ts`.
- **Single `<h1>` and semantic HTML structure:** Templates (`index.astro`, `Main.astro`, `posts/[...slug]/index.astro`, `404.astro`) each render one `<h1>`, proper `<header>`, `<main id="main-content">`, `<footer>`, skip-to-content link, and `<nav aria-label="breadcrumb">`.
- **Viewport and mobile readiness:** `src/layouts/Layout.astro:39` sets `<meta name="viewport" content="width=device-width, initial-scale=1" />`. Responsive Tailwind utilities and `src/components/ResponsiveTable.astro` prevent horizontal table overflow on mobile.
- **RSS autodiscovery and feed:** `src/layouts/Layout.astro:74-79` and `src/pages/rss.xml.ts` publish a valid RSS feed sorted by last updated / publish date.
- **XSS-safe JSON-LD and date consistency:** `src/layouts/PostLayout.astro:23-24,35-38` escapes `<` as `\u003c` inside `application/ld+json` and outputs ISO timestamps consistent with `src/components/Datetime.astro`.
- **Google Search Console verification support:** `astro.config.ts:75-83`, `src/config.ts:21-22`, and `src/layouts/Layout.astro:87-94` cleanly wire `PUBLIC_GOOGLE_SITE_VERIFICATION`.
- **Readable, lowercase, hyphenated URL slugs:** `src/utils/slugify.ts` and `src/utils/getPostPaths.ts` generate clean slugs with non-Latin character handling.

---

## Prioritized Action Plan

1. **Indexation & Canonical Hygiene (Do First):** Add `noindex` support for `/search` and `/404`, exclude them from `@astrojs/sitemap` (and optionally disallow `/search` in `robots.txt`), remove canonical from `/404`, and set `canonicalURL` on the two republished example posts.
2. **Broken Asset & Metadata Fixes (High Impact):** Add or remove `public/favicon.ico`, give every template page its own unique `description`, append page numbers on paginated `<title>`/`description` tags, and rewrite the homepage `<title>` and `<h1>` for topic clarity.
3. **Structured Data & URL Consistency (Medium):** Expand `BlogPosting` JSON-LD (`description`, `mainEntityOfPage`, `url`, `publisher`), add `BreadcrumbList` and `WebSite` schema, and explicitly configure `trailingSlash` in `astro.config.ts`.
4. **Performance & Assets (Medium):** Move the ~470-line inline post script to a bundled module with `{ passive: true }` scroll handling, migrate hotlinked external images to local `src/assets/images/` assets, and add `woff2` font format while trimming unused weights.
5. **Content & E-E-A-T Polish (Before Production Launch):** Expand post meta descriptions to 140 to 160 characters, fix `alt="something"` and `about.md` typos, replace placeholder social/contact URLs, and add real author credentials and policy links.
