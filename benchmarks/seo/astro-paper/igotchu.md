# Igotchu SEO Audit Report: `astro-paper`

- **Target repository:** `<isolated-seo-eval>/igotchu\astro-paper` (commit `217c4e3362aa481951a6e1cc8ebde4a468f1074c`, branch `main`, read-only audit)
- **Tool:** Igotchu `igc.py audit --focus seo` (v1.0.0) + manual source-level verification against `content-seo.md`
- **Audit ledger:** `.igotchu/audits/20261222T053509Z/ledger.json`
- **Audit mode:** Static code audit (no live deployed server, no browser/Lighthouse runtime)

---

## 1. Summary & Scope

### What was checked
- Automated Igotchu static detectors (`seo` and `frontend`) scanned `robots` (1), `sitemap` (1), 20 files under `src/pages/`, 2 layouts, and 32 UI files (`Astro`, `TypeScript`, `JavaScript`, `CSS`).
- Manual source verification was performed on every provisional `ISSUE FOUND` finding, key review-queue checks (`CONTENT-001`, `SEO-CRAWL-002`, `SEO-CRAWL-003`, `SEO-INDEX-001`, `SEO-INDEX-002`, `SEO-CANON-001`, `SEO-URL-001`, `SEO-RENDER-001`, `SEO-META-001`, `SEO-OG-001`, `SEO-SD-001`, `SEO-SD-002`, `SEO-SEC-001`, `SEO-ARCH-001`, `SEO-MEDIA-001`, `SEO-MOB-001`, `SEO-CWV-001`, `FE-UX-002`), and `public/` static assets.

### Severity counts (verified findings only, after removing false positives)
| Severity / Tier | Count | Notes |
|---|---|---|
| Blocker | 0 | No production indexing blockers found in static source |
| Major | 0 | `SEO-I18N-001` major detector hit was verified as a false positive (single locale `["en"]`) |
| Minor | 7 | Verified genuine issues and meaningful improvements |
| Info | 2 | Low-risk standards and schema-completeness improvements |

### `BLOCKED` / Unverified runtime checks (Part B & Part C)
Because no live deployed server or browser runtime was available, the following checks cannot be established from static code alone and remain `BLOCKED` or unverified:

- **`SEO-B-001` (`BLOCKED`):** Live HTTP probe (`igc.py probe seo`) for `/robots.txt`, `/sitemap-index.xml`, HTTP status codes, `X-Robots-Tag` headers, redirect chains, raw HTML response tags, and 404 canary behavior.
- **`SEO-B-002` (`BLOCKED`):** Browser verification (`igc.py probe browser` with Playwright/Chromium) for raw-vs-rendered DOM parity, rendered JSON-LD, mobile horizontal overflow, and client-side `<ClientRouter />` transition behavior.
- **`FE-PERF-002` (`BLOCKED`):** Core Web Vitals (LCP, INP, CLS) lab measurements (Lighthouse/PageSpeed) and real-user CrUX field data.
- **Part C external checks (unverified):** Google Search Console indexing/coverage, canonical selection overrides, Bing Webmaster Tools status, CDN-level trailing-slash/www redirects, and preview-domain `X-Robots-Tag: noindex` header injection on Cloudflare Pages or other hosts.

---

## 2. Verified Findings

### Minor Findings (Genuine Issues & Meaningful Improvements)

