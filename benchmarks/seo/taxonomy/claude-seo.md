# Claude SEO Audit Report: `taxonomy`

- **Audit Framework:** Claude SEO (`AgriciDaniel/claude-seo` v3.0.0) adapted for static source-code analysis
- **Target Repository:** `<isolated-seo-eval>/competitors\taxonomy` (audit-only, no files modified)
- **Sub-skills Applied:** `seo-audit`, `seo-technical`, `seo-sitemap`, `seo-schema`, `seo-content`, `seo-geo`, `seo-images`, `seo-agentic`
- **Configured Site URL:** `https://tx.shadcn.com` (`config/site.ts:7`)
- **Framework Stack:** Next.js `13.3.2-canary.13` (App Router), React `18.2.0`, Contentlayer `0.3.1`, Tailwind CSS `3.3.1`

## 1. Summary & Scope

### What Was Audited (Static Source Code)
All public routes, layouts, metadata exports, middleware, `next.config.mjs`, `app/robots.ts`, `contentlayer.config.js`, `components/` navigation/MDX/search/pager components, all 15 MDX files in `content/`, `app/api/og/route.tsx`, and all image assets in `public/` and `app/`.

### Findings Count by Severity
| Severity | Count |
|----------|-------|
| Critical | 2 |
| High | 7 |
| Medium | 9 |
| Low | 6 |
| **Total** | **24** |

### Unavailable / Unverified Checks (No Live URL or Configured Runtime)
Because there is no deployed URL and DB/NextAuth/Stripe are unconfigured, the following Claude SEO checks could not run and are **not scored** (no fabricated metrics):

| Check / Tool | Status | Reason |
|--------------|--------|--------|
| `render_page.py` / Playwright screenshots / `js_gap` | Unavailable | No live deployed URL |
| `crawl_site.py` / HTTP status codes / redirect chains | Unavailable | No live deployed URL |
| `sitemap_discovery.py` (live HTTP fetch) | Unverified | Checked statically; no sitemap generator exists in source |
| `transport_check.py` (TLS cert, HSTS, live headers) | Unverified | No live host; static `next.config.mjs` checked instead |
| Core Web Vitals (LCP, INP, CLS), PSI, CrUX | Unavailable | No live URL or Google API credentials |
| Lighthouse Agentic Browsing fraction (`X/N`) | Unavailable | No live URL or Chromium/PSI run |
| `agent_ux_check.py` (live DOM accessibility tree) | Unavailable | No live URL or Chromium |
| `parse_html.py --probe-images` (served WebP/AVIF negotiation) | Unverified | Local source asset bytes inspected; CDN/Next Image runtime output unverified |
| `image_duplicates.py` (near-duplicate hash check) | Partial | Exact SHA256 check ran on `public/og.jpg` vs `app/opengraph-image.jpg`; rendered page duplicates not checked |
| `content_quality.py` / Flesch readability | Partial | Word counts, duplicate SHA256 body hashes, and placeholder checks ran statically |
| Search Console (`gsc_inspect.py`), GA4, Matomo, PostHog | Unavailable | No credentials |
| WebSearch / DataForSEO / Backlinks / Entity Grounding | Unavailable | Out of scope for offline static repo audit |
| Live Assistant Visibility Snapshot / WAF UA matrix | Unavailable | No live host |

Note: Per Claude SEO v3.0.0's honest-scoping rules, this report does **not** fabricate a composite 0-100 SEO Health Score where live CWV, rendering, and transport measurements are missing.

---

## 2. Findings by Severity

### Critical (2)

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|----|----------|-------|-----------|----------|--------------|
| C-1 | Content Quality / Duplicate Content | Identical placeholder bodies across all 4 blog posts and both guides | `content/blog/*.mdx`, `content/guides/*.mdx` | SHA256 of body text matches identically across all 4 blog posts (`D1CC698C9D46`, 1,908 words each: Tailwind Typography demo / Lorem Ipsum) and across both guides (`69D88EF15F61`, 1,939 words each). Fails Google's Who/How/Why helpfulness test and risks severe duplicate-content / soft-thin penalties. | Replace each blog post and guide with original, topic-specific content (or mark unpublished with `published: false` and exclude from static generation until real copy exists). |
| C-2 | Content Quality / E-E-A-T Trust | Legal pages (`/privacy`, `/terms`) contain Lorem Ipsum placeholder text | `content/pages/privacy.mdx:6-22`, `content/pages/terms.mdx:6-30` | Both legal pages consist entirely of Lorem Ipsum (including typo `Lorem ipsumMagna` in `terms.mdx:6`). Directly undermines Trustworthiness (the highest-weighted E-E-A-T factor in Claude SEO v3.0.0). | Replace with accurate, reviewed Privacy Policy and Terms & Conditions (or add `robots: { index: false }` while the app remains a demo). |

