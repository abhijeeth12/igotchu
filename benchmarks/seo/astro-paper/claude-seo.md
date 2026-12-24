# Claude SEO Audit Report: `astro-paper` (Static Source-Code Adaptation)

- **Repository:** `<isolated-seo-eval>/competitors\astro-paper`
- **Project / Version:** `astro-paper-v6` v7.2.1 (Astro `^7.4.12`, Tailwind CSS `^4.3.5`, SSG)
- **Configured Site URL:** `https://astro-paper.pages.dev/` (`astro-paper.config.ts:5`)
- **Methodology:** `AgriciDaniel/claude-seo` v3.0.0 (`seo-audit`, `seo-technical`, `seo-sitemap`, `seo-schema`, `seo-content`, `seo-geo`, `seo-images`, `seo-agentic`)
- **Audit Mode:** Static source-code audit only (no live URL, no build output, no Chromium/Playwright, no external APIs). Repository files were not modified.

---

## 1. Summary & Scope

`astro-paper` is a clean, static-site-generated (SSG) Astro blog theme with strong technical fundamentals: full server-rendered HTML, self-referencing canonicals, XML sitemap integration, `robots.txt` with sitemap pointer, RSS autodiscovery, dynamic Satori/Sharp OG image generation, semantic landmarks, and `BlogPosting` JSON-LD on post pages.

Its main static-code SEO gaps are:
1. Missing `public/favicon.ico` referenced in `Layout.astro` (guaranteed 404 on every page).
2. Missing structured data coverage (`WebSite`, `Person`/`Organization`, `BreadcrumbList`) and a `BlogPosting` bug where frontmatter `author` is ignored in favor of `site.author`.
3. Duplicate default meta descriptions across listing/utility pages (`posts`, `tags`, `archives`, `search`, `404`), plus an un-noindexed `/search` page included in the XML sitemap.
4. Generated `#` heading-anchor links in post articles lack accessible names (`agent-accessibility-tree` risk).
5. Unoptimized hotlinked external images (including third-party `_ipx` proxy URLs and GIFs) and large raw PNG source files in the repo.
6. Non-descriptive homepage `<h1>` (`Mingalaba`) and placeholder social URLs in the default config.

### Scoring Model & Static Adaptation

Per Claude SEO's rule ("score only what was measured; a category you could not measure is reported as not measured, never given a number"), runtime categories are marked **Not Measured** rather than assigned estimated numbers.

| Category | Claude SEO Weight | Audit Status | Notes |
|----------|-------------------|--------------|-------|
| Technical SEO | 22% | Partially Verified (Static) | Crawl/config/meta/canonical verified; TLS, headers, HTTP status codes, redirects, live `robots.txt` reachability not measured. |
| Content Quality | 23% | Partially Verified (Static) | Frontmatter, headings, word counts, and demo content checked; no SERP/keyword/competitor/GSC data. |
| On-Page SEO | 20% | Verified (Static) | Titles, descriptions, canonicals, OG/Twitter tags, heading hierarchy, internal links, pagination verified. |
| Schema / Structured Data | 10% | Verified (Static) | JSON-LD extraction and property review completed on layouts/components. |
| Performance (CWV) | 10% | **Not Measured** | Requires live URL / CrUX / PageSpeed Insights / Lighthouse (`LCP`, `INP`, `CLS`). |
| AI Search Readiness (`seo-geo` + `seo-agentic`) | 10% | Partially Verified (Static) | SSRHTML, `robots.txt` policy, `llms.txt`, and static a11y tree checks done; Lighthouse Agentic Browsing `X/N`, WAF matrix, and Search/Entity Grounding Check not run. |
| Images | 5% | Partially Verified (Static) | Markdown alt text, source file sizes, and hotlinks checked; served format/bytes (`--probe-images`), duplicate hashes, and responsive output require build/live URL. |

