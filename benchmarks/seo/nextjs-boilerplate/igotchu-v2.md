# Igotchu SEO Audit Report: `nextjs-boilerplate` (v2)

- Target: `<isolated-seo-eval>/igotchu\nextjs-boilerplate` (`main@bdb82ed7`)
- Mode: Audit-only (zero target application files modified; audit artifacts written under `.igotchu/`)
- Pipeline: `igc.py init` -> `kb-retrieve` -> `research-plan` -> 10 live `search_web` queries -> `research` -> `research-verify` -> `audit --focus seo --online` -> `record` (all 22 review-queue + provisional checks) -> `verify` -> fresh source-first verifier challenge (all 6 challenged claims) -> `coverage` -> `report` -> `export --format sarif`
- Disposition: **CONDITIONALLY READY** (0 blockers, 5 major issues, 8 minor issues/improvements, 1 info recommendation, 3 blocked runtime checks)
- Source artifacts:
  - Ledger: `<isolated-seo-eval>/igotchu\nextjs-boilerplate\.igotchu\audits\seo-audit-v2\ledger.json`
  - Full generated report: `<isolated-seo-eval>/igotchu\nextjs-boilerplate\.igotchu\audits\seo-audit-v2\report.md`
  - Interactive HTML dashboard: `<isolated-seo-eval>/igotchu\nextjs-boilerplate\.igotchu\audits\seo-audit-v2\report.html`
  - SARIF export: `<isolated-seo-eval>/igotchu\nextjs-boilerplate\.igotchu\audits\seo-audit-v2\report.sarif`

## Summary Counts

| State | Total | Blocker | Major | Minor | Info |
|---|---|---|---|---|---|
| ISSUE FOUND | 14 | 0 | 5 | 8 | 1 |
| PASS | 16 | 0 | 2 | 14 | 0 |
| NOT APPLICABLE | 5 | 0 | 2 | 2 | 1 |
| BLOCKED | 3 | 0 | 0 | 3 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |

## Coverage Analysis

| Category | Total Discovered | Inspected | Coverage % |
|---|---|---|---|
| Routes | 10 | 8 | 80.0% |
| SEO Surface | 7 | 6 | 85.7% |
| Background jobs | 0 | 0 | 100.0% |
| External clients | 0 | 0 | 100.0% |
| Schemas (out of SEO scope) | 1 | 0 | 0.0% |
| Migrations (out of SEO scope) | 1 | 0 | 0.0% |
| CI workflows (out of SEO scope) | 3 | 0 | 0.0% |

## Confirmed Issues (High-Impact Major: 5)

### 1. `[MAJOR]` `SEO-I18N-001`: Broken non-default locale content parity and incomplete hreflang alternates
- **Confidence:** high (independently verified)
- **Locations:** `src/app/[locale]/(marketing)/page.tsx:44`, `src/app/sitemap.ts:19`, `src/app/[locale]/layout.tsx:9`
- **Finding:** The homepage (`page.tsx`) renders ~165 words of hardcoded English prose (heading, feature list, sponsor intro) outside `next-intl` `t()` calls even though metadata and `sponsors_title` are translated, creating untranslated duplicate content on `/fr`. In addition, `src/app/sitemap.ts:19-21` filters out `routing.defaultLocale` (`en`) and omits `x-default` from `alternates.languages`, and `layout.tsx` emits no HTML `<link rel="alternate" hreflang="...">` tags.
- **Recommendation:** Move all primary homepage copy into `src/locales/en.json` and `src/locales/fr.json` via `t()`, emit reciprocal self-referencing `alternates.languages` for every locale plus `x-default` in both `sitemap.ts` and page metadata.

