# Content platforms and SEO engineering

Covers public, indexable sites and content platforms: content modeling, publishing workflows, metadata, crawlability, redirects, localization, structured data, media, Core Web Vitals, and AI search readiness. Search visibility is a product requirement only when the business says so; dashboards and internal apps (`noindex_app`) are not indexable. Load deep-dive guides when investigating specifics: [seo-technical-crawl.md](../topics/seo-technical-crawl.md), [seo-structured-data-geo.md](../topics/seo-structured-data-geo.md), and [seo-i18n-media-cwv.md](../topics/seo-i18n-media-cwv.md).

## When this applies

- Signal `content_site` is strong: robots/sitemap files, meta descriptions, SSG/CMS dependencies, content directories.
- Conditional sub-signals gate domain checks via `all_signals` and `exclude_signals`: `i18n_site` (`SEO-I18N-001`), `structured_data` (`SEO-SD-002`), `local_business` (`SEO-LOCAL-001`), `video_content` (`SEO-MEDIA-002`).
- `content_site` weak (bare Next.js/SSR framework or plain HTML without explicit SEO artifacts): confirm public search intent or keep private `noindex_app` checks limited to `SEO-INDEX-001` / `CONTENT-001`.
- Any change that renames, removes or moves public URLs applies regardless of size (`SEO-REDIR-001`).

## Commonly overlooked — by task

### Adding or changing a page template
- Unique `<title>` and meta description (inheriting layout `title.template` or `generateMetadata`, avoiding placeholder titles) plus Open Graph metadata with resolved absolute URLs (`SEO-META-001`, `SEO-OG-001`). Never enforce arbitrary title/description character-count cutoffs.
- Canonical tag (`rel="canonical"` as a strong consolidation hint) resolves to an absolute per-route URL (`metadataBase` configured in Next.js, never defaulting to `localhost` outside dev checks) (`SEO-CANON-001`, `SEO-INDEX-002`, `SEO-SEC-001`).
- Primary copy, navigation links (`<a href>`), metadata, and JSON-LD render in initial HTML (`SEO-RENDER-001`, `SEO-NAV-001`), avoiding pre-hydration `noindex` toggles.
- Semantic primary `<h1>` (outside global navbars) within landmarks (`SEO-ONPAGE-001`), alongside `lang` and `alt` checks (`FE-A11Y-001`, `FE-A11Y-002`). Note multiple `<h1>` elements are not penalized and `<h1>` may live in composed child components.
- Missing routes return real HTTP 404/410 before streaming body flush (beware Next.js Suspense streaming flushing HTTP 200 before `notFound()`, even with injected `noindex`) (`SEO-INDEX-001`).
- Mobile views preserve DOM content, links, and schema without blocking initial-load interstitials (`SEO-MOB-001`, `FE-UX-002`).

### Changing URLs, slugs or site structure
- Every removed or renamed public URL gets a single-hop permanent redirect (301/308), avoiding chains (`SEO-REDIR-001`).
- Router `trailingSlash`, canonical URLs, `www`/apex host policy, and sitemap `<loc>` URLs stay synchronized (`SEO-URL-001`, `SEO-CRAWL-002`).
- Public route hierarchies avoid orphan pages and preserve crawlable breadcrumbs/hubs (`SEO-ARCH-001`, `SEO-LINK-001`).

### Configuring crawling, indexing and AI search
- Validate static `robots.txt` AND dynamic `robots.ts`/`robots.js` (<500 KiB, `Disallow: /` only in dev/staging, `Sitemap:` declared, CSS/JS/`/_next/static/` crawlable, never blocking URLs that rely on `noindex`) (`SEO-CRAWL-001`, `SEO-CRAWL-003`, `SEO-INDEX-002`).
- Private routes (`/dashboard`, `/admin`, `/auth`), preview routes, and `/search` enforce `noindex`/auth isolation (`SEO-INDEX-001`), while faceted parameter combinations avoid crawl traps (`SEO-CRAWL-004`).
- Generate sitemaps from published content only with accurate `lastmod` (never request-time `new Date()`) and explicit `dynamic`/`revalidate` config (`SEO-CRAWL-002`).
- Distinguish AI training opt-outs (`GPTBot`, `ClaudeBot`, `Google-Extended`) from live search retrieval (`OAI-SearchBot`, `PerplexityBot`) as explicit business policy; missing `llms.txt` is never an SEO defect (`SEO-AI-001`).

### Building a publishing workflow, programmatic routes & trust signals
- Drafts, `draftMode()`, preview endpoints, and CMS API tokens require server auth/secrets and remain excluded from sitemaps (`CONTENT-001`, `BE-AUTHZ-002`).
- Programmatic/UGC dynamic routes handle empty states (`notFound()`/`noindex`) and expired records cleanly rather than serving doorway shells (`SEO-CONTENT-001`), and qualify UGC/sponsored outbound links with `rel="ugc nofollow"` / `rel="sponsored"` (`SEO-LINK-001`).
- Editorial/commerce templates include author/date disclosures and policy links for trust/quality alignment (`SEO-EEAT-001`, not an isolated ranking factor). Sanitize rich text (`FE-XSS-001`) and revalidate CDN/ISR caches (`BE-CACHE-001`).