### High (7)

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|----|----------|-------|-----------|----------|--------------|
| H-1 | Technical SEO / Sitemap | No XML sitemap generator or `Sitemap:` directive | `app/` (missing `app/sitemap.ts`), `app/robots.ts:1-10` | No `app/sitemap.ts`, `public/sitemap.xml`, or sitemap dependency exists anywhere in the repo, and `app/robots.ts` returns only `rules` with no `sitemap` field. | Create `app/sitemap.ts` exporting `MetadataRoute.Sitemap` with all public marketing, blog, docs (excluding `/docs/in-progress`), guides, and legal URLs using accurate `lastModified` dates from Contentlayer `date` fields, and add `sitemap: "${siteConfig.url}/sitemap.xml"` to `app/robots.ts`. |
| H-2 | Technical SEO / Crawlability | `app/robots.ts` allows everything with no private-route disallow or AI crawler policy | `app/robots.ts:3-9` | Returns `{ rules: { userAgent: "*", allow: "/" } }`. Does not disallow `/api/`, `/dashboard/`, or `/editor/`, and defines no separate groups for AI training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`) vs search crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`). | Add `disallow: ["/api/", "/dashboard/", "/editor/"]` under `User-agent: *` (note: auth middleware remains the real access control since user-triggered fetchers may ignore robots.txt). Optionally add explicit, separate rules per AI crawler purpose based on licensing preference. |
| H-3 | Technical SEO / Indexability | Missing `metadataBase` and self-referencing canonical URLs | `app/layout.tsx:27-71`, `app/(marketing)/**/*.tsx`, `app/(docs)/**/*.tsx` | Repo-wide search for `metadataBase` and `canonical` returns 0 matches. Without `metadataBase`, relative metadata URLs cannot resolve cleanly; without `alternates.canonical`, pages risk duplicate-URL clustering across query strings (`?from=...`), `www`, or trailing slashes. | Add `metadataBase: new URL(siteConfig.url)` in `app/layout.tsx` and set `alternates: { canonical: ... }` in root layout (`"/"`) and in every page's `metadata` / `generateMetadata` using the canonical path or `absoluteUrl(doc.slug)`. |
| H-4 | Schema / Structured Data | Zero structured data (no JSON-LD, Microdata, or RDFa) | Repo-wide (0 matches for `ld+json`, `schema.org`, `itemscope`, `itemprop`) | No page emits structured data. Missing `Organization` / `WebSite` on homepage, `BlogPosting` / `Article` on blog posts and guides, `Person` for authors, and `BreadcrumbList` on docs/guides/blog. | Add server-rendered `<script type="application/ld+json">` blocks with verified facts only: `WebSite` + `Organization` in root/home, `BlogPosting` (with `headline`, `datePublished`, `image`, `author`) on `app/(marketing)/blog/[...slug]/page.tsx`, and `BreadcrumbList` on nested docs/guides/blog routes. |
| H-5 | On-Page SEO / Internal Links | Broken internal link and misdirected documentation cards | `content/docs/index.mdx:8`, `content/docs/documentation/index.mdx:28,44,52` | `content/docs/index.mdx:8` links to `/docs/documentation/contentlayer` (does not exist, 404). In `content/docs/documentation/index.mdx`, the `Code Blocks` card (line 44) and `Style Guide` card (line 52) both link to `/docs/documentation/components` instead of their own pages; `Contentlayer` (line 28) self-links to `/docs/documentation`. | Fix `content/docs/index.mdx:8` to point to a valid page (e.g., `/docs/documentation`), and update `content/docs/documentation/index.mdx` cards to `/docs/documentation/code-blocks` and `/docs/documentation/style-guide`. |
| H-6 | On-Page SEO / Heading Hierarchy | Missing `<h1>` on `/pricing` page | `app/(marketing)/pricing/page.tsx:15` | Page starts with `<h2>Simple, transparent pricing</h2>`, followed by `<h3>` and `<h4>$19</h4>`. There is no `<h1>` on the page. | Change line 15 (`<h2>`) to `<h1>`, and adjust child headings sequentially (`<h2>` for plan features, non-heading `<p>` or `<span>` for the `$19` price figure). |
| H-7 | Technical SEO / Security | No security headers configured in `next.config.mjs` | `next.config.mjs:6-15` | `nextConfig` omits an `async headers()` function. No `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, or `Permissions-Policy` are configured in app code (hosting platform defaults unverified). | Add `async headers()` in `next.config.mjs` returning `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY` (or CSP `frame-ancestors`), HSTS, and a tested CSP. Verify live response headers after deployment. |

### Medium (9)

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|----|----------|-------|-----------|----------|--------------|
| M-1 | On-Page SEO / Metadata | Missing page descriptions on `/pricing` and `/blog`; incomplete per-page OG/Twitter metadata | `app/(marketing)/pricing/page.tsx:7-9`, `app/(marketing)/blog/page.tsx:8-10`, `app/(docs)/guides/page.tsx:8-12` | `/pricing` and `/blog` only export `{ title }` and fall back to the generic root description (`"An open source application built using..."`). None of `/pricing`, `/blog`, or `/guides` override `openGraph` or `twitter`. | Add unique `description`, `openGraph`, and `twitter` metadata tailored to each landing/listing page. |
| M-2 | On-Page SEO / Metadata | Duplicate `<title>` on `/docs` and `/docs/documentation` | `content/docs/index.mdx:2`, `content/docs/documentation/index.mdx:2` | Both files set `title: Documentation`, resulting in identical `<title>Documentation | Taxonomy</title>`. | Rename one clearly, e.g., `title: Introduction` for `content/docs/index.mdx` and `title: Documentation Overview` for `content/docs/documentation/index.mdx`. |
| M-3 | Technical SEO / Thin Content | Indexable 31-word stub page `/docs/in-progress` linked by `DocsPager` | `content/docs/in-progress.mdx:1-10`, `components/pager.tsx:45-58` | `in-progress.mdx` has 31 words, defaults to `published: true` in `contentlayer.config.js:32-34`, and `DocsPager` builds prev/next links from all `docsConfig.sidebarNav` items without filtering `disabled: true` items (whose `href` is `/docs/in-progress`). | Filter out `link.disabled` items in `getPagerForDoc()` in `components/pager.tsx`, and add `robots: { index: false, follow: false }` (or `published: false`) for `/docs/in-progress`. |
| M-4 | Images / Alt Text | Generic `alt="Image"` on 7 inline MDX `<Image>` elements | `content/blog/*.mdx:71`, `content/guides/*.mdx:74`, `content/docs/documentation/style-guide.mdx:68` | All 7 content images reuse `src="/images/blog/blog-post-4.jpg"` with non-descriptive `alt="Image"`. | Replace with unique, context-relevant images and descriptive alt text (10-125 characters describing the visual content). |
| M-5 | Images / Format & Duplication | Static raster assets use JPEG/PNG; byte-identical duplicate OG image files | `public/images/**`, `public/og.jpg`, `app/opengraph-image.jpg` | Source assets are `.jpg`/`.png` (24 KB to 112 KB; runtime Next.js Image WebP/AVIF negotiation is unverified without a live server). `public/og.jpg` and `app/opengraph-image.jpg` are exact duplicates (112.1 KB each, SHA256 `2DF77871D9E757B9`). | Remove the redundant `public/og.jpg` if relying on Next.js `app/opengraph-image.jpg` convention (or keep one canonical OG source), and consider converting source photos to WebP/AVIF while confirming Next.js Image optimization is active in production. |
| M-6 | On-Page SEO / Social Metadata | Incomplete `openGraph` fields on root layout and articles | `app/layout.tsx:50-57`, `app/(marketing)/blog/[...slug]/page.tsx:50-63`, `app/(docs)/guides/[...slug]/page.tsx:50-63` | Root `openGraph` omits `images` (relies on file convention only). Blog post `openGraph` omits `publishedTime` and `authors`, and passes raw author slug ID (`"shadcn"`) to `metadata.authors` instead of resolved `author.title`. | Add explicit `images` to root `openGraph` if `public/og.jpg` is kept; add `publishedTime: post.date` to blog/guide `openGraph`, and resolve author display names from `allAuthors`. |
| M-7 | AI Search / GEO & Agentic | Missing `/llms.txt`, `Content-Signal`, and `/.well-known` discovery files | `public/` (no `llms.txt`, no `.well-known/`) | Repo contains no `llms.txt`, no `Content-Signal` directives in `app/robots.ts`, and no Markdown negotiation. Per Claude SEO v3.0.0 (`seo-geo` / `seo-agentic`), `llms.txt` and `Content-Signal` are optional proposals that do **not** affect Google Search rankings, but are noted for completeness for non-Google agents. | Optionally add a clean `public/llms.txt` summarizing key public routes (docs, guides, blog) and, if desired, `Content-Signal` directives in `robots.txt` once an AI-training policy is chosen. |
| M-8 | Technical SEO / Indexability | Auth and private routes lack `noindex`; middleware generates crawlable `?from=` login URLs | `app/(auth)/login/page.tsx:9-12`, `app/(auth)/register/page.tsx:8-11`, `app/(dashboard)/dashboard/page.tsx:12-14`, `middleware.ts:21-29` | Neither auth pages nor dashboard/billing/settings/editor pages set `robots: { index: false, follow: false }`. Middleware redirects unauthenticated hits to `/login?from=<encoded path>`, creating parameterized login URLs that crawlers could encounter if linked. | Export `robots: { index: false, follow: false }` in `app/(auth)/layout.tsx`, `app/(dashboard)/dashboard/layout.tsx`, and `app/(editor)/editor/layout.tsx`. Disallow private paths in `robots.ts` and ensure no public links point to them. |
| M-9 | Technical SEO / Error Handling | No root `app/not-found.tsx`; dead `null` statements in dynamic route loaders | `app/` (no `not-found.tsx`), `app/(marketing)/blog/[...slug]/page.tsx:26-28`, `app/(marketing)/[...slug]/page.tsx:23-25`, `app/(docs)/docs/[[...slug]]/page.tsx:26-28`, `app/(docs)/guides/[...slug]/page.tsx:27-29` | Only `app/(editor)/editor/[postId]/not-found.tsx` exists; unknown public URLs fall back to Next.js default 404. All 4 dynamic route helpers write `if (!item) { null }` (missing `return`; currently harmless only because the next line returns `undefined`). | Add a branded root `app/not-found.tsx` with helpful navigation links (Home, Docs, Blog) and fix `if (!item) { return null }`. |

### Low (6)

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|----|----------|-------|-----------|----------|--------------|
| L-1 | On-Page SEO / Internal Links | Generic anchor text on stretched-link cards | `components/mdx-card.tsx:31-33`, `app/(marketing)/blog/page.tsx:58-60`, `app/(docs)/guides/page.tsx:54-56` | Card overlay `<Link>` elements use `<span className="sr-only">View</span>` or `View Article` instead of descriptive destination titles. | Include the title text in the link (`<span className="sr-only">{title}</span>`) or wrap the heading itself inside `<Link>` so anchor text is descriptive for crawlers and screen readers. |
| L-2 | Accessibility / Agentic UX | Missing accessible label on `DocsSearch` input and `aria-expanded` on mobile menu toggle | `components/search.tsx:26-30`, `components/main-nav.tsx:48-55` | `DocsSearch` uses only `placeholder="Search documentation..."` with no `<label>` or `aria-label`, and submitting shows a `"Not implemented"` toast. `MainNav` button toggles mobile menu without `aria-expanded={showMobileMenu}`. | Add `aria-label="Search documentation"` (or visually hidden `<label>`) to the search input, either implement search or hide the stub control until ready, and add `aria-expanded={showMobileMenu}` to the mobile menu button. |
| L-3 | Technical SEO / Social & OG | Kebab-case SVG attributes in Edge OG generator; missing `rel="noopener noreferrer"` on external author links | `app/api/og/route.tsx:44,47,48,62,89-91,96-98`, `app/(marketing)/blog/[...slug]/page.tsx:125-129` | `app/api/og/route.tsx` uses HTML-style `clip-path`, `fill-rule`, `clip-rule`, `stroke-width`, `stroke-linecap`, `stroke-linejoin` inside JSX. Author links open external Twitter profiles without `rel="noopener noreferrer"`. | Convert SVG props to React camelCase (`clipPath`, `fillRule`, `clipRule`, `strokeWidth`, `strokeLinecap`, `strokeLinejoin`) and add `rel="noopener noreferrer"` on external links. |
| L-4 | Technical SEO / Protocol | No IndexNow support | Repo-wide (0 matches for `indexnow`) | No IndexNow key file or ping hook exists for notifying Bing, Yandex, or Naver on content updates. | Optional: add an IndexNow API key file in `public/` and trigger notifications when publishing new posts/docs. |
| L-5 | Content Quality / Freshness | Dated content (2022 to early 2023) with no visible `dateModified` | `content/blog/*.mdx`, `content/guides/*.mdx`, `contentlayer.config.js:56-91` | Blog posts are dated Jan to Apr 2023; guides are dated Nov 2022. Contentlayer schema has `date` only, no `updated` / `dateModified` field. | Add an optional `updated` date field in `contentlayer.config.js`, refresh content as Next.js evolves, and display both published and updated dates when modified. |
| L-6 | On-Page SEO / Metadata | Deprecated `keywords` meta tag and legacy `themeColor` metadata key | `app/layout.tsx:32-38,46-49` | `metadata.keywords` is ignored by Google Search. `themeColor` inside `metadata` is valid in Next.js 13.3 but deprecated in Next.js 14+ (moved to `viewport` export). | Remove `keywords` from `app/layout.tsx`; plan to move `themeColor` to `viewport` when upgrading Next.js. |

---

## 3. Checks & Areas That PASS

- **Server-Side Rendering / Static Generation (SSG/RSC):** All public routes (`/` marketing, `/pricing`, `/blog`, `/blog/[...slug]`, `/docs/[[...slug]]`, `/guides`, `/guides/[...slug]`, `/[...slug]`) are React Server Components using `generateStaticParams` for MDX content. Primary content is rendered server-side in initial HTML rather than behind client-only SPA shells.
- **Root Document Language:** `app/layout.tsx:76` sets `<html lang="en" suppressHydrationWarning>`.
- **Title Template:** `app/layout.tsx:28-31` configures a clean title template (`%s | Taxonomy`) with default `"Taxonomy"`.
- **Clean, Descriptive URLs:** Routes use short, hyphenated, lowercase slugs (`/pricing`, `/blog/deploying-next-apps`, `/docs/documentation/code-blocks`, `/guides/build-blog-using-contentlayer-mdx`) with no query parameters required for public content.
- **Favicons & Web App Manifest:** `public/favicon.ico`, `favicon-16x16.png`, `favicon-32x32.png`, `apple-touch-icon.png`, `android-chrome-192x192.png`, `android-chrome-512x512.png`, and valid `public/site.webmanifest` are all present and linked in `app/layout.tsx:65-70`.
- **Explicit Image Dimensions & Priority Hints:** `app/(marketing)/blog/page.tsx:40-47` sets `width={804} height={452}` and `priority={index <= 1}`; `app/(marketing)/blog/[...slug]/page.tsx:130-156` sets explicit `width`/`height` on avatar (`42x42`) and hero image (`720x405`, `priority`); MDX `<Image>` elements set `width="718" height="404"`. This helps prevent CLS.
- **Semantic HTML Landmarks:** Layouts use `<header>`, `<nav>`, `<main>`, `<footer>`, and `<article>` elements; docs and guides include a table of contents (`DashboardTableOfContents`) and MDX heading slugs/autolinks (`rehype-slug`, `rehype-autolink-headings`).
- **Font Loading Optimization:** `app/layout.tsx:12-21` uses `next/font/google` (`Inter`) and `next/font/local` (`CalSans-SemiBold.woff2`) with CSS variables.
- **Dynamic OG Image Route:** `app/api/og/route.tsx` provides an Edge-runtime `@vercel/og` endpoint (`1200x630`) validated with Zod (`lib/validations/og.ts`).
- **Asset Sizes Within Thresholds:** All images in `public/images/` are under 100 KB (24.3 KB to 87.7 KB); OG images are 112.1 KB. No oversized hero/content images (>200 KB) were found in source.
- **No Anti-Pattern Hacks:** No hidden text, cloaking, back-button hijacking (`history.pushState`/`replaceState` abuse), or prompt-like AI instructions were found anywhere in the repo.
- **Private Data Protected by Middleware:** `middleware.ts` enforces NextAuth token checks on `/dashboard/:path*` and `/editor/:path*` (and server components call `getCurrentUser()` and redirect).
