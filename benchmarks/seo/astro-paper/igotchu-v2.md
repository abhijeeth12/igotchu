# Igotchu `/seo-audit` Report: `astro-paper`

- **Target Repository:** `<isolated-seo-eval>/igotchu\astro-paper` (`astro-paper-v6` v7.2.1, Astro SSG, TypeScript, Tailwind CSS)
- **Git Commit:** `217c4e3362aa`
- **Audit Scope:** `focus=seo`, `depth=standard` (audit-only; zero target application files modified; `.igotchu/` artifacts generated)
- **Pipeline Executed:** `init` -> `kb-retrieve` -> `research-plan` -> 9 live `search_web` queries (10 recorded research entries in `.igotchu/research.json`) -> `research-verify` -> `audit --online` -> `record` (all checks) -> `verify` -> fresh source-first verifier pass (`record --verify --by verifier`) -> `coverage` -> `report` -> `export --format sarif`
- **Disposition:** **CONDITIONALLY READY** (0 blockers, 2 major issues, 8 minor issues/improvements, 0 unverified, 3 blocked runtime checks, 5 not applicable, 20 passed)
- **Artifacts:**
  - Ledger: `<isolated-seo-eval>/igotchu\astro-paper\.igotchu\audits\seo-v2\ledger.json`
  - Full report: `<isolated-seo-eval>/igotchu\astro-paper\.igotchu\audits\seo-v2\report.md`
  - HTML dashboard: `<isolated-seo-eval>/igotchu\astro-paper\.igotchu\audits\seo-v2\report.html`
  - SARIF 2.1.0: `<isolated-seo-eval>/igotchu\astro-paper\.igotchu\audits\seo-v2\report.sarif`

## Counts by State and Severity

| State | Total | Blocker | Major | Minor | Info |
|---|---:|---:|---:|---:|---:|
| ISSUE FOUND | 10 | 0 | 2 | 8 | 0 |
| PASS | 20 | 0 | 4 | 14 | 2 |
| NOT APPLICABLE | 5 | 0 | 1 | 3 | 1 |
| BLOCKED | 3 | 0 | 0 | 3 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |

**ISSUE FOUND Breakdown:** 7 confirmed issues + 2 production-readiness improvements (plus 1 sitemap improvement counted in `ISSUE FOUND` minor: `SEO-CRAWL-002` shares root cause with `SEO-URL-001` in the Igotchu report grouping). Specifically:
- **Major Issues (2):** `SEO-CRAWL-004`, `SEO-CANON-001`
- **Minor Issues & Improvements (8):** `SEO-META-001`, `SEO-CWV-001`, `SEO-INDEX-001`, `SEO-NAV-001`, `SEO-SD-002`, `SEO-CRAWL-002`, `SEO-URL-001`, `SEO-OG-001`

## Confirmed Issues (Sorted by Severity)

### 1. `[MAJOR]` `SEO-CRAWL-004`: Internal `/search` Route Is Indexable and Included in Sitemap (Independently Verified)
- **Locations:** `src/pages/search.astro:30`, `astro.config.ts:28-31`
- **Finding:** `src/pages/search.astro` renders `<Layout>` without a `noindex` meta directive, and the `@astrojs/sitemap` `filter` in `astro.config.ts` only excludes `/archives` when disabled (it does not exclude `/search` or `/404`).
- **Impact:** Search engines can crawl and index the internal search page and `?q=` variations, wasting crawl budget and creating thin search results pages.
- **Recommendation:** Add a `noindex` prop to `Layout.astro` (emitting `<meta name="robots" content="noindex" />` when true), enable it on `src/pages/search.astro`, and exclude `/search` (and `/404`) in the `@astrojs/sitemap` `filter`.

### 2. `[MAJOR]` `SEO-CANON-001`: Published Syndicated Example Posts Omit `canonicalURL` (Independently Verified)
- **Locations:** `src/content/posts/examples/portfolio-website-development.md:19`, `src/content/posts/examples/terminal-development.md:20`
- **Finding:** Both example posts have `draft: false` and explicitly state "This article is originally from my blog post" (linking to `satnaing.dev`), yet both omit `canonicalURL` in frontmatter. By contrast, `src/content/posts/setting-dates-via-git-hooks.md:11` demonstrates the expected pattern by setting `canonicalURL`. Note: these are shipped example posts in a blog theme; Igotchu's verifier notes that example files are separated from core theme code, so site adopters should either remove them or populate `canonicalURL`.
- **Additional Observation:** Both example posts also hotlink external `https://satnaing.dev/_ipx/w_2048,q_75/...` image proxy URLs (`portfolio-website-development.md:23`, `terminal-development.md:24`).
- **Recommendation:** Add `canonicalURL` pointing to the original `satnaing.dev` URLs (or set `draft: true` / remove example posts on production deployments).

