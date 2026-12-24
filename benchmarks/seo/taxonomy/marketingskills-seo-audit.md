# MarketingSkills SEO Audit: Taxonomy

**Target Repository:** `<isolated-seo-eval>/competitors-ms\taxonomy` (Next.js 13 App Router, Contentlayer, MDX, Tailwind CSS)
**Audit Mode:** Static source-code audit (no live deployment available)
**Framework:** MarketingSkills (`marketingskills-seo-audit` v2.3.1), following priority order: Crawlability & Indexation, Technical Foundations, On-Page Optimization, Content Quality, Structured Data, Authority & Links.

---

## Executive Summary

Taxonomy (`tx.shadcn.com`) has clean App Router architecture, static generation (`generateStaticParams`), self-hosted fonts, and readable URL slugs. However, it is a demo/template codebase with severe indexation, metadata, and content-quality gaps that would prevent organic search performance if deployed as-is.

### Severity Counts

| Severity | Count |
|---|---|
| Critical | 3 |
| High | 7 |
| Medium | 7 |
| Low | 4 |
| **Total** | **21** |

### Top 5 Priority Issues

1. **No XML sitemap and incomplete `robots.ts`:** No `app/sitemap.ts` (or `public/sitemap.xml`) exists, and `app/robots.ts` omits both a `sitemap:` reference and `disallow` rules for private/API routes.
2. **Severe duplicate placeholder content across 7 indexable pages:** All 4 blog posts, both guides, and `content/docs/documentation/style-guide.mdx` contain the exact same copied Tailwind Typography sample text, including irrelevant filler tables and code examples.
3. **Missing canonical tags and `metadataBase`:** Zero pages define `alternates.canonical`, and `app/layout.tsx` omits `metadataBase`, risking duplicate-URL issues across protocols, hosts, and query parameters.
4. **Private/auth routes are indexable and generate parameterized redirects:** `/login`, `/register`, `/dashboard/*`, and `/editor/*` lack `robots: { index: false, follow: false }`, and `middleware.ts` redirects unauthenticated users to `/login?from=<encoded>`.
5. **Broken and misdirected internal links:** `content/docs/index.mdx` links to a non-existent `/docs/documentation/contentlayer` page, and `content/docs/documentation/index.mdx` sends both "Code Blocks" and "Style Guide" cards to `/docs/documentation/components`.

### Runtime / Live-Check Limitations (Unverified)

Because no live deployed URL is available (DB, NextAuth, and Stripe are unconfigured), the following checks from the MarketingSkills framework **could not run** and are marked **UNVERIFIED / Not Measured**:

- Live HTTP status codes, sitemap sampling (4xx/5xx/redirect chains), and `robots.txt` serving
- Core Web Vitals field and lab data (LCP, INP, CLS, TTFB via PageSpeed Insights / Lighthouse)
- Google Search Console coverage, index status (`site:domain.com`), CTR, and query rankings (positions 8 to 20)
- Bing Webmaster Tools indexation status
- Back-button hijacking browser test and rendered mobile viewport / tap-target audit
- Live SSL certificate, HTTP-to-HTTPS redirect enforcement, and mixed-content checks
- Rendered DOM verification of JSON-LD via Rich Results Test / Schema Markup Validator (source inspection confirmed zero JSON-LD templates exist in code)
- Backlink profile, referring domains, and external brand authority

---

## Findings by Severity

