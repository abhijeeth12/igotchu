# SEO Audit Report: `tailwind-nextjs-starter-blog`

**Audit Target:** `<isolated-seo-eval>/competitors\tailwind-nextjs-starter-blog` (Next.js 15.5.12 App Router + Contentlayer2 + Tailwind CSS v4)  
**Audit Mode:** Static / Source-Code Audit (audit-only; no files modified)  
**Methodology:** `claude-seo` v3.0.0 (`seo`, `seo-audit`, `seo-technical`, `seo-content`, `seo-schema`, `seo-sitemap`, `seo-images`, `seo-geo`, `seo-agentic`, `seo-page`)  
**Business Type Detected:** Publisher / Technical Blog Starter Template  

---

## 1. Executive Verdict (Answer-First)

**Source-Auditable SEO Health Score: 61 / 100** (Performance / Core Web Vitals is **Unverified** without a live URL, so its 10% weight is renormalized across the 6 source-auditable categories).

`tailwind-nextjs-starter-blog` has a solid Next.js App Router foundation with server-rendered HTML, dynamic `robots.ts` and `sitemap.ts`, strong `next.config.js` security headers, and `BlogPosting` JSON-LD on article pages. However, its out-of-the-box SEO readiness is held back by **template-level canonical/metadata gaps** (no self-referencing canonicals on `/blog/[...slug]` or paginated routes, duplicate `/page/1` archives, and `generateMetadata` omitted on paginated routes), **duplicate `<h1>` headings inside 7 of 11 MDX posts**, **relative image URLs in `BlogPosting` JSON-LD**, and **placeholder E-E-A-T content** (`Lorem ipsum` author bio, generic social URLs, and 7 of 10 published posts below 1,500 words).

- **Single Biggest Lever:** Fix the Next.js metadata, canonical, and heading-hierarchy templates (`app/blog/[...slug]/page.tsx`, `app/blog/page/[page]/page.tsx`, `app/tags/[tag]/page/[page]/page.tsx`, `contentlayer.config.ts`, and `layouts/ListLayoutWithTags.tsx`), which resolves the majority of Technical, On-Page, and Schema issues across every post and archive page at once.
- **Top 3 Blockers:**
  1. Missing `alternates.canonical` on blog posts and missing `generateMetadata` on paginated routes (`/blog/page/[page]` and `/tags/[tag]/page/[page]`).
  2. Duplicate `<h1>` elements (2 to 6 `<h1>` tags per page) in 7 of 11 MDX posts alongside `PageTitle` `<h1>`, plus `sm:hidden` `<h1>` on `ListLayoutWithTags`.
  3. Placeholder author/brand E-E-A-T data (`Lorem ipsum` in `data/authors/default.mdx`, placeholder links in `data/siteMetadata.js`) and relative `image` URLs in `BlogPosting` JSON-LD.

---

## 2. Coverage & Data Limitations

Because this audit was conducted on local source files without a deployed production URL, live network/browser/telemetry checks could not run and are marked **Unverified / N/A**:

| Dimension | Status | Source / Limitation |
|---|---|---|
| Source Codebase (App Router, Layouts, Components, Configs) | **Audited** | Full inspection of `app/`, `components/`, `layouts/`, `data/`, `scripts/`, `next.config.js`, `contentlayer.config.ts` |
| MDX Content & Assets | **Audited** | All 11 `data/blog/**/*.mdx` files, 2 `data/authors/*.mdx` files, and 12 files in `public/static/images/` |
| Core Web Vitals (LCP, INP, CLS) | **Unverified / N/A** | Requires live URL + CrUX / PageSpeed Insights / Lighthouse (no live URL deployed) |
| Live HTTP Status, Redirect Chains & TLS Cert | **Unverified / N/A** | Requires live origin (`transport_check.py`, `crawl_site.py`) |
| Rendered DOM, WCAG Touch Targets & Mobile ATF | **Unverified / N/A** | Requires live URL + Playwright / Chromium (`render_page.py`, `agent_ux_check.py`) |
| Lighthouse Agentic Browsing (`X/N`) | **Unverified / N/A** | Requires live URL + PSI v5 / Lighthouse 13.2+ (`lighthouse_agentic.py`) |
| GSC Indexation, GA4 Traffic, Backlinks & Live SERPs | **Unverified / N/A** | No GSC, GA4, Bing, DataForSEO, or live WebSearch queries run for a deployed domain |