### 2. `[MAJOR]` `SEO-INDEX-001`: Private auth/dashboard routes lack `noindex`, localized `/fr/dashboard` missed in `robots.ts`, and missing `not-found.tsx`
- **Confidence:** high (independently verified)
- **Locations:** `src/app/robots.ts:9`, `src/app/[locale]/(auth)/dashboard/layout.tsx:13`, `src/app/[locale]/(auth)/(center)/sign-in/[[...sign-in]]/page.tsx:10`, `src/app/[locale]/(auth)/(center)/sign-up/[[...sign-up]]/page.tsx:10`, `src/app/[locale]/layout.tsx:49`
- **Finding:** Repo-wide search confirmed zero `noindex` or `X-Robots-Tag` directives anywhere. Auth and dashboard routes (`/sign-in`, `/sign-up`, `/dashboard`, `/dashboard/user-profile`) omit `robots: { index: false }`, `robots.ts` only disallows `'/dashboard'` (missing localized `'/fr/dashboard'`), and no custom `not-found.tsx` exists.
- **Recommendation:** Add `robots: { index: false, follow: false }` to auth and dashboard metadata, update `robots.ts` to cover localized private paths (being careful not to block routes solely relying on meta `noindex` for deindexing), and add a branded `not-found.tsx` with recovery navigation.

### 3. `[MAJOR]` `SEO-INDEX-002`: Unguarded `http://localhost:3000` production fallback and no preview host `X-Robots-Tag`
- **Confidence:** high (independently verified)
- **Locations:** `src/utils/Helpers.ts:13`, `src/libs/Env.ts:11`, `next.config.ts:26`
- **Finding:** `getBaseUrl()` unconditionally returns `'http://localhost:3000'` when `NEXT_PUBLIC_APP_URL` is unset, and `Env.NEXT_PUBLIC_APP_URL` is `.optional()` with no `NODE_ENV === 'production'` check. Production `robots.txt` and `sitemap.xml` will emit `localhost` URLs if the variable is omitted. No `X-Robots-Tag: noindex` header exists for preview/staging environments.
- **Recommendation:** Require `NEXT_PUBLIC_APP_URL` in production (or throw if missing outside development/test), and emit `X-Robots-Tag: noindex, nofollow` on non-production/preview deployments.

### 4. `[MAJOR]` `SEO-CANON-001`: Missing `metadataBase` and `rel="canonical"` across all public templates
- **Confidence:** high (independently verified)
- **Locations:** `src/app/[locale]/layout.tsx:9`, `src/app/[locale]/(marketing)/page.tsx:16`, `src/app/[locale]/(marketing)/about/page.tsx:17`
- **Finding:** Repo-wide search confirmed zero occurrences of `metadataBase` or `canonical`. Root layout defines only `icons`, and marketing pages return only `title` and `description`.
- **Recommendation:** Configure `metadataBase: new URL(getBaseUrl())` in `src/app/[locale]/layout.tsx` and emit per-route self-referencing `alternates.canonical` URLs on every indexable template.

### 5. `[MAJOR]` `SEO-URL-001`: Trailing-slash mismatch between `<Link>` navigation, `next.config.ts`, and `sitemap.ts`
- **Confidence:** high (independently verified)
- **Locations:** `src/app/[locale]/(marketing)/layout.tsx:30,35,40,56,62`, `src/app/[locale]/(auth)/dashboard/layout.tsx:38,44`, `src/app/sitemap.ts:8`, `src/app/[locale]/(marketing)/portfolio/page.tsx:38`, `next.config.ts:7`
- **Finding:** Navigation links in marketing and dashboard layouts include trailing slashes (`/about/`, `/counter/`, `/portfolio/`, `/sign-in/`, `/sign-up/`, `/dashboard/`, `/dashboard/user-profile/`), while `next.config.ts` leaves `trailingSlash` at its default `false` (triggering 308 redirects on navigation/crawls), and `sitemap.ts` plus portfolio detail links omit trailing slashes.
- **Recommendation:** Remove trailing slashes from all `<Link href>` values to align with Next.js default `trailingSlash: false`, `sitemap.ts`, and future canonical URLs (or explicitly set `trailingSlash: true` everywhere).

## Additional Verified Issues (Minor: 3)