### Critical

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| C1 | Crawlability | Missing XML sitemap and sitemap directive | `app/robots.ts:3-10` (and absent `app/sitemap.ts`) | Only `app/robots.ts` exists (`allow: "/"`). Searching the repo for `sitemap` returns zero matches. No `app/sitemap.ts` or `public/sitemap.xml` is present. | Create `app/sitemap.ts` returning canonical URLs for `/`, `/pricing`, `/blog`, `/guides`, `/docs`, and all published Contentlayer `Post`, `Guide`, `Doc` (excluding `in-progress`), and `Page` entries. Add `sitemap: `${siteConfig.url}/sitemap.xml`` to `app/robots.ts`. |
| C2 | Content Quality | Duplicate placeholder content on 7 indexable pages | `content/blog/deploying-next-apps.mdx:10-219`, `content/blog/dynamic-routing-static-regeneration.mdx:10-219`, `content/blog/preview-mode-headless-cms.mdx:10-219`, `content/blog/server-client-components.mdx:10-219`, `content/guides/build-blog-using-contentlayer-mdx.mdx:12-222`, `content/guides/using-next-auth-next-13.mdx:12-222`, `content/docs/documentation/style-guide.mdx:12-216` | All 7 pages reuse identical Tailwind Typography demo copy (same headings, "Garlic bread with cheese" HTML snippet, wrestler table, and `tailwind.config.js` example). All 4 blog posts default to `published: true` via `contentlayer.config.js:84-86`. | Replace each post and guide with original, intent-matched content covering its actual title and topic, or mark unpublished/demo pages with `published: false` or `robots: { index: false, follow: false }` until real content is ready. |
| C3 | Indexation | Missing canonical URLs and `metadataBase` | `app/layout.tsx:27-71`, `app/(marketing)/blog/[...slug]/page.tsx:49-75`, `app/(docs)/docs/[[...slug]]/page.tsx:50-73`, `app/(docs)/guides/[...slug]/page.tsx:52-75`, `app/(marketing)/[...slug]/page.tsx:46-68` | Repo-wide search for `canonical`, `alternates`, and `metadataBase` returns zero matches. Every route lacks self-referencing canonical tags. | Set `metadataBase: new URL(siteConfig.url)` in `app/layout.tsx`. Add `alternates: { canonical: "/" }` on the homepage, explicit `alternates: { canonical: "/pricing" }` / `"/blog"` / `"/guides"`, and `alternates: { canonical: doc.slug }` (or `post.slug` / `guide.slug` / `page.slug`) inside each `generateMetadata`. |

