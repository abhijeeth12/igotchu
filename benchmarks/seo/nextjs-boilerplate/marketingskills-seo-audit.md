# MarketingSkills SEO Audit: `nextjs-boilerplate`

- **Audit Framework**: `marketingskills-seo-audit` v2.3.1 (references: `technical-seo.md`, `on-page-and-content.md`, `title-tags.md`, `international-seo.md`)
- **Target Repository**: `<isolated-seo-eval>/competitors-ms\nextjs-boilerplate`
- **Next.js Version**: `16.5.0` (App Router) with `next-intl` `4.13.4` (`locales: ['en', 'fr']`, `defaultLocale: 'en'`, `localePrefix: 'as-needed'`)
- **Audit Type**: Static source-code audit (no files modified)

---

## Executive Summary

Overall SEO health is **Poor (Needs Significant Work Before Production Launch)**. While the repository has solid framework foundations (App Router SSR/SSG, `next/image`, dynamic `generateMetadata`, valid `<html lang>`, `robots.ts`, `sitemap.ts`, and basic security headers), it contains multiple high-impact technical, international SEO, and on-page defects. Notably, the homepage markets `"SEO optimization (metadata, JSON-LD, Open Graph tags)"`, yet neither JSON-LD nor Open Graph/Twitter tags nor canonical URLs exist anywhere in `src/`.

**Counts by Severity**:
- **Critical**: 3
- **High**: 6
- **Medium**: 8
- **Low**: 5
- **Total Findings**: 22

**Top 5 Priority Issues**:
1. **Broken multilingual XML sitemap** (`src/app/sitemap.ts:14-24`): omits self-referencing `<xhtml:link>` for `en`, omits `x-default`, omits `/fr/...` `<url>` entries, and stamps `lastModified: new Date()` on every request.
2. **Missing canonical tags and `metadataBase`** across all routes (`src/app/[locale]/layout.tsx`, all `page.tsx` files).
3. **Partial translation on `/fr` homepage** (`src/app/[locale]/(marketing)/page.tsx:31-131`): main body copy is hardcoded in English while UI chrome and metadata are French.
4. **Duplicate and conflicting heading hierarchy** (`src/templates/BaseTemplate.tsx:16-17`, `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:43`): every page shares the same `<h1>Nextjs Starter</h1>`, and `/portfolio/[slug]` renders two `<h1>` elements.
5. **Thin/duplicate portfolio pages and placeholder metadata** (`src/locales/en.json:37-53`, `src/locales/fr.json:37-53`): all six `/portfolio/[0-5]` pages share identical body copy and placeholder titles/descriptions.

### Scope & Unverified Runtime Checks

Because no live deployment URL, database, or Clerk credentials were configured, the following checks from the MarketingSkills framework **could not be executed** and are honestly marked **Unavailable / Unverified**:
- Live crawl and HTTP status sampling of sitemap URLs (200/301/404/5xx verification, redirect chains/loops).
- Google Search Console coverage, index status (`site:`), query/CTR data, and Core Web Vitals field data.
- Core Web Vitals lab metrics (LCP, INP, CLS, TTFB) via PageSpeed Insights or headless Lighthouse.
- Live mobile rendering checks (actual tap target sizing, horizontal overflow, rendered viewport).
- HTTPS certificate validity, mixed content, HTTP-to-HTTPS redirects, and back-button hijacking runtime tests.
- Runtime verification of JS-injected JSON-LD schema (static source contains zero `application/ld+json`, and no third-party schema plugin is installed in `package.json`, though runtime DOM inspection was not run).
- Arcjet bot protection runtime behavior against search and AI crawlers when `ARCJET_KEY` is set.
- Authoritative/backlink profile, Search Console CTR baseline, and competitive SERP analysis.

---

## Findings by Severity / Priority

Priority order follows MarketingSkills: (1) Crawlability & Indexation, (2) Technical Foundations, (3) On-Page Optimization, (4) Content Quality, (5) Authority & Links.

### Critical