**Overall Composite Health Score:** `N/A` (static source audit; Performance/CWV, live transport/headers, and live crawl/rendering checks are unverified).

### Findings Summary by Severity

| Severity | Count |
|----------|-------|
| Critical | 0 |
| High | 2 |
| Medium | 9 |
| Low | 6 |
| Info | 4 |
| **Total** | **21** |

---

## 2. Findings Table (Grouped by Severity)

| # | Severity | Category | Title | Exact File:Line | Evidence | Concrete Fix |
|---|----------|----------|-------|-----------------|----------|--------------|
| 1 | High | Technical SEO | Broken favicon link (`favicon.ico` missing) | `src/layouts/Layout.astro:39` | `<link rel="icon" href={getAssetPath("favicon.ico")} />`, but `public/` only contains `default-og.jpg` and `favicon.svg`. Every page triggers a 404 request for `/favicon.ico`. | Add `public/favicon.ico` or remove line 39 (keep `favicon.svg` and optionally add an `apple-touch-icon`). |
| 2 | High | Schema / Structured Data | `BlogPosting.author` ignores per-post frontmatter `author` | `src/layouts/PostLayout.astro:25-31`, `src/pages/posts/[...slug]/index.astro:100-107` | `PostLayout.astro` always sets `author.name` to `site.author` and does not accept an `author` prop, even though `src/content.config.ts:12` defines `author` per post and `index.png.ts:153` uses `props.data.author`. | Add `author?: string` to `PostLayout.astro` Props, pass `author={post.data.author}` from `index.astro`, and emit `author.name: author ?? site.author` (only attaching `site.profile` when the post author matches `site.author`). |
| 3 | Medium | On-Page SEO | Duplicate default meta descriptions across listing and utility pages | `src/pages/posts/[...page].astro:25`, `src/pages/tags/index.astro:19`, `src/pages/tags/[tag]/[...page].astro:39`, `src/pages/archives/index.astro:42`, `src/pages/search.astro:29`, `src/pages/404.astro:14` | None of these pages pass a `description` prop to `<Layout>`, so all fall back to `site.description` (`src/layouts/Layout.astro:22`). | Pass unique localized descriptions (e.g., `t.pages.postsDesc`, `t.pages.tagsDesc`, `t.pages.archivesDesc`, `t.pages.searchDesc`, and a tag-specific description for `/tags/[tag]`). |
| 4 | Medium | Technical SEO / Sitemap | `/search` page is indexable and included in XML sitemap | `astro.config.ts:28-32`, `src/pages/search.astro:29` | The sitemap filter only excludes `/archives` when `showArchives === false`. `/search` (a client-side Pagefind UI page) is emitted into `sitemap-index.xml` and has no `noindex` meta tag. | Add `!/\/search\/?$/.test(page)` to the `@astrojs/sitemap` `filter` option and pass a `robots="noindex, follow"` prop (or head slot meta tag) on `src/pages/search.astro`. |
| 5 | Medium | Schema / Structured Data | Incomplete `BlogPosting` JSON-LD properties | `src/layouts/PostLayout.astro:19-32` | `BlogPosting` omits `description`, `mainEntityOfPage`/`url`, and `publisher`. It also uses `author` as an array for a single author. | Add `description`, `mainEntityOfPage: canonicalURL`, `url: canonicalURL`, and `publisher` (`Organization` or `Person` matching site config) using verified config/frontmatter values only. |
| 6 | Medium | Schema / Structured Data | Missing `WebSite`, `Person`/`Organization`, and `BreadcrumbList` structured data | `src/pages/index.astro:27`, `src/components/Breadcrumb.astro:58-96` | Homepage emits no JSON-LD; `Breadcrumb.astro` renders visual breadcrumbs with `aria-label="breadcrumb"` but no `BreadcrumbList` schema. | Emit `WebSite` + `Person`/`Organization` JSON-LD on the homepage and `BreadcrumbList` JSON-LD (using absolute URLs) inside `Breadcrumb.astro`. Do not add `SearchAction` (Sitelinks Searchbox retired). |
| 7 | Medium | Agentic Browsing / Accessibility | Generated heading `#` anchor links lack accessible names | `src/pages/posts/[...slug]/index.astro:211-229` | `addHeadingLinks()` appends `<a href="#id"><span aria-hidden="true">#</span></a>` to every `h2`-`h6` inside `#article` with no `aria-label` or visible text, exposing unnamed links to screen readers and Lighthouse `agent-accessibility-tree`. | Set `link.setAttribute("aria-label", \`Link to section: ${heading.textContent?.trim() ?? ""}\`)` when creating each heading anchor link. |
| 8 | Medium | Images | Hotlinked external images bypass Astro optimization and risk breakage/bloat | `src/content/posts/examples/portfolio-website-development.md` (lines with `satnaing.dev/_ipx/...`, `res.cloudinary.com`, `user-images.githubusercontent.com`), `src/content/posts/examples/terminal-development.md` (`satnaing.dev/_ipx/...`, `i.ibb.co` GIFs), `src/content/posts/_color-schemes/predefined-color-schemes.mdx`, `src/content/posts/_releases/astro-paper-2.md`, `astro-paper-3.md`, `astro-paper-4.md`, `src/content/posts/dynamic-og-images.md`, `src/content/posts/how-to-configure-astropaper-theme.mdx` | Multiple posts embed external images from third-party hosts, including Nuxt IPX proxy URLs (`satnaing.dev/_ipx/w_2048...`), `i.ibb.co` animated GIFs, and GitHub attachment URLs. Served size, format, HTTP status, and CLS dimensions are unverified and uncontrolled. | Mirror needed images into `src/assets/` so Astro optimizes them into WebP/AVIF with intrinsic dimensions, or replace animated GIFs with compressed `<video>`/WebP. |
| 9 | Medium | On-Page SEO | Homepage `<h1>` is a generic greeting (`Mingalaba`) | `src/pages/index.astro:36-38` | The sole `<h1>` on the homepage reads `Mingalaba`, while the brand name (`AstroPaper`) is only an `<a>` in the header (`src/components/Header.astro:50-55`). Weak primary topical/entity signal in the first heading. | Use a descriptive `<h1>` reflecting the site's identity or main topic (e.g., site title or value proposition) and keep greetings as a subtitle/eyebrow if desired. |
| 10 | Medium | Security (Static Config) | Docker/Nginx config ships with zero HTTP security headers | `Dockerfile:15-17` | The runtime stage uses bare `nginx:mainline-alpine-slim` with no `nginx.conf` setting `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, or `Permissions-Policy`. | Add a custom `nginx.conf` with baseline security headers (and note CDN/host-level headers separately if deploying to Cloudflare Pages/Netlify/Vercel). |
| 11 | Medium | Technical SEO / Sitemap | XML sitemap lacks post `<lastmod>` dates | `astro.config.ts:28-32` | `@astrojs/sitemap` is configured only with `filter`. No `serialize` callback passes `modDatetime ?? pubDatetime` from posts to `<lastmod>`. | Configure `serialize` (or a custom sitemap endpoint) to attach accurate W3C Datetime `<lastmod>` values from `modDatetime ?? pubDatetime` for post URLs, and avoid fabricating dates on static pages. |
| 12 | Low | On-Page SEO / Social Meta | Twitter meta tags use `property=` instead of `name=` | `src/layouts/Layout.astro:66-70` | Emits `<meta property="twitter:card" ...>` etc. The standard Twitter/X Cards specification uses `name="twitter:*"`. | Change `property="twitter:..."` to `name="twitter:..."` on lines 66-70. |
| 13 | Low | On-Page SEO / Social Meta | Missing `og:locale`, `og:image:alt`, and `twitter:site`/`twitter:creator` | `src/layouts/Layout.astro:58-70` | Open Graph block omits `og:locale` and `og:image:alt`; Twitter block omits `twitter:site`/`twitter:creator` (optional). | Add `og:locale` (from `site.lang`) and `og:image:alt` (e.g., page title or descriptive image alt). |
| 14 | Low | Technical SEO | `robots.txt` response omits explicit `Content-Type` header | `src/pages/robots.txt.ts:12` | Returns `new Response(getRobotsTxt(sitemapURL))` without `headers: { "Content-Type": "text/plain; charset=utf-8" }`. | Explicitly pass `headers: { "Content-Type": "text/plain; charset=utf-8" }` (and trim leading blank line in template literal). |
| 15 | Low | Images | Large raw PNG source files in repo | `src/content/posts/_color-schemes/assets/kha-yan.png` (1,295,572 B), `src/content/posts/_releases/assets/AstroPaper-v6.png` (841,039 B), `pyit-tine-htaung.png` (442,220 B), `jadeite.png` (414,780 B), `nila.png` (399,949 B), `paper-light.png` (392,604 B), `espresso.png` (342,839 B), `ember.png` (326,467 B), `src/assets/images/forrest-gump-quote.png` (281,244 B) | Nine local PNGs exceed Claude SEO's 200 KB content-image warning threshold (one exceeds the 500 KB critical threshold for unoptimized delivery). Astro's build optimizer may compress them, so served size is unverified statically. | Verify final `dist/` output sizes after build and re-compress oversized PNG sources or convert source assets to WebP. |
| 16 | Low | Images / Content | Duplicate/generic alt text in markdown posts | `src/content/posts/_releases/astro-paper-2.md` (two distinct images both use `alt="Introducing AstroPaper 2.0"`), `src/content/posts/adding-new-post.mdx:259,279` (example uses `alt="something"`), `src/content/posts/how-to-update-dependencies.md` (`alt="Forrest Gump Fake Quote"`) | Reused identical alt text on different images provides poor descriptive value; placeholder alt text in docs encourages poor authoring habits. | Give each image a distinct, descriptive 10-125 char alt text and update example docs to demonstrate good alt text. |
| 17 | Low | Content Quality / E-E-A-T | Placeholder social links and demo content in default config/collection | `astro-paper.config.ts:32-34`, `src/content/posts/examples/` | Ships with `https://x.com/username`, `https://www.linkedin.com/in/username/`, `mailto:yourmail@gmail.com`. Also ships `EXAMPLE POST:` articles in the main published `posts` collection alongside theme docs (e.g., `tailwind-typography.md`, `portfolio-website-development.md`, `terminal-development.md`). | Expected for a starter theme, but deployers must replace placeholder socials and remove or draft example posts before launch. Document this prominently in deployment checklist. |
| 18 | Info | AI Search / GEO (`seo-geo` / `seo-agentic`) | No explicit AI crawler policy or `Content-Signal` in `robots.txt` | `src/pages/robots.txt.ts:3-8` | Only `User-agent: * / Allow: /` is present. Training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`, `Applebot-Extended`) and search crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`, `Applebot`) are not separately declared. All are currently allowed by default. | Keep `Allow: /` for search citability crawlers (`Googlebot`, `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Applebot`). Add explicit rules for training crawlers only if licensing policy requires blocking them. Optionally add `Content-Signal` (draft standard). |
| 19 | Info | AI Search / GEO (`seo-geo` / `seo-agentic`) | No `/llms.txt` or `/.well-known/` AI discovery files | `public/` (absent) | Neither `public/llms.txt` nor `src/pages/llms.txt.ts` exists. Note per Claude SEO / Google's AI optimization guide: `llms.txt` has **no** ranking or citation weight for Google Search and is reported for completeness only. | Optional: add a concise `/llms.txt` summarizing key docs/posts for non-Google tools that consume it. |
| 20 | Info | Technical SEO | No IndexNow integration | repo-wide | No IndexNow API key file or build-time ping script for Bing/Yandex/Naver. | Optional: add IndexNow submission during CI/CD if targeting Bing Copilot / non-Google search engines. |
| 21 | Info | Technical SEO / On-Page | `404.astro` lacks defensive `noindex` and `Layout.astro` emits redundant `meta[name="title"]` | `src/pages/404.astro:14`, `src/layouts/Layout.astro:53` | `404.astro` relies solely on HTTP 404 status without a `noindex` meta tag. `Layout.astro` includes `<meta name="title" content={title} />` alongside `<title>`. | Optional: add `<meta name="robots" content="noindex" />` on `404.astro` and remove redundant `meta[name="title"]`. |