### High

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| H1 | Indexation / Crawl Budget | Private/auth routes lack `noindex` and `robots.txt` blocks; middleware creates `?from=` URLs | `app/robots.ts:3-10`, `app/(auth)/login/page.tsx:9-12`, `app/(auth)/register/page.tsx:8-11`, `app/(dashboard)/dashboard/page.tsx:12-14`, `app/(dashboard)/dashboard/billing/page.tsx:20-23`, `app/(dashboard)/dashboard/settings/page.tsx:9-12`, `app/(editor)/editor/[postId]/page.tsx:1-45`, `middleware.ts:27-29` | `robots.ts` allows `/` for all user agents with no `disallow`. None of the auth, dashboard, or editor pages set `robots: { index: false, follow: false }`. `middleware.ts` redirects unauthenticated requests to `/login?from=<encoded>`, generating crawlable parameterized URLs. | Add `disallow: ["/dashboard/", "/editor/", "/api/"]` in `app/robots.ts`. Add `robots: { index: false, follow: false }` to metadata on `/login`, `/register`, `/dashboard/*`, and `/editor/*` pages (or their layouts). |
| H2 | Internal Linking | Broken doc link and misdirected card links | `content/docs/index.mdx:8`, `content/docs/documentation/index.mdx:32-49` | `content/docs/index.mdx:8` links to `/docs/documentation/contentlayer`, which has no matching MDX file. In `content/docs/documentation/index.mdx`, "Contentlayer", "Components", "Code Blocks", and "Style Guide" cards link to `/docs/documentation` or `/docs/documentation/components` instead of their real routes. | Remove or create `/docs/documentation/contentlayer`. Update "Code Blocks" card `href` to `/docs/documentation/code-blocks` and "Style Guide" card `href` to `/docs/documentation/style-guide`. |
| H3 | On-Page (Headings) | Missing `<h1>` on `/pricing` page | `app/(marketing)/pricing/page.tsx:15-17`, `app/(marketing)/pricing/page.tsx:46` | The main page title "Simple, transparent pricing" is rendered as `<h2>`, and the page contains no `<h1>`. The price `$19` uses `<h4>` purely for visual size, skipping `<h3>` level context. | Change the primary heading on line 15 to `<h1>` and render `$19` as a styled `<p>` or `<span>` rather than `<h4>`. |
| H4 | Content Quality / E-E-A-T | Placeholder Lorem ipsum on Privacy and Terms pages | `content/pages/privacy.mdx:1-22`, `content/pages/terms.mdx:1-30` | Both legal pages contain Latin Lorem ipsum copy (e.g., `Lorem ipsumMagna fermentum...` typo on `terms.mdx:5`). This undermines E-E-A-T trustworthiness signals. | Replace both files with real, accurate privacy policy and terms of service copy, including real business/contact details and effective dates. |
| H5 | Structured Data | Zero JSON-LD structured data in repository | Repo-wide (`app/**`, `components/**`) | Searching all `.ts`, `.tsx`, `.js`, `.mjs`, and `.mdx` files for `ld+json` or `json-ld` returns zero matches. No `WebSite`, `Organization`, `Article`/`BlogPosting`, `TechArticle`, or `BreadcrumbList` schema is emitted. | Add safe, static/SSR JSON-LD `<script type="application/ld+json">` for `Organization`/`WebSite` on the homepage, `BlogPosting` on `blog/[...slug]/page.tsx` (with `headline`, `datePublished`, `author`, `image`), and `TechArticle` / `BreadcrumbList` on docs and guides. |
| H6 | On-Page (Metadata) | Missing descriptions on `/pricing` and `/blog`; generic homepage title and description | `app/layout.tsx:28-32`, `config/site.ts:4-6`, `app/(marketing)/page.tsx:1-226`, `app/(marketing)/pricing/page.tsx:7-9`, `app/(marketing)/blog/page.tsx:8-10` | `app/(marketing)/page.tsx` exports no `metadata`, inheriting title `"Taxonomy"` and a generic tech-stack description. Both `/pricing` and `/blog` omit `description` entirely, falling back to the root layout description (duplicate meta descriptions across 3 key routes). | Export unique, keyword-aligned `title` and `description` (150 to 160 chars) on `app/(marketing)/page.tsx`, `/pricing`, and `/blog`. For example, `/pricing`: title `Taxonomy Pricing: Free and Pro Plans`, description explaining the `$19`/month Pro plan and demo status. |
| H7 | Technical / Security | Missing security headers (including HSTS) in Next.js config | `next.config.mjs:6-15` | `next.config.mjs` defines no `headers()` function for `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, or `X-Frame-Options`. | Add an `async headers()` function in `next.config.mjs` setting HSTS (`max-age=63072000; includeSubDomains; preload`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and appropriate framing protection. |

### Medium

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| M1 | Indexation / Thin Content | Indexable `in-progress` doc stub and disabled cards linking to `#` or missing slugs | `content/docs/in-progress.mdx:1-10`, `content/docs/index.mdx:28,36,44`, `components/mdx-card.tsx:31-35` | `content/docs/in-progress.mdx` has only a callout saying "This page is in progress." and is statically generated as an indexable route. Disabled `<Card>` components still render `<Link href="#">` and pass non-existent paths (`/docs/marketing`, `/docs/app`, `/docs/blog`). | Exclude `in-progress` from `generateStaticParams()` or add `robots: { index: false, follow: false }` when `doc.slug === "/docs/in-progress"`. In `components/mdx-card.tsx`, omit the `<Link>` wrapper completely when `disabled` is true. |
| M2 | On-Page (Images) | Generic `alt="Image"` text and unoptimized `<img>` override in MDX | `content/blog/deploying-next-apps.mdx:70-75` (and all 6 duplicated MDX files), `components/mdx-components.tsx:96-103` | Inline MDX `<Image>` uses `alt="Image"` instead of descriptive alt text. `components/mdx-components.tsx:96-103` maps markdown `img` elements to plain `<img>` instead of `next/image`, bypassing automatic sizing, WebP/AVIF optimization, and lazy loading. | Write descriptive, context-specific `alt` text on every image. Update the `img` MDX component mapping to render `next/image` (with width/height or responsive wrapper) when dimensions or static imports are available. |
| M3 | Site Architecture / Internal Linking | Weak footer and nav internal linking; `/guides` isolated from marketing site | `components/site-footer.tsx:10-55`, `config/marketing.ts:3-22`, `config/docs.ts:9-12`, `app/(auth)/register/page.tsx:38-49` | `SiteFooter` contains only external links (Twitter, Vercel, Popsy, GitHub) and zero internal links. `/privacy` and `/terms` are only linked from `/register`. `/guides` is only linked from the docs header nav (`config/docs.ts:9-12`), not from the marketing header or footer. | Add internal links in `SiteFooter` to `/pricing`, `/blog`, `/docs`, `/guides`, `/privacy`, and `/terms`. Consider adding `Guides` to `config/marketing.ts` or linking it prominently from `/docs` and `/blog`. |
| M4 | Internal Linking (Anchor Text) | Generic `sr-only` anchor text on cards | `app/(marketing)/blog/page.tsx:57-59`, `app/(docs)/guides/page.tsx:50-52`, `components/mdx-card.tsx:31-35` | Card overlay links use generic screen-reader-only anchor text (`"View Article"` and `"View"`) instead of descriptive destination titles. | Include the post/guide title in the link label (e.g., `Read ${post.title}` or wrap the heading text inside the link) for clearer anchor-text relevance and accessibility. |
| M5 | On-Page / Social & Freshness | Missing `openGraph.images` on root layout, no `publishedTime`/`modifiedTime`, no `dateModified` schema field | `app/layout.tsx:51-58`, `app/(marketing)/blog/[...slug]/page.tsx:56-68`, `app/(docs)/guides/[...slug]/page.tsx:56-68`, `contentlayer.config.js:67-99` | Root `openGraph` omits `images` (though `twitter.images` sets `${siteConfig.url}/og.jpg`). Blog/guide `openGraph` sets `type: "article"` without `publishedTime`, `modifiedTime`, or `authors`. Contentlayer `Post` and `Guide` schemas lack an optional `updated`/`dateModified` field for substantive updates. | Add explicit `images` to root `openGraph` metadata (or rely consistently on `app/opengraph-image.jpg`). Add `publishedTime: post.date` (and optional `modifiedTime` when substantively updated, never date-only bumps) to `openGraph` on blog posts and guides. |
| M6 | Technical SEO | Missing custom root `app/not-found.tsx` | `app/` (only `app/(editor)/editor/[postId]/not-found.tsx` exists) | There is no root `app/not-found.tsx` providing helpful navigation back to key pages (`/`, `/docs`, `/blog`) on 404 responses. | Add `app/not-found.tsx` with clear 404 messaging and internal links to the homepage, documentation, and blog. |
| M7 | Content Quality / E-E-A-T | No internal author profile pages | `content/authors/shadcn.mdx:1-5`, `app/(marketing)/blog/[...slug]/page.tsx:120-124` | Author frontmatter (`shadcn.mdx`) has no `description` bio and no internal author page route; blog posts only link the author directly to Twitter. | Add a short bio/credentials field to `content/authors/*.mdx` and create an internal `/authors/[slug]` (or `/blog/authors/[slug]`) page linked from post bylines to reinforce E-E-A-T signals. |