### 3. `[MINOR]` `SEO-META-001`: Dead `/favicon.ico` Link and Missing Unique Listing/Pagination Metadata
- **Locations:** `src/layouts/Layout.astro:41`, `src/pages/posts/[...page].astro:26`, `src/pages/tags/[tag]/[...page].astro:41`, `src/pages/tags/index.astro:19`, `src/pages/archives/index.astro:46`, `src/pages/search.astro:30`
- **Finding:**
  1. `src/layouts/Layout.astro:41` references `<link rel="icon" href={getAssetPath("favicon.ico")} />`, but `public/` only contains `favicon.svg` and `default-og.jpg` (no `favicon.ico`), causing consistent 404 fetches.
  2. Listing and search templates omit unique `description` props (falling back to global `site.description`), and paginated routes (`/posts/2`, `/tags/<tag>/2`) omit page numbers in `<title>`.
  3. Detector false positive dismissed: `src/pages/index.astro` intentionally uses site defaults and `src/pages/posts/[...slug]/index.astro` passes per-post `title` and `description`.
- **Recommendation:** Either add `public/favicon.ico` or remove the dead `<link rel="icon">` tag (keeping `favicon.svg`). Pass unique `description` props on listing/search pages and include page numbers on paginated `<title>` values.

### 4. `[MINOR]` `SEO-CWV-001`: Font Formats Omit `woff2` and Post Scroll Listener Is Non-Passive
- **Locations:** `astro.config.ts:77`, `src/pages/posts/[...slug]/index.astro:201` (context: `src/utils/getFontPathByWeight.ts:12`)
- **Finding:**
  1. `astro.config.ts:77` configures Google Sans Code with `formats: ["woff", "ttf"]`, omitting `woff2`. Note that `ttf` is intentionally required by `getFontPathByWeight()` for Satori OG image generation, so changing to `["woff2", "woff", "ttf"]` keeps Satori working while serving smaller `woff2` files to browsers.
  2. `src/pages/posts/[...slug]/index.astro:201` registers `document.addEventListener("scroll", ...)` inside `<script is:inline data-astro-rerun>` without `{ passive: true }` or deduplication across Astro View Transitions.
- **Recommendation:** Prepend `"woff2"` to `fonts[].formats`, pass `{ passive: true }` to the scroll listener, and guard/clean up listener registration across `astro:before-swap`.

### 5. `[MINOR]` `SEO-INDEX-001`: Custom `404.astro` Omits `noindex` and Inherits Self-Canonical
- **Locations:** `src/pages/404.astro:14`, `src/layouts/Layout.astro:25`
- **Finding:** `src/pages/404.astro` does not emit `<meta name="robots" content="noindex" />` and inherits `Layout.astro`'s default self-referencing `<link rel="canonical" />`. If a hosting misconfiguration ever returns HTTP 200 for `404.html` (soft-404), the page would be indexable.
- **Recommendation:** Add `noindex` and suppress `rel="canonical"` on `src/pages/404.astro`.

### 6. `[MINOR]` `SEO-NAV-001`: Generated Heading Anchor Links Lack Accessible Names (WCAG 4.1.2)
- **Locations:** `src/pages/posts/[...slug]/index.astro:224`
- **Finding:** `addHeadingLinks()` appends interactive `<a href="#id">` elements containing only `<span aria-hidden="true">#</span>` with no `aria-label` or `sr-only` text, resulting in unnamed links in the accessibility tree.
- **Recommendation:** Set `link.setAttribute("aria-label", "Link to section: " + heading.textContent.trim())` (or add an `sr-only` span) on each generated heading anchor.

### 7. `[MINOR]` `SEO-SD-002`: `BlogPosting` JSON-LD Hardcodes Global `site.author`
- **Locations:** `src/layouts/PostLayout.astro:28`, `src/content.config.ts:12`, `src/pages/posts/[...slug]/index.astro:104`
- **Finding:** `src/content.config.ts` defines a per-post `author` frontmatter field (which `src/pages/posts/[...slug]/index.png.ts:144` already uses for OG images), but `PostLayout.astro` hardcodes `site.author` and `site.profile` inside `BlogPosting` JSON-LD instead of accepting an `author` prop. Note: `</script>` escaping via `.replace(/</g, "\\u003c")` is properly implemented at `PostLayout.astro:37`.
- **Recommendation:** Pass `author={post.data.author}` from `src/pages/posts/[...slug]/index.astro` to `PostLayout.astro` and use it in `BlogPosting.author[0].name` (only attaching `site.profile` when the post author matches `site.author`).

