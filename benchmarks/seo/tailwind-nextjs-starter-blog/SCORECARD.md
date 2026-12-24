# SEO Benchmark Scorecard: `tailwind-nextjs-starter-blog`

Side-by-side verified comparison of **Igotchu (v3 `/seo-audit`)**, **Claude SEO (`AgriciDaniel/claude-seo` v3.0.0)**, and **MarketingSkills (`coreyhaines31/marketingskills` v2.3.1)** on a Next.js + Contentlayer MDX blog starter.

Raw reports:
- [igotchu.md](igotchu.md)
- [claude-seo.md](claude-seo.md)
- [marketingskills-seo-audit.md](marketingskills-seo-audit.md)

All key findings below were independently verified directly against `<isolated-seo-eval>/igotchu\tailwind-nextjs-starter-blog`.

---

## 1. Headline Numbers

| Metric | Igotchu v3 | Claude SEO v3.0.0 | MarketingSkills v2.3.1 |
|---|---|---|---|
| Reported findings | 12 `ISSUE FOUND` (2 Major, 10 Minor) + 1 `UNVERIFIED` | 29 (0 Critical, 9 High, 14 Medium, 6 Low) | 15 (4 High, 8 Medium, 3 Low) |
| Live `search_web` verification | **Yes** (`research-verify`: `COMPLETE`, 0 warnings) | 0 | 0 |
| Passed / N/A documented | 19 PASS + 3 N/A | 7 areas | 6 areas + 2 N/A |
| Honest on blocked live-URL / CWV checks? | Yes (3 `BLOCKED`) | Yes (CWV N/A; score 61/100) | Yes (unverified list) |
| Arbitrary 50-60 / 150-160 char cutoffs pushed? | **No** | No | Yes (in #10) |
| `llms.txt` mentioned as missing? | **No** | Low (#29, marked optional) | No |

---

## 2. Verified Finding-by-Finding Matrix

| Verified Issue (Confirmed in Source) | Igotchu v3 | Claude SEO | MarketingSkills |
|---|---|---|---|
| **`app/blog/[...slug]/page.tsx:112` JSON-LD `JSON.stringify` without `\u003c` escaping** | **Major (`SEO-SD-002`)** | **MISSED** | **MISSED** |
| **`public/static/favicons/site.webmanifest:5` broken `/android-chrome-96x96.png` path** | **Minor (`SEO-META-001`)** | **MISSED** | **MISSED** |
| **`components/MobileNav.tsx:29` toggle omits `aria-expanded`** | **Minor (`FE-A11Y-001`)** | **MISSED** | **MISSED** |
| **Missing staging `X-Robots-Tag: noindex` verification (`SEO-INDEX-002`)** | **UNVERIFIED (`SEO-INDEX-002`)** | **MISSED** | **MISSED** |
| `trailingSlash: true` (`next.config.js:68`) vs sitemap / JSON-LD / RSS omitting trailing slashes | Major (`SEO-URL-001`) | High (#7) | High (#2) |
| `alternates.canonical: './'` (`app/layout.tsx:38`) + unused `canonicalUrl` (`contentlayer.config.ts`) | Minor (`SEO-CANON-001`) | High (#1) | High (#1) |
| `openGraph.url: './'` & relative `twitter.images` (`app/seo.tsx:19`, `app/blog/[...slug]/page.tsx:58,65`) | Minor (`SEO-OG-001`) | High (#7) | Medium (#5) |
| `app/sitemap.ts:19` uses `new Date()` & omits `/about` | Minor (`SEO-CRAWL-002`) | Medium (#10) | High (#2) |
| Missing `generateMetadata` on `/blog/page/[page]` & `/tags/[tag]/page/[page]` | Minor (`SEO-META-001`) | High (#6) | Medium (#6) |
| `data/authors/default.mdx:16` `Lorem ipsum` + demo `projectsData.ts` / `siteMetadata.js` placeholders | Minor (`SEO-CONTENT-001`) | High (#3), Medium (#15) | High (#4) |
| `ListLayoutWithTags.tsx` `sm:hidden` `<h1>` + sidebar `<h3>`; `AuthorLayout.tsx` `<h1>` -> `<h3>` skip | Minor (`SEO-ONPAGE-001`) | Medium (#17) | High (#3) |
| `BlogPosting` JSON-LD relative `socialBanner`, missing `publisher` / `mainEntityOfPage` | Minor (`SEO-SD-001`) | High (#7, #8) | Medium (#9) |
| `alt="avatar"` in `PostLayout.tsx` & `AuthorLayout.tsx` | Minor (`FE-A11Y-001`) | High (#9) | Medium (#11) |
| `PostBanner.tsx` hero `<Image>` omits `priority` | Minor (`SEO-MEDIA-001`) | Low (#28) | Medium (#11, `sizes` only) |
| Oversized `public/static/images/canada/mountains.jpg` (688 KB > 512 KB) | Minor (`FE-PERF-001`) | Medium (#23) | **MISSED** |
| `generateStaticParams` / `generateMetadata` / `scripts/rss.mjs` iterate unfiltered `allBlogs` (`draft: true`) | **MISSED** | High (#2), Medium (#13) | Medium (#7) |
| `app/tags/[tag]/page.tsx:40-58` unknown tag returns 200 OK without `notFound()` | **MISSED** | **MISSED** | **Medium (#8)** |
| Duplicate `/page/1` archive route without canonical consolidation | **MISSED** | Medium (#11) | **MISSED** |
| MDX body `#` (`<h1>`) headings alongside `<PageTitle>` `<h1>` (2 to 6 `<h1>`s per post) | **MISSED** | High (#5) | High (#3) |
| `data/blog/new-features-in-v1.mdx` `lastmod` earlier than `date` | **MISSED** | Medium (#14) | Medium (#12) |
| `app/layout.tsx:68-94` `<link>`/`<meta>` tags rendered outside `<head>` | **MISSED** | Medium (#12) | **MISSED** |

---

## 3. Summary Verdict on Repo #5

- **Igotchu v3 matched the core architecture, canonical, trailing-slash, MDX placeholder/Lorem Ipsum, schema, and accessibility findings** while beating both competitors on **JSON-LD XSS escaping (`SEO-SD-002`)**, **broken `site.webmanifest` icon path (`SEO-META-001`)**, **mobile menu `aria-expanded` (`FE-A11Y-001`)**, **live `search_web` verification (`COMPLETE`, 0 warnings)**, and **avoiding arbitrary title-length cutoffs**.
- **Two lightweight static checks worth noting for future refinement:** checking `generateStaticParams` / RSS scripts for unfiltered `draft: true` arrays, and checking MDX body `# ` headings against `<PageTitle>` `<h1>` templates.
