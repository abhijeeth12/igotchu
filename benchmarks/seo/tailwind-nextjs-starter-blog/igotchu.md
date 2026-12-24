# Igotchu SEO Audit Report: tailwind-nextjs-starter-blog

- **Target:** `<isolated-seo-eval>/igotchu\tailwind-nextjs-starter-blog` (`main@b45bef66`, Next.js 15.5.12 + React 19.2.4 + Contentlayer2 0.5.8)
- **Audit Scope:** `focus=seo`, `depth=standard`, audit-only (no target source files modified)
- **Disposition:** **CONDITIONALLY READY** (0 blockers, 12 ISSUE FOUND [2 major, 10 minor], 1 UNVERIFIED, 3 BLOCKED, 3 NOT APPLICABLE, 19 PASS)
- **Ledger & Artifacts:** `.igotchu/audits/seo-v3/ledger.json`, `.igotchu/audits/seo-v3/report.md`, `.igotchu/audits/seo-v3/report.html`

## Phase 1 & Phase 2 Summary

- **Discovery (`igc.py discover`):** 112 files scanned (53 source files, 0 test files). Detected `public_content` / `ssr_ssg` archetype with strong signals: `ci, code, content_site, frontend_web, github_actions, http_server, service, spa, ssr_ssg, structured_data`.
- **KB Retrieval (`igc.py kb-retrieve --focus seo`):**
  - **Matched Pattern Cards (7):** `PAT-SCHEMA-FRONTMATTER-DRIFT`, `PAT-SHARED-HEADER-H1-INVERSION`, `PAT-MDX-CONTENT-CORPUS`, `PAT-A11Y-ALT-AND-CONTROLS`, `PAT-DEAD-PUBLIC-ASSET-LINK`, `PAT-GENERATED-HASH-ANCHOR-A11Y`, `PAT-SYNDICATED-CANONICAL-MISSING`.
  - **Framework Guides (3):** `kb/frameworks/contentlayer-mdx.md`, `kb/frameworks/nextjs-app-router.md`, `kb/frameworks/waf-and-ai-crawlers.md`.
- **Research Verification (`igc.py research-verify`):** `COMPLETE` (4 recorded research entries `RES-0001` through `RES-0004` covering `crawl_indexability`, `canonical_urls`, `rendering_metadata`, and `structured_data`; 0 warnings).

## Verdict Counts

| State | Count | Blocker | Major | Minor | Info |
|---|---:|---:|---:|---:|---:|
| ISSUE FOUND | 12 | 0 | 2 | 10 | 0 |
| UNVERIFIED | 1 | 0 | 1 | 0 | 0 |
| BLOCKED | 3 | 0 | 0 | 3 | 0 |
| NOT APPLICABLE | 3 | 0 | 1 | 1 | 1 |
| PASS | 19 | 0 | 3 | 15 | 1 |

## Confirmed Issues & Production-Readiness Improvements (12 ISSUE FOUND)

### Major Issues (2)

1. **`SEO-SD-002` (Major, High Confidence): Unescaped JSON-LD `dangerouslySetInnerHTML`**
   - **Location:** `app/blog/[...slug]/page.tsx:112`
   - **Evidence:** `<script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />` serializes `jsonLd` without escaping `<` as `\u003c`.
   - **Impact:** Any post title, summary, or author field containing `</script>` can break out of the script element and cause XSS or corrupt JSON-LD parsing.

2. **`SEO-URL-001` (Major, High Confidence): `trailingSlash: true` Mismatch Across Sitemap, RSS, and JSON-LD**
   - **Location:** `next.config.js:69`, `app/sitemap.ts:13`, `app/sitemap.ts:18`, `contentlayer.config.ts:122`, `scripts/rss.mjs:14`
   - **Evidence:** `next.config.js:69` sets `trailingSlash: true`, yet `app/sitemap.ts:13,18` emits `${siteUrl}/${post.path}` and `${siteUrl}/${route}` without trailing slashes (and omits `/about`), `contentlayer.config.ts:122` emits `structuredData.url` without a trailing slash, and `scripts/rss.mjs:14,16,28` emits non-trailing-slash URLs.
   - **Impact:** Sitemap `<loc>` entries and JSON-LD `url` values point to URLs that Next.js 308-redirects to trailing-slash URLs, wasting crawl budget and fragmenting canonical signals.