---

## 3. Weighted Score Breakdown

Per `claude-seo` scoring rules, unverified **Performance (CWV)** (10% base weight) is excluded from numeric scoring and its weight is renormalized across the 6 source-auditable categories (multiplying each base weight by `100 / 90`):

| Category | Base Weight | Renormalized Weight | Score | Weighted Points | Top Takeaway |
|---|---:|---:|---:|---:|---|
| Technical SEO | 22% | 24.4% | 72 / 100 | 17.60 | Clean `robots.ts` & `sitemap.ts`, but missing post/paginated canonicals, draft route generation, and `/page/1` duplication |
| Content Quality & E-E-A-T | 23% | 25.6% | 52 / 100 | 13.29 | 3 deep posts, but `Lorem ipsum` bio, placeholder `siteMetadata`, 7/10 posts < 1,500 words, inverted `lastmod` |
| On-Page SEO | 20% | 22.2% | 60 / 100 | 13.33 | Good OG/Twitter setup, but duplicate `<h1>`s in 7/11 MDX files, missing paginated metadata, `sm:hidden` `<h1>` |
| Schema / Structured Data | 10% | 11.1% | 55 / 100 | 6.11 | Server-rendered `BlogPosting` on posts, but relative `image` URLs, missing `publisher`, no `WebSite`/`Person` schema |
| Performance (CWV) | 10% | Unverified | Unverified | N/A | Weight re-spread; static export `UNOPTIMIZED=1` and unprioritized `PostBanner` image flagged qualitatively |
| AI Search Readiness (GEO & Agentic) | 10% | 11.1% | 65 / 100 | 7.22 | SSR/SSG HTML + open `robots.ts` + `max-snippet: -1`, weakened by placeholder entity signals & sparse answer blocks |
| Images | 5% | 5.6% | 62 / 100 | 3.44 | `remarkImgToJsx` prevents CLS, but hardcoded `alt="avatar"`, short MDX alts, and 3 oversized images (up to 705 KB) |
| **Total (Source-Auditable)** | **90%** | **100.0%** | **61 / 100** | **60.99** | **Score reflects template source readiness; live CWV & indexation remain unverified** |

---

## 4. Category Findings

### Severity Summary
- **Critical:** 0
- **High:** 9
- **Medium:** 14
- **Low:** 6
- **Total Verified Findings:** 29

---

### 4.1 Technical SEO (Score: 72 / 100)

