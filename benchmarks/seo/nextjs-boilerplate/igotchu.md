# Igotchu SEO Audit Report: `nextjs-boilerplate`

- **Target repository:** `<isolated-seo-eval>/igotchu\nextjs-boilerplate` (commit `bdb82ed7`)
- **Stack:** Next.js 16.5.0 (App Router), React 19.3.1, TypeScript 7.0.2, `next-intl` 4.13.4 (`en`, `fr`, `localePrefix: 'as-needed'`), Clerk 7.5.12, Drizzle ORM, Arcjet 1.10.0, Sentry 10.70.0, Tailwind CSS 4.3.3
- **Audit mode:** Static code audit only (`--focus seo`, read-only on target application source). Executed `igc.py discover` and `igc.py audit --focus seo`, then verified every candidate check directly against source files.
- **Note on em-dashes:** None used in this report.

## 1. Summary & Scope

### Scope Checked (Static Source Verification)
- `igc.py audit --focus seo` generated ledger `20261222T053041Z` with 38 applicable checks (31 SEO domain + 7 frontend SEO-critical checks).
- Manually read and verified all routing, layout, metadata, sitemap, robots, middleware, navigation, template, component, config, and locale files under `src/`, `next.config.ts`, `.env.production` (non-secret keys only), `package.json`, and `public/assets/images/`.
- Cross-checked `src/` with literal-path regex search for `canonical`, `metadataBase`, `openGraph`, `twitter`, `ld+json`, `noindex`, `X-Robots`, `hreflang`, `alternates`, `notFound`, `trailingSlash`, `redirect`, `next/font`, `loading=`, `priority`, `fetchPriority`, `<iframe`, `<video`, `window.`, `localStorage`, `document.`, `useMediaQuery`, `isMobile`.

### Provisional vs. Verified Counts
- **Genuine Issues:** 13 total (0 Blocker, 4 Major, 7 Minor, 2 Info)
- **Meaningful Improvements:** 2 (documented separately below)
- **PASS (static):** 9 checks/areas
- **NOT APPLICABLE:** 5 checks/areas
- **BLOCKED (runtime/external):** 3 checks (`SEO-B-001`, `SEO-B-002`, `FE-PERF-002`)
- **False Positives Caught & Dropped:** 1 detector framing issue (`SEO-ONPAGE-001` "no `<h1>` heading" claim)

### BLOCKED / Unverified Runtime & External Checks
No live server was started or probed (Clerk, PostgreSQL, and deployment env are not configured in this environment). No runtime metrics were fabricated.

| Check ID | Status | What Is Unverified |
|---|---|---|
| `SEO-B-001` | `BLOCKED` | Live HTTP probe (`igc.py probe seo`): `/robots.txt`, `/sitemap.xml`, actual 301/308 redirect hops, `X-Robots-Tag` / `Link` headers, initial raw HTML, and 404 canary status codes. |
| `SEO-B-002` | `BLOCKED` | Browser/Playwright verification (`igc.py probe browser`): raw-vs-rendered DOM parity, JS hydration output, and live mobile horizontal overflow rendering. |
| `FE-PERF-002` | `BLOCKED` | Core Web Vitals (LCP, INP, CLS) lab data (Lighthouse/Unlighthouse) and field telemetry (CrUX / Search Console). |
| Part C (External) | `BLOCKED` | Google Search Console coverage, live index count, crawl budget, backlinks, and real-user ranking telemetry. |

---

## 2. Findings Grouped by Severity

### Major (4)