| # | Category | Title | Location | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| 1 | Crawlability / i18n | Sitemap omits self-referencing hreflang, `x-default`, and `/fr` `<url>` entries | `src/app/sitemap.ts:14-24` | `.filter((locale) => locale !== routing.defaultLocale)` strips `en` from `alternates.languages`. Per Next.js docs (and `international-seo.md`), `alternates.languages` does **not** auto-include the `<loc>` URL's own language. `x-default` is absent, and only default-locale URLs are returned as `<url>` entries. | Emit a `<url>` entry for every locale variant (including `/fr/...`). On each entry, include **all** locales (`en`, `fr`) plus `x-default` pointing to the chosen fallback URL with absolute URLs. |
| 2 | Indexation / Canonicalization | Missing canonical URLs and `metadataBase` on all pages | `src/app/[locale]/layout.tsx:9-32` (and all `src/app/[locale]/**/page.tsx`) | Search across `src/` found zero occurrences of `canonical` or `metadataBase` (only `sitemap.ts:17` uses `alternates`). Pages lack self-referencing canonicals, risking duplicate-URL consolidation across query parameters, trailing-slash variants, and locales. | Set `metadataBase: new URL(getBaseUrl())` in `src/app/[locale]/layout.tsx`, and return `alternates: { canonical: getI18nPath(route, locale), languages: { ... } }` in every indexable page's `generateMetadata`. |
| 3 | International SEO / Content | Partial translation: `/fr` homepage renders English main content | `src/app/[locale]/(marketing)/page.tsx:31-131` | Only `zap_emoji_label` and `sponsors_title` call `t(...)`. The headline (`Boilerplate Code for Your Next.js Project with Tailwind CSS`), intro paragraph, all 18 feature bullets, and sponsor blurb are hardcoded in English even on `/fr`. Google uses visible content (not `<html lang>`) to detect page language. | Move all homepage copy into `src/locales/en.json` and `src/locales/fr.json` and render it via `getTranslations({ locale, namespace: 'Index' })` so `/fr` contains genuinely translated main content. |

### High

| # | Category | Title | Location | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| 4 | On-Page / Headings | Global duplicate `<h1>` in `BaseTemplate` and multiple `<h1>` on portfolio detail pages | `src/templates/BaseTemplate.tsx:16-17`; `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:43` | `BaseTemplate` renders `<h1>{AppConfig.name}</h1>` (`Nextjs Starter`) and `<h2>{t('description')}</h2>` in `<header>` on every page. Every marketing page shares the same non-descriptive H1, and `/portfolio/[slug]` adds a second `<h1>` inside `<main>`. | Change the header brand title and tagline in `BaseTemplate` to non-heading elements (`<Link>`/`<span>` and `<p>`). Add one unique, keyword-aligned `<h1>` per page inside `<main>`. |
| 5 | Content Quality | Duplicate and thin content across all 6 portfolio detail pages | `src/locales/en.json:47-53`; `src/locales/fr.json:47-53`; `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:41-44` | All routes `/portfolio/0` through `/portfolio/5` (in both `en` and `fr`) render the exact same single paragraph (`t('content')`, 41 words in English) with only the number changed. | Replace placeholder items with distinct project records containing unique titles, descriptions, headings, case-study details, and descriptive slugs. |
| 6 | Technical SEO / Social & Rich Snippets | Missing Open Graph, Twitter Card, and JSON-LD structured data (contradicts homepage claim) | `src/app/[locale]/(marketing)/page.tsx:121`; entire `src/` directory | Line 121 advertises `SEO optimization (metadata, JSON-LD, Open Graph tags)`, yet regex search across `src/` found zero `openGraph`, `twitter`, or `application/ld+json` definitions (other than the `@Ixartz on Twitter` link). | Add `openGraph` and `twitter` metadata (using `public/assets/images/nextjs-starter-banner.png` or page-specific images) in `layout.tsx` / `generateMetadata`. Add relevant JSON-LD (`WebSite` / `Organization` / `SoftwareApplication` or `CreativeWork`) rendered server-side via `<script type="application/ld+json">` and remove or fulfill the homepage claim. |
| 7 | Crawlability / Security | `robots.ts` misses localized `/fr/dashboard`, auth routes, and `/api/` | `src/app/robots.ts:6-10` | `disallow: '/dashboard'` does not match `/fr/dashboard`, `/sign-in`, `/sign-up`, `/fr/sign-in`, `/fr/sign-up`, or `/api/`. | Update `disallow` to an array covering `['/dashboard', '/*/dashboard', '/sign-in', '/*/sign-in', '/sign-up', '/*/sign-up', '/api/']`. Also add `robots: { index: false, follow: false }` metadata on auth/dashboard routes (without blocking crawlers from seeing `noindex` if you prefer `noindex` over `robots.txt` disallow). |
| 8 | Technical SEO / URL Consistency | Trailing slash inconsistency across internal links and sitemap | `src/app/[locale]/(marketing)/layout.tsx:28-64`; `src/app/[locale]/(auth)/dashboard/layout.tsx:39-47`; `src/app/sitemap.ts:8-11`; `src/app/[locale]/(marketing)/portfolio/page.tsx:38`; `src/components/DemoBanner.tsx:5` | Primary nav links use trailing slashes (`/about/`, `/counter/`, `/portfolio/`, `/sign-in/`, `/sign-up/`, `/dashboard/`), while `sitemap.ts`, `portfolio/page.tsx` (`/portfolio/${i}`), and `DemoBanner.tsx` (`/sign-up`) omit them. `next.config.ts` does not set `trailingSlash`. | Standardize on one format (recommended: no trailing slash, matching Next.js default) across all `<Link>` components, `sitemap.ts`, canonicals, and hreflang annotations. |
| 9 | Technical SEO / Base URL | `getBaseUrl()` silently falls back to `http://localhost:3000` | `src/utils/Helpers.ts:8-14`; `src/libs/Env.ts:11` | `NEXT_PUBLIC_APP_URL` is `.optional()` in `Env.ts`. If omitted in production, `robots.ts` and `sitemap.ts` emit `http://localhost:3000` URLs. | Validate `NEXT_PUBLIC_APP_URL` as a required HTTPS URL in production builds (or throw when `NODE_ENV === 'production'` and it is missing/localhost). |