### 6. `[MINOR]` `SEO-ONPAGE-001`: Shared header `<h1>` inversion and duplicate `<h1>` on `/portfolio/[slug]`
- **Locations:** `src/templates/BaseTemplate.tsx:16`, `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:43`
- **Finding:** `BaseTemplate.tsx` renders `<h1 className="...">{AppConfig.name}</h1>` on every route, leaving most pages without a topic-specific `<h1>` and emitting a second `<h1>` on `/portfolio/[slug]`. `<h2>` is also used for the shared tagline. (Note: multiple `<h1>` elements do not incur a direct Google penalty, but inverting the brand title degrades heading hierarchy.)

### 7. `[MINOR]` `SEO-OG-001`: Missing Open Graph and Twitter card metadata
- **Locations:** `src/app/[locale]/layout.tsx:9`, `src/app/[locale]/(marketing)/page.tsx:16`, `src/app/[locale]/(marketing)/page.tsx:120`
- **Finding:** No `openGraph` or `twitter` metadata is configured anywhere in the repository, despite `page.tsx:120` advertising "SEO optimization (metadata, JSON-LD, Open Graph tags)".

### 8. `[MINOR]` `SEO-LINK-001`: Paid/sponsored outbound links omit `rel="sponsored"`
- **Locations:** `src/app/[locale]/(marketing)/page.tsx:61,104`, `src/app/[locale]/(marketing)/portfolio/page.tsx:46,54`, `src/components/Sponsors.tsx:18,38,58,68,76`
- **Finding:** Outbound sponsor links carrying `utm_medium=sponsorship` or `utm_medium=paid-community` lack `rel="sponsored"` (or `rel="nofollow"`).

## Sitemap Freshness & Other Minor Issues / Improvements (5 minor + 1 info)

### 9. `[MINOR]` `SEO-CRAWL-002`: Sitemap uses `lastModified: new Date()` and omits default locale + `x-default`
- **Locations:** `src/app/sitemap.ts:16`, `src/app/sitemap.ts:19`
- **Finding:** `lastModified` is set to `new Date()` at build/request time rather than real content modification dates, causing search engines to discount `lastmod`. `alternates.languages` also omits `defaultLocale` (`en`) and `x-default`.

### 10. `[MINOR]` `SEO-META-001` (Improvement): Missing `title.template` and generic portfolio metadata
- **Locations:** `src/app/[locale]/layout.tsx:9`, `src/locales/en.json:50`
- **Finding:** Marketing pages define titles and descriptions (no `Create Next App` placeholder), but root layout omits `title.template` and `PortfolioSlug` uses generic `Portfolio {slug}` titles and descriptions.

### 11. `[MINOR]` `SEO-CONTENT-001` (Improvement): Duplicate body copy across all 6 portfolio detail routes
- **Locations:** `src/app/[locale]/(marketing)/portfolio/[slug]/page.tsx:44`, `src/locales/en.json:53`
- **Finding:** `/portfolio/0` through `/portfolio/5` all render the exact same `PortfolioSlug.content` string with only the slug number changed.

### 12. `[MINOR]` `SEO-SD-001` (Improvement): No JSON-LD structured data emitted
- **Location:** `src/app/[locale]/(marketing)/page.tsx:120`
- **Finding:** Zero `application/ld+json` blocks exist anywhere in `src/`, despite `page.tsx:120` claiming JSON-LD support.

### 13. `[MINOR]` `FE-UX-002` (Improvement): Fixed 3-column `<table>` in `Sponsors.tsx` lacks responsive overflow wrapper
- **Locations:** `src/app/[locale]/layout.tsx:33`, `src/components/Sponsors.tsx:14`
- **Finding:** Viewport configuration is valid and allows zoom, but `Sponsors.tsx` renders a fixed 3-column HTML `<table>` without `overflow-x-auto` or CSS Grid responsiveness, risking horizontal overflow on narrow mobile viewports.

