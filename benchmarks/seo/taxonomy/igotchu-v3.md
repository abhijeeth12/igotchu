# Igotchu SEO Audit Summary: `taxonomy`

- **Target Repository**: `<isolated-seo-eval>/igotchu\taxonomy` (`hybrid_saas` / `ssr_ssg`, 9 public route templates, 4 private route templates)
- **Audit Workspace**: `<isolated-seo-eval>/igotchu\taxonomy\.igotchu\audits\seo-v3`
- **Disposition**: `CONDITIONALLY READY` (0 blockers, 8 confirmed issues, 3 production-readiness improvements, 2 optional unverified checks, 3 Part B blocked runtime checks)

## 1. `kb-retrieve` Matched Pattern IDs & Guides

**Pattern Cards (8):**
- `PAT-MDX-CONTENT-CORPUS`
- `PAT-HYBRID-AUTH-ROBOTS-TRAP`
- `PAT-SHARED-HEADER-H1-INVERSION`
- `PAT-A11Y-ALT-AND-CONTROLS`
- `PAT-SCHEMA-FRONTMATTER-DRIFT`
- `PAT-SYNDICATED-CANONICAL-MISSING`
- `PAT-DEAD-PUBLIC-ASSET-LINK`
- `PAT-GENERATED-HASH-ANCHOR-A11Y`

**Framework Guides (3):**
- `kb/frameworks/contentlayer-mdx.md`
- `kb/frameworks/nextjs-app-router.md`
- `kb/frameworks/waf-and-ai-crawlers.md`

## 2. `research-verify` Final Status

- **Status**: `COMPLETE` (4 recorded research entries in `.igotchu/research.json`: `RES-0001` through `RES-0004`, including out-of-catalog `content_corpus` entry mapped to `SEO-CONTENT-001`)
- **Warning / Gap Count**: `0`

## 3. Final Check Counts (`ledger.json` / `report.md`)

| State | Count |
|---|---|
| `PASS` | 16 |
| `ISSUE FOUND` | 11 (8 confirmed issues + 3 production-readiness improvements) |
| `UNVERIFIED` | 2 (both optional: `SEO-EEAT-001`, `SEO-SD-001`) |
| `BLOCKED` | 3 (Part B runtime checks: `SEO-B-001`, `SEO-B-002`, `FE-PERF-002`) |
| `NOT APPLICABLE` | 6 (`SEO-CRAWL-004`, `SEO-REDIR-001`, `SEO-I18N-001`, `SEO-LOCAL-001`, `SEO-MEDIA-002`, `SEO-SD-002`) |

## 4. Every `ISSUE FOUND` Item (with exact `file:line` and concise evidence)

### Confirmed Issues (8)

1. **`SEO-CONTENT-001` [MAJOR, high confidence, issue]**: Published MDX pages contain Lorem Ipsum placeholder text, verbatim duplicated sample bodies, and duplicate frontmatter titles.
   - `content/pages/privacy.mdx:6` and `content/pages/terms.mdx:6`: published legal pages contain Latin Lorem Ipsum placeholder text.
   - `content/blog/deploying-next-apps.mdx:10` (and 3 peer blog posts: `dynamic-routing-static-regeneration.mdx`, `preview-mode-headless-cms.mdx`, `server-client-components.mdx`) plus `content/guides/build-blog-using-contentlayer-mdx.mdx:1` (and `using-next-auth-next-13.mdx`): verbatim duplicated Tailwind Typography sample body.
   - `content/docs/index.mdx:2` and `content/docs/documentation/index.mdx:2`: duplicate frontmatter `title: Documentation` in the `docs` collection.

2. **`FE-A11Y-001` [MINOR, high confidence, issue]**: Generic placeholder image `alt` text, unlabeled search input, and missing `aria-expanded` on mobile menu toggle.
   - `components/user-avatar.tsx:15`: `<AvatarImage alt="Picture" src={user.image} />` uses generic placeholder alt text.
   - `content/blog/deploying-next-apps.mdx:71` (and 6 other MDX files): `<Image alt="Image" />` uses generic placeholder alt text.
   - `components/search.tsx:25`: `<Input type="search" placeholder="Search documentation..." />` lacks an explicit `<label>` or `aria-label`.
   - `components/main-nav.tsx:50`: mobile menu toggle `<button>` lacks `aria-expanded`.

3. **`SEO-ARCH-001` [MINOR, high confidence, issue]**: Broken internal docs links and unguarded disabled pagination destinations.
   - `content/docs/index.mdx:8`: Markdown link `[ContentLayer](/docs/documentation/contentlayer)` targets a non-existent route.
   - `content/docs/index.mdx:30`, `content/docs/index.mdx:38`, `content/docs/index.mdx:46`: `<Card href="/docs/marketing" disabled>`, `/docs/app`, and `/docs/blog` point to non-existent routes.
   - `components/pager.tsx:48`: `flatten(docsConfig.sidebarNav)` does not filter `disabled: true` entries (such as `/docs/in-progress` in `config/docs.ts`).