### Minor Issues & Improvements (10)

3. **`SEO-CRAWL-002` (Minor, High Confidence): Dynamic Sitemap `lastModified` Uses Current Build/Request Date**
   - **Location:** `app/sitemap.ts:19`
   - **Evidence:** Static routes (`''`, `'blog'`, `'projects'`, `'tags'`) set `lastModified: new Date().toISOString().split('T')[0]`, and `/about` is omitted from the route list.
   - **Impact:** Search engines discount `lastmod` timestamps when static pages report a fresh date on every build without actual content changes.

4. **`SEO-CANON-001` (Minor, High Confidence): Static Root Canonical Inherited by Child Routes**
   - **Location:** `app/layout.tsx:38`, `app/seo.tsx:12`, `app/blog/[...slug]/page.tsx:50`, `app/tags/[tag]/page.tsx:22`
   - **Evidence:** `app/layout.tsx:38` sets `alternates: { canonical: './' }`. Child pages using `genPageMetadata` (`app/seo.tsx`) or `app/blog/[...slug]/page.tsx` do not override `alternates.canonical` (and `app/tags/[tag]/page.tsx:22` also sets `'./'`), causing Next.js Metadata API to resolve `./` against `metadataBase` (`https://tailwind-nextjs-starter-blog.vercel.app/`). Additionally, `contentlayer.config.ts:110` defines `canonicalUrl` on `Blog`, but `app/blog/[...slug]/page.tsx` ignores it.
   - **Impact:** Child pages inherit the root URL as their canonical, collapsing per-page canonical signals.

5. **`SEO-META-001` (Minor, Medium Confidence): Missing Route-Specific Metadata on 3 of 9 Public Templates**
   - **Location:** `app/page.tsx:1`, `app/blog/page/[page]/page.tsx:1`, `app/tags/[tag]/page/[page]/page.tsx:1`
   - **Evidence:** `app/page.tsx`, `app/blog/page/[page]/page.tsx`, and `app/tags/[tag]/page/[page]/page.tsx` do not export `metadata` or `generateMetadata`, inheriting the root layout's default title and description across paginated and home routes. (Additionally, `public/static/favicons/site.webmanifest:5` references `/android-chrome-96x96.png` instead of `/static/favicons/android-chrome-96x96.png`, causing a 404 for the manifest icon.)

6. **`SEO-OG-001` (Minor, High Confidence): `openGraph.url` Hardcoded to `'./'` and Relative `twitter.images`**
   - **Location:** `app/seo.tsx:19`, `app/blog/[...slug]/page.tsx:58`, `app/blog/[...slug]/page.tsx:65`
   - **Evidence:** `app/seo.tsx:19` and `app/blog/[...slug]/page.tsx:58` set `openGraph.url: './'`, and `app/blog/[...slug]/page.tsx:65` passes `images: imageList` (relative paths such as `/static/images/twitter-card.png`) to `twitter.images` instead of `ogImages`.

7. **`SEO-CONTENT-001` (Minor, High Confidence): Lorem Ipsum Placeholder Copy on Published `/about` Page**
   - **Location:** `data/authors/default.mdx:16`, `app/about/page.tsx:15`, `app/projects/page.tsx:15`
   - **Evidence:** `data/authors/default.mdx:16` contains verbatim `"Lorem ipsum dolor sit amet, consectetur adipiscing elit..."` rendered on `/about` (`app/about/page.tsx:15`), and `app/projects/page.tsx:15` ships template placeholder copy (`"Showcase your projects with a hero image (16 x 9)"`).