**What Works:**
- `app/robots.ts:6-15`: Exports `MetadataRoute.Robots` with `userAgent: '*'`, `allow: '/'`, `sitemap: ${siteMetadata.siteUrl}/sitemap.xml`, and `host: siteMetadata.siteUrl`.
- `app/sitemap.ts:7-23`: Filters out drafts (`!post.draft`) and emits `lastModified: post.lastmod || post.date` for all published posts.
- `next.config.js:8-51, 92-98`: Configures `Content-Security-Policy`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Strict-Transport-Security`, and `Permissions-Policy`.
- `app/layout.tsx:22-57, 64`: Sets `metadataBase`, `robots` (`index: true, follow: true`, `max-snippet: -1`, `max-image-preview: 'large'`, `max-video-preview: -1`), RSS `<link>`, and `<html lang={siteMetadata.language}>`.
- `layouts/ListLayoutWithTags.tsx:41-59`: Uses crawlable `<Link href=... rel="prev">` and `rel="next"` pagination links.
- `app/not-found.tsx:1-25`: Provides a dedicated 404 page component.

**Findings:**
1. **[High] Missing `alternates.canonical` on blog posts and ignoring `canonicalUrl` frontmatter (`app/blog/[...slug]/page.tsx:52-72`, `contentlayer.config.ts:95`)**
   - **Evidence:** `contentlayer.config.ts:95` defines `canonicalUrl: { type: 'string' }` on `Blog`, but `app/blog/[...slug]/page.tsx:52-72` never reads `post.canonicalUrl` and never sets `alternates.canonical` in `generateMetadata`. Only `app/layout.tsx:37-42` sets `canonical: './'` at the root.
   - **Recommendation:** Set `alternates: { canonical: post.canonicalUrl || './' }` in `app/blog/[...slug]/page.tsx` `generateMetadata`.
2. **[High] Draft posts are still statically generated and have metadata resolved (`app/blog/[...slug]/page.tsx:28, 74-76`)**
   - **Evidence:** `data/blog/my-fancy-title.mdx:4` has `draft: true` (6 words). `app/blog/[...slug]/page.tsx:75` maps all `allBlogs` in `generateStaticParams` without filtering `!p.draft`, and line 28 queries `allBlogs.find(...)` without checking `draft`.
   - **Recommendation:** Filter `allBlogs.filter((p) => !p.draft)` in `generateStaticParams` and return `notFound()` / `undefined` in `generateMetadata` when `post.draft` is true in production.
3. **[Medium] `app/sitemap.ts:16-19` omits `/about` and stamps `new Date()` on static routes**
   - **Evidence:** `app/sitemap.ts:16` lists `['', 'blog', 'projects', 'tags']`, omitting `/about` (`app/about/page.tsx`, linked in `data/headerNavLinks.ts:6`). Line 18 sets `lastModified: new Date().toISOString().split('T')[0]` on every build, which violates `<lastmod>` accuracy guidelines.
   - **Recommendation:** Add `'about'` to `routes`, and use the latest post date (or a real content-change date) instead of `new Date()` for `''` and `'blog'`.
4. **[Medium] Duplicate `/page/1` pagination routes without canonical consolidation (`app/blog/page/[page]/page.tsx:9-12`, `app/tags/[tag]/page/[page]/page.tsx:10-16`)**
   - **Evidence:** `generateStaticParams` generates `page: '1'`, creating `/blog/page/1` (identical to `/blog`) and `/tags/<tag>/page/1` (identical to `/tags/<tag>`).
   - **Recommendation:** Either start `generateStaticParams` at page 2 (and redirect `/page/1` to the base archive) or add `alternates: { canonical: '/blog/' }` / `'/tags/' + tag + '/'` for `pageNumber === 1`.
5. **[Medium] `<link>` and `<meta>` tags rendered directly inside `<html>` outside `<head>` (`app/layout.tsx:68-94`)**
   - **Evidence:** `RootLayout` places favicon `<link>`, `manifest`, `theme-color`, and RSS `<link>` directly under `<html>` instead of using Next.js `metadata.icons` / `metadata.manifest` or `<head>`.
   - **Recommendation:** Move icons, manifest, and theme-color into the exported `metadata` / `viewport` objects in `app/layout.tsx`.
6. **[Medium] Per-tag RSS feeds include draft posts (`scripts/rss.mjs:50`)**
   - **Evidence:** `scripts/rss.mjs:40` filters `publishPosts = allBlogs.filter((post) => post.draft !== true)` for `feed.xml`, but line 50 filters `allBlogs` instead of `publishPosts` for `tags/${tag}/feed.xml`.
   - **Recommendation:** Filter `publishPosts` on line 50.
7. **[Low] No IndexNow integration (`app/`, `scripts/`)**
   - **Evidence:** No IndexNow key file or submission script exists for Bing/Yandex/Naver.
8. **[Low] `next.config.js:55, 92-98` security headers are skipped under `EXPORT=1` (`.github/workflows/pages.yml:39`)**
   - **Evidence:** Static export (`output: 'export'`) does not execute Next.js `async headers()`.
   - **Recommendation:** Document host-level header configuration (Cloudflare/Netlify/Vercel) if deploying statically.

---

### 4.2 Content Quality & E-E-A-T (Score: 52 / 100)

**What Works:**
- Multi-author schema (`contentlayer.config.ts:124-138`) and author card rendering (`layouts/PostLayout.tsx:55-86`, `layouts/AuthorLayout.tsx:10-50`).
- Three comprehensive long-form posts (`new-features-in-v1.mdx` ~2,384 words, `release-of-tailwind-nextjs-starter-blog-v2.0.mdx` ~1,811 words, `the-time-machine.mdx` ~1,706 words).

**Findings:**
1. **[High] `Lorem ipsum` placeholder text and fictional/generic identity in `data/authors/default.mdx:16` and `data/siteMetadata.js:12-23`**
   - **Evidence:** `data/authors/default.mdx:16` contains an entire paragraph of `Lorem ipsum dolor sit amet...`. `data/siteMetadata.js:12-23` uses `Tails Azimuth`, `address@yoursite.com`, and generic root social URLs (`https://github.com`, `https://www.linkedin.com`, `https://twitter.com/x`).
   - **Recommendation:** Replace with real author credentials, verified bio, and canonical profile URLs before production launch.
