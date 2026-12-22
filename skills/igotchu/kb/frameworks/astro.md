# Astro SSG SEO Knowledge Pack

Applies when `astro` is detected in a content, blog, or docs repository.

## High-Signal Pitfalls
1. **Single-Locale vs Multilingual Config**: Astro's `i18n: { locales: ["en"], defaultLocale: "en" }` is a single-locale setup. Do not require `hreflang` unless 2 or more locales exist.
2. **`@astrojs/sitemap` Exclusions & `<lastmod>`**: Verify `sitemap({ filter, serialize })` in `astro.config.*`. Exclude `/search` and `/404`, and attach real `modDatetime ?? pubDatetime` timestamps via `serialize` for blog posts.
3. **Non-HTML Route Files under `src/pages/`**: Files such as `robots.txt.ts`, `rss.xml.ts`, `og.png.ts`, `index.png.ts`, and `_utils/` helpers are NOT HTML pages; exclude them from `<h1>`, title, and description checks.
4. **`trailingSlash` Policy**: When omitted, Astro defaults to `"ignore"`, which can serve both `/about` and `/about/` and desync internal `<a href>` slashes from canonicals. Set `"always"` or `"never"` explicitly and align `Tag.astro` / `Header.astro` links.
5. **Head Metadata, Favicons & Twitter Tags**: Verify `<link rel="icon" href="/favicon.ico">` against `public/`, ensure listing/tag/archive/search pages pass unique `description` props (and page numbers on paginated `<title>`s), and prefer `name="twitter:*"` over `property="twitter:*"`.
6. **Content Schema vs JSON-LD & Syndication**: Cross-check `content.config.ts` fields (`author`, `modDatetime`, `canonicalURL`) against `PostLayout.astro` JSON-LD so per-post authors aren't overwritten by `site.author`. Scan markdown posts for "originally from" attributions missing `canonicalURL` and external hotlinked `_ipx` / `.gif` URLs.
7. **Built-in Fonts, Inline Scripts & Heading Anchors**: Check `fonts[].formats` for `woff2`, inspect large `<script is:inline>` blocks for non-passive `scroll` listeners, and confirm JS-inserted `#` heading anchors include an `aria-label`.