### Medium

| # | Category | Title | Location | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| 10 | On-Page / Titles & Meta | Placeholder, overly short, or generic titles and meta descriptions | `src/locales/en.json:15-52`; `src/locales/fr.json:15-52` | Examples: `About` title is `"About"` (5 chars), description is `"About page description"` (22 chars); `Counter` description is `"An example of DB operation"` (26 chars); `Portfolio` description is `"Welcome to my portfolio page!"` (29 chars); `PortfolioSlug` description is `"Portfolio {slug} description"` (24 chars); `Index` title is `"Next.js Boilerplate Presentation"` (32 chars, generic `"Presentation"`), description has `"Next js"` typo (122 chars); French `About` title is `"A propos"` (missing accent `À`). | Rewrite all titles to 50-60 chars (`[Primary query] + [value] \| [Brand]`) and descriptions to 150-160 chars with clear value propositions and CTAs. Fix `"Next js"` to `"Next.js"` and `"A propos"` to `"À propos"`. |
| 11 | Crawlability / Freshness | Sitemap uses `lastModified: new Date()` on every request | `src/app/sitemap.ts:16` | Every URL gets the current timestamp regardless of whether content changed. Per `on-page-and-content.md`, rebuild/redeploy date bumps do not reflect substantive edits and erode trust in `lastmod`. | Omit `lastModified` for static pages without a real edit timestamp, or derive it from real content/git modification dates tied to substantive edits. |
| 12 | International SEO / URLs | `localePrefix: 'as-needed'` instead of explicit prefix on default locale | `src/utils/AppConfig.ts:6` | `as-needed` serves English at `/` (unprefixed) and French at `/fr/`. Per `international-seo.md`, `localePrefix: 'always'` with `/` handling `x-default` is preferred for clarity across frameworks. | Either switch to `localePrefix: 'always'` (if acceptable for site architecture) or keep `as-needed` with strict, consistent self-canonicals, reciprocal hreflang, and `x-default` on every page and sitemap entry. |
| 13 | International SEO / Bing | No `<meta http-equiv="content-language">` supplementary signal | `src/app/[locale]/layout.tsx:56-57` | `<html lang={locale}>` is set correctly, but Bing treats hreflang as a weak signal and also looks at `content-language`. | Optionally add `other: { 'content-language': locale }` in `generateMetadata` (or an HTTP `Content-Language` header in `next.config.ts`) to reinforce locale targeting for Bing. |
| 14 | Technical SEO / URL Structure | Non-descriptive numeric URL slugs for portfolio items | `src/app/sitemap.ts:11`; `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:13-16` | Routes are `/portfolio/0` through `/portfolio/5`, providing no keyword relevance or readability. | Use descriptive lowercase hyphenated slugs (e.g., `/portfolio/corporate-event-branding`) mapped to real content records. |
| 15 | Authority / Link Attributes | Paid/sponsored outbound links lack `rel="sponsored"` or `rel="nofollow"` | `src/components/Sponsors.tsx:18-100`; `src/app/[locale]/(marketing)/page.tsx:62-119` | Sponsor links carry `utm_medium=sponsorship` and `utm_medium=paid-community`, indicating paid/sponsored placements, but contain no `rel` attribute. | Add `rel="sponsored noopener"` (or `rel="nofollow"`) to paid/sponsor outbound links across `Sponsors.tsx` and the homepage feature list. |
| 16 | Technical SEO / Error Handling | No custom localized `not-found.tsx` page | `src/app/` (missing `not-found.tsx` / `[locale]/not-found.tsx`) | Only `src/app/global-error.tsx` exists. Broken URLs render the generic unbranded Next.js 404 without navigation links to recover users/crawlers. | Add `src/app/[locale]/not-found.tsx` with proper localized copy, HTTP 404 behavior, and links back to key marketing pages. |
| 17 | Technical SEO / Crawl Access | Arcjet bot protection may block non-search AI/utility crawlers when enabled | `src/proxy.ts:21-32` | `detectBot` runs in `LIVE` mode allowing only `CATEGORY:SEARCH_ENGINE`, `CATEGORY:PREVIEW`, and `CATEGORY:MONITOR`. If AI search crawlers fall outside `CATEGORY:SEARCH_ENGINE`, they receive `403 Forbidden` when `ARCJET_KEY` is set. | Confirm Arcjet's current bot category mappings for desired AI search crawlers (e.g., ChatGPT/Perplexity/Claude search bots) and explicitly allow intended crawlers while blocking abusive scrapers. |