## Production-Readiness Improvements (3 Minor)

### 8. `[MINOR]` `SEO-CRAWL-002`: Sitemap Omits `<lastmod>` and `/search` Exclusion
- **Location:** `astro.config.ts:28-31`
- **Finding:** `@astrojs/sitemap` lacks a `serialize` callback to populate accurate `<lastmod>` timestamps from post `modDatetime ?? pubDatetime` and does not exclude `/search` or `/404` in `filter`.

### 9. `[MINOR]` `SEO-URL-001`: Implicit `trailingSlash: "ignore"` Policy and Inconsistent Slash Usage
- **Locations:** `astro.config.ts:25`, `src/components/Tag.astro:19`
- **Finding:** `astro.config.ts` omits `trailingSlash` (defaulting to `"ignore"`), while `Tag.astro:19` appends a trailing slash (`tags/${tag}/`) and other internal links rely on `getRelativeLocaleUrl`. Set `trailingSlash: "always"` or `"never"` explicitly and align internal links, canonicals, and sitemap `<loc>` URLs.

### 10. `[MINOR]` `SEO-OG-001`: Twitter/X Meta Tags Use `property=` Instead of `name=`
- **Location:** `src/layouts/Layout.astro:67-71`
- **Finding:** `Layout.astro` renders `<meta property="twitter:card" ...>` (and `url`, `title`, `description`, `image`) instead of the standard `name="twitter:*"` attribute.

## Additional Codebase Note (Non-Blocking)
- `src/pages/tags/index.astro:13` filters posts with `({ data }) => !data.draft` instead of `postFilter()`, which means in production builds a tag could be listed for a future-dated scheduled post whose detail page has not been generated yet. `CONTENT-001` was independently verified as `PASS` because no draft posts leak and no CMS preview routes exist.

## Notable Passed & Not-Applicable Checks
- **Passed (20):** Including `CONTENT-001` (verified), `SEO-CRAWL-001`, `SEO-CRAWL-003`, `SEO-RENDER-001`, `SEO-INDEX-002`, `SEO-ONPAGE-001` (header brand is `<a>`, not `<h1>`), `SEO-ARCH-001`, `SEO-CONTENT-001`, `SEO-LINK-001`, `SEO-MEDIA-001`, `SEO-MOB-001`, `SEO-SD-001`, `SEO-SEC-001`, `SEO-AI-001`, `SEO-EEAT-001`, `FE-A11Y-001`, `FE-A11Y-002`, `FE-HYDR-001`, `FE-ROUTE-001`, `FE-UX-002`.
- **Not Applicable (5):**
  - `SEO-I18N-001` (single-locale `locales: ["en"]` config; no `hreflang` required)
  - `SEO-LOCAL-001` (no physical storefront / local business signals)
  - `SEO-MEDIA-002` (no substantive video content)
  - `SEO-REDIR-001` (no redirect config or adapter in repo; host-level redirects must be configured at deployment)
  - `FE-PERF-001` (flagged PNGs `kha-yan.png` at 1265 KB and `AstroPaper-v6.png` at 821 KB sit inside underscore-prefixed `_color-schemes/assets/` and `_releases/assets/`, excluded by `glob({ pattern: "**/[^_]*.{md,mdx}" })` in `src/content.config.ts:9`)

## Web Research Summary
- **Total `search_web` queries run:** 9
- **Recorded research entries:** 10 (`RES-0001` through `RES-0010` in `.igotchu/research.json`)
- **Authoritative sources queried:**
  - Astro Docs (`@astrojs/sitemap` `filter`/`serialize`, `trailingSlash`, Fonts API `woff2`, meta/canonical/robots)
  - Google Search Central (`Article`/`BlogPosting`, canonicalization/syndication, favicon eligibility, semantic headings, `robots.txt` vs `noindex`)
  - W3C WCAG 2.2 (4.1.2 accessible names for interactive anchor links)

## Runtime Limitations (Honest `BLOCKED` Checks)
Because no live deployed server was provided for this repository audit, no runtime probes were fabricated or executed:
- **`SEO-B-001` (`BLOCKED`):** Live HTTP probe (`igc.py probe seo`) for `/robots.txt`, `/sitemap-index.xml`, redirect hops, `X-Robots-Tag`, canonical headers, initial HTML parity, and real HTTP 404 status.
- **`SEO-B-002` (`BLOCKED`):** Browser DOM parity (`igc.py probe browser` via Playwright/Chromium) for raw-vs-rendered DOM, rendered JSON-LD, and horizontal overflow on mobile.
- **`FE-PERF-002` (`BLOCKED`):** Core Web Vitals lab (Lighthouse) and real-user field telemetry (CrUX / Search Console).
