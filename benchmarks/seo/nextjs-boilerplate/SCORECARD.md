# SEO Benchmark Scorecard: `nextjs-boilerplate` (`bdb82ed`)

Side-by-side verified comparison of **Igotchu (`seo-audit`)**, **Claude SEO (`AgriciDaniel/claude-seo` v3.0.0)**, and **MarketingSkills (`coreyhaines31/marketingskills` v2.3.1)**.

Raw reports:
- [igotchu.md](igotchu.md)
- [claude-seo.md](claude-seo.md)
- [marketingskills-seo-audit.md](marketingskills-seo-audit.md)

All key findings below were independently verified directly against source files in `<isolated-seo-eval>/igotchu\nextjs-boilerplate`.

---

## 1. Headline Numbers

| Metric | Igotchu | Claude SEO v3.0.0 | MarketingSkills v2.3.1 |
|---|---|---|---|
| Total reported findings | 13 issues + 2 improvements | 24 issues | 22 issues |
| Critical / Blocker | 0 | 2 | 3 |
| High / Major | 4 | 9 | 6 |
| Medium / Minor | 7 | 7 | 8 |
| Low / Info | 2 | 6 | 5 |
| Passed checks documented | 11 areas (+5 N/A) | 12 areas | 10 areas |
| Runtime checks honestly marked unverified/`BLOCKED` | Yes (3 checks + Part C) | Yes (full table) | Yes (list) |
| Invented live scores/CWV | No | No | No |
| Arbitrary 50-60 / 140-160 char cutoffs pushed | **No** | Yes (in M4) | Yes (in #10 + title table) |
| Missed major real bug verified in source | **Hardcoded English `/fr` homepage body**, missing `not-found.tsx` | Missing `X-Robots-Tag` staging host framing (minor) | Missing `LocaleSwitcher` JS `<select>` issue, missing mobile table overflow |

---

## 2. Verified Finding-by-Finding Matrix

| Verified Issue (Confirmed in Source) | Igotchu | Claude SEO | MarketingSkills |
|---|---|---|---|
| `src/app/sitemap.ts:14-24` drops `en` self-hreflang, `x-default`, `/fr/*` rows | Major (F-01) | Critical (C1) | Critical (#1) |
| `src/app/sitemap.ts:16` uses `lastModified: new Date()` | Minor (F-05) | Medium (M1) | Medium (#11) |
| Missing `metadataBase` & `rel="canonical"` on all pages | Major (F-02) | High (H1) | Critical (#2) |
| `src/utils/Helpers.ts:8-14` falls back to `http://localhost:3000` | Major (F-03) | Medium (M3) | High (#9) |
| Trailing slash mismatch (`<Link href="/about/">` vs sitemap) | Major (F-04) | Medium (M2) | High (#8) |
| `src/app/robots.ts:9` misses `/fr/dashboard` & auth pages lack `noindex` | Minor (F-06) | High (H2, H3) | High (#7) |
| Missing Open Graph / Twitter Card metadata (claimed in `page.tsx:122`) | Minor (F-07) | High (H4) | High (#6) |
| Zero JSON-LD structured data (claimed in `page.tsx:122`) | Improvement (IMP-02) | High (H5) | High (#6) |
| `BaseTemplate.tsx:16-17` global `<h1>` + duplicate `<h1>` on `/portfolio/[slug]` | Minor (F-08) | High (H6) | High (#4) |
| **Hardcoded English body copy on `/fr` homepage (`page.tsx:31-131`)** | **MISSED** | **High (H7)** | **Critical (#3)** |
| Identical duplicate copy across `/portfolio/0..5` (`en.json`, `fr.json`) | Minor (F-10) | High (H8) | High (#5) |
| Paid/sponsor outbound links omit `rel="sponsored"` (`Sponsors.tsx`) | Minor (F-09) | Medium (M6) | Medium (#15) |
| Sponsor layout `<table>` mobile overflow risk (`Sponsors.tsx:14`) | Minor (F-11) | Medium (M6) | Low (#21, semantics only) |
| `LocaleSwitcher.tsx` uses `<select>` + `router.push` (non-crawlable) | Info (F-12) | Low (L4) | **MISSED** |
| Arcjet `detectBot` `LIVE` mode bot-blocking risk (`src/proxy.ts:21-43`) | Info (F-13) | Critical (C2) | Medium (#17) |
| Missing custom `not-found.tsx` page | **MISSED** | Medium (M5) | Medium (#16) |
| Missing HSTS / CSP / Permissions-Policy (`next.config.ts`) | Not reported (`--focus seo`) | High (H9) | Low (#18, HSTS only) |
| Generic/placeholder titles & descriptions (`en.json`/`fr.json`) | Improvement (IMP-01) | Medium (M4) | Medium (#10 + table) |
| Missing Privacy / Terms / Contact trust pages | **MISSED** | Medium (M7) | Low (#20) |
| Large raster assets in `public/assets/images/` (`263 KB`, `102 KB`) | Explicitly checked & passed (<500 KB) | Low (L1, L2) | Low (#19) |
| Missing `aria-label` on secondary `<nav>` (`BaseTemplate.tsx:24`) | **MISSED** | Low (L6) | Low (#21) |
| Minor copy typo (`en.json:44`: `"I'm to showcase"`) | **MISSED** | Medium (M4) | Low (#22) |
| Staging host `X-Robots-Tag: noindex` gap | Major (F-03) | **MISSED** | **MISSED** |

---

## 3. Where Igotchu Shines vs. Where Competitors Beat It

### Igotchu's Real Strengths
1. **Better severity & myth discipline:** Did not inflate missing JSON-LD or placeholder copy into "High" SEO blockers, did not push outdated 50-60 / 140-160 character title/description rules, and did not penalize missing `llms.txt`.
2. **Unique staging-host catch:** Only tool to flag missing `X-Robots-Tag: noindex` protection for staging/preview hosts (bundled cleanly with the `localhost:3000` fallback in `F-03`).
3. **Structured, auditable coverage:** Cleanly separated **Genuine Issues** (13), **Meaningful Improvements** (2), **PASS** (11), **N/A** (5), and **BLOCKED** (3).
4. **Verification caught a real internal bug:** Igotchu's own `igc.py` static detector falsely claimed 4 marketing pages had "no `<h1>` heading" because it didn't follow the layout wrapper `BaseTemplate.tsx`. The verification step caught and fixed that framing into `F-08`!

### Where Competitors Beat Igotchu (Concrete Gaps to Fix in Igotchu)
1. **Missed `/fr` homepage untranslated English body (`src/app/[locale]/(marketing)/page.tsx:31-131`):** Both Claude SEO and MarketingSkills caught this huge real i18n defect immediately. Adding an **i18n content-parity check** (hardcoded English copy inside localized route templates) to `seo_detectors.py` / `SEO-I18N-001` would be a high-value upgrade.
2. **Missed `not-found.tsx` absence:** Both competitors caught the missing custom localized `not-found.tsx`.
3. **Static `<h1>` detector blind spot:** `igc.py`'s `SEO-ONPAGE-001` detector did not trace layout-wrapped `BaseTemplate.tsx:16`, producing a misleading raw warning that only the verification step caught.
4. **Missed trust/E-E-A-T page links & copy QA:** Both competitors flagged missing Privacy/Terms/Contact pages (`SEO-EEAT-001` gap in Igotchu for this repo) and caught the secondary `<nav>` missing `aria-label`.
5. **Under-weighted Arcjet `LIVE` bot-blocking risk:** Claude SEO flagged `src/proxy.ts:21-43` as Critical (`C2`) because `detectBot` returns HTTP 403 to any bot outside 3 broad categories. Igotchu rated it only `Info (F-13)`.

---

## 4. Fair Caveat on Host Mode
- **Igotchu** ran with its native Python CLI (`igc.py audit --focus seo`) + static detectors.
- **Claude SEO** is built primarily as a live-URL Claude Code plugin with Python/Chromium scripts, so in this static repo-only round its live crawl, Lighthouse, PSI, CrUX, and `seo-agentic` tools could not execute.
- **MarketingSkills** is a prompt/reference-driven skill, so static source auditing is its native sweet spot.