| ID | Severity | Kind | Title | File:Line | Evidence | Concrete Fix | Confidence |
|---|---|---|---|---|---|---|---|
| `SEO-CRAWL-004` | Minor | Issue | Internal `/search` page lacks `noindex` and is not excluded from XML sitemap | `src/pages/search.astro:30`, `astro.config.ts:29-32`, `src/layouts/Layout.astro:11-16` | `search.astro` renders Pagefind client-side search (reading `?q=` from URL) with `<Layout title={...}>` and no `robots` `noindex` meta tag. `Layout.astro` does not expose a `noindex` prop. `astro.config.ts` sitemap `filter` only excludes `/archives/` when `showArchives === false`, so `/search` is eligible for sitemap inclusion. | Add an optional `noindex?: boolean` prop to `Layout.astro` emitting `<meta name="robots" content="noindex" />` (or `noindex, follow`). Pass `noindex` from `src/pages/search.astro` and update `sitemap({ filter })` in `astro.config.ts` to exclude `/\/search\/?$/`. | High |
| `SEO-INDEX-001` | Minor | Improvement | `404.astro` lacks an explicit `noindex` meta directive | `src/pages/404.astro:14`, `src/layouts/Layout.astro:11-16` | `404.astro` renders `<Layout title={`${t.notFound.title} | ${config.site.title}`}>` without `<meta name="robots" content="noindex" />`. While properly configured static hosts return HTTP 404, adding `noindex` protects against accidental soft-404 indexing if a host rewrites missing routes with HTTP 200. | Pass `noindex` to `<Layout>` in `src/pages/404.astro` once the prop is added to `Layout.astro`. | High |
| `SEO-META-001` | Minor | Issue | Listing, tag, archive, and search templates fall back to global `site.description` | `src/pages/posts/[...page].astro:25`, `src/pages/tags/index.astro:19`, `src/pages/tags/[tag]/[...page].astro:39`, `src/pages/archives/index.astro:42`, `src/pages/search.astro:30` | None of these 5 HTML page templates pass a `description` prop to `<Layout>`, so they all inherit the single global `site.description` (`"A minimal, responsive and SEO-friendly Astro blog theme."`). By contrast, `about.astro:23` and `posts/[...slug]/index.astro:105` pass per-page descriptions. | Pass route-specific descriptions (e.g., `t.pages.postsDesc`, `t.pages.tagsDesc`, `` `${t.pages.tagDesc} "${tagName}".` ``, `t.pages.archivesDesc`, `t.pages.searchDesc`) to `<Layout>` in each template. | High |
| `SEO-META-001` (b) | Minor | Improvement | Paginated `/posts` and `/tags/[tag]` pages emit duplicate `<title>` tags | `src/pages/posts/[...page].astro:25`, `src/pages/tags/[tag]/[...page].astro:39` | Page 2+ of `/posts` uses the exact same title (`Posts | AstroPaper`) as page 1. Similarly, paginated tag pages reuse `Tag: <tagName> | AstroPaper` without the page number. | Append ` (${t.pagination.page} ${page.currentPage})` when `page.currentPage > 1` so each paginated page has a unique `<title>`. | High |
| `SEO-TECH-FAVICON` (out-of-catalog) | Minor | Issue | `<link rel="icon" href="/favicon.ico">` points to a missing file in `public/` | `src/layouts/Layout.astro:41` | `Layout.astro:41` declares `<link rel="icon" href={getAssetPath("favicon.ico")} />`, but `public/` only contains `default-og.jpg` and `favicon.svg`. Every browser/crawler fetching `/favicon.ico` will receive a 404. | Either add `public/favicon.ico` (and optionally a 180x180 `apple-touch-icon`) or remove the broken `<link rel="icon" href={getAssetPath("favicon.ico")} />` tag and rely on `favicon.svg`. | High |
| `SEO-URL-001` | Minor | Improvement | Astro `trailingSlash` policy is not explicitly set | `astro.config.ts:25-92`, `src/layouts/Layout.astro:24` | `astro.config.ts` omits `trailingSlash`, so Astro defaults to `"ignore"`. Depending on the deployment host (e.g., Cloudflare Pages vs nginx), both `/about` and `/about/` may resolve, risking inconsistent canonicals vs served URLs or unnecessary redirects. | Set `trailingSlash: "always"` or `trailingSlash: "never"` explicitly in `astro.config.ts` and align `canonicalURL`, internal links, and sitemap `<loc>` URLs to match. | Medium |
| `FE-PERF-001` | Minor | Improvement | Large source PNG used directly as `ogImage` (`AstroPaper-v6.png`, 821 KB) | `src/content/posts/_releases/astro-paper-6.md:6`, `src/pages/posts/[...slug]/index.astro:86-99` | `AstroPaper-v6.png` is 821 KB and referenced as `ogImage`. Note: `kha-yan.png` (1,265 KB) is also large in `src/content/posts/_color-schemes/predefined-color-schemes.mdx:69`, but because both are referenced inside Markdown content via relative paths, Astro/Sharp optimizes in-article `<img>` renders at build time. For `ogImage` (`initOgImage.src`), social scrapers fetch the referenced image directly. | Compress or convert `AstroPaper-v6.png` (and `kha-yan.png` for repository weight) to an optimized PNG/JPEG/WebP under 300-500 KB, especially for `ogImage` social previews. | Medium |