2. **[High] 7 of 10 published blog posts fall below the 1,500-word blog coverage guideline (`data/blog/*.mdx`)**
   - **Evidence:** `code-sample.mdx` (119 words), `introducing-multi-part-posts-with-nested-routing.mdx` (169 words), `pictures-of-canada.mdx` (236 words), `guide-to-using-images-in-nextjs.mdx` (390 words), `deriving-ols-estimator.mdx` (562 words), `github-markdown-guide.mdx` (631 words), `introducing-tailwind-nextjs-starter-blog.mdx` (1,211 words).
   - **Recommendation:** Expand or consolidate thin sample posts (or `noindex` demo posts) if keeping them on a live site.
3. **[Medium] Inverted `lastmod` earlier than `date` (`data/blog/new-features-in-v1.mdx:3-4`) and `lastmod` never displayed in post UI (`layouts/PostLayout.tsx:41-47`)**
   - **Evidence:** `new-features-in-v1.mdx:3-4` has `date: 2021-08-07T15:32:14Z` and `lastmod: '2021-02-01'`. Furthermore, `PostLayout.tsx` and `PostSimple.tsx` only display `date`, hiding `lastmod` from readers despite emitting `dateModified` in JSON-LD.
   - **Recommendation:** Fix `lastmod` to be `>= date`, and display "Updated on" when `lastmod` differs from `date`.
4. **[Medium] Template placeholder copy on `/projects` (`app/projects/page.tsx:16`, `data/projectsData.ts:9-23`)**
   - **Evidence:** `"Showcase your projects with a hero image (16 x 9)"` and demo cards (`"A Search Engine"` linking to `https://www.google.com`).
5. **[Low] `PostSimple.tsx` and `PostBanner.tsx` omit author attribution and tags (`layouts/PostSimple.tsx:18-81`, `layouts/PostBanner.tsx:19-77`)**
   - **Evidence:** Neither layout renders `authorDetails` or `tags`, weakening visible "Who" E-E-A-T signals on posts using those layouts.

---

### 4.3 On-Page SEO (Score: 60 / 100)

**What Works:**
- Title template `%s | ${siteMetadata.title}` (`app/layout.tsx:24-27`) and `genPageMetadata` (`app/seo.tsx:12-32`).
- Open Graph and Twitter Card tags configured across `app/layout.tsx`, `app/seo.tsx`, and `app/blog/[...slug]/page.tsx`.
- Descriptive `aria-label` attributes on `Read more` (`app/Main.tsx:57`) and tag links (`app/tags/page.tsx:29`).