---

## 3. Checks & Areas That PASS (with Evidence)

| Area | Check | Evidence |
|------|-------|----------|
| Technical SEO | Static/SSG HTML rendering (no CSR gate for primary content) | Astro 7 SSG (`astro.config.ts`, `src/pages/**/*.astro`); full article, headings, metadata, and JSON-LD rendered at build time. |
| Technical SEO | Self-referencing canonical URLs | `src/layouts/Layout.astro:24,40` builds `canonicalURL = new URL(Astro.url.pathname, Astro.site).href` and outputs `<link rel="canonical" href={canonicalURL} />`. |
| Technical SEO | `robots.txt` exists with absolute `Sitemap:` directive | `src/pages/robots.txt.ts:3-13` allows crawling and points to `new URL("sitemap-index.xml", site).href`. |
| Technical SEO | XML sitemap integration enabled | `astro.config.ts:28-32` uses `@astrojs/sitemap` and conditionally excludes `/archives` when disabled; `<link rel="sitemap">` present in `src/layouts/Layout.astro:56`. |
| Technical SEO | Draft and future-scheduled posts excluded in production | `src/utils/postFilter.ts:22-31` filters `data.draft` and future `pubDatetime` in production builds; used by `getSortedPosts`, `getUniqueTags`, `archives`, and `index.png.ts`. |
| Technical SEO | Clean, crawlable `<a href>` pagination | `src/components/Pagination.astro:24-43` uses standard `<a href>` links for previous/next pages (no JS-only infinite scroll). |
| Technical SEO | RSS feed and autodiscovery | `src/pages/rss.xml.ts:1-22` generates valid RSS with `@astrojs/rss`; `src/layouts/Layout.astro:73-78` adds `<link rel="alternate" type="application/rss+xml">`. |
| Technical SEO | No back-button hijacking | `history.replaceState` appears only in `src/pages/search.astro:84,108` to sync/clear `?q=` query params on user search input (benign UX). |
| On-Page SEO | Viewport, charset, `lang`, and `dir` attributes | `src/layouts/Layout.astro:32-38` sets `<!doctype html>`, `dir`, `lang`, `charset="UTF-8"`, and `viewport="width=device-width, initial-scale=1"`. |
| On-Page SEO | Unique `<title>` format and Open Graph core tags | `Layout.astro:52-63` sets `<title>`, `og:type`, `og:site_name`, `og:title`, `og:description`, `og:url`, `og:image`; `PostLayout.astro:45-62` overrides `og:type` to `article` and adds `article:published_time` / `article:modified_time`. |
| On-Page SEO | Dynamic OG image generation + safe fallback | `src/pages/og.png.ts` and `src/pages/posts/[...slug]/index.png.ts` generate 1200x630 PNG OG images via Satori + Sharp; `resolveDefaultOgImagePath.ts` prevents path traversal. |
| On-Page SEO | One `<h1>` per article page (no real H1 in markdown bodies) | Verified across all `src/content/**/*.md(x)` files: `# ` occurrences in `astro-paper-4.md`, `adding-new-post.mdx`, and `setting-dates-via-git-hooks.md` are all inside fenced code blocks. Page templates supply a single `<h1>`. |
| Schema | Valid JSON-LD syntax & safe escaping | `src/layouts/PostLayout.astro:19-40,65-69` emits `@context: "https://schema.org"`, `@type: "BlogPosting"`, and escapes `<` as `\u003c` to prevent script-breakout XSS. |
| Content / A11y | Semantic landmarks & skip-to-content navigation | `src/components/Header.astro:35-42` provides `#skip-to-content`; `<header>`, `<nav>`, `<main id="main-content">`, `<article>`, `<aside>`, and `<footer>` are properly used. |
| Content / A11y | Social and share icon links have accessible labels | `src/components/Socials.astro:29-31` and `src/pages/posts/[...slug]/_components/ShareLinks.astro:39-47` include both `title` and `<span class="sr-only">`. |
| Content | Published post metadata & dates | All published posts in `src/content/posts/` define `title`, `description`, `pubDatetime`, and visible `<time datetime="...">` in `src/components/Datetime.astro:55-60`. |
| Content | Internal linking & table of contents | `PostToc.astro` builds structured TOC navigation; `AdjacentPostNav.astro` links previous/next posts; `Tag.astro` and `Breadcrumb.astro` maintain shallow crawl depth. |
| Performance (Static Hygiene) | Font preloading & reduced motion support | `Layout.astro:45-48` preloads the Google Sans Code Latin 400 font via Astro's font API; `Layout.astro:34` and `index.astro` lightbox respect `prefers-reduced-motion`. |