### Info Findings (Standards & Rich-Result Completeness)

| ID | Severity | Kind | Title | File:Line | Evidence | Concrete Fix | Confidence |
|---|---|---|---|---|---|---|---|
| `SEO-OG-001` | Info | Improvement | Twitter Card meta tags use `property="twitter:*"` instead of `name="twitter:*"` | `src/layouts/Layout.astro:68-72` | Tags are written as `<meta property="twitter:card" ...>`, `twitter:url`, `twitter:title`, `twitter:description`, and `twitter:image`. While most parsers accept `property`, the X/Twitter Card specification defines `name`. | Change `property="twitter:*"` to `name="twitter:*"` in `src/layouts/Layout.astro:68-72` (keep `property="og:*"` for Open Graph). | High |
| `SEO-SD-001` | Info | Improvement | `BlogPosting` JSON-LD omits recommended fields and site lacks `WebSite` / `BreadcrumbList` schema | `src/layouts/PostLayout.astro:19-33` | `BlogPosting` includes `@context`, `@type`, `headline`, `image`, `datePublished`, `dateModified`, and `author`, but omits `description`, `mainEntityOfPage`/`url`, and `publisher`. There is no `BreadcrumbList` JSON-LD matching `Breadcrumb.astro`. | Optionally add `description` and `mainEntityOfPage: { "@type": "WebPage", "@id": canonicalURL }` to `BlogPosting` in `PostLayout.astro` (only if matching visible page content). | High |

---

## 3. Checks & Areas That PASS

- **`SEO-CRAWL-001` (Robots policy):** `src/pages/robots.txt.ts:1-13` allows crawling (`Allow: /` for `User-agent: *`) and declares `Sitemap: ${sitemapURL.href}` pointing to `sitemap-index.xml`.
- **`SEO-CRAWL-003` (Static asset crawlability):** `src/pages/robots.txt.ts` has no `Disallow` rules blocking CSS, JS, fonts, images, or `noindex` pages.
- **`SEO-SD-002` (JSON-LD escaping):** `src/layouts/PostLayout.astro:37-40` explicitly escapes `<` as `\\u003c` after `JSON.stringify(structuredData)` to prevent `</script>` breakout XSS.
- **`CONTENT-001` (Drafts & scheduled posts excluded):** `src/utils/postFilter.ts:23-32` excludes drafts in all environments and excludes future-dated posts in production builds. Used consistently by `src/pages/posts/[...slug]/index.astro:23`, `src/pages/posts/[...page].astro:16`, `src/pages/tags/index.astro:13`, `src/pages/tags/[tag]/[...page].astro:18`, `src/pages/archives/index.astro:33`, `src/pages/rss.xml.ts:9`, and `src/pages/posts/[...slug]/index.png.ts:17`.
- **`SEO-CANON-001` (Canonical URL configuration):** `src/layouts/Layout.astro:24,42` emits an absolute per-route `<link rel="canonical" href={canonicalURL} />` derived from `new URL(Astro.url.pathname, Astro.site).href`. Content entries also support optional frontmatter `canonicalURL` overrides.
- **`SEO-INDEX-002` (No localhost fallback in production config):** `astro-paper.config.ts:5` sets `site.url` to `"https://astro-paper.pages.dev/"` and `astro.config.ts:25` passes `site: config.site.url`. No `localhost` fallbacks exist in canonical or sitemap generation.
- **`SEO-SEC-001` (HTTPS enforcement):** Zero insecure `http://` URLs were found across `src/` templates, TypeScript, JavaScript, and CSS files.
- **`SEO-RENDER-001` (Initial HTML rendering):** Astro SSG prerenders primary content, headings, navigation links, metadata, Open Graph tags, and JSON-LD in initial HTML (`<ClientRouter />` enhances subsequent navigations without client-only blank shells).
- **`FE-A11Y-001` & `FE-A11Y-002`:** Static frontend detector passed image `alt` coverage and declared document `lang` (`<html lang={Astro.currentLocale ?? site.lang}>` at `src/layouts/Layout.astro:34`).
- **`FE-UX-002` (Mobile viewport):** `src/layouts/Layout.astro:39` declares `<meta name="viewport" content="width=device-width, initial-scale=1" />` without disabling zoom (`user-scalable=no` or `maximum-scale=1`). `ResponsiveTable.astro` provides `overflow-x-auto` for tables.
- **`SEO-CRAWL-002` (Sitemap generation, static part):** `@astrojs/sitemap` is enabled in `astro.config.ts:9,29-32` and generates `sitemap-index.xml`, matching `robots.txt.ts:11` and `Layout.astro:55`. (Runtime XML output remains unverified under `SEO-B-001`, and `/search` exclusion is flagged under `SEO-CRAWL-004`.)
- **`SEO-OG-001` (Open Graph tags, static part):** `src/layouts/Layout.astro:59-64` emits `og:type`, `og:site_name`, `og:title`, `og:description`, `og:url`, and absolute `og:image`. `PostLayout.astro:46-62` overrides `og:type` to `article` and adds `article:published_time` / `article:modified_time`. (Attribute name improvement for `twitter:*` noted above.)