| ID | Check | Title | Exact Location | Evidence | Concrete Fix | Confidence |
|---|---|---|---|---|---|---|
| F-01 | `SEO-I18N-001` | Missing `hreflang` alternates in HTML pages and broken non-reciprocal `sitemap.ts` i18n entries | `src/app/sitemap.ts:14-24`, `src/app/[locale]/layout.tsx:1-32` | `sitemap.ts` only emits `<url>` rows for the default locale (`en`), never `/fr/*` rows, and filters out the default locale in `alternates.languages` (`routing.locales.filter((locale) => locale !== routing.defaultLocale)`), omitting both the `en` self-reference and `x-default`. No `alternates.languages` metadata is emitted on any HTML page. | Emit `<url>` entries for every locale (`en` and `fr`) in `sitemap.ts` with reciprocal `alternates.languages` including `en`, `fr`, and `x-default` (using absolute URLs). Also add `alternates.languages` in each page's `generateMetadata` (or shared helper). | High |
| F-02 | `SEO-CANON-001` | No `metadataBase` and no per-route `rel="canonical"` declarations | `src/app/[locale]/layout.tsx:9-32`, `src/app/[locale]/(marketing)/page.tsx:9-20` (and `about`, `counter`, `portfolio`, `portfolio/[slug]`) | Literal search across all of `src/` confirmed zero occurrences of `metadataBase` or `canonical`. `next-intl` unprefixed/prefixed routing and query params lack explicit self-referencing canonical hints. | Configure `metadataBase: new URL(getBaseUrl())` in `src/app/[locale]/layout.tsx` (after hardening `getBaseUrl()` in F-03), and add `alternates: { canonical: getI18nPath(route, locale) }` in every public route's `generateMetadata`. | High |
| F-03 | `SEO-INDEX-002` | `getBaseUrl()` falls back to `http://localhost:3000` unconditionally and staging hosts lack `noindex` protection | `src/utils/Helpers.ts:8-14`, `src/libs/Env.ts:11`, `next.config.ts:26-45` | `getBaseUrl()` returns `'http://localhost:3000'` whenever `Env.NEXT_PUBLIC_APP_URL` is unset, with no `NODE_ENV === 'production'` guard (and `NEXT_PUBLIC_APP_URL` is `.optional()` in `Env.ts`). Although `.env.production` currently sets `https://demo.nextjs-boilerplate.com`, any preview/fork/CI build missing it silently emits `http://localhost:3000` in `robots.txt` and `sitemap.xml`. No `X-Robots-Tag: noindex` header is set for staging/preview hosts. | Fail or require `NEXT_PUBLIC_APP_URL` in production builds, or validate/resolve verified platform origins explicitly. Add conditional `X-Robots-Tag: noindex, nofollow` (via `next.config.ts` headers or middleware) when running on non-production/preview hosts. | High |
| F-04 | `SEO-URL-001` | Trailing-slash mismatch across internal nav links, sitemap, and Next.js config causes unnecessary 308 redirects | `src/app/[locale]/(marketing)/layout.tsx:30-63`, `src/app/[locale]/(auth)/dashboard/layout.tsx:39-48`, `src/app/sitemap.ts:8-11`, `next.config.ts:7-46` | `next.config.ts` omits `trailingSlash` (defaults to `false`). Sitemap URLs (`'/about'`, `'/counter'`, `'/portfolio'`), `portfolio/page.tsx:38`, and `DemoBanner.tsx:5` omit trailing slashes, while all nav links in `(marketing)/layout.tsx` (`'/about/'`, `'/counter/'`, `'/portfolio/'`, `'/sign-in/'`, `'/sign-up/'`) and `(auth)/dashboard/layout.tsx` (`'/dashboard/'`, `'/dashboard/user-profile/'`) include trailing slashes. | Standardize on one policy (default `trailingSlash: false`). Remove trailing slashes from `<Link href>` values in `(marketing)/layout.tsx` and `(auth)/dashboard/layout.tsx` so internal links match canonicals and sitemap `<loc>` entries without 308 redirect hops. | High |

### Minor (7)

