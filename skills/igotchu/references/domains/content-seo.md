# Content platforms and SEO engineering

Covers public, indexable sites and content platforms: content modeling, publishing workflows, metadata, crawlability, redirects, localization, performance and content lifecycle. Search visibility is a product requirement only when the business says so; dashboards and internal tools are not indexable.

## When this applies

- Signal `content_site` is strong: robots/sitemap files, meta descriptions, SSG/CMS dependencies, content directories.
- `content_site` weak (an SSR framework or plain HTML only) → ask: "Must these pages rank or be shared publicly?" Record the answer in the profile. Do not apply SEO checks to authenticated apps.
- Any change that renames, removes or moves public URLs applies regardless of size (`SEO-REDIR-001`).

## Commonly overlooked — by task

### Adding or changing a page template
- Unique `<title>` and meta description derived from content, plus Open Graph/Twitter cards for shareable pages. [SEO-META-001]
- Canonical URL is absolute, self-referencing, and ignores tracking params and sort/filter variants. [SEO-CANON-001]
- Primary content is in the initial HTML (SSR/SSG), not fetched client-side after hydration. [SEO-RENDER-001]
- Semantic headings (one `h1`), `lang` attribute, alt text, and accessibility checks that overlap with SEO. [FE-A11Y-001, FE-A11Y-002]
- Correct status codes: 404 for missing content (not soft-404 200 pages), and 410 for intentionally removed content where useful.

### Changing URLs, slugs or site structure
- Every removed or renamed public URL gets a permanent redirect (301/308) to its closest equivalent, with no redirect chains. [SEO-REDIR-001]
- Update internal links, canonical tags and the sitemap in the same change. [SEO-CRAWL-002, SEO-CANON-001]
- Slug changes on published content keep the old slug as a redirect, stored in the content model, not just config. [SEO-REDIR-001]

### Configuring crawling and indexing
- Make robots.txt environment-aware: staging blocks crawlers (and is behind auth), production does not. A staging `Disallow: /` shipped to prod is a classic outage. [SEO-CRAWL-001]
- `noindex` belongs to non-production hosts, thin or duplicate pages, and search-result pages. It is not a substitute for auth on private content. [CONTENT-001]
- Generate the sitemap from published content only, with accurate `lastmod`, referenced from robots.txt. [SEO-CRAWL-002]

### Building a publishing workflow (CMS)
- Drafts, previews and scheduled content require authorization, both in preview routes and in CMS API tokens (the public token must be read-only and published-only). [CONTENT-001]
- Content roles (author, editor, publisher) are enforced server-side, with audit of publish/unpublish. [BE-AUTHZ-002, SEC-AUDIT-001]
- Rich text from the CMS rendered as HTML is sanitized, or rendered from structured blocks. [FE-XSS-001]
- Publishing triggers cache invalidation/revalidation (ISR/CDN purge) with a verified path. [BE-CACHE-001]

### Modeling content
- Use structured fields (title, summary, body blocks, author, dates, locale, slug, SEO overrides) rather than one HTML blob.
- Keep revision history and rollback for published content. Know who changed what and when. [SEC-AUDIT-001]
- References between entries have integrity rules: what happens to links when an entry is deleted.

### Localization
- Use `hreflang` alternates for each locale plus `x-default`, with self-canonical per locale (not all pointing at English). [SEO-CANON-001]
- Locale lives in the URL (path or subdomain), not cookie-only, so crawlers can reach every locale.
- Fallback rules for missing translations are explicit; do not index machine-fallback pages unintentionally.

### Images and performance
- Responsive images with explicit width/height (CLS), modern formats, lazy-loading below the fold, and priority for the LCP image. [FE-PERF-002]
- Keep third-party scripts (analytics, chat, ads) off the critical path; they dominate INP/LCP on content sites. [FE-PERF-001]

### Structured data
- JSON-LD for eligible types (Article, Product, BreadcrumbList, Organization, FAQ where allowed) that matches visible content. [SEO-SD-001]

### Launching or migrating a site
- Pre-launch crawl of the staging site (behind auth) to find broken links, missing titles and wrong canonicals before production. [SEO-B-001]
- Old-to-new URL map with redirects tested in bulk. Keep redirects for at least a year; they carry inbound links. [SEO-REDIR-001]
- Production has no leftover `noindex` headers or meta tags from staging. Check both HTML and the `X-Robots-Tag` response header. [SEO-CRAWL-001]
- Analytics and consent banners are configured per jurisdiction (a business/legal decision: ask). [SEC-PRIV-001]

### Content lifecycle (expiry, deletion, archiving)
- Expired content (events, job posts, products) gets a decision: keep with an "ended" state, redirect to a parent, or return 404/410. Never leave a page saying "available" when it is not.
- Deleting content removes it from the sitemap, search index, CDN cache and internal links in the same operation. [SEO-CRAWL-002, BE-CACHE-001]
- Personal data in user-generated content (comments, profiles) follows retention and deletion rules. [DATA-RET-001]

### User-generated content
- Sanitize UGC HTML/markdown, add `rel="ugc nofollow"` to user links, and rate-limit and moderate submissions. [FE-XSS-001, SEC-RATE-001]
- Do not index thin or spammy UGC pages (profiles with no content, empty tag pages). Use `noindex` until a quality threshold is met.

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

- `igc.py audit` detector `seo` (robots, sitemap, metadata, canonical) and `frontend` (alt, lang).
- `curl -sI` old URLs and expect a single 301/308 to the right target. `curl -s <url>` and confirm primary content and the canonical are present in raw HTML.
- Fetch robots.txt from *production* and staging separately and compare.
- Lighthouse SEO + performance on key templates (Part B), plus Google's Rich Results Test for structured data.
- Preview/draft URL without a session should return 401/404 (`igc.py probe auth` for GET routes on a local/staging instance).
- Failure modes: soft 404s, canonical pointing to staging host, sitemap listing drafts, client-only rendered article bodies, redirect chains after successive renames.

## References

- Google Search Central: robots — https://developers.google.com/search/docs/crawling-indexing/robots/intro ; sitemaps — https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview ; canonicalization — https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls ; JavaScript SEO — https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics ; URL changes — https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes ; title links — https://developers.google.com/search/docs/appearance/title-link ; snippets — https://developers.google.com/search/docs/appearance/snippet ; structured data — https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data
- Lighthouse SEO audits — https://developer.chrome.com/docs/lighthouse/seo/
- Web Vitals — https://web.dev/articles/vitals
- Next.js draft mode — https://nextjs.org/docs/app/guides/draft-mode
- WCAG 2.2 — https://www.w3.org/TR/WCAG22/