8. **`SEO-ONPAGE-001` (Minor, High Confidence): Desktop `<h1>` Hidden via `sm:hidden` and Heading Level Skips**
   - **Location:** `layouts/ListLayoutWithTags.tsx:76`, `layouts/ListLayoutWithTags.tsx:82`, `layouts/AuthorLayout.tsx:32`
   - **Evidence:** `layouts/ListLayoutWithTags.tsx:76` applies `sm:hidden` to `<h1>{title}</h1>`, hiding the primary `<h1>` on desktop viewports (`>=640px`) while rendering `<h3>` in the sidebar (`lines 82, 95`). `layouts/AuthorLayout.tsx:32` renders `<h3>{name}</h3>` directly after `<h1>About</h1>` (`line 18`), skipping `<h2>`.

9. **`SEO-SD-001` (Minor, High Confidence): `BlogPosting` JSON-LD Relative Image and Non-Trailing URL**
   - **Location:** `contentlayer.config.ts:121`, `contentlayer.config.ts:122`
   - **Evidence:** `structuredData.image` defaults to relative `siteMetadata.socialBanner` (`/static/images/twitter-card.png`) instead of an absolute HTTPS URL, and `structuredData.url` omits the trailing slash required by `next.config.js:69`.

10. **`SEO-MEDIA-001` (Minor, High Confidence, Improvement): Hero Banner Image Lacks `priority` / `fetchPriority="high"`**
    - **Location:** `layouts/PostBanner.tsx:34`
    - **Evidence:** `<Image src={displayImage} alt={title} fill className="object-cover" />` omits `priority` / `fetchPriority="high"`, defaulting the primary LCP hero visual to `loading="lazy"`.

11. **`FE-A11Y-001` (Minor, Medium Confidence, Improvement): Generic `alt="avatar"` Placeholders**
    - **Location:** `layouts/AuthorLayout.tsx:25`, `layouts/PostLayout.tsx:66`
    - **Evidence:** Both layouts render author avatar `<Image>` elements with `alt="avatar"` rather than the author's name (e.g., `alt={author.name}`). Additionally, `components/MobileNav.tsx:29` omits `aria-expanded={navShow}` on the mobile menu toggle button.

12. **`FE-PERF-001` (Minor, Medium Confidence, Improvement): Oversized Static Image Asset**
    - **Location:** `public/static/images/canada/mountains.jpg:1`
    - **Evidence:** Static image asset is 688 KB (> 512 KB threshold).

## Unverified & Blocked Checks

- **`SEO-INDEX-002` (UNVERIFIED, Major):** `data/siteMetadata.js:9` uses an `https://` origin (`https://tailwind-nextjs-starter-blog.vercel.app`) with no `localhost` fallback, but no app-level middleware or `vercel.json` in the repo enforces `X-Robots-Tag: noindex` on preview/staging hosts.
- **`SEO-B-001` (BLOCKED, Minor):** Live HTTP probe (`igc.py probe seo`) not run (no running local/staging server provided).
- **`SEO-B-002` (BLOCKED, Minor):** Browser DOM parity & CWV lab verification (`igc.py probe browser` / Lighthouse) not run.
- **`FE-PERF-002` (BLOCKED, Minor):** Core Web Vitals lab/CrUX field telemetry not available.

## Not Applicable (3) & Passed (19)

- **NOT APPLICABLE (3):** `SEO-I18N-001` (no `i18n_site` signal), `SEO-LOCAL-001` (no `local_business` signal), `SEO-MEDIA-002` (no `video_content` signal).
- **PASS (19):** `CONTENT-001`, `FE-A11Y-002`, `FE-HYDR-001`, `FE-ROUTE-001`, `FE-UX-002`, `SEO-AI-001`, `SEO-ARCH-001`, `SEO-CRAWL-001`, `SEO-CRAWL-003`, `SEO-CRAWL-004`, `SEO-CWV-001`, `SEO-EEAT-001`, `SEO-INDEX-001`, `SEO-LINK-001`, `SEO-MOB-001`, `SEO-NAV-001`, `SEO-REDIR-001`, `SEO-RENDER-001`, `SEO-SEC-001`.