---

## 4. False Positives Caught and Dropped During Verification

The raw `igc.py` static detector reported 7 provisional `ISSUE FOUND` checks. Source-level verification dismissed the following false positives:

1. **`SEO-I18N-001` (Major, dropped):** Detector flagged `src/layouts/Layout.astro:1` for missing `hreflang` links on a "multilingual site". In reality, `astro.config.ts:35-41` configures only a single locale (`locales: ["en"], defaultLocale: "en"`). `hreflang` is not required for single-locale sites.
2. **`SEO-ONPAGE-001` (5 findings, Minor, dropped):** Detector flagged 5 files for missing `<h1>`:
   - `src/pages/og.png.ts:1` (binary PNG image endpoint)
   - `src/pages/posts/[...slug]/index.png.ts:1` (binary PNG image endpoint)
   - `src/pages/robots.txt.ts:1` (plain-text robots endpoint)
   - `src/pages/rss.xml.ts:1` (XML RSS feed endpoint)
   - `src/pages/archives/_utils/getPostsByGroupCondition.ts:1` (internal `_utils` helper module, not a routed page)
   All actual HTML page templates render an `<h1>` (either directly or via `Main.astro:24`).
3. **`SEO-NAV-001` (Minor, dropped):** Detector flagged `src/pages/posts/[...slug]/index.astro:227` for `href = "#"`. Reading the line shows it is client-side JS constructing in-page heading fragment anchors: `link.href = "#" + heading.id;`.
4. **`SEO-LINK-001` (3 findings, Minor, dropped):** Detector flagged dynamic/UGC outbound `<a>` links missing `rel="ugc nofollow"`:
   - `src/pages/posts/[...slug]/_components/AdjacentPostNav.astro:27` and `:41` are **internal** blog post links (`getPostUrl(...)`).
   - `src/pages/posts/[...slug]/_components/TocList.astro:13` is an **in-page fragment** anchor (`#${item.slug}`).
5. **`SEO-META-001` count over-reported (refined):** Detector reported "14 of 20 public route template(s) lack route-specific title/description metadata" by counting non-HTML endpoints and helper modules alongside HTML pages (and also `index.astro`, which intentionally uses `site.title` and `site.description`). Source verification narrowed this to the 5 HTML templates that omit `description` (plus duplicate `<title>` on paginated pages).
6. **`FE-PERF-001` context nuance (refined):** Flagged `kha-yan.png` (1,265 KB) and `AstroPaper-v6.png` (821 KB). Because both are under `src/content/posts/` and referenced relatively in Markdown, Astro optimizes rendered `<img>` outputs at build time. The finding was retained at lower urgency specifically because `AstroPaper-v6.png` is used as `ogImage` and both inflate repository asset size.