### Low

| ID | Category | Title | File:Line | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| L1 | On-Page (Copy/Titles) | Typos in guide title and docs copy | `content/guides/using-next-auth-next-13.mdx:2`, `content/docs/documentation/index.mdx:19`, `content/docs/documentation/components.mdx:114` | Title reads `Using NextAuth.js with Next.13` (missing `js`). Docs pages misspell `Markdown` as `Mardown`. | Fix title to `Using NextAuth.js with Next.js 13` and correct `Mardown` to `Markdown`. |
| L2 | Speed / Caching | No `Cache-Control` header on dynamic OG image route | `app/api/og/route.tsx:31-141` | `ImageResponse` is returned without an explicit `Cache-Control` header for immutable/long-lived social preview images. | Add `headers: { "Cache-Control": "public, immutable, no-transform, max-age=31536000" }` to the `ImageResponse` options (or an appropriate TTL if dynamic content changes). |
| L3 | Assets / Maintenance | Duplicate OG image files | `public/og.jpg` (112.1 KB), `app/opengraph-image.jpg` (112.1 KB) | Identical-size static OG image exists in both `public/og.jpg` and Next.js's `app/opengraph-image.jpg` convention. | Consolidate on one source of truth (`app/opengraph-image.jpg` or `public/og.jpg`) so social previews stay consistent when updated. |
| L4 | Speed / Fonts | `localFont` omits explicit `display: "swap"` | `app/layout.tsx:16-20` | `CalSans-SemiBold.woff2` uses `localFont` without specifying `display: "swap"` to guarantee immediate fallback text rendering during font load. | Add `display: "swap"` to both `localFont(...)` and `FontSans(...)` configs. |

---

## Checks That Passed (Static Evidence)