| ID | Check | Title | Exact Location | Evidence | Concrete Fix | Confidence |
|---|---|---|---|---|---|---|
| F-05 | `SEO-CRAWL-002` | Sitemap sets `lastModified: new Date()` on every entry | `src/app/sitemap.ts:16` | `lastModified: new Date()` produces a build/request timestamp instead of actual content modification dates, causing search engines to distrust `lastmod`. | Replace `new Date()` with real per-route/CMS modification dates, or omit `lastModified` until genuine timestamps exist. | High |
| F-06 | `SEO-INDEX-001` | Private and auth routes lack `noindex`, and `robots.ts` misses `/fr/dashboard` | `src/app/robots.ts:7-10`, `src/app/[locale]/(auth)/(center)/sign-in/[[...sign-in]]/page.tsx:10-21`, `src/app/[locale]/(auth)/(center)/sign-up/[[...sign-up]]/page.tsx:10-21`, `src/app/[locale]/(auth)/dashboard/layout.tsx:13-24` | `robots.ts` only sets `disallow: '/dashboard'`, missing `/fr/dashboard`. None of `sign-in`, `sign-up`, `dashboard`, or `user-profile` export `robots: { index: false, follow: false }` or `X-Robots-Tag: noindex`. Note that `disallow` also prevents crawlers from seeing a meta `noindex` tag if one is added to `/dashboard`. | Add `robots: { index: false, follow: false }` in `src/app/[locale]/(auth)/layout.tsx` (or individual auth/dashboard metadata exports), and update `robots.ts` to either cover both `/dashboard` and `/fr/dashboard` or let `noindex` handle deindexing cleanly. | High |
| F-07 | `SEO-OG-001` | Missing Open Graph and Twitter Card metadata on all public templates | `src/app/[locale]/layout.tsx:9-32`, `src/app/[locale]/(marketing)/page.tsx:9-20` | Zero occurrences of `openGraph` or `twitter` metadata exist in `src/` (even though `page.tsx:120` lists Open Graph tags as a feature and `public/assets/images/nextjs-starter-banner.png` exists at 263.4 KB). | Define default `openGraph` and `twitter` metadata in `src/app/[locale]/layout.tsx` (with `metadataBase` so image URLs resolve to absolute HTTPS URLs) and override `openGraph.title`, `description`, and `url` per public route. | High |
| F-08 | `SEO-ONPAGE-001` | Shared `<header>` renders boilerplate site name as `<h1>` on every route, causing duplicate/inverted heading hierarchy | `src/templates/BaseTemplate.tsx:16-17`, `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:42`, `src/app/[locale]/(marketing)/page.tsx:44` | `BaseTemplate.tsx:16` hardcodes `<h1>{AppConfig.name}</h1>` (`Nextjs Starter`) and `<h2>{t('description')}</h2>` inside `<header>` on every marketing and dashboard page. As a result, `portfolio/[slug]/page.tsx:42` emits a second `<h1>`, and `page.tsx:44` starts its main content at `<h2>`. | Change the site title and tagline in `BaseTemplate.tsx:16-17` to `<p>` or `<a>`/`<span>` (not `<h1>`/`<h2>`), and give each public page a unique descriptive `<h1>` inside `<main>`. | High |
| F-09 | `SEO-LINK-001` | Paid/sponsored outbound links omit `rel="sponsored"` | `src/components/Sponsors.tsx:18-100`, `src/app/[locale]/(marketing)/page.tsx:62,99-105` | Multiple outbound sponsor links include `utm_medium=sponsorship` or `utm_medium=paid-community` (Clerk, Sentry, Better Stack, PostHog, Checkly, CodeRabbit, Nexconn) with no `rel="sponsored"` (or `rel="sponsored noopener"`). | Add `rel="sponsored"` to all paid/sponsored outbound anchor tags in `Sponsors.tsx` and `page.tsx`. | High |
| F-10 | `SEO-CONTENT-001` | All 6 dynamic portfolio detail pages render identical boilerplate body content | `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:42-43`, `src/locales/en.json:47-51`, `src/locales/fr.json:47-51` | `PortfolioSlug.content` has no `{slug}` or item-specific data, so `/portfolio/0` through `/portfolio/5` serve identical body copy (differing only in the slug number in title, description, and `<h1>`). | Populate each portfolio route from unique structured data/CMS content or mark placeholder demo routes `noindex` until real content is added. | High |
| F-11 | `FE-UX-002` | Fixed 3-column sponsor `<table>` lacks responsive overflow handling on narrow mobile screens | `src/components/Sponsors.tsx:14-103` | `Sponsors.tsx` renders a 3-column HTML `<table>` containing `width={220}` `<Image>` cells (`>= 660px` total width plus borders/padding) with no `overflow-x-auto` wrapper or responsive grid/stacking. Likely causes horizontal overflow at ~375px width (live layout confirmation blocked under `SEO-B-002`). | Replace the layout `<table>` with a responsive CSS Grid (`grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4`) or wrap it in `overflow-x-auto` and constrain images with `max-w-full h-auto`. | Medium |