### Low

| # | Category | Title | Location | Evidence | Concrete Fix |
|---|---|---|---|---|---|
| 18 | Technical SEO / Security | Missing HSTS (`Strict-Transport-Security`) header | `next.config.ts:25-44` | Security headers set `X-Content-Type-Options`, `Referrer-Policy`, and `X-Frame-Options`, but omit `Strict-Transport-Security` (bonus in `technical-seo.md`). | Add `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload` on production HTTPS deployments (via `next.config.ts` or edge/CDN config). |
| 19 | On-Page / Performance | Unoptimized/large static image files in `public/assets/images/` | `public/assets/images/nexconn-logo.jpg` (102.2 KB); `public/assets/images/nextjs-starter-banner.png` (263.4 KB) | `nexconn-logo.jpg` is relatively large for a 220px-wide logo slot (`Sponsors.tsx:96`). `nextjs-starter-banner.png` is 263.4 KB (unused in `src/`). | Compress and convert raster logos to optimized SVG/WebP/PNG sized for their rendered dimensions. Note: `next/image` handles runtime optimization. |
| 20 | On-Page / Content & E-E-A-T | Missing trust pages (Privacy Policy, Terms of Service, Contact) and boilerplate demo chrome | `src/components/DemoBanner.tsx:3-7`; `src/components/DemoBadge.tsx:1-10`; `src/app/[locale]/(marketing)/` | Boilerplate renders persistent `DemoBanner` and fixed `DemoBadge` on all pages and has no `/privacy`, `/terms`, or `/contact` pages. Expected for a starter template, but must be resolved before production launch. | Remove `DemoBanner` and `DemoBadge` in production sites and add Privacy Policy, Terms of Service, and Contact pages linked from the footer. |
| 21 | On-Page / HTML Semantics | Header logo/title link missing; secondary `<nav>` lacks `aria-label`; sponsor grid uses `<table>` | `src/templates/BaseTemplate.tsx:15-28`; `src/components/Sponsors.tsx:14` | The right-side `<nav>` has no `aria-label` (unlike left `<nav>`), header title is not a link to `/`, and `Sponsors.tsx` uses a layout `<table>` instead of CSS Grid/Flexbox. | Wrap brand name in `<Link href="/">`, add `aria-label` to the secondary `<nav>`, and replace `<table>` in `Sponsors.tsx` with a responsive CSS grid. |
| 22 | On-Page / Copy & i18n | Minor grammar/clarity issues in marketing copy | `src/locales/en.json:43`; `src/app/[locale]/(marketing)/page.tsx:86` | `en.json:43` reads `"I'm to showcase my expertise"` (missing word `"here"` or `"aiming"`). Homepage line 86 claims `ESLint, Prettier` while `package.json` uses `oxlint` and `oxfmt` (`ultracite`). | Proofread copy and keep feature descriptions accurate to the actual stack. |

