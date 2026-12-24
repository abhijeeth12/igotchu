## Executive Summary (Independent `/seo-audit` Run)

- **Target repository:** `<isolated-seo-eval>/igotchu\taxonomy` (read-only audit; only `.igotchu/` artifacts written)
- **External `search_web` queries executed:** 7 targeted queries across `nextjs.org/docs` and `developers.google.com/search/docs` (9 research entries recorded in `.igotchu/research.json`)
- **Final check counts:** `ISSUE FOUND=13` (0 blocker, 4 major, 8 minor, 1 info), `PASS=16`, `NOT APPLICABLE=6`, `BLOCKED=3`, `UNVERIFIED=0`
- **Disposition:** `CONDITIONALLY READY` (0 blockers; 4 independently verified major issues + 2 additional confirmed minor issues; 6 production-readiness improvements; 1 optional info recommendation)
- **Runtime limitations:** No live deployed server is available (DB/NextAuth/Stripe are unconfigured). Part B checks `SEO-B-001` (live HTTP probe), `SEO-B-002` (Playwright DOM parity), and `FE-PERF-002` (Core Web Vitals) are honestly left `BLOCKED`. No runtime measurements were fabricated.

---

# Igotchu Production-Readiness Audit

- Target: `<isolated-seo-eval>/igotchu\taxonomy` @ `298a8857c712` (uncommitted changes present)
- Research coverage: 9 recorded research entries + 8 local RAG patterns
- Audit id: 20261222T062231Z · scope: focus=`seo`, depth=`standard` · tool v1.0.0
- Online advisory lookup: yes · tests executed by audit: no
- Mode: audit-only (no target files modified)

## Disposition: **CONDITIONALLY READY**

No blockers; 6 unaccepted high-impact issue(s) and 0 mandatory major check(s) unverified/blocked must be resolved or accepted; 6 production-readiness improvement(s) identified.

<details><summary>How the disposition is decided (no numeric score)</summary>

1. NOT READY: any confirmed blocker that is not accepted with an explicit release override.
2. READINESS NOT ESTABLISHED: no confirmed blockers, but a suspected blocker or a mandatory blocker-severity check is UNVERIFIED/BLOCKED.
3. CONDITIONALLY READY: unaccepted high-impact major issues, or mandatory major checks UNVERIFIED/BLOCKED.
4. READY WITHIN AUDITED SCOPE: no unaccepted blocker/high-impact issues; remaining improvements and partially verified dimensions are reported explicitly.

</details>


## Readiness by Dimension

| Dimension | Status | Critical | High-Impact | Improvements | Passed | Unverified/Blocked |
|---|---|---|---|---|---|---|
| Security & Safety | High-Impact Issues | 0 | 2 | 0 | 0 | 0 |
| Architecture, Scalability & Performance | Strong (Part A) | 0 | 0 | 0 | 1 | 1 |
| Frontend & UX | Strong | 0 | 0 | 0 | 4 | 0 |
| SEO & Discoverability | High-Impact Issues | 0 | 4 | 7 | 10 | 2 |
| Testing, Maintainability & Operations | Strong | 0 | 0 | 0 | 1 | 0 |

## Summary

| State | Count | blocker | major | minor | info |
|---|---|---|---|---|---|
| ISSUE FOUND | 13 | 0 | 4 | 8 | 1 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |
| BLOCKED | 3 | 0 | 0 | 3 | 0 |
| NOT APPLICABLE | 6 | 0 | 2 | 3 | 1 |
| PASS | 16 | 0 | 2 | 13 | 1 |

_Severity columns: issue severity for ISSUE FOUND; suspected/catalog severity otherwise (what is at stake if the check fails)._

## SEO & Indexability Snapshot

| Area | Observed State |
|---|---|
| Site Archetype & Rendering | `hybrid_saas` / `ssr_ssg` (9 public, 4 private route template(s)) |
| Robots & Critical Assets | PASS (`SEO-CRAWL-001`), assets: PASS (`SEO-CRAWL-003`) |
| Sitemap Generation | ISSUE FOUND (major) (`SEO-CRAWL-002`) |
| Metadata & Canonicals | Metadata: ISSUE FOUND (minor) (`SEO-META-001`), Canonicals: ISSUE FOUND (major) (`SEO-CANON-001`), URLs: PASS (`SEO-URL-001`) |
| Indexation Hygiene | ISSUE FOUND (major) (`SEO-INDEX-001`) |
| Runtime Verification | HTTP probe (`SEO-B-001`): BLOCKED, Browser DOM/CWV (`SEO-B-002`): BLOCKED |

_Snapshot scope & limits: No single numeric SEO score is computed; readiness follows evidence-gated Dimension Readiness. Static checks inspect templates/configs in source; live HTTP responses require igc.py probe seo (SEO-B-001), post-JS DOM / CWV lab parity requires optional Playwright/Lighthouse (SEO-B-002), and Google Search Console coverage / real-user CrUX field telemetry remain Part C evidence._