### Info (2)

| ID | Check | Title | Exact Location | Evidence | Concrete Fix | Confidence |
|---|---|---|---|---|---|---|
| F-12 | `SEO-NAV-001` | `LocaleSwitcher` uses `<select>` + `router.push` instead of crawlable `<a href>` links | `src/components/LocaleSwitcher.tsx:14-37` | Language switching is handled only by an `onChange` handler calling `router.push(...)`. Search engine crawlers do not execute `<select>` change events, so combined with missing `hreflang` (F-01), `/fr/*` routes have no crawlable in-page entry links from `/` or other `en` pages. | Add crawlable `<Link href={pathname} locale={elt}>` links (or a progressive-enhancement menu) so bots can follow localized URLs directly. | High |
| F-13 | `SEO-AI-001` | Arcjet bot rule does not document AI retrieval bot policy | `src/proxy.ts:21-32`, `src/app/robots.ts:4-12` | When `ARCJET_KEY` is configured, `detectBot({ mode: 'LIVE' })` allows only `CATEGORY:SEARCH_ENGINE`, `CATEGORY:PREVIEW`, and `CATEGORY:MONITOR`. `robots.ts` uses only `userAgent: '*'`. (Note: missing `llms.txt` is NOT an SEO defect.) | Document an explicit business policy separating AI search retrieval bots (`OAI-SearchBot`, `PerplexityBot`) from training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`), and verify Arcjet category allowlists match that policy. | Medium |

### Meaningful Improvements (Separate from Confirmed Issues)

| ID | Check | Opportunity | Location | Recommendation |
|---|---|---|---|---|
| IMP-01 | `SEO-META-001` | Add `title.template` and replace generic starter meta copy | `src/app/[locale]/layout.tsx:9-32`, `src/locales/en.json:15-51`, `src/locales/fr.json:15-51` | Add `title: { default: ..., template: '%s | <Brand>' }` in the root layout and replace generic descriptions like `"About page description"` and `"Portfolio {slug} description"` with real, route-specific summaries. |
| IMP-02 | `SEO-SD-001` | Add minimal Schema.org JSON-LD (`WebSite` / `Organization`) | `src/app/[locale]/layout.tsx` or `(marketing)/page.tsx` | Not a ranking requirement, but `page.tsx:120` currently claims JSON-LD support that does not exist. If added, serialize via `JSON.stringify(data).replace(/</g, '\\u003c')`. |

---

## 3. Checks & Areas That PASS (Static Evidence)

| Check ID | Area | Brief Static Evidence |
|---|---|---|
| `SEO-CRAWL-001` | Robots policy exists and allows production crawling | `src/app/robots.ts:4-12` exports `MetadataRoute.Robots` with `allow: '/'`, `disallow: '/dashboard'`, and a `sitemap` declaration. |
| `SEO-CRAWL-003` | Render-critical static assets remain crawlable | `src/app/robots.ts:9` only disallows `/dashboard`; `/_next/static/`, CSS, JS, and `/assets/images/` are allowed. |
| `SEO-RENDER-001` | Public pages are Server Components rendering primary content and metadata in initial HTML | `page.tsx`, `about/page.tsx`, `portfolio/page.tsx`, `portfolio/[slug]/page.tsx`, and `counter/page.tsx` are Server Components exporting `generateMetadata` and `setRequestLocale`. (Only `CounterForm` is `'use client'`, and `CurrentCount` renders server-side.) |
| `SEO-NAV-001` (core) | Primary navigation uses crawlable `<Link href>` / `<a href>` | `(marketing)/layout.tsx:25-66` and `portfolio/page.tsx:38` use `next-intl` `<Link href>` and standard `<a href>` (exception noted in F-12 for `LocaleSwitcher`). |
| `SEO-ARCH-001` | No orphan public routes | All public routes (`/`, `/about`, `/counter`, `/portfolio`, `/portfolio/0..5`) are reachable via `<Link>` within 1 to 2 clicks from `/`. |
| `SEO-MEDIA-001` / `FE-A11Y-001` | Images use `next/image` with `alt` text and explicit `width` | `Sponsors.tsx`, `about/page.tsx`, `counter/page.tsx`, `portfolio/page.tsx`, and `portfolio/[slug]/page.tsx` all use `<Image>` with `alt` and `width`. Largest image in `public/assets/images/` is 263.4 KB (`nextjs-starter-banner.png`). No above-the-fold hero image is forced to `loading="lazy"`. |
| `FE-A11Y-002` | Document `lang` attribute declared | `src/app/[locale]/layout.tsx:56` renders `<html lang={locale}>` dynamically for `en` and `fr`. |
| `FE-HYDR-001` | No unsafe browser-only reads during initial render | Literal search found only `src/components/LocaleSwitcher.tsx:21` (`window.location`), which is strictly inside the `handleChange` event handler. |
| `FE-UX-002` (viewport) | Responsive viewport defined without disabling zoom | `src/app/[locale]/layout.tsx:34-37` exports `viewport: Viewport = { width: 'device-width', initialScale: 1 }` with no `userScalable: false` or `maximumScale: 1`. |
| `CONTENT-001` (scope) | No exposed draft/preview endpoints | Searched all `src/` routes; only marketing pages, Clerk auth/dashboard routes, and `/api/counter` exist. No `draftMode()` or CMS preview routes exist. |
| `SEO-INDEX-001` (404 guards) | Invalid locale and portfolio slugs call `notFound` / `dynamicParams = false` | `src/app/[locale]/layout.tsx:50` calls `notFound()` for unsupported locales, and `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:63` exports `dynamicParams = false`. (Actual HTTP 404 status remains unverified under `SEO-B-001`.) |

### Not Applicable (Static Evidence)
- `SEO-CRAWL-004` (faceted/search crawl traps): No `/search` route or faceted filter URL builders exist under `src/app`.
- `SEO-SD-002` (JSON-LD escaping/validation): No `application/ld+json` blocks exist in `src/`.
- `SEO-MEDIA-002` (video SEO / `VideoObject`): No `<video>` or `<iframe>` video embeds exist in `src/`.
- `SEO-LOCAL-001` (local storefront NAP / `LocalBusiness`): No storefront/location routes or physical address data exist.
- `SEO-REDIR-001` (custom URL move chains): No custom `redirects()` in `next.config.ts`. (Trailing-slash 308 behavior from mismatched links is tracked under `SEO-URL-001` / F-04.)

---

## 4. False Positives Caught & Dropped During Verification

- **`SEO-ONPAGE-001` detector message ("defines no `<h1>` heading"):** `igc.py` flagged `src/app/[locale]/(marketing)/page.tsx`, `about/page.tsx`, `counter/page.tsx`, and `portfolio/page.tsx` as having **no `<h1>` heading (inline or in imported components)**. Source inspection showed this is a false positive as stated: `src/app/[locale]/(marketing)/layout.tsx:21` wraps all four pages in `BaseTemplate`, which renders `<h1>{AppConfig.name}</h1>` at `src/templates/BaseTemplate.tsx:16`. The *real* defect is not a missing `<h1>`, it is the inverted/duplicate heading hierarchy (boilerplate site name as `<h1>` on every page, plus a second `<h1>` on `portfolio/[slug]/page.tsx:42`), which is accurately reported in **F-08**.
- **`SEO-MEDIA-001` / `FE-PERF-001` (no oversized assets):** Largest asset in `public/assets/images/` is 263.4 KB, well below the 500 KB threshold.
- **`FE-A11Y-001` / `SEO-CWV-001`:** No unlabelled images, no render-blocking `<head>` scripts, and no unsized embeds were found.