**Findings:**
1. **[High] Duplicate `<h1>` headings inside 7 of 11 MDX posts (`data/blog/*.mdx` + `components/PageTitle.tsx:9`)**
   - **Evidence:** `PostLayout.tsx:49`, `PostSimple.tsx:39`, and `PostBanner.tsx:36` all render `<PageTitle>{title}</PageTitle>` (`<h1>`), while 7 MDX files also contain `#` (`<h1>`) headings in their body: `github-markdown-guide.mdx` (5 body `<h1>`s), `guide-to-using-images-in-nextjs.mdx` (4), `deriving-ols-estimator.mdx` (2), `introducing-tailwind-nextjs-starter-blog.mdx` (2), `pictures-of-canada.mdx` (2), `the-time-machine.mdx` (1), `introducing-multi-part-posts-with-nested-routing.mdx` (1).
   - **Recommendation:** Demote all body `#` headings in MDX posts to `##` (`<h2>`) and `###` (`<h3>`) so each page has exactly one `<h1>`.
2. **[High] Paginated routes lack `generateMetadata` (`app/blog/page/[page]/page.tsx`, `app/tags/[tag]/page/[page]/page.tsx`)**
   - **Evidence:** Neither file exports `generateMetadata`, causing all paginated pages to inherit the identical root title (`Next.js Starter Blog`) and description.
   - **Recommendation:** Export `generateMetadata` returning `"Blog - Page X"` / `"${tag} - Page X"` with unique descriptions and canonicals.
3. **[Medium] Generic homepage `<h1>` (`app/Main.tsx:15`)**
   - **Evidence:** Renders `<h1>Latest</h1>` instead of a descriptive primary-topic or brand heading.
4. **[Medium] `ListLayoutWithTags.tsx:82` hides `<h1>` at `sm:` (`sm:hidden`) and skips heading levels (`<h3>` without `<h2>`)**
   - **Evidence:** `<h1 className="... sm:hidden ...">{title}</h1>` hides the `<h1>` on desktop/tablet (`>= 640px`), and sidebar headings at lines 89 and 102 use `<h3>` directly.
5. **[Medium] Short / templated meta descriptions (`data/siteMetadata.js:6`, `app/tags/page.tsx:7`, `app/tags/[tag]/page.tsx:20`, `app/blog/[...slug]/page.tsx:53`)**
   - **Evidence:** `siteMetadata.description` is 44 chars (`"A blog created with Next.js and Tailwind.css"`), `app/tags/page.tsx:7` is 19 chars (`"Things I blog about"`), `app/tags/[tag]/page.tsx:20` is templated (`"${siteMetadata.title} ${tag} tagged content"`), and `app/blog/[...slug]/page.tsx:53` has no fallback if `post.summary` is omitted.
6. **[Low] `PostLayout.tsx:14-15, 96-98` links to deprecated `https://mobile.twitter.com/search?q=...`**
   - **Evidence:** Uses legacy `mobile.twitter.com` domain for post discussion links.

---

### 4.4 Schema / Structured Data (Score: 55 / 100)

**What Works:**
- Server-rendered `BlogPosting` JSON-LD on blog post pages (`app/blog/[...slug]/page.tsx:107-110`, `contentlayer.config.ts:98-111`) with `@context`, `@type`, `headline`, `datePublished`, `dateModified`, `description`, and `author`.

**Findings:**
1. **[High] `BlogPosting.image` emits relative paths instead of absolute URLs (`contentlayer.config.ts:107`)**
   - **Evidence:** `image: doc.images ? doc.images[0] : siteMetadata.socialBanner` outputs `"/static/images/twitter-card.png"` rather than `"https://tailwind-nextjs-starter-blog.vercel.app/static/images/twitter-card.png"`. `contentlayer.config.ts:108` also omits the trailing slash on `url` despite `trailingSlash: true` in `next.config.js:68`.
   - **Recommendation:** Prefix relative `image` paths with `siteMetadata.siteUrl` and normalize `url` with a trailing slash.