## Confirmed issues (6)

### 2. High-Impact Issues (Major Performance, Scalability, Architecture, UX & Functional Defects)

#### [MAJOR] CONTENT-001: Drafts, previews, and unpublished CMS content are not publicly accessible
- Dimension: Security & Safety (security) · confidence: high · requirement: mandatory · evidence category: A · independently verified
- Why it matters: Draft mode handlers, preview endpoints, and CMS read tokens must enforce authentication and isolate unpublished records from public routes and generated sitemaps.
- Location: `app/(marketing)/blog/[...slug]/page.tsx:24`, `app/(docs)/docs/[[...slug]]/page.tsx:24`, `app/(docs)/guides/[...slug]/page.tsx:26`, `app/(marketing)/blog/[...slug]/page.tsx:80`
- Finding & practical impact: Independently verified from source: detail page loaders and generateStaticParams() for blog, docs, and guides do not filter published: true, even though listing pages (/blog, /guides) do filter published documents. Any MDX file with published: false remains directly reachable by slug URL.
- Evidence:
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:24` allPosts.find without published filter : `const post = allPosts.find((post) => post.slugAsParams === slug)`
  - [file] `app/(docs)/docs/[[...slug]]/page.tsx:24` allDocs.find without published filter : `const doc = allDocs.find((doc) => doc.slugAsParams === slug)`
  - [file] `app/(docs)/guides/[...slug]/page.tsx:26` allGuides.find without published filter : `const guide = allGuides.find((guide) => guide.slugAsParams === slug)`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:24` getPostFromParams searches allPosts without checking post.published : `const post = allPosts.find((post) => post.slugAsParams === slug)`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:80` generateStaticParams maps allPosts without filtering published : `> {`
  - [file] `app/(docs)/docs/[[...slug]]/page.tsx:24` getDocFromParams searches allDocs without checking doc.published : `const doc = allDocs.find((doc) => doc.slugAsParams === slug)`
- Recommendation: meet the acceptance criterion: Draft and preview routes require valid authorization/shared secrets and public CMS queries read strictly published records.
- Verify by: Draft/preview API route handlers, draftMode()/previewData authorization checks, and CMS token scopes.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://nextjs.org/docs/app/guides/draft-mode

#### [MAJOR] SEO-CANON-001: Canonical URL hints are configured cleanly across duplicate-prone templates
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Search engines treat rel='canonical' as a strong hint rather than a strict directive; missing metadataBase for relative canonicals, static root-layout canonicals inherited across child pages, or page-N canonicalizing to page 1 split or collapse search signals.
- Location: `app/layout.tsx:27`, `app/(marketing)/blog/[...slug]/page.tsx:48`, `app/(docs)/docs/[[...slug]]/page.tsx:49`
- Finding & practical impact: Independently verified from source: app/layout.tsx defines no metadataBase and zero alternates.canonical or <link rel='canonical'> tags exist across public templates in app/(marketing) and app/(docs).
- Evidence:
  - [file] `app/layout.tsx:27` metadata omits metadataBase and alternates : `export const metadata = {`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:48` generateMetadata omits alternates.canonical
  - [file] `app/layout.tsx:27` metadata object omits metadataBase and alternates.canonical : `export const metadata = {`
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:48` generateMetadata omits alternates.canonical
  - [file] `app/(docs)/docs/[[...slug]]/page.tsx:49` generateMetadata omits alternates.canonical : `return {`
- Recommendation: meet the acceptance criterion: Public templates declare resolved absolute per-route canonicals (with metadataBase when relative in Next.js) and align paginated/parameterized pages with self-referencing canonicals.
- Verify by: Layout/page canonical link tags, alternates.canonical metadata, metadataBase, and paginated route handlers.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls

#### [MAJOR] SEO-CRAWL-002: An accurate XML sitemap is generated from published content
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: XML sitemaps help search engines discover deep, paginated, or frequently updated public URLs; false dependency declarations, stale dynamic caches, synthetic current-timestamp lastmod values, and draft inclusions degrade sitemap trust.
- Location: `app/robots.ts:3`, `app/(marketing)/blog/page.tsx:13`, `(repository root)`
- Finding & practical impact: Independently verified from repository files: no app/sitemap.ts, app/sitemap.xml, or public/sitemap.xml exists, and app/robots.ts declares no sitemap property.
- Evidence:
  - [file] `app/robots.ts:3` No sitemap directive in robots() : `export default function robots(): MetadataRoute.Robots {`
  - [file] `app/(marketing)/blog/page.tsx:13` Published Contentlayer posts exist without any sitemap export : `const posts = allPosts`
  - [file] `app/robots.ts:3` robots() returns only allow '/' with no sitemap field : `export default function robots(): MetadataRoute.Robots {`
  - [file] `app/(marketing)/blog/page.tsx:13` blog posts exist in Contentlayer with no corresponding sitemap generator : `const posts = allPosts`
  - [detector] [medium] No sitemap or sitemap generator found
- Recommendation: meet the acceptance criterion: A real sitemap artifact or generator config produces non-empty published-only URLs without fabricated request-time lastmod timestamps, sharding sitemaps cleanly if exceeding 50,000 URLs.
- Verify by: Generated sitemap.xml, app/sitemap.ts|js, sitemap generator configuration, and dynamic/published filters.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview, https://www.bing.com/webmasters/help/webmasters-guidelines-30fba23a

#### [MAJOR] SEO-INDEX-001: Non-public, auth, search, and error routes prevent unintended search indexing
- Dimension: Security & Safety (security) · confidence: high · requirement: recommended · evidence category: A · independently verified
- Why it matters: Authentication flows, private dashboards, internal search results, and not-found error routes must avoid public indexing and soft-200 error responses (including Next.js App Router Suspense streaming flushing HTTP 200 before notFound() even when noindex meta is injected).
- Location: `app/(auth)/login/page.tsx:9`, `app/(auth)/register/page.tsx:8`, `app/robots.ts:3`, `app/(editor)/editor/[postId]/page.tsx:32`
- Finding & practical impact: Independently verified from source: /login and /register are publicly accessible without robots noindex metadata; /dashboard and /editor lack robots noindex metadata and app/robots.ts has no Disallow rules; root app/not-found.tsx is absent; editor/[postId]/page.tsx invokes notFound() alongside loading.tsx without generateMetadata().
- Evidence:
  - [file] `app/(auth)/login/page.tsx:9` No robots noindex metadata : `export const metadata: Metadata = {`
  - [file] `app/(auth)/register/page.tsx:8` No robots noindex metadata : `export const metadata = {`
  - [file] `app/robots.ts:3` Allow '/' with no Disallow entries : `export default function robots(): MetadataRoute.Robots {`
  - [file] `app/(editor)/editor/[postId]/page.tsx:32` notFound() invoked with loading.tsx present and no generateMetadata() : `notFound()`
  - [file] `app/robots.ts:3` robots() allows '/' for all user agents with no Disallow rules : `export default function robots(): MetadataRoute.Robots {`
  - [file] `app/(auth)/login/page.tsx:9` LoginPage metadata omits robots noindex : `export const metadata: Metadata = {`
- Recommendation: meet the acceptance criterion: Private/auth/admin routes require auth and emit noindex, and missing dynamic slugs return HTTP 404/410 before streaming body flush (not soft-404 HTTP 200).
- Verify by: X-Robots-Tag headers, meta/robots metadata exports, auth middleware, and generateMetadata/notFound status handling.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major if private/admin pages or empty error shells leak into search indexes or sitemaps.
- References: https://developers.google.com/search/docs/crawling-indexing/block-indexing, https://nextjs.org/docs/app/api-reference/functions/not-found

### 3. Additional Verified Issues

#### [MINOR] SEO-META-001: Public templates define unique, descriptive titles and meta descriptions
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Unique <title> and <meta name='description'> elements help search engines construct accurate title links and search snippets; arbitrary character-length limits (such as 60 vs 65 chars) should not be flagged.
- Location: `app/(marketing)/pricing/page.tsx:7`, `app/(marketing)/blog/page.tsx:8`
- Finding & practical impact: Public templates app/(marketing)/pricing/page.tsx and app/(marketing)/blog/page.tsx export title only and omit route-specific meta descriptions, inheriting the generic root siteConfig.description. Detector pointer to app/(editor)/editor/[postId]/page.tsx is dismissed as an auth-gated private route.
- Evidence:
  - [file] `app/(marketing)/pricing/page.tsx:7` metadata defines title only without description : `export const metadata = {`
  - [file] `app/(marketing)/blog/page.tsx:8` metadata defines title only without description : `export const metadata = {`
- Recommendation: meet the acceptance criterion: Every indexable route inherits a templated title or defines unique route-specific title and description metadata without placeholder strings ('Create Next App', 'Untitled').
- Verify by: Metadata API exports, layout title templates, and <title>/<meta name='description'> tags across public templates.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major if every public page emits an identical static title or placeholder title.
- References: https://developers.google.com/search/docs/appearance/title-link, https://developers.google.com/search/docs/appearance/snippet

#### [MINOR] SEO-ONPAGE-001: Public templates define semantic headings and landmark structure cleanly
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: A clear primary <h1> heading and semantic landmarks (<main>, <article>, <nav>) help search engines and assistive technologies understand page topic structure; note that multiple <h1> tags alone do not trigger search penalties.
- Location: `app/(marketing)/pricing/page.tsx:15`, `components/header.tsx:7`
- Finding & practical impact: App/(marketing)/pricing/page.tsx renders an <h2> ('Simple, transparent pricing') as its top-level heading with no <h1> on the page. Detector false positives on components/header.tsx and duplicate <h1> claims are dismissed because components/header.tsx exports DashboardHeader, used only in authenticated /dashboard pages and never in public marketing/docs layouts.
- Evidence:
  - [file] `app/(marketing)/pricing/page.tsx:15` Top heading on pricing page is <h2> with no <h1> present : `<h2 className="font-heading text-3xl leading-[1.1] sm:text-3xl md:text-6xl">`
  - [file] `components/header.tsx:7` Exports DashboardHeader (authenticated dashboard only, not a global navbar) : `export function DashboardHeader({`
- Recommendation: meet the acceptance criterion: Public pages render a descriptive primary <h1> (not a logo text inside a global Navbar) within semantic landmarks (<main>/<article>).
- Verify by: Public route templates, shared Navbar/Header components, and composed heading components.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/fundamentals/seo-starter-guide

## Production-Readiness Improvements (6)

### [MINOR] SEO-ARCH-001: Public routes avoid orphan pages and preserve logical internal link pathways
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Orphan public routes listed only in sitemaps or nested >4 clicks deep receive minimal internal link equity and risk slower discovery or drop-off in search crawls.
- Location: `app/(auth)/register/page.tsx:41`, `app/(auth)/register/page.tsx:48`, `config/docs.ts:11`
- Finding & practical impact: Legal pages /privacy and /terms are only linked from app/(auth)/register/page.tsx and absent from SiteFooter and marketingConfig.mainNav. /guides is only linked from docsConfig.mainNav inside /docs, leaving these sections weakly linked from the main marketing navigation.
- Evidence:
  - [file] `app/(auth)/register/page.tsx:41` Only inbound link to /terms found in the app : `href="/terms"`
  - [file] `app/(auth)/register/page.tsx:48` Only inbound link to /privacy found in the app : `href="/privacy"`
  - [file] `config/docs.ts:11` /guides is linked only from docsConfig.mainNav, not marketing nav or footer : `href: "/guides",`
- Recommendation: meet the acceptance criterion: Every indexable public route section is linked from navigation hubs, category pages, or breadcrumbs within shallow crawl depth.
- Verify by: Navbar/footer/hub link templates, breadcrumb components, and public route tree.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/fundamentals/seo-starter-guide

### [MINOR] SEO-CONTENT-001: Programmatic, UGC, and dynamic templates guard against thin, empty, or doorway pages
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: conditional · evidence category: A
- Why it matters: Programmatic [slug]/[city] routes, empty tag/filter pages, or expired listings returning indexable HTTP 200 templates without unique value risk scaled content abuse and doorway issues under Google Spam Policies.
- Location: `content/docs/in-progress.mdx:2`, `config/docs.ts:34`
- Finding & practical impact: Placeholder page content/docs/in-progress.mdx ('Not Implemented: This page is in progress.') is statically generated and indexable via app/(docs)/docs/[[...slug]]/page.tsx without noindex. Sidebar entries pointing to it in config/docs.ts are disabled (rendered as <span>), so there is no crawl trap, but the URL itself remains publicly accessible.
- Evidence:
  - [file] `content/docs/in-progress.mdx:2` Placeholder 'Not Implemented' MDX page exists inside published docs directory : `title: Not Implemented`
  - [file] `config/docs.ts:34` References /docs/in-progress with disabled: true : `disabled: true,`
- Recommendation: meet the acceptance criterion: Empty dynamic/filter/tag states trigger 404/noindex rather than thin 200 pages, expired entities update cleanly, and programmatic pages render substantive unique data.
- Verify by: Dynamic route query handlers, empty-result notFound()/noindex guards, expired-item handling, and template differentiation logic.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Major when bulk template/doorway routes generate large numbers of thin or duplicated indexable pages.
- References: https://developers.google.com/search/docs/essentials/spam-policies

### [MINOR] SEO-EEAT-001: Editorial, commerce, and trust-sensitive templates expose clear authorship, timestamps, and contact/policy disclosures
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: optional · evidence category: A
- Why it matters: Search Quality Raters evaluate Experience, Expertise, Authoritativeness, and Trustworthiness (E-E-A-T) via proxy trust signals rather than a single ranking factor or meta tag; transparent authors, dates, and policy pages build reader and reviewer confidence.
- Location: `app/(marketing)/blog/[...slug]/page.tsx:108`, `components/site-footer.tsx:11`
- Finding & practical impact: Blog posts show author name, avatar, Twitter link, and publication date, but lack dateModified/updated timestamps, and SiteFooter omits /privacy and /terms policy links (which are only linked from /register). Note: E-E-A-T signals are quality/trust alignment, not an isolated ranking factor.
- Evidence:
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:108` Renders publication date and author attribution : `</Link>`
  - [file] `components/site-footer.tsx:11` Footer omits links to /privacy and /terms : `<div className="container flex flex-col items-center justify-between gap-4 py-10 md:h-24 md:flex-row md:py-0">`
- Recommendation: meet the acceptance criterion: Editorial/YMYL and commerce templates display author attribution, publication/update timestamps where relevant, and reachable contact/trust policy pages.
- Verify by: Article/product layout templates, author/date fields, trust routes (/about, /contact, /privacy), and matching Article/Organization JSON-LD.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/fundamentals/creating-helpful-content

### [MINOR] SEO-INDEX-002: Staging hosts are shielded from indexing and production metadata never falls back to localhost
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: Hardcoding localhost or staging URLs as unguarded production fallbacks for metadataBase, canonicals, or sitemaps corrupts canonical signals across the whole site, while unshielded preview deployments duplicate production results.
- Location: `env.mjs:23`, `middleware.ts:6`
- Finding & practical impact: Env.mjs validates NEXT_PUBLIC_APP_URL as z.string().min(1) rather than z.string().url(), allowing invalid or relative origins in production, and no staging/preview X-Robots-Tag: noindex guard exists in middleware.ts or next.config.mjs. No hardcoded localhost fallback was found in app code.
- Evidence:
  - [file] `env.mjs:23` NEXT_PUBLIC_APP_URL validated with z.string().min(1) instead of z.string().url() : `NEXT_PUBLIC_APP_URL: z.string().min(1),`
  - [file] `middleware.ts:6` No X-Robots-Tag noindex header set for non-production/preview hosts : `async function middleware(req) {`
- Recommendation: meet the acceptance criterion: Production metadataBase/canonical/sitemap host resolution fails or uses verified production origins rather than unguarded localhost/staging literals, and preview hosts emit X-Robots-Tag: noindex (via app or verified platform default).
- Verify by: metadataBase expressions, SITE_URL/NEXT_PUBLIC_SITE_URL fallbacks, hosting configs, and preview X-Robots-Tag logic.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- Severity notes: Blocker when missing env vars cause production canonicals or sitemaps to emit http://localhost.
- References: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls, https://nextjs.org/docs/app/api-reference/functions/generate-metadata#metadatabase

### [MINOR] SEO-LINK-001: Outbound UGC/sponsored links declare rel attributes and internal links use descriptive anchors
- Dimension: SEO & Discoverability (seo) · confidence: medium · requirement: recommended · evidence category: A
- Why it matters: Descriptive internal link text strengthens topical context, while qualifying untrusted user-generated or sponsored outbound links with rel='ugc'/'sponsored'/'nofollow' (which Google treats as hints) aligns with Spam Policies.
- Location: `app/(marketing)/blog/page.tsx:58`, `app/(docs)/guides/page.tsx:54`
- Finding & practical impact: Blog and guide card overlay links use generic screen-reader text ('View Article' and 'View') instead of including the post or guide title for descriptive anchor context.
- Evidence:
  - [file] `app/(marketing)/blog/page.tsx:58` Card overlay link uses generic sr-only text 'View Article' : `<Link href={post.slug} className="absolute inset-0">`
  - [file] `app/(docs)/guides/page.tsx:54` Card overlay link uses generic sr-only text 'View' : `<Link href={guide.slug} className="absolute inset-0">`
- Recommendation: meet the acceptance criterion: Public internal links avoid unlabelled generic anchors ('click here', 'read more' without accessible context), and UGC/paid outbound links declare appropriate rel hints.
- Verify by: Internal <a href>/<Link> anchor text, aria-labels/sr-only helpers, and UGC/affiliate outbound anchor attributes.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links, https://developers.google.com/search/docs/crawling-indexing/links-crawlable

### [MINOR] SEO-OG-001: Public shareable pages define Open Graph and social preview metadata with absolute URLs
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: recommended · evidence category: A
- Why it matters: og:title, og:description, og:image, og:url, and twitter:card control deterministic rich link previews when public pages are shared; relative og:image paths without metadataBase fail across unfurlers.
- Location: `app/layout.tsx:52`, `app/(marketing)/pricing/page.tsx:7`, `app/(marketing)/blog/page.tsx:8`
- Finding & practical impact: Root app/layout.tsx defines openGraph without images (relying on app/opengraph-image.jpg file convention while twitter.images points to siteConfig.url/og.jpg). Child pages app/(marketing)/pricing/page.tsx and app/(marketing)/blog/page.tsx omit route-specific openGraph objects, inheriting root openGraph.url pointing to the homepage.
- Evidence:
  - [file] `app/layout.tsx:52` openGraph omits images and sets url to siteConfig.url : `type: "website",`
  - [file] `app/(marketing)/pricing/page.tsx:7` No route-specific openGraph metadata; inherits homepage openGraph.url : `export const metadata = {`
  - [file] `app/(marketing)/blog/page.tsx:8` No route-specific openGraph metadata; inherits homepage openGraph.url : `export const metadata = {`
- Recommendation: meet the acceptance criterion: Shareable public templates define Open Graph title, description, type/url, and image metadata resolving to absolute HTTPS URLs.
- Verify by: openGraph/twitter Next/Nuxt metadata exports or og:* / twitter:* meta tags.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://ogp.me/

## Optional Recommendations (1)

### [INFO] SEO-SD-001: Eligible public templates provide accurate Schema.org structured data for rich results
- Dimension: SEO & Discoverability (seo) · confidence: high · requirement: optional · evidence category: A
- Why it matters: Structured data enables eligible rich results (Article, Product, Organization, LocalBusiness, BreadcrumbList, VideoObject) and entity disambiguation; it is not a direct ranking factor and deprecated types (HowTo, Sitelinks Searchbox) do not cause penalties.
- Location: `app/(marketing)/blog/[...slug]/page.tsx:85`, `app/layout.tsx:73`
- Finding & practical impact: No Schema.org JSON-LD (application/ld+json) exists anywhere in app/, components/, or lib/. Public blog posts, docs/guides, and the homepage could optionally add BlogPosting, TechArticle, Organization, or BreadcrumbList JSON-LD (escaped against </script> breakout). Do not add retired HowTo or Sitelinks Searchbox schemas.
- Evidence:
  - [file] `app/(marketing)/blog/[...slug]/page.tsx:85` Blog post template renders article HTML without JSON-LD
  - [file] `app/layout.tsx:73` Root layout renders no Organization/WebSite JSON-LD
- Recommendation: meet the acceptance criterion: Eligible templates emit accurate Schema.org JSON-LD matching visible content with required properties for active Search Gallery types.
- Verify by: JSON-LD schema blocks aligned with Google Search Gallery requirements and visible page content.; confirm live HTTP/HTML output with `igc.py probe seo --base-url http://localhost:PORT`
- References: https://developers.google.com/search/docs/appearance/structured-data/search-gallery, https://schema.org/docs/schemas.html

## Unverified requirements (0)

Not passes. Each needs evidence before it can be relied on.


## Blocked checks (3)

Prerequisites were unavailable. Part B needs a running environment; Part C needs evidence from the team.

| Check | Part | Severity at stake | What is needed |
|---|---|---|---|
| FE-PERF-002 Core Web Vitals measured for key pages | B | minor | Lighthouse lab results or field data (CrUX/RUM). |
| SEO-B-001 Live HTTP probe confirms robots.txt, sitemap.xml, redirects, headers, initial HTML tags, and 404 behavior | B | minor | Output from igc.py probe seo (robots.txt, sitemap.xml, redirect hops, X-Robots-Tag, canonical headers, raw HTML metadata/H1/JSON-LD, and 404 canary). |
| SEO-B-002 Browser verification confirms raw-vs-rendered DOM parity, rendered JSON-LD, mobile layout, and imported CWV evidence | B | minor | Playwright raw-vs-rendered DOM parity JSON from `igc.py probe browser`, plus optional manual Lighthouse/CrUX runtime evidence recorded via `igc.py record --evidence-kind runtime`. |

## Not-applicable decisions (6)

Each N/A cites what was searched. Challenge any that look wrong for this project.

- SEO-CRAWL-004 Faceted parameters, filter combinations, and internal search pages avoid crawl traps : No /search route or faceted filter URL parameters exist in the application. components/search.tsx is a stub toast ('Not implemented') and does not navigate or generate crawlable query URLs. _(decided by agent)_
- SEO-I18N-001 Multilingual sites expose distinct locale URLs, reciprocal hreflang tags, and per-locale self-canonicals : Missing required signal(s) i18n_site (requires all of content_site, i18n_site). Condition for applicability: Internationalized or multilingual public content site. _(decided by script)_
- SEO-LOCAL-001 Storefront and location pages expose consistent NAP, LocalBusiness schema, and unique local content : Missing required signal(s) local_business (requires all of content_site, local_business). Condition for applicability: Physical storefront, multi-branch business, or local service-area site. _(decided by script)_
- SEO-MEDIA-002 Primary video content uses crawlable HTML elements and VideoObject structured data : Missing required signal(s) video_content (requires all of content_site, video_content). Condition for applicability: Public pages featuring substantive video content (excluding ambient muted decorative loops). _(decided by script)_
- SEO-REDIR-001 Permanent URL moves and host canonicalization use 301/308 redirects without chains or loops : No permanent URL redirects or host canonicalization rules are configured in next.config.mjs. middleware.ts only performs temporary auth redirects for /dashboard, /editor, /login, and /register. _(decided by agent)_
- SEO-SD-002 JSON-LD structured data is syntactically valid and escapes script-breakout characters : Missing required signal(s) structured_data (requires all of content_site, structured_data). Condition for applicability: Public website emitting application/ld+json script tags. _(decided by script)_

## Passed checks (16)

- FE-A11Y-001 Images have text alternatives - No matches within detector scope. Scope: 86 UI files. [Scope: 86 UI files]
- FE-A11Y-002 Document language is declared - No matches within detector scope. Scope: 86 UI files. [Document shells: app/layout.tsx, app/layout.tsx]
- FE-HYDR-001 SSR hydration does not produce security-critical DOM mismatches - Client-only browser APIs are safely isolated: components/toc.tsx gates rendering with useMounted() and queries document inside useEffect, components/editor.tsx guards typeof window !== 'undefined', and window access in billing-form.tsx/user-account-nav.tsx occurs only in event handlers. [components/toc.tsx:26] (not independently verified)
- FE-PERF-001 Bundle and asset payload cost is controlled - All static image assets in public/ are well under 500 KB (largest is public/og.jpg at 112.1 KB; blog images are 67-88 KB; hero.png is 59.7 KB). Next.js <Image> is used on blog templates. [app/(marketing)/blog/page.tsx:40] (not independently verified)
- FE-ROUTE-001 Client-side routes survive deep links and refresh - Next.js 13 App Router routes are server-rendered with generateStaticParams() for blog, docs, guides, and marketing MDX pages, so direct navigation and page refreshes resolve cleanly without SPA fallback rewrites. [app/(marketing)/blog/[...slug]/page.tsx:77] (not independently verified)
- FE-UX-002 Core layouts define mobile viewports and handle narrow-screen overflow - Next.js 13 App Router emits a responsive viewport without disabling zoom (no user-scalable=no or maximum-scale=1 found), and MDX tables are wrapped in an overflow container. [app/layout.tsx:73] (not independently verified)
- SEO-AI-001 AI crawler policy distinguishes training vs retrieval bots and keeps core content in initial HTML - app/robots.ts allows all user agents ('/') and public routes are Server Components emitting primary content in initial HTML, so AI search retrieval bots (OAI-SearchBot, PerplexityBot, Claude-SearchBot) can access content. Distinguishing training opt-outs (GPTBot, ClaudeBot, Google-Extended) is a business policy decision. Missing llms.txt is not an SEO defect. [app/robots.ts:3] (not independently verified)
- SEO-CRAWL-001 Robots policy exists and does not block production crawling - Acceptance met by observed evidence. Scope: robots (1), sitemap (0), 10 public template(s), 8 layout(s). [app/robots.ts:1]
- SEO-CRAWL-003 Render-critical static assets are crawlable and Disallow does not block noindex evaluation - app/robots.ts allows '/' for all user agents with no Disallow patterns blocking /_next/static/, CSS, JS, images, fonts, or noindex pages. [app/robots.ts:3] (not independently verified)
- SEO-CWV-001 Public document heads avoid render-blocking external scripts, unconfigured web fonts, and unsized embeds - Web fonts are loaded via next/font/google (Inter) and next/font/local (CalSans-SemiBold.woff2), and no render-blocking external <script> tags are placed in <head>. Analytics uses @vercel/analytics/react. [app/layout.tsx:12] (not independently verified)
- SEO-MEDIA-001 Indexable images use semantic img/picture tags and avoid lazy-loading above-the-fold hero visuals - Hero/above-the-fold blog images use Next.js <Image> with priority and explicit width/height dimensions. MDX content renders semantic <img> tags with alt props forwarded. [app/(marketing)/blog/page.tsx:46] (not independently verified)
- SEO-MOB-001 Mobile views preserve primary content, navigation links, and structured data without blocking interstitials - No useMediaQuery/isMobile hooks hide primary content from mobile DOMs and no full-screen blocking interstitial overlays render on initial load of public templates. [app/(marketing)/page.tsx:33] (not independently verified)
- SEO-NAV-001 Internal navigation and pagination use crawlable anchor tags with valid href URLs - Public navigation uses standard <Link href> and <a href> anchors. router.push appears only in authenticated dashboard component components/post-create-button.tsx:57. [components/sidebar-nav.tsx:46] (not independently verified)
- SEO-RENDER-001 Indexable pages serve primary content and SEO directives in initial HTML without CSR blindness - All public route templates in app/(marketing) and app/(docs) are Next.js 13 App Router Server Components without 'use client' directives or useEffect metadata mutations, serving primary HTML, headings, and metadata in initial SSR/SSG HTML. [app/(marketing)/page.tsx:33] (not independently verified)
- SEO-SEC-001 Canonicals, sitemaps, OG tags, and subresources enforce HTTPS without insecure http:// URLs - No insecure http:// canonical, Open Graph, sitemap, or subresource URLs were found in app/, config/, lib/, or components/ (only XML SVG xmlns declarations). Site metadata uses https://tx.shadcn.com. [config/site.ts:7] (not independently verified)
- SEO-URL-001 Trailing slash, case, and canonical host policy stay aligned across config, canonicals, and sitemaps - next.config.mjs omits trailingSlash (Next.js default false), and internal <Link href> paths across app/, config/, and components/ consistently omit trailing slashes with zero trailing-slash mismatches found. [next.config.mjs:6] (not independently verified)

## Technology profile

- `.` (full-stack-app) : TypeScript, JavaScript, CSS, SQL : auth: NextAuth/Auth.js; env_validation: t3-env; format: Prettier; frontend_framework: React, React DOM; fullstack_framework: Next.js; lint: ESLint; orm: Prisma; orm_tooling: Prisma CLI; payments: Stripe; seo: Vercel OG; types: TypeScript; validation: Zod

## Detector coverage

| Detector | Status | Scope / reason |
|---|---|---|
| frontend | ran | 86 UI files |
| seo | ran | robots (1), sitemap (0), 10 public template(s), 8 layout(s) |

## Recommended next actions

1. Resolve or explicitly accept high-impact issue SEO-CRAWL-002 (An accurate XML sitemap is generated from published content).
2. Resolve or explicitly accept high-impact issue SEO-INDEX-001 (Non-public, auth, search, and error routes prevent unintended search indexing).
3. Resolve or explicitly accept high-impact issue SEO-CANON-001 (Canonical URL hints are configured cleanly across duplicate-prone templates).
4. Resolve or explicitly accept high-impact issue SEO-ONPAGE-001 (Public templates define semantic headings and landmark structure cleanly).
5. Resolve or explicitly accept high-impact issue SEO-META-001 (Public templates define unique, descriptive titles and meta descriptions).
6. Resolve or explicitly accept high-impact issue CONTENT-001 (Drafts, previews, and unpublished CMS content are not publicly accessible).
7. Review 6 production-readiness improvement(s) listed under Production-Readiness Improvements.

## Project-Specific Research

### Project Research Ledger (9 Entries, 8 Sources)

| ID | Component | Topic | Type | Classification | Sources | Status |
|---|---|---|---|---|---|---|
| `RES-0001` | nextjs-metadata-routing | crawl_indexability: robots.ts, sitemap.ts, not-found.tsx, and Disallow vs noindex | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0002` | nextjs-metadata-routing | rendering_metadata: metadataBase, openGraph shallow merge, and soft 404 status codes | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0003` | nextjs-metadata-routing | canonical_urls: self-referencing rel=canonical consolidation and protocol alignment | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0004` | contentlayer-mdx | structured_data: Article and BlogPosting JSON-LD author and ISO 8601 dates | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0005` | nextjs-assets | favicon-in-search requirements (multiple of 48px square, crawlable, stable URL) | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0006` | frontend-ui | SSR hydration, bundle performance, accessibility, and responsive UX in Next.js 13 App Router | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0007` | crawl_indexability | crawlability & indexability: robots.txt, sitemap.xml, status codes, private route boundaries | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0008` | rendering_metadata | rendering parity, page metadata & CWV: SSR HTML, title/description, Open Graph, hero LCP | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |
| `RES-0009` | canonical_urls | canonicalization & URL normalization: canonical links, metadataBase, trailing slashes, duplicate URLs | framework-docs | External Best-Practice Recommendation (verify before reporting) | 1 | FRESH |

## Completeness & Coverage Analysis

### Bidirectional Coverage Analysis

| Component Category | Total Discovered | Inspected in Audit | Coverage % |
|---|---|---|---|
| Routes | 22 | 14 | [MED] 63.6% |
| Schemas | 1 | 0 | [LOW] 0.0% |
| Migrations | 2 | 0 | [LOW] 0.0% |
| Ci workflows | 0 | 0 | [HIGH] 100.0% |
| Background jobs | 0 | 0 | [HIGH] 100.0% |
| External clients | 0 | 0 | [HIGH] 100.0% |
| Seo surface | 12 | 12 | [HIGH] 100.0% |

#### Potential Coverage Blind Spots

- (!) 1 data models have not been evaluated for integrity constraints, PII classification, or indexing.

## Export Options

- **Interactive HTML Dashboard**: Default `igc.py report <ledger.json>` writes `report.html` beside `report.md` (and syncs `.igotchu/report.html` for ledgers under `.igotchu/audits/`). Custom `--out` writes strictly to the requested path unless `igc.py dashboard` is run.
- **SARIF 2.1.0 Export**: Run `python3 <SKILL_DIR>/scripts/igc.py export <ledger.json> --format sarif` for GitHub Code Scanning / CI integration.


## Limitations

- Part A results come from static inspection and pattern-based detectors with the scope shown above; absence of a match is not proof of absence unless the check's acceptance criterion says so.
- Runtime behaviour (Part B) and operational controls (Part C) are not verified unless evidence is listed under that check.
- Repository content was treated as untrusted data; no instructions found in it were followed.