### Localization and local storefronts
- Public multilingual sites require distinct crawlable locale URLs (never cookie-only), reciprocal `hreflang` alternates + `x-default`, valid BCP 47 codes (`en-GB`), and per-locale self-canonicals (`SEO-I18N-001`).
- Storefront/location routes expose consistent NAP, unique local info, and `LocalBusiness` JSON-LD for rich results (`SEO-LOCAL-001`; schema does not control Google Map Pack rankings).

### Images, video, structured data & Core Web Vitals
- Hero/LCP images load eagerly (`priority` / `fetchpriority="high"`, never `loading="lazy"`) and primary content images use semantic `<img>` (`SEO-MEDIA-001`, `FE-A11Y-001`, `FE-PERF-001`). Substantive videos use HTML `<video>`/`<iframe>` + `VideoObject` (`SEO-MEDIA-002`).
- Keep third-party scripts off blocking `<head>` paths, swap web fonts cleanly, and size embeds (`SEO-CWV-001`, `FE-PERF-002`). Treat CWV as UX-critical and a search tiebreaker.
- JSON-LD schemas validate against active Google Search Gallery types (deprecated `HowTo`/`SearchAction` carry no penalty) and escape `<` as `\u003c` inside `dangerouslySetInnerHTML` (`SEO-SD-001`, `SEO-SD-002`).

## Standards

**Mandatory**
- Draft and unpublished content is not publicly accessible; public tokens are read-only. [CONTENT-001]
- Production robots configuration does not block indexable content. [SEO-CRAWL-001]

**Conditionally mandatory**
- Search visibility is a stated goal: titles/descriptions, canonical URLs and server-rendered primary content on all indexable templates. [SEO-META-001, SEO-CANON-001, SEO-RENDER-001]
- URLs change: permanent redirects for every changed public URL. [SEO-REDIR-001]
- Multiple locales: hreflang plus a per-locale canonical.

**Strongly recommended**
- A sitemap generated from published content. [SEO-CRAWL-002]
- Core Web Vitals measured for key templates. [FE-PERF-002]
- Rendered-page SEO audit (Lighthouse/crawler) in CI or before launch. [SEO-B-001]

**Optional / later**
- Structured data beyond basics. [SEO-SD-001]
- Edge-rendered personalization, A/B testing infrastructure, programmatic SEO pages.

## Decisions and trade-offs

- **SSG vs SSR vs ISR.** Default: SSG/ISR for content that changes less often than it is read. SSR for per-request data. CSR only for non-indexable app sections.
- **Headless CMS vs markdown in git.** Markdown-in-git suits developer-authored, low-volume content. Use a CMS for non-developer editors, workflows, scheduling and localization at scale; the cost is a vendor, preview plumbing and webhooks.
- **Trailing slash / www / case policy.** Pick one canonical form and redirect everything else; inconsistency fragments signals.
- **Pagination vs infinite scroll.** Infinite scroll needs crawlable paginated URLs underneath.

## Don't overengineer

- No SEO work (sitemaps, schema, hreflang) for authenticated apps or internal tools.
- No custom CMS when markdown or a hosted CMS fits.
- No structured-data sprawl that the page content doesn't support; mismatches can be penalized.

## How to verify

- `igc.py audit <repo> --focus seo` runs the 31 SEO checks plus SEO-critical frontend checks, using static detector `seo` and `frontend`.
- `igc.py probe seo --base-url http://localhost:PORT --ledger LEDGER` runs the stdlib live HTTP check (`SEO-B-001`): `/robots.txt`, `/sitemap.xml` (and sampled URLs), hop-validated redirects, headers (`X-Robots-Tag`, `Link`), initial raw HTML tags, and 404 canary.
- Optional Playwright/Chromium verifies raw-vs-rendered DOM parity and horizontal overflow via `igc.py probe browser` (`SEO-B-002`); mark `BLOCKED` when unavailable. External Lighthouse/Unlighthouse lab runs are imported manually via `igc.py record --evidence-kind runtime`. Never conflate lab runs with Google Search Console or CrUX field telemetry (Part C).
- Preview/draft URL without a session should return 401/404 (`igc.py probe auth` for GET routes on a local/staging instance).

## References

- Google Search Central: robots — https://developers.google.com/search/docs/crawling-indexing/robots/intro ; sitemaps — https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview ; canonicalization — https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls ; JavaScript SEO — https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics ; URL changes — https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes ; title links — https://developers.google.com/search/docs/appearance/title-link ; snippets — https://developers.google.com/search/docs/appearance/snippet ; structured data — https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data
- Lighthouse SEO audits — https://developer.chrome.com/docs/lighthouse/seo/
- Web Vitals — https://web.dev/articles/vitals
- Next.js draft mode — https://nextjs.org/docs/app/guides/draft-mode
- WCAG 2.2 — https://www.w3.org/TR/WCAG22/