---

## 4. Claude SEO Checks Requiring a Live URL or External Tools (Not Run)

The following `AgriciDaniel/claude-seo` v3.0.0 checks could **not** be executed because no deployed URL, Chromium instance, or third-party credentials were provided:

- **Stage 0 Fetch & Crawl (`render_page.py`, `crawl_site.py`, `sitemap_discovery.py`):** Live HTTP status codes, redirect chains/hops, `robots.txt` reachability, sitemap XML validation/totals, crawl depth verification, and `js_gap` raw-vs-rendered HTML comparison.
- **Transport & Security (`transport_check.py`):** Live TLS certificate validity/expiry/coverage, HTTP-to-HTTPS and www/non-www redirects, live HSTS/CSP/X-Frame-Options/X-Content-Type-Options/Referrer-Policy/Permissions-Policy headers, and cookie flags.
- **Core Web Vitals & Performance (`seo-performance`, `pagespeed_check.py`, `crux_history.py`):** Field CrUX and lab PSI/Lighthouse measurements for `LCP`, `INP`, and `CLS` (mobile and desktop).
- **Visual & Mobile (`seo-visual`, Playwright):** Above-the-fold desktop/mobile screenshots, horizontal overflow check, rendered WCAG 2.2 AA touch targets (24x24 CSS px minimum), mobile/desktop content parity, and contrast checks.
- **Images Runtime (`parse_html.py --probe-images`, `image_duplicates.py`):** Actual `served_format` (WebP/AVIF negotiation), `served_bytes` after Astro's build optimizer, HTTP availability of hotlinked external images, and exact/near-duplicate hashing.
- **Agentic Browsing (`lighthouse_agentic.py`, `agent_ux_check.py`, `agentic_check.py --ua-matrix`):** Lighthouse Agentic Browsing `X/N` fraction, rendered accessibility tree score, live HTTP 404 verification on unknown URLs, and WAF treatment of AI agent user agents.
- **GEO Visibility & Search Data (`seo-geo`, `seo-cluster`, `seo-backlinks`, `seo-google`, `seo-dataforseo`):** Search & Entity Grounding Check (WebSearch proxy) / Live Assistant Visibility Snapshot, Off-Site Entity Consistency Matrix, keyword volume/difficulty/PAA, competitor gap analysis, backlink profile, GSC indexation (`gsc_inspect.py`), and GA4/Matomo/PostHog traffic data.