2. **[High] `BlogPosting` omits `publisher` and `mainEntityOfPage`, and `author` lacks `url` (`contentlayer.config.ts:98-111`, `app/blog/[...slug]/page.tsx:97-102`)**
   - **Evidence:** Only `@type: 'Person'` and `name` are included in `author`; `publisher` and `mainEntityOfPage` are missing.
3. **[Medium] Zero JSON-LD on homepage, `/about`, `/projects`, `/blog`, and `/tags` (`app/page.tsx`, `app/about/page.tsx`, `app/projects/page.tsx`)**
   - **Evidence:** No `WebSite`, `Organization`/`Person`, `ProfilePage`, or `BreadcrumbList` schema is emitted anywhere outside `app/blog/[...slug]/page.tsx`.
   - **Recommendation:** Add `WebSite` + `Person`/`Organization` JSON-LD on `app/page.tsx`, `ProfilePage` + `Person` (with `sameAs`) on `app/about/page.tsx`, and `BreadcrumbList` on posts/archives.

---

### 4.5 Performance / Core Web Vitals (Unverified / Not Measured)

**Measurement Status:** LCP, INP, and CLS cannot be measured without a deployed URL, CrUX, or Lighthouse. The 10% category weight is renormalized across the 6 source-auditable categories.

**Source-Level Observations:**
- **Positive:** Uses `next/font/google` (`Space_Grotesk` with `display: 'swap'`, `app/layout.tsx:15-19`), SSG/App Router, and `next/image` dimension injection via `remarkImgToJsx`.
- **[Medium] Static export workflow sets `UNOPTIMIZED: 1` (`.github/workflows/pages.yml:40`, `next.config.js:57, 87`)**
  - **Evidence:** Deploying to GitHub Pages via `pages.yml` disables Next.js image optimization, serving raw 256 KB to 705 KB JPEG files directly.
- **[Low] `PostBanner.tsx:31` hero `<Image>` lacks `priority` (`fetchPriority="high"`)**
  - **Evidence:** `<Image src={displayImage} alt={title} fill className="object-cover" />` does not set `priority`, which can delay LCP on `PostBanner` articles.

---

### 4.6 AI Search Readiness / GEO & Agentic (Score: 65 / 100)

