# SEO Audit Report: `tailwind-nextjs-starter-blog`

**Target Repository:** `<isolated-seo-eval>/competitors\tailwind-nextjs-starter-blog` (note: the prompt referenced `competitors-ms\tailwind-nextjs-starter-blog`, which does not exist; the repository is located under `competitors\tailwind-nextjs-starter-blog`)
**Audit Framework:** `marketingskills-seo-audit` (v2.3.1)
**Audit Mode:** Static codebase audit (no live deployed URL; live crawl, Core Web Vitals field/lab metrics, and Search Console checks are marked as Unverified / N/A)

---

## Executive Summary

### Overall Health Assessment
`tailwind-nextjs-starter-blog` (v2.4.0, Next.js 15.5.12 App Router + Contentlayer2) has a solid technical foundation for a static/hybrid blog: it ships Next.js Metadata API integration, dynamic `robots.ts` and `sitemap.ts`, `BlogPosting` JSON-LD structured data, `next/image`, `next/font/google` (`Space_Grotesk` with `display: 'swap'`), security headers (HSTS, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`), and semantic `<article>`/`<time>` markup.

However, the codebase has **several high-impact SEO defects** out of the box, primarily around **canonical URL resolution**, **trailing-slash mismatches between Next.js routing and `sitemap.xml`**, **duplicate/missing metadata on paginated routes**, **multiple `<h1>` tags per blog post** (and a hidden `<h1>` on desktop list pages), and **unreplaced placeholder/demo content**.

### Severity Summary
| Severity | Count |
|---|---:|
| **High** | 4 |
| **Medium** | 8 |
| **Low** | 3 |
| **Total Verified Findings** | **15** |

### Top 5 Priority Issues
1. **Broken/Misconfigured Canonical URLs & Unused `canonicalUrl` Field (High):** Root `metadata` sets `alternates.canonical: './'`, which resolves against `metadataBase` to the homepage for subpages that do not override it, while `app/blog/[...slug]/page.tsx` never sets `alternates.canonical` and ignores the `canonicalUrl` schema field.
2. **Sitemap URLs Conflict with `trailingSlash: true` & Omit Key Routes (High):** `next.config.js` enables `trailingSlash: true`, but `app/sitemap.ts` emits non-trailing-slash URLs (causing 308 redirects on every sitemap URL) and omits `/about` and `/tags/[tag]`.
3. **Multiple `<h1>` Elements & Hidden Desktop `<h1>` (High):** 7 MDX blog posts include `#` (`<h1>`) headings in the body in addition to `PageTitle`'s `<h1>`, while `ListLayoutWithTags.tsx` hides the page `<h1>` on `sm:` and larger screens (`sm:hidden`).
4. **Placeholder Identity, Lorem Ipsum, and Demo Content (High):** `siteMetadata.js`, `data/authors/default.mdx`, `data/projectsData.ts`, and `site.webmanifest` ship with dummy/placeholder text and generic social URLs.
5. **Missing Metadata on Paginated Routes & Duplicate Fallback Descriptions (Medium):** `/blog/page/[page]` and `/tags/[tag]/page/[page]` export no `metadata`/`generateMetadata`, and `/about`, `/projects`, and `/blog` fall back to the root description.

### Quick Wins Identified
- Add explicit, trailing-slash-consistent `alternates.canonical` to `genPageMetadata`, `app/blog/[...slug]/page.tsx` (honoring `post.canonicalUrl`), and paginated routes.
- Update `app/sitemap.ts` to emit trailing-slash URLs matching `trailingSlash: true`, include `/about` and `/tags/[tag]`, and filter out draft posts cleanly.
- Replace `# ` headings in MDX posts with `## ` and remove `sm:hidden` from `ListLayoutWithTags.tsx`'s `<h1>`.
- Add `notFound()` in `app/tags/[tag]/page.tsx` when `filteredPosts.length === 0`.

---

## Passed / Sound Areas

- **Robots & Crawl Directives (`app/robots.ts:6-14`, `app/layout.tsx:43-52`):** `robots.ts` allows `/` for `*` and references `${siteMetadata.siteUrl}/sitemap.xml`. Root `metadata.robots` sets `index: true, follow: true` with `max-image-preview: 'large'` and `max-snippet: -1`.
- **Clean URL Structure (`data/blog/`, `app/blog/[...slug]/page.tsx`):** Lowercase, hyphen-separated, readable slugs without unnecessary query parameters.
- **Font Loading (`app/layout.tsx:15-19`):** Uses `next/font/google` (`Space_Grotesk`) with `display: 'swap'` to prevent invisible text (FOIT) and reduce CLS.
- **Image Component Usage (`components/Image.tsx:5-7`, `components/MDXComponents.tsx:10`):** Wraps `next/image` and maps markdown `<img>` to `Image` via `remarkImgToJsx`.
- **Security Headers (`next.config.js:18-50`):** Configures `Strict-Transport-Security`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy` (note: only active in server/Node mode, not `EXPORT=true`).
- **404 Handling (`app/not-found.tsx`, `app/blog/[...slug]/page.tsx:82-84`, `app/blog/page/[page]/page.tsx:22-24`):** Custom `not-found.tsx` exists and `notFound()` is called for missing blog posts and out-of-range pagination pages.
- **Semantic HTML & Accessibility Basics (`app/layout.tsx:66`, `layouts/PostLayout.tsx:40-49`, `app/Main.tsx:25-33`):** Sets `<html lang={siteMetadata.language}>`, wraps main content in `<main>`, and uses `<article>` and `<time dateTime={date}>`.
- **Responsive Design (`components/MobileNav.tsx`, `css/tailwind.css`):** Single responsive codebase (no separate `m.` site) with mobile navigation drawer.

---

## Technical SEO Findings

### T1. Misconfigured Canonical URLs and Unused `canonicalUrl` Frontmatter Field
- **Issue:** Root `metadata` sets `alternates.canonical: './'` (`app/layout.tsx:37-38`), which resolves relative to `metadataBase` (`https://tailwind-nextjs-starter-blog.vercel.app`). Neither `genPageMetadata` (`app/seo.tsx:12-31`) nor `app/blog/[...slug]/page.tsx:26-71` sets a page-specific canonical URL. Furthermore, `contentlayer.config.ts:104` defines `canonicalUrl: { type: 'string' }` on `Blog`, but `app/blog/[...slug]/page.tsx` never reads or outputs it.
- **Impact:** High
- **Evidence:**
  - `app/layout.tsx:22,37-42`: `metadataBase: new URL(siteMetadata.siteUrl)` and `alternates: { canonical: './', ... }`
  - `app/seo.tsx:12-31`: `genPageMetadata` does not set `alternates.canonical`
  - `app/tags/[tag]/page.tsx:18-23`: sets `alternates: { canonical: './' }`, which resolves to `/` rather than `/tags/${tag}/`
  - `app/blog/[...slug]/page.tsx:46-70`: returns `title`, `description`, `openGraph`, `twitter` with no `alternates` object
  - `contentlayer.config.ts:104`: `canonicalUrl: { type: 'string' }` is unused
- **Fix:** Pass an explicit canonical path into `genPageMetadata` (e.g., `/about/`, `/projects/`, `/blog/`, `/tags/`, `/tags/${tag}/`), set `alternates: { canonical: post.canonicalUrl || \`/blog/${slug}/\` }` in `app/blog/[...slug]/page.tsx`, and set page-specific canonicals on paginated routes.
- **Priority:** 1 (Critical / High)

### T2. Sitemap URLs Conflict with `trailingSlash: true` and Omit `/about` and `/tags/[tag]`
- **Issue:** `next.config.js:68` configures `trailingSlash: true`, but `app/sitemap.ts:12-18` generates URLs without trailing slashes for blog posts and top-level routes (`blog`, `projects`, `tags`). Additionally, `app/sitemap.ts:16` omits `/about` and all `/tags/[tag]` pages.
- **Impact:** High
- **Evidence:**
  - `next.config.js:68`: `trailingSlash: true,`
  - `app/sitemap.ts:12-13`: ``url: `${siteUrl}/${post.path}`,`` (produces e.g. `.../blog/code-sample` instead of `.../blog/code-sample/`)
  - `app/sitemap.ts:16-17`: `const routes = ['', 'blog', 'projects', 'tags'].map(...)` -> ``url: `${siteUrl}/${route}`,`` (produces `.../blog` instead of `.../blog/`, and omits `about`)
- **Fix:** Append trailing slashes to all non-root sitemap URLs (`${siteUrl}/${post.path}/`, `${siteUrl}/${route}/` when `route !== ''`) to match `trailingSlash: true` and avoid 308 redirects in `sitemap.xml`. Add `'about'` and published `/tags/${tag}/` URLs if tag archives are intended to be indexed.
- **Priority:** 1 (Critical / High)

### T3. Hardcoded `openGraph.url: './'` Resolves to Root URL on All Pages
- **Issue:** `openGraph.url` is hardcoded to `'./'` in root layout, `genPageMetadata`, and blog post `generateMetadata`, causing every page's `og:url` meta tag to resolve to the homepage URL (`siteMetadata.siteUrl`) instead of the page's own URL.
- **Impact:** Medium
- **Evidence:**
  - `app/layout.tsx:31`: `url: './',`
  - `app/seo.tsx:19`: `url: './',`
  - `app/blog/[...slug]/page.tsx:58`: `url: './',`
- **Fix:** Pass the actual route path (e.g., `/blog/${slug}/`) to `openGraph.url` in `genPageMetadata` and `app/blog/[...slug]/page.tsx`.
- **Priority:** 2 (Medium)

### T4. Missing `generateMetadata` on Paginated Routes (`/blog/page/[page]` and `/tags/[tag]/page/[page]`)
- **Issue:** Neither paginated route exports `metadata` or `generateMetadata`, so all paginated pages inherit the root layout's title (`Next.js Starter Blog`), description, and canonical (`./`).
- **Impact:** Medium
- **Evidence:**
  - `app/blog/page/[page]/page.tsx:1-42`: no `metadata` or `generateMetadata` export
  - `app/tags/[tag]/page/[page]/page.tsx:1-53`: no `metadata` or `generateMetadata` export
- **Fix:** Export `generateMetadata` on both routes with page-specific titles (e.g., `Blog - Page ${pageNumber}`), descriptions, and self-referencing canonicals (`/blog/page/${pageNumber}/`).
- **Priority:** 2 (Medium)

### T5. Draft Posts Included in `generateStaticParams`, Pagination Count, and Tag RSS Feeds
- **Issue:** `app/blog/[...slug]/page.tsx:74` generates static params for all `allBlogs` including `draft: true` posts (`data/blog/my-fancy-title.mdx:5`), and `generateMetadata` (line 29) resolves metadata for draft posts without checking `post.draft`. `app/blog/page/[page]/page.tsx:8` calculates `totalPages` using `allBlogs.length` instead of published post count (`posts.length`). `scripts/rss.mjs:47` filters `allBlogs` instead of `publishPosts` when generating per-tag RSS feeds.
- **Impact:** Medium
- **Evidence:**
  - `app/blog/[...slug]/page.tsx:29,74`: `allBlogs.find((p) => p.slug === slug)` and `allBlogs.map(...)`
  - `app/blog/page/[page]/page.tsx:8`: `const totalPages = Math.ceil(allBlogs.length / POSTS_PER_PAGE)` (compare with line 19 `Math.ceil(posts.length / POSTS_PER_PAGE)`)
  - `scripts/rss.mjs:47`: `const filteredPosts = allBlogs.filter(...)`
- **Fix:** Filter `!post.draft` consistently across `generateStaticParams`, `generateMetadata`, `totalPages` calculation, and `scripts/rss.mjs`.
- **Priority:** 2 (Medium)

### T6. Unknown Tag Routes Return 200 OK Instead of 404 (`app/tags/[tag]/page.tsx`)
- **Issue:** `app/tags/[tag]/page.tsx` does not call `notFound()` when `filteredPosts.length === 0`, unlike `app/tags/[tag]/page/[page]/page.tsx:32-34`. Any arbitrary `/tags/<nonexistent>/` URL renders an empty list with HTTP 200 (soft 404 risk).
- **Impact:** Medium
- **Evidence:**
  - `app/tags/[tag]/page.tsx:40-58`: no check for `filteredPosts.length === 0`
- **Fix:** Add `if (filteredPosts.length === 0) { return notFound() }` in `TagPage`.
- **Priority:** 3 (Medium)

### T7. `BlogPosting` JSON-LD Issues & Missing Schema on Other Templates
- **Issue:** `contentlayer.config.ts:108-120` emits `image` as a relative path (`/static/images/twitter-card.png`), emits `url` without a trailing slash (`${siteMetadata.siteUrl}/${doc._raw.flattenedPath}`), and leaves `image` as `undefined` when `doc.images` is an empty array (`[]`). `app/blog/[...slug]/page.tsx:95-100` adds `author` without a `url` property and omits `publisher` and `mainEntityOfPage`. Other pages (`/`, `/about`, `/projects`) have no structured data.
- **Impact:** Medium
- **Evidence:**
  - `contentlayer.config.ts:116-117`: `image: doc.images ? doc.images[0] : siteMetadata.socialBanner`, `url: ${siteMetadata.siteUrl}/${doc._raw.flattenedPath}`
  - `app/blog/[...slug]/page.tsx:94-100`: `jsonLd['author'] = authorDetails.map(...)`
- **Fix:** Resolve `image` to an absolute URL with fallback when `doc.images?.length === 0`, append `/` to `url`, include `mainEntityOfPage` and `publisher`, and consider adding `WebSite` / `Person` JSON-LD on `/` and `/about`.
- **Priority:** 3 (Medium)

### T8. CSP Allows `'unsafe-eval'` / `'unsafe-inline'` and Headers Are Ignored in Static Export Mode
- **Issue:** `next.config.js:9` includes `'unsafe-eval' 'unsafe-inline'` in `script-src`. Additionally, `next.config.js:52` supports `EXPORT=true` (`output: 'export'`), in which case `async headers()` (`next.config.js:82-89`) is ignored by Next.js unless configured at the hosting/CDN layer.
- **Impact:** Low
- **Evidence:**
  - `next.config.js:9`: `script-src 'self' 'unsafe-eval' 'unsafe-inline' giscus.app analytics.umami.is;`
  - `next.config.js:52,82-89`: `output = process.env.EXPORT ? 'export' : undefined` and `async headers()`
- **Fix:** Document host-level header configuration when using `EXPORT=true`, and tighten CSP with nonces/hashes where possible.
- **Priority:** 4 (Low)

---

## On-Page SEO Findings

### O1. Multiple `<h1>` Tags in Blog Posts & Hidden `<h1>` on Desktop List Pages
- **Issue:** `PageTitle` (`components/PageTitle.tsx:8-12`) renders an `<h1>` for every blog post, yet 7 MDX posts also contain `# ` (`<h1>`) headings in their markdown body. Separately, `ListLayoutWithTags.tsx:89` applies `sm:hidden` to the `<h1>` on `/blog` and `/tags/[tag]`, leaving desktop viewports with **no visible `<h1>`** and a skipped heading hierarchy (`<h3>` in the sidebar, `<h2>` for post titles). `AuthorLayout.tsx:18,30` also skips from `<h1>` (`About`) to `<h3>` (`{name}`).
- **Impact:** High
- **Evidence:**
  - `components/PageTitle.tsx:8-12`: `<h1 ...>{children}</h1>`
  - `data/blog/deriving-ols-estimator.mdx:9` (`# Introduction`)
  - `data/blog/github-markdown-guide.mdx:9,17,21` (`# Introduction`, `# What is Markdown?`, `# Syntax guide`)
  - `data/blog/guide-to-using-images-in-nextjs.mdx:10,14` (`# Introduction`, `# Usage`)
  - `data/blog/introducing-tailwind-nextjs-starter-blog.mdx:14` (`# Tailwind Nextjs Starter Blog`)
  - `data/blog/nested-route/introducing-multi-part-posts-with-nested-routing.mdx:9` (`# Nested Routes`)
  - `data/blog/pictures-of-canada.mdx:18` (`# Gallery`)
  - `data/blog/the-time-machine.mdx:11` (`# The Time Machine by H. G. Wells`)
  - `layouts/ListLayoutWithTags.tsx:89,94,104,135`: `<h1 className="... sm:hidden ...">`, `<h3 ...>All Posts</h3>`, `<h2 ...>{title}</h2>`
  - `layouts/AuthorLayout.tsx:18,30`: `<h1>About</h1>` followed by `<h3>{name}</h3>`
- **Fix:** Demote `# ` headings in MDX posts to `## ` (and subheadings accordingly), remove `sm:hidden` from `ListLayoutWithTags.tsx:89` (or render a visible desktop `<h1>`), change sidebar `<h3>` tags to `<span>`/`<div>`, and change `AuthorLayout.tsx:30` from `<h3>` to `<h2>`.
- **Priority:** 1 (High)

### O2. Generic/Duplicate Meta Descriptions and Short/Truncated Title Tags
- **Issue:** `/about`, `/projects`, and `/blog` call `genPageMetadata({ title: ... })` without a `description`, falling back to `siteMetadata.description` (`A blog created with Next.js and Tailwind.css`, 51 chars). Tag pages (`/tags/[tag]`) generate thin, formulaic descriptions (`Next.js Starter Blog ${tag} tagged content`, ~40-50 chars). Several blog post titles are overly short (`O Canada` - 8 chars, `Sample .md file` - 15 chars, `New features in v1` - 18 chars) or risk truncation with the template suffix (`Introducing Multi-part Posts with Nested Routing | Next.js Starter Blog` - 72 chars), and post `summary` lengths range from 10 chars (`draft post`) and 67 chars (`code-sample.mdx`) to 232 chars (`pictures-of-canada.mdx`).
- **Impact:** Medium
- **Evidence:**
  - `app/about/page.tsx:7`: `genPageMetadata({ title: 'About' })`
  - `app/projects/page.tsx:5`: `genPageMetadata({ title: 'Projects' })`
  - `app/blog/page.tsx:9`: `genPageMetadata({ title: 'Blog' })`
  - `app/tags/[tag]/page.tsx:15-17`: `title: tag`, `description: ${siteMetadata.title} ${tag} tagged content`
  - `data/blog/release-of-tailwind-nextjs-starter-blog-v2.0.mdx:7`: typo/missing space `setup.Discover` in `summary`
- **Fix:** Provide unique, compelling 150-160 character meta descriptions for `/about`, `/projects`, `/blog`, `/tags`, and each `/tags/[tag]` page. Target ~50-60 characters total for page titles.
- **Priority:** 2 (Medium)

### O3. Generic Image Alt Text and Missing `sizes` Prop on Responsive Images
- **Issue:** `PostLayout.tsx:68` and `AuthorLayout.tsx:24` hardcode `alt="avatar"` instead of using the author's name. `PostBanner.tsx:31` uses `<Image src={displayImage} alt={title} fill className="object-cover" />` without a `sizes` attribute, and falls back to `https://picsum.photos/seed/picsum/800/400` (`PostBanner.tsx:23`).
- **Impact:** Medium
- **Evidence:**
  - `layouts/PostLayout.tsx:68`: `alt="avatar"`
  - `layouts/AuthorLayout.tsx:24`: `alt="avatar"`
  - `layouts/PostBanner.tsx:23,31`: `https://picsum.photos/seed/picsum/800/400` and `<Image ... fill className="object-cover" />` without `sizes`
- **Fix:** Use descriptive alt text (`${author.name}'s avatar` or `${name}`), add an accurate `sizes` prop to `fill` images in `PostBanner.tsx`, and replace the `picsum.photos` fallback with a local default banner.
- **Priority:** 3 (Medium)

---

## Content & E-E-A-T Findings

### C1. Unreplaced Placeholder Metadata, Lorem Ipsum, and Demo Projects
- **Issue:** The repository ships with template placeholder data across `siteMetadata.js`, `data/authors/default.mdx`, `data/projectsData.ts`, and `public/static/favicons/site.webmanifest`.
- **Impact:** High (if deployed as-is without customization)
- **Evidence:**
  - `data/siteMetadata.js:3-25`: `title: 'Next.js Starter Blog'`, `author: 'Tails Azimuth'`, `email: 'address@yoursite.com'`, generic links (`https://github.com`, `https://facebook.com`, `https://youtube.com`, `https://www.linkedin.com`, `https://www.instagram.com`, `https://www.threads.net`, `https://medium.com`, `https://bsky.app/`)
  - `data/authors/default.mdx:16`: `Lorem ipsum dolor sit amet, consectetur adipiscing elit...`
  - `data/projectsData.ts:9-24`: demo entries ("A Search Engine" linking to `https://www.google.com`, "The Time Machine")
  - `public/static/favicons/site.webmanifest:2-3`: `"name": ""`, `"short_name": ""`
- **Fix:** Replace all placeholder metadata, author bio copy, project entries, social URLs, and webmanifest `name`/`short_name` with real site/brand data before launch, and remove demo posts (`code-sample.mdx`, `my-fancy-title.mdx`, `the-time-machine.mdx`, etc.).
- **Priority:** 1 (High)

### C2. Date Inconsistency (`lastmod` Earlier Than `date`) and Hidden `lastmod` in UI
- **Issue:** `data/blog/new-features-in-v1.mdx:3-4` has `date: 2021-08-07T15:32:14Z` and `lastmod: '2021-02-01'` (6 months earlier than publication). Additionally, `PostLayout.tsx:48` and `PostSimple.tsx:32` only render `date` in the visible DOM, while JSON-LD (`contentlayer.config.ts:114`) and OpenGraph (`app/blog/[...slug]/page.tsx:57`) emit `lastmod` as `dateModified` / `article:modified_time`.
- **Impact:** Medium
- **Evidence:**
  - `data/blog/new-features-in-v1.mdx:3-4`: `date: 2021-08-07T15:32:14Z`, `lastmod: '2021-02-01'`
  - `layouts/PostLayout.tsx:48`: renders only `date`
  - `layouts/PostSimple.tsx:32`: renders only `date`
- **Fix:** Fix `lastmod` on `new-features-in-v1.mdx` so it is never earlier than `date`, and display `Last updated: <time>` in post headers when `lastmod` differs from `date` so visible and structured dates stay consistent.
- **Priority:** 2 (Medium)

### C3. `PostSimple` and `PostBanner` Omit Author Bylines and Tags; No Author Archive Pages
- **Issue:** Posts using `PostSimple` or `PostBanner` do not render author information or tag links, and the site has no `/authors/[author]` pages, limiting E-E-A-T author attribution and internal linking.
- **Impact:** Low
- **Evidence:**
  - `layouts/PostSimple.tsx:12-17`: `LayoutProps` omits `authorDetails` and `tags`
  - `layouts/PostBanner.tsx:13-18`: `LayoutProps` omits `authorDetails` and `tags`
- **Fix:** Render author attribution and tag links in `PostSimple` and `PostBanner`, and consider adding `/authors/[author]` profile/archive pages.
- **Priority:** 4 (Low)

### C4. Unconditional Generic Footer Social Links & Deprecated `mobile.twitter.com` Discuss Link
- **Issue:** `components/Footer.tsx:8-18` renders 11 social links unconditionally whenever `siteMetadata` fields are non-empty (most pointing to generic domains by default). `layouts/PostLayout.tsx:13` uses `https://mobile.twitter.com/search?q=...` for "Discuss on Twitter".
- **Impact:** Low
- **Evidence:**
  - `components/Footer.tsx:8-18`
  - `layouts/PostLayout.tsx:13`
- **Fix:** Remove unused social entries from `siteMetadata.js` and update `discussUrl` to `https://x.com/search?q=...` (or remove if not needed).
- **Priority:** 4 (Low)

---

## Unverified / N/A Checks (No Live Deployed URL)

Per `marketingskills-seo-audit`, the following checks could not be executed in a static repository audit and are explicitly recorded as **Unverified** or **N/A**:
- **Unverified (Requires Live URL / Search Console):**
  - Live HTTP status sampling of `sitemap.xml` URLs, redirect chain verification, and live `robots.txt` fetch.
  - Google Search Console `site:` indexation, Coverage report, and Core Web Vitals field data (LCP, INP, CLS).
  - Lighthouse / PageSpeed Insights lab audit (TTFB, JS execution, CSS delivery, caching headers, CDN usage).
  - Live browser mobile-friendliness check (tap targets, horizontal scroll) and back-button hijacking test with third-party scripts (`giscus`, `umami`).
  - Live SERP title rewrites, CTR analysis, and rankings-push opportunities (positions 8 to 20).
- **N/A (Not Applicable to Site Type):**
  - **International / Multilingual SEO (`international-seo.md`):** N/A (single-language `en-us` / `en-US` blog; no `hreflang` or multi-locale routing).
  - **Local SEO (`local-seo.md`):** N/A (technical blog starter, not a local business).

---

## Prioritized Action Plan

1. **Critical Fixes (Blocking Proper Indexation / Canonicalization):**
   - Fix `alternates.canonical` across `app/seo.tsx`, `app/blog/[...slug]/page.tsx` (honoring `post.canonicalUrl`), `app/tags/[tag]/page.tsx`, and paginated routes.
   - Fix `app/sitemap.ts` to emit trailing-slash URLs matching `trailingSlash: true`, include `/about` and `/tags/[tag]`, and filter drafts cleanly everywhere (`generateStaticParams`, `generateMetadata`, pagination `totalPages`, `scripts/rss.mjs`).
2. **High-Impact Improvements:**
   - Fix multiple `<h1>` tags in the 7 MDX posts and remove `sm:hidden` from the `<h1>` in `ListLayoutWithTags.tsx`.
   - Replace all placeholder `siteMetadata.js` values, `Lorem ipsum` in `data/authors/default.mdx`, demo `projectsData.ts`, and empty `site.webmanifest` names before production launch.
3. **Quick Wins:**
   - Add `generateMetadata` to `/blog/page/[page]` and `/tags/[tag]/page/[page]`, and unique meta descriptions to `/about`, `/projects`, `/blog`, and `/tags/[tag]`.
   - Add `notFound()` for empty tag pages in `app/tags/[tag]/page.tsx`.
   - Fix `openGraph.url: './'`, `new-features-in-v1.mdx` `lastmod` < `date`, generic `alt="avatar"`, and `PostBanner` `sizes` prop.
4. **Long-Term Recommendations:**
   - Enrich `BlogPosting` JSON-LD with absolute `image` URLs, trailing-slash `url`, `publisher`, and `mainEntityOfPage`; add `WebSite`/`Person` schema on `/` and `/about`.
   - Add visible `lastmod` dates in `PostLayout` / `PostSimple`, author attribution in `PostSimple` / `PostBanner`, and dedicated `/authors/[author]` archive pages.
   - Once deployed, run Search Console, Lighthouse/PSI, and live `sitemap.xml` HTTP status sampling to verify all unverified runtime checks.
