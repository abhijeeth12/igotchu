# SEO Internationalization, Local, Media, Mobile & Core Web Vitals

Domain-conditional SEO checks require strict applicability gating so authenticated dashboards (`i18next`), global SaaS footers (`LocalBusiness`), ambient background videos, and responsive CSS drawers do not produce false positives (`SEO-I18N-001`, `SEO-LOCAL-001`, `SEO-MEDIA-001`, `SEO-MEDIA-002`, `SEO-MOB-001`, `SEO-CWV-001`, `SEO-SEC-001`, `SEO-B-001`, `SEO-B-002`).

---

## 1. International & Multilingual SEO (`SEO-I18N-001`)

- **Applicability Gate:** Requires `content_site` AND `i18n_site`, excluding `noindex_app`. Internal authenticated apps using `i18next` must remain `NOT APPLICABLE`.
- **High-Impact Defects to Verify:**
  1. **Cookie-Only Switching:** Swapping locales via cookie/`localStorage` on a single URL prevents search engines from crawling non-default languages; require distinct locale path/subdomain URLs (`/en/...`, `/de/...`).
  2. **Canonical Collapse:** A localized `[locale]/layout.tsx` or `generateMetadata()` setting `alternates.canonical` to `/` or `/en` de-indexes every translated route. Every locale URL must declare a per-locale self-referencing canonical.
  3. **BCP 47 & Reciprocity Errors:** Validate language-region codes (reject `en-UK` -> use `en-GB`, `jp` -> `ja`, underscores `en_US` -> hyphens), confirm reciprocal `hreflang` links across all alternates, and verify an `x-default` fallback.

---

## 2. Local SEO Without Ranking Myths (`SEO-LOCAL-001`)

- **Applicability Gate:** Trigger only on explicit physical storefront/branch routes (`/locations`, `/stores`), address/map components, or `LocalBusiness` markup. Global SaaS footers listing a legal registered address do NOT make the site a local business.
- **Technical Accuracy:** `LocalBusiness` JSON-LD (`PostalAddress`, `GeoCoordinates`, `OpeningHoursSpecification`) improves entity understanding and rich-result eligibility. It does **not** govern Google Maps / Map Pack rankings (which depend on Google Business Profile, proximity, relevance, and prominence). Also flag identical `/locations/[city]` city-swap templates lacking unique local data (`SEO-CONTENT-001` doorway risk).

---

## 3. Image & Video SEO (`SEO-MEDIA-001`, `SEO-MEDIA-002`)

- **Hero LCP Anti-Pattern (`SEO-MEDIA-001`):** Applying `loading="lazy"` on above-the-fold hero images delays LCP discovery; prefer `priority` (`next/image`) or `fetchpriority="high"`. Never flag `loading="lazy"` on below-the-fold galleries. Verify primary product/editorial visuals use semantic `<img>`/`<picture>` rather than CSS `background-image` (not indexed in Google Images). Overlap check: `alt` belongs in `FE-A11Y-001` and >512 KB files belong in `FE-PERF-001`.
- **Video SEO (`SEO-MEDIA-002`):** Conditional on substantive videos (`<video>`, YouTube/Vimeo/Mux/Stream embeds), explicitly excluding muted decorative background hero loops (`autoPlay muted loop`). Verify initial HTML mount elements plus `VideoObject` schema.

---

## 4. Mobile-First Parity, Core Web Vitals & HTTPS (`SEO-MOB-001`, `SEO-CWV-001`, `SEO-SEC-001`, `SEO-B-001`, `SEO-B-002`)

1. **Mobile Parity (`SEO-MOB-001`):** Flag JavaScript hooks (`isMobile` / `useMediaQuery`) that unmount primary copy, navigation links, or JSON-LD on narrow screens. Do **not** flag CSS-hidden responsive elements (`hidden md:flex`) where DOM content remains intact for crawlers.
2. **Core Web Vitals (`SEO-CWV-001`):** Treat CWV (LCP <= 2.5 s, INP <= 200 ms, CLS <= 0.1) accurately as a UX/conversion priority and search tiebreaker, not a dominant ranking boost. Check `<head>` for synchronous external `<script src>`, missing font `display=swap` / `next/font`, and unsized `<iframe>` embeds (allowlisting tiny inline dark-mode init scripts).
3. **HTTPS Consistency (`SEO-SEC-001`):** HTTPS is a lightweight ranking signal whose real impact is mixed-content blocking and avoiding HTTP/HTTPS canonical splits. Flag `http://` in canonicals, `sitemap.xml`, `og:url`, `hreflang`, and active scripts/iframes/stylesheets, while **strictly allowlisting XML namespaces** (`http://www.sitemaps.org/schemas/sitemap/0.9`, `http://schema.org`, `http://www.w3.org/2000/svg`), `localhost`, and standard external `<a href>` references.
4. **Part B Runtime vs. Lab vs. Field Data (`SEO-B-001`, `SEO-B-002`):** Run `igc.py probe seo` (stdlib) for live HTTP headers, redirects, robots/sitemap XML, and raw HTML. Use optional Playwright/Chromium via `igc.py probe browser` for raw-vs-rendered DOM parity and overflow (`SEO-B-002`), keeping missing browser tools `BLOCKED`. Import external Lighthouse lab runs via `igc.py record --evidence-kind runtime`; Search Console and CrUX field data remain external Part C evidence.

---

## Authoritative References

- Managing Multi-Regional & Multilingual Sites: https://developers.google.com/search/docs/specialty/international/localized-versions
- Google Image SEO Best Practices: https://developers.google.com/search/docs/appearance/google-images
- Video SEO Best Practices: https://developers.google.com/search/docs/appearance/video
- Mobile-First Indexing Best Practices: https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing
- Web Vitals & LCP: https://web.dev/articles/vitals
- HTTPS as a Lightweight Signal & Page Experience: https://developers.google.com/search/docs/appearance/page-experience ; https://web.dev/articles/why-https-matters