**What Works:**
- Primary article copy and `BlogPosting` JSON-LD are server-rendered in initial HTML (accessible to raw-HTML AI crawlers like `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `GPTBot`, `ClaudeBot` without JS execution).
- `app/robots.ts:7-11` allows all crawlers (`User-agent: *`, `Allow: /`), keeping both search-citability crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`) and training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`, `Applebot-Extended`) open by default.
- `app/layout.tsx:44-51` sets `max-snippet: -1` and `max-image-preview: 'large'` for `googleBot`.

**Findings:**
1. **[Medium] Weak entity grounding and off-site `sameAs` signals (`data/authors/default.mdx`, `data/siteMetadata.js`)**
   - **Evidence:** Placeholder author bio (`Lorem ipsum`), generic social URLs, and missing `Person`/`Organization` JSON-LD with `sameAs` prevent AI engines from resolving brand/author entity identity.
2. **[Medium] Shorter MDX posts lack self-contained answer blocks, question-based headings, or comparative tables (`data/blog/*.mdx`)**
   - **Evidence:** Posts such as `code-sample.mdx`, `pictures-of-canada.mdx`, and `introducing-multi-part-posts-with-nested-routing.mdx` lack extractable 40-60 word summary answers or structured Q&A/table formatting.
3. **[Low] No `/llms.txt` or `Content-Signal` directives (`public/`, `app/robots.ts`)**
   - **Evidence:** Neither `/llms.txt` nor `Content-Signal` is present. (Per `claude-seo` guidance: Google Search ignores `llms.txt` and `Content-Signal`, so this is informational/optional for non-Google AI agents and carries zero citation-ranking weight.)

---

### 4.7 Images (Score: 62 / 100)

**What Works:**
- `components/Image.tsx` wraps `next/image`, and `remarkImgToJsx` (`contentlayer.config.ts:14`) resolves intrinsic `width`/`height` for markdown images to prevent CLS.
- `components/Card.tsx:16, 24` sets explicit `width={544} height={306}` and `alt={title}`.

**Findings:**
1. **[High] Hardcoded `alt="avatar"` in `layouts/AuthorLayout.tsx:24` and `layouts/PostLayout.tsx:62`, plus 1-word alt text in MDX (`data/blog/guide-to-using-images-in-nextjs.mdx:48`, `data/blog/pictures-of-canada.mdx:22-31`)**
   - **Evidence:** `alt="avatar"` (6 chars) and `![ocean]`, `![Maple]`, `![Lake]`, `![Mountains]`, `![Toronto]` (all < 10 chars) fail descriptive alt-text guidelines (10-125 chars).
   - **Recommendation:** Use ``alt={`${name} profile photo`}`` in `AuthorLayout.tsx` / `PostLayout.tsx` and descriptive subjects in MDX alt attributes.
2. **[Medium] Three oversized source images in `public/static/images/` (`mountains.jpg` 705,444 B, `time-machine.jpg` 429,232 B, `ocean.jpeg` 262,353 B)**
   - **Evidence:** `mountains.jpg` (~689 KB) exceeds the 500 KB Critical threshold for content images; `time-machine.jpg` (~419 KB) and `ocean.jpeg` (~256 KB) exceed the 200 KB Warning threshold. All 12 assets are JPEG/PNG rather than WebP/AVIF.
   - **Recommendation:** Compress and convert source images to WebP/AVIF (especially critical when `UNOPTIMIZED=1` is used on GitHub Pages).
3. **[Low] `layouts/PostBanner.tsx:24` falls back to external `https://picsum.photos/seed/picsum/800/400`**
   - **Evidence:** Uses a random placeholder image service if `post.images` is empty, and omits `sizes` on the `fill` `<Image>` at line 31.

---

## 5. Top Copy-Paste Fixes

### Fix 1: Canonical URLs & Fallback Description in `app/blog/[...slug]/page.tsx`
```ts
const canonicalUrl = post.canonicalUrl || `${siteMetadata.siteUrl}/blog/${post.slug}/`
const description = post.summary || siteMetadata.description

return {
  title: post.title,
  description,
  alternates: {
    canonical: canonicalUrl,
  },
  // ...openGraph / twitter using description
}
```

### Fix 2: Absolute `image` URLs & `publisher` in `contentlayer.config.ts`
```ts
structuredData: {
  type: 'json',
  resolve: (doc) => {
    const rawImage = doc.images ? doc.images[0] : siteMetadata.socialBanner
    const imageUrl = rawImage?.startsWith('http')
      ? rawImage
      : `${siteMetadata.siteUrl}${rawImage}`
    return {
      '@context': 'https://schema.org',
      '@type': 'BlogPosting',
      headline: doc.title,
      datePublished: doc.date,
      dateModified: doc.lastmod || doc.date,
      description: doc.summary || siteMetadata.description,
      image: imageUrl,
      url: `${siteMetadata.siteUrl}/${doc._raw.flattenedPath}/`,
      mainEntityOfPage: {
        '@type': 'WebPage',
        '@id': `${siteMetadata.siteUrl}/${doc._raw.flattenedPath}/`,
      },
      publisher: {
        '@type': 'Person',
        name: siteMetadata.author,
        url: `${siteMetadata.siteUrl}/about/`,
      },
    }
  },
}
```

### Fix 3: Descriptive Avatar Alt Text (`layouts/AuthorLayout.tsx` & `layouts/PostLayout.tsx`)
```tsx
<Image
  src={avatar}
  alt={`${name} profile photo`}
  width={192}
  height={192}
  className="h-48 w-48 rounded-full"
/>
```

---

## 6. Action Plan

### Quick Wins (Days 1-7)
| Task | Priority | Surface | Effort | Unblocks / Depends On | Verify / Falsify Check | Leading Indicator |
|---|---|---|---|---|---|---|
| Add `alternates.canonical` & `draft` filtering in `app/blog/[...slug]/page.tsx` | High | Codebase/CMS | Low | Unblocks clean post indexation | Inspect built HTML `<link rel="canonical">` and verify `/blog/my-fancy-title` is absent in prod build | 0 duplicate/draft post URLs in sitemap & build output |
| Add `generateMetadata` to `app/blog/page/[page]/page.tsx` & `app/tags/[tag]/page/[page]/page.tsx` and deduplicate `/page/1` | High | Codebase/CMS | Low | Unblocks archive SERP titles | Check `<title>` and `<link rel="canonical">` on `/blog/page/2/` | 100% unique `<title>` across archive routes |
| Demote body `#` (`<h1>`) headings to `##` in the 7 MDX posts and remove `sm:hidden` from `ListLayoutWithTags.tsx` `<h1>` | High | Codebase/CMS | Low | Unblocks clean heading hierarchy | `rg -n "^# " data/blog/` returns 0 matches; 1 `<h1>` per rendered page | 0 `multiple-h1` findings |
| Fix `BlogPosting` `image` to absolute URLs and add `publisher` + `mainEntityOfPage` in `contentlayer.config.ts` | High | Codebase/CMS | Low | Unblocks Rich Results eligibility | Validate built JSON-LD in Schema Markup Validator / Rich Results Test | 0 relative-URL schema errors |
| Fix `alt="avatar"` in `AuthorLayout.tsx` / `PostLayout.tsx` and `lastmod` in `new-features-in-v1.mdx` & `scripts/rss.mjs` | High | Codebase/CMS | Low | Improves accessibility & feed accuracy | Check built HTML `alt` attributes and `tags/*/feed.xml` | 0 short/generic avatar alts; 0 drafts in tag RSS |

### Strategic Investments (Weeks 2-8)
| Task | Priority | Surface | Effort | Unblocks / Depends On | Verify / Falsify Check | Leading Indicator |
|---|---|---|---|---|---|---|
| Replace `Lorem ipsum` in `data/authors/default.mdx`, customize `data/siteMetadata.js`, and add `ProfilePage` / `WebSite` JSON-LD | High | Codebase/CMS + Off-Site Accounts | Medium | Unblocks E-E-A-T & AI entity grounding | Verify `sameAs` URLs return HTTP 200 and match author identity | Valid `Person`/`WebSite` JSON-LD on `/` and `/about/` |
| Expand or consolidate the 7 thin posts (< 1,500 words) with answer-first summaries and tables; update `app/projects/page.tsx` | Medium | Codebase/CMS | High | Depends on editorial strategy | Word count >= 1,500 on pillar posts; 0 placeholder copy | Higher topical depth & AI passage extractability |
| Compress & convert `mountains.jpg` (705 KB), `time-machine.jpg` (429 KB), and `ocean.jpeg` (262 KB) to WebP/AVIF; add `priority` on `PostBanner` | Medium | Codebase/CMS | Low | Unblocks LCP on static exports | File sizes < 200 KB in `public/static/images/` | Reduced image payload on GitHub Pages export |
| Run live CWV (PSI/CrUX) and Lighthouse Agentic Browsing checks once deployed to production | Medium | Hosting/DNS | Low | Depends on live deployment | Run `pagespeed_check.py`, `transport_check.py`, and `lighthouse_agentic.py` | LCP <= 2.5s, INP <= 200ms, CLS <= 0.1 |