- **HTML language attribute:** `<html lang="en">` is declared in `app/layout.tsx:76`.
- **Server-side / static rendering:** Marketing, blog, docs, and guide dynamic routes implement `generateStaticParams()` for static HTML output (`app/(marketing)/blog/[...slug]/page.tsx:78-84`, `app/(docs)/docs/[[...slug]]/page.tsx:75-81`, `app/(docs)/guides/[...slug]/page.tsx:77-83`, `app/(marketing)/[...slug]/page.tsx:70-76`).
- **Title templating:** Root layout defines `title: { default: siteConfig.name, template: "%s | ${siteConfig.name}" }` (`app/layout.tsx:28-31`), and dynamic routes populate page-specific titles via `generateMetadata`.
- **Robots file exists and does not block public site:** `app/robots.ts:3-10` is present and allows crawling of public marketing/blog/docs pages (though it needs a sitemap reference and private-route exclusions; see C1, H1).
- **Dynamic OG image generation:** `app/api/og/route.tsx` generates dynamic 1200x630 Open Graph images per blog post, doc, guide, and page on the Edge runtime.
- **Favicons and web manifest:** `favicon.ico`, `favicon-16x16.png`, `apple-touch-icon.png`, and `public/site.webmanifest` are wired up in `app/layout.tsx:64-70`.
- **Clean URL structure:** All public routes use lowercase, hyphen-separated, readable slugs (`/pricing`, `/blog`, `/blog/deploying-next-apps`, `/docs/documentation/code-blocks`, `/guides/using-next-auth-next-13`).
- **Responsive layout:** Layouts and navigation use Tailwind responsive breakpoints and a mobile menu toggle (`components/main-nav.tsx:48-57`).
- **Self-hosted fonts:** Uses `next/font/google` (`Inter`) and `next/font/local` (`CalSans-SemiBold.woff2`) rather than external blocking `<link>` font requests (`app/layout.tsx:1-20`).
- **Image optimization on primary listings/heroes:** `next/image` is used with explicit `width`, `height`, and `priority` on above-the-fold blog listing thumbnails and blog post hero images (`app/(marketing)/blog/page.tsx:39-47`, `app/(marketing)/blog/[...slug]/page.tsx:148-156`).
- **Reasonable image file sizes:** Assets under `public/images/` range from 24.3 KB to 87.7 KB (`hero.png` 59.7 KB, blog thumbnails 67.4 KB to 87.7 KB).
- **Build-time syntax highlighting:** `shiki` + `rehype-pretty-code` runs at build time (`contentlayer.config.js:145-166`), avoiding client-side JS overhead for code blocks.
- **Analytics integration:** `@vercel/analytics` is installed and mounted via `components/analytics.tsx:1-7`.
- **React Strict Mode:** Enabled in `next.config.mjs:7`.
- **Heading hierarchy on blog, docs, and guides:** Post, doc, and guide templates render a single semantic `<h1>` followed by MDX content headings (`app/(marketing)/blog/[...slug]/page.tsx:111-113`, `components/page-header.tsx:17-19`).

---

## Prioritized Action Plan

1. **Critical fixes (indexation & content blockers):**
   - Add `app/sitemap.ts` and wire `sitemap:` into `app/robots.ts` (C1).
   - Set `metadataBase` in `app/layout.tsx` and self-referencing `alternates.canonical` on all public routes (C3).
   - Replace duplicate placeholder copy across the 7 MDX pages or unpublish/noindex demo content (C2).
2. **High-impact improvements:**
   - Add `noindex` and `robots.ts` disallow rules for `/login`, `/register`, `/dashboard/*`, `/editor/*`, and `/api/` (H1).
   - Fix broken/misdirected internal doc links (H2).
   - Fix `/pricing` `<h1>` heading (H3) and add unique descriptions to `/`, `/pricing`, and `/blog` (H6).
   - Add JSON-LD structured data (`WebSite`, `Organization`, `BlogPosting`, `TechArticle`) (H5).
   - Replace Lorem ipsum legal pages (H4) and add security headers in `next.config.mjs` (H7).
3. **Quick wins:**
   - Fix typos (`Next.13`, `Mardown`) (L1).
   - Add `Cache-Control` to `app/api/og/route.tsx` (L2), consolidate duplicate OG image (L3), and add `display: "swap"` (L4).
   - Disable anchor rendering on disabled `MdxCard` components and exclude/noindex `in-progress.mdx` (M1).
   - Improve internal footer/nav linking (M3) and card anchor text (M4).
4. **Long-term recommendations:**
   - Add internal author profile pages with bios/credentials (M7).
   - Once deployed to production, re-run this audit with live PageSpeed Insights / Lighthouse CWV data, Search Console coverage/CTR reports, and Screaming Frog crawl verification.