---

## Title Tag Audit Table (`en` Locale)

Per `title-tags.md`, proposed replacements follow `[Primary query] + [value] | [Brand]` (approx. 50-60 chars) where a real product name would be substituted for `[Brand]`:

| Route | Current Title | Chars | Proposed Title Pattern | Reason |
|---|---|---|---|---|
| `/` | `Next.js Boilerplate Presentation` | 32 | `Next.js Starter Boilerplate with Tailwind & TypeScript` | Drops generic `"Presentation"`, puts primary keywords first |
| `/about` | `About` | 5 | `About Us: Our Team & Mission \| [Brand]` | Replaces generic single-word title prone to Google rewrite |
| `/counter` | `Counter` | 7 | `Database Counter Demo with Drizzle ORM \| [Brand]` | Describes what the page actually demonstrates |
| `/portfolio` | `Portfolio` | 9 | `Portfolio: Selected Web & Branding Projects \| [Brand]` | Adds scope and click context |
| `/portfolio/[slug]` | `Portfolio {slug}` | 11 | `[Project Name]: [Category] Case Study \| [Brand]` | Replaces numeric placeholder with descriptive title |

---

## Checks That Passed (With Evidence)

1. **Dynamic Metadata API implemented on routes**: Every marketing and auth page exports `generateMetadata` using `next-intl` translations (`src/app/[locale]/(marketing)/page.tsx:9-20`, `about/page.tsx:10-21`, `counter/page.tsx:9-22`, `portfolio/page.tsx:11-22`, `portfolio/[slug]/page.tsx:20-31`, `sign-in/[[...sign-in]]/page.tsx:10-21`, `sign-up/[[...sign-up]]/page.tsx:10-21`, `dashboard/layout.tsx:13-24`).
2. **Valid `<html lang={locale}>` attribute**: Root locale layout correctly sets `<html lang={locale}>` (`src/app/[locale]/layout.tsx:56`).
3. **Viewport properly configured**: Exports `viewport: Viewport = { width: 'device-width', initialScale: 1 }` (`src/app/[locale]/layout.tsx:34-37`).
4. **Static/SSR-friendly rendering with `setRequestLocale`**: Marketing pages and root layout call `setRequestLocale(locale)` and `generateStaticParams()` is defined for locales and portfolio slugs (`src/app/[locale]/layout.tsx:39-41`, `portfolio/[slug]/page.tsx:11-18`, `dynamicParams = false`).
5. **Descriptive image `alt` text and `next/image` usage**: All rendered images in `Sponsors.tsx`, `about/page.tsx`, `counter/page.tsx`, `portfolio/page.tsx`, and `portfolio/[slug]/page.tsx` use `next/image` with non-empty `alt` text and explicit `width` (no missing `alt` attributes found).
6. **`robots.txt` references XML sitemap**: `src/app/robots.ts:11` includes `sitemap: ${getBaseUrl()}/sitemap.xml`.
7. **Baseline security headers and disabled `X-Powered-By`**: `next.config.ts:11` sets `poweredByHeader: false`, and `next.config.ts:25-44` sets `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and `X-Frame-Options: SAMEORIGIN`.
8. **Responsive layout structure**: `BaseTemplate.tsx` and Tailwind utility classes use a single responsive layout (no separate `m.` site).
9. **Favicon and touch icon declarations**: `src/app/[locale]/layout.tsx:9-32` declares `apple-touch-icon`, `32x32` and `16x16` PNG icons, and `favicon.ico`, all present in `public/`.
10. **Clean subdirectory i18n URL strategy**: Uses `/fr/` subdirectory rather than `?lang=` query parameters (`src/libs/I18nRouting.ts:4-8`).
