# Igotchu SEO v1 vs. v2 (RAG + Guided Research) Benchmark Comparison

Comparison against `AgriciDaniel/claude-seo` v3.0.0 and `coreyhaines31/marketingskills` v2.3.1 on the exact same pinned commits (`nextjs-boilerplate@bdb82ed`, `astro-paper@217c4e3`), same model (`Gemini Helium Medium`), and isolated repo copies.

## 1. Pipeline & Research Execution Turnaround

| Metric | Igotchu v1 | Igotchu v2 (RAG + Research) |
|---|---|---|
| `search_web` queries executed | 0 / 0 | **10** (`nextjs-boilerplate`) / **9** (`astro-paper`) |
| `.igotchu/research.json` entries recorded | 0 / 0 | **9** (`nextjs-boilerplate`) / **10** (`astro-paper`) |
| Full `verify` + challenge + `report` + `sarif` run | Skipped | **Completed on both** |
| False positive `SEO-I18N-001` on single-locale Astro | Fired raw detector hit | **Eliminated (`NOT APPLICABLE`)** |
| False positive non-HTML routes (`og.png.ts`, `robots.txt.ts`, `rss.xml.ts`, `_utils`) | 5 raw hits | **Eliminated** |
| False positive `SEO-ONPAGE-001` ("no `<h1>`") on layout-wrapped Next.js pages | 4 raw hits | **Eliminated (header `<h1>` inversion reported directly)** |

## 2. Catch-Rate Comparison vs. Competitors

### `nextjs-boilerplate` (`bdb82ed`)
- **Previously missed by Igotchu v1, now caught by Igotchu v2:**
  - Hardcoded English body prose (~165 words) on `/fr` homepage (`src/app/[locale]/(marketing)/page.tsx:44`)
  - Missing `not-found.tsx` (`SEO-INDEX-001`)
  - `sitemap.ts` `.filter(l => l !== defaultLocale)` & missing `x-default` called out cleanly alongside HTML hreflang
  - Arcjet `detectBot` `LIVE` mode AI crawler 403 risk elevated cleanly (`SEO-AI-001`)
  - All 5 `rel="sponsored"` gaps across `page.tsx`, `portfolio/page.tsx`, and `Sponsors.tsx`
- **Still unique to Igotchu:**
  - Staging host `X-Robots-Tag: noindex` gap (`SEO-INDEX-002`)
  - Zero outdated 50-60 / 140-160 character cutoff myths
  - Full deterministic ledger + SARIF + interactive HTML dashboard

### `astro-paper` (`217c4e3`)
- **Previously missed by Igotchu v1, now caught by Igotchu v2:**
  - `BlogPosting` JSON-LD hardcoding `site.author` instead of `post.data.author` (`PostLayout.astro:28`, previously *only* Claude SEO caught)
  - Unnamed `#` heading anchor links (`posts/[...slug]/index.astro:224`, previously *only* Claude SEO caught)
  - `@astrojs/sitemap` missing `<lastmod>` `serialize` (`astro.config.ts:28-31`, previously *only* Claude SEO caught)
  - Republished `satnaing.dev` example posts missing `canonicalURL` + hotlinked `_ipx` URLs (previously *only* MarketingSkills caught)
  - `Google Sans Code` omitting `woff2` (`astro.config.ts:77`, noting `ttf` must stay for Satori OG rendering!) + non-passive `scroll` listener (previously *only* MarketingSkills caught)
- **Bonus catch unique to Igotchu v2 (missed by both competitors):**
  - `src/pages/tags/index.astro:13` filters `!data.draft` instead of `postFilter()`, risking tag listing drift for future-dated scheduled posts.
  - Correctly identified `_color-schemes` / `_releases` underscore exclusion in `src/content.config.ts:9` (`FE-PERF-001` N/A rather than noisy false alarm).

## 3. Remaining Minor Polish Noted
- `igc.py research-verify` reported `GAPS_IDENTIFIED` on `nextjs-boilerplate` due to strict pillar-label matching against recorded component names even when all 4 SEO pillars were researched (good future polish in `research.py`'s `verify_research_completeness` keyword matcher).
- `HSTS` / `CSP` / `Permissions-Policy` in `next.config.ts` belong to Igotchu's security domain (`SEC-HDR-*`), which `--focus seo` intentionally scopes out (covered by `/audit` and `/security-audit`).