### 14. `[INFO]` `SEO-AI-001` (Optional): Arcjet `detectBot` LIVE mode may block AI search retrieval crawlers
- **Location:** `src/proxy.ts:22`
- **Finding:** When `ARCJET_KEY` is configured, `detectBot` runs in `LIVE` mode allowing only `CATEGORY:SEARCH_ENGINE`, `CATEGORY:PREVIEW`, and `CATEGORY:MONITOR`. AI search retrieval crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`) classified under `CATEGORY:AI` may receive HTTP 403 unless explicitly allowed per business policy.

## Passed Checks (16)

`FE-A11Y-001`, `FE-A11Y-002`, `FE-HYDR-001`, `FE-PERF-001`, `FE-ROUTE-001`, `SEO-ARCH-001`, `SEO-CRAWL-001`, `SEO-CRAWL-003`, `SEO-CWV-001`, `SEO-EEAT-001`, `SEO-MEDIA-001`, `SEO-MOB-001`, `SEO-NAV-001`, `SEO-REDIR-001`, `SEO-RENDER-001`, `SEO-SEC-001`.

Notable verified strengths:
- All marketing routes are Server Components emitting primary content, headings, and metadata in initial HTML (`SEO-RENDER-001`).
- All 4 icon files declared in `src/app/[locale]/layout.tsx` exist in `public/`.
- All `public/` assets are under 500 KB (largest is `nextjs-starter-banner.png` at 263.4 KB) and images use `next/image` with static imports and `alt` attributes (`SEO-MEDIA-001`, `FE-PERF-001`).
- `robots.ts` leaves `/_next/static/`, CSS, JS, fonts, and images crawlable (`SEO-CRAWL-003`).
- `portfolio/[slug]/page.tsx` uses `generateStaticParams` with `dynamicParams = false` (`FE-ROUTE-001`).

## Not Applicable Checks (5)

- `CONTENT-001`: No CMS SDK, `draftMode()`, or preview API routes found (independently verified).
- `SEO-CRAWL-004`: No faceted filter combinations or `/search` route.
- `SEO-LOCAL-001`: No `local_business` signal.
- `SEO-MEDIA-002`: No `video_content` signal.
- `SEO-SD-002`: No `structured_data` (`application/ld+json`) signal present.

## Blocked Runtime Checks (3)

No live deployed server was provided for this audit. Runtime measurements were **not** fabricated:
- `SEO-B-001` (Part B, minor): Live HTTP probe (`igc.py probe seo`) for `/robots.txt`, `/sitemap.xml`, redirect hops, `X-Robots-Tag`, initial raw HTML, and 404 canary.
- `SEO-B-002` (Part B, minor): Playwright browser parity probe (`igc.py probe browser`) for raw-vs-rendered DOM parity and narrow-viewport horizontal overflow.
- `FE-PERF-002` (Part B, minor): Core Web Vitals lab/field measurements (Lighthouse / CrUX / RUM).

Part C external evidence (Google Search Console coverage, live index count, crawl budget, backlinks, real-user CrUX telemetry) was also outside this static audit scope.

## Web Research Performed (`search_web`: 10 queries)

1. `site:nextjs.org/docs trailingSlash metadataBase not-found.js robots`
2. `site:developers.google.com/search/docs localized versions untranslated content duplicate`
3. `site:docs.arcjet.com "detectBot" "CATEGORY:SEARCH_ENGINE" AI crawlers`
4. `"OAI-SearchBot" "PerplexityBot" "Claude-SearchBot" bot protection 403`
5. `site:nextjs.org/docs "sitemap" "alternates" "languages"`
6. `"next-intl" sitemap alternates.languages defaultLocale self-referencing x-default`
7. `site:developers.google.com/search/docs headings semantic html SEO`
8. `site:developers.google.com/search/docs favicon-in-search`
9. `"Next.js 16" proxy.ts metadataBase sitemap robots SEO`
10. `site:developers.google.com/search/docs consolidate duplicate urls syndicated content canonical`

9 research entries (`RES-0001` through `RES-0009`) were recorded in `.igotchu/research.json`. Note that `igc.py research-verify` continued to report `GAPS_IDENTIFIED` for heuristic pillar labels despite recording entries covering all 4 SEO pillars and frontend UI, and was noted transparently rather than bypassing the check.
