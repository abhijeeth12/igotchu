# SEO Benchmark Scorecard: `astro-paper` (`217c4e3`)

Side-by-side verified comparison of **Igotchu (`seo-audit`)**, **Claude SEO (`AgriciDaniel/claude-seo` v3.0.0)**, and **MarketingSkills (`coreyhaines31/marketingskills` v2.3.1)**.

Raw reports:
- [igotchu.md](igotchu.md)
- [claude-seo.md](claude-seo.md)
- [marketingskills-seo-audit.md](marketingskills-seo-audit.md)

All key unique findings below were independently verified directly against source files in `<isolated-seo-eval>/igotchu\astro-paper`.

---

## 1. Headline Numbers

| Metric | Igotchu | Claude SEO v3.0.0 | MarketingSkills v2.3.1 |
|---|---|---|---|
| Verified reported findings | 9 (0 Blocker, 0 Major, 7 Minor, 2 Info) | 21 (0 Critical, 2 High, 9 Medium, 6 Low, 4 Info) | 16 (0 Critical, 5 High, 7 Medium, 4 Low) |
| Passed checks documented | 12 areas | 18 areas | 10 areas |
| Runtime checks honestly marked unverified/`BLOCKED` | Yes (3 checks + Part C) | Yes (full table) | Yes (list) |
| Invented live scores/CWV | No | No (`N/A`) | No |
| Arbitrary 50-60 / 140-160 char cutoffs pushed | **No** | No (only alt text 10-125 chars) | **Yes** (#4 title 50-60, #8 desc 150-160) |
| Raw detector false positives caught & dropped | **Yes (6 dropped/refined)** | N/A | N/A |

---

## 2. Verified Finding-by-Finding Matrix

| Verified Issue (Confirmed in Source) | Igotchu | Claude SEO | MarketingSkills |
|---|---|---|---|
| Missing `public/favicon.ico` referenced in `Layout.astro:41` | Minor (`SEO-TECH-FAVICON`) | High (#1) | High (#5) |
| `/search` lacks `noindex` and not excluded from `@astrojs/sitemap` | Minor (`SEO-CRAWL-004`) | Medium (#4) | High (#1) |
| `404.astro` lacks defensive `noindex` | Minor (`SEO-INDEX-001`) | Info (#21) | High (#1, plus canonical note) |
| 5-6 templates reuse fallback `site.description` | Minor (`SEO-META-001`) | Medium (#3) | High (#3) |
| Paginated `/posts` & `/tags/[tag]` emit duplicate `<title>` | Minor (`SEO-META-001b`) | **MISSED** | Medium (#6) |
| `astro.config.ts` omits explicit `trailingSlash` policy | Minor (`SEO-URL-001`) | **MISSED** | Medium (#10) |
| `BlogPosting` omits `description`, `mainEntityOfPage`, `url`, `publisher` | Info (`SEO-SD-001`) | Medium (#5) | Medium (#7) |
| Missing `WebSite` / `BreadcrumbList` / `Person` schema | Info (`SEO-SD-001`) | Medium (#6) | Medium (#7) |
| `property="twitter:*"` instead of `name="twitter:*"` (`Layout.astro:68-72`) | Info (`SEO-OG-001`) | Low (#12) | **MISSED** |
| **Republished `satnaing.dev` example posts lack `canonicalURL` override** | **MISSED** | **MISSED** | **High (#2)** |
| **`BlogPosting.author` ignores frontmatter `author` (`PostLayout.astro:25-31`)** | **MISSED** | **High (#2)** | **MISSED** |
| **Generated `#` heading anchor links have no accessible name (`index.astro:221-233`)** | **MISSED** | **Medium (#7)** | **MISSED** |
| Hotlinked external images (`_ipx` proxy URLs, GIFs, Cloudinary) | **MISSED** | Medium (#8) | Medium (#9) |
| Homepage `<h1>` is generic greeting (`Mingalaba`) | **MISSED** | Medium (#9) | High (#4) |
| XML sitemap lacks post `<lastmod>` dates (`astro.config.ts:28-32`) | **MISSED** | Medium (#11) | **MISSED** |
| Bare `nginx` Dockerfile ships with zero security headers | Not reported (`--focus seo`) | Medium (#10) | **MISSED** |
| `Google Sans Code` omits `woff2` format (`astro.config.ts:76`) | **MISSED** | **MISSED** | **Low (#16)** |
| ~470-line inline `<script is:inline>` with non-passive scroll listener | **MISSED** | **MISSED** | Medium (#12) |
| Large raw PNG source files (`kha-yan.png`, `AstroPaper-v6.png`) | Minor (`FE-PERF-001`, refined) | Low (#15) | **MISSED** |
| Placeholder social URLs & `about.md` author/typo | **MISSED** | Low (#17) | Medium (#11) |

---

## 3. Cross-Repo Takeaways (`nextjs-boilerplate` + `astro-paper`)

1. **Igotchu's strongest edge:** Zero SEO myth noise (no arbitrary 50-60 / 140-160 char rules, no `llms.txt` guilt), rock-solid **source verification** (caught and dropped every raw detector false positive), and best-in-class separation of Issues vs. Improvements vs. PASS vs. N/A vs. `BLOCKED`.
2. **Igotchu's clearest weakness across both repos:** **Content & template nuance.** On `astro-paper`, Claude SEO and MarketingSkills each found genuine, verified bugs Igotchu missed:
   - **Claude SEO:** `BlogPosting.author` ignoring frontmatter `author`, missing accessible name on `#` heading anchors, missing sitemap `<lastmod>` dates, hotlinked external `_ipx` images.
   - **MarketingSkills:** Republished `satnaing.dev` posts missing `canonicalURL`, missing `woff2` font format, large inline script with non-passive scroll listener.
3. **Concrete `seo_detectors.py` bugs revealed by Astro:**
   - Fired `SEO-I18N-001` on a single-locale site (`locales: ["en"]`).
   - Counted non-HTML endpoints (`og.png.ts`, `robots.txt.ts`, `rss.xml.ts`) and `_utils` helpers as HTML pages missing `<h1>` and `meta`.
   - Flagged `link.href = "#" + heading.id` as a dead `#` nav link.
   - Flagged internal post links and `#slug` TOC anchors as outbound UGC links missing `rel="ugc nofollow"`.
   - Failed to trace layout-wrapped `<h1>` on Next.js (`BaseTemplate.tsx`).