4. **`SEO-CANON-001` [MINOR, high confidence, issue]**: Missing `metadataBase` and missing `alternates.canonical` on public templates.
   - `app/layout.tsx:28`: `metadata` export omits `metadataBase`.
   - `app/(marketing)/blog/[...slug]/page.tsx:46`, `app/(docs)/docs/[[...slug]]/page.tsx:49`, `app/(docs)/guides/[...slug]/page.tsx:44`, `app/(marketing)/[...slug]/page.tsx:44`: `generateMetadata` sets `openGraph.url` via `absoluteUrl(...)` but omits `alternates.canonical`.

5. **`SEO-CRAWL-002` [MINOR, high confidence, issue]**: No XML sitemap or sitemap generator exists.
   - `app/robots.ts:1`: declares `allow: "/"` with no `sitemap` field, and no `app/sitemap.ts` or `public/sitemap.xml` exists in the repository.

6. **`SEO-INDEX-001` [MINOR, high confidence, issue]**: Auth routes lack `noindex`, root `not-found.tsx` is missing, and streaming `notFound()` lacks pre-flush check.
   - `app/(auth)/login/page.tsx:9` and `app/(auth)/register/page.tsx:8`: `metadata` sets `title` and `description` without `robots: { index: false }`.
   - `app/(editor)/editor/[postId]/page.tsx:32`: invokes `notFound()` alongside `app/(editor)/editor/[postId]/loading.tsx` without a `generateMetadata()` existence check.
   - Root `app/not-found.tsx` is absent.

7. **`SEO-NAV-001` [MINOR, high confidence, issue]**: Disabled navigation and pagination entries emit invalid/non-crawlable links.
   - `components/pager.tsx:48`: `DocsPager` flattens `docsConfig.sidebarNav` without filtering `disabled: true` items, risking `/docs/in-progress` links.
   - `components/main-nav.tsx:34`: disabled `MainNav` items render `href="#"`.

8. **`SEO-ONPAGE-001` [MINOR, high confidence, issue]**: Missing `<h1>` on pricing page and skipped heading levels in docs sidebar.
   - `app/(marketing)/pricing/page.tsx:14`: `PricingPage` omits `<h1>` and starts directly at `<h2>` (`Simple, transparent pricing`).
   - `components/sidebar-nav.tsx:20`: `DocsSidebarNav` renders `<h4>` without preceding `<h2>` or `<h3>` heading levels.
   - *(Note: The detector's `components/header.tsx:15` shared-header duplicate-`<h1>` hit was dismissed as a false positive because `components/header.tsx` is `DashboardHeader`, used only in private dashboard routes.)*

### Production-Readiness Improvements (3)

9. **`SEO-INDEX-002` [MINOR, high confidence, improvement]**: `metadataBase`, URL validation, and preview-host `noindex` hardening.
   - `app/layout.tsx:28`: `RootLayout` `metadata` lacks `metadataBase`.
   - `env.mjs:23`: `NEXT_PUBLIC_APP_URL` uses `z.string().min(1)` without `.url()`.
   - `middleware.ts:1`: no `X-Robots-Tag: noindex` header logic for staging/preview hosts.

10. **`SEO-META-001` [MINOR, high confidence, improvement]**: Public landing, pricing, and blog index pages lack unique route-specific metadata.
    - `app/(marketing)/page.tsx:35`: no route-specific `metadata` export (inherits root layout defaults).
    - `app/(marketing)/pricing/page.tsx:7` and `app/(marketing)/blog/page.tsx:8`: export `title` without route-specific `description`.
    - *(Note: The detector's `app/(editor)/editor/[postId]/page.tsx:1` hit was dismissed because it is a private authenticated route.)*

11. **`SEO-OG-001` [MINOR, high confidence, improvement]**: Duplicated Open Graph image file and missing `openGraph.images` in root layout.
    - `app/opengraph-image.jpg:1` and `public/og.jpg:1`: byte-identical duplicates (SHA-256 `2df77871d9e757b9`).
    - `app/layout.tsx:52`: `openGraph` omits an explicit `images` array while `twitter.images` references `${siteConfig.url}/og.jpg`.

## 5. Notable `UNVERIFIED` / `BLOCKED` Items

- **`SEO-EEAT-001` [UNVERIFIED, minor, optional]**: Blog posts render author and publication date (`app/(marketing)/blog/[...slug]/page.tsx:113-138`), but legal/policy pages (`content/pages/privacy.mdx:6`, `content/pages/terms.mdx:6`) contain Lorem Ipsum.
- **`SEO-SD-001` [UNVERIFIED, info, optional]**: No `application/ld+json` Schema.org structured data (`BlogPosting`, `WebSite`) is emitted on public templates.
- **`SEO-B-001`, `SEO-B-002`, `FE-PERF-002` [BLOCKED, minor]**: Part B runtime checks require a live running server (`igc.py probe seo`, `igc.py probe browser`, and Lighthouse/CrUX metrics).
