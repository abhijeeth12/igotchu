# Multilingual & E-commerce SEO Knowledge Pack

Applies when `i18n_site` (2+ locales) or `ecommerce` signals are active.

## Multilingual (`i18n_site`) Pitfalls
1. **Body Content Parity**: Check that `[locale]` / `[lang]` pages render translated main body copy via `t(...)`, not just translated `<title>`, `<meta>`, and navbar labels. Mixed-language pages confuse Google's language detection and weaken international indexing.
2. **Reciprocal `hreflang` + Self-Reference + `x-default`**: Every locale URL must link to all other locales AND to itself (`en` -> `en` + `fr` + `x-default`). Missing self-referencing or return tags invalidates the hreflang cluster.
3. **Per-Locale Self-Canonicals**: Never point `/fr/...` canonicals to `/` or `/en/...`; each translated URL must canonicalize to itself.
4. **Crawlable Switcher**: Language switchers using `<select onChange={router.push}>` without `<a href>` / `<Link>` links cannot be crawled by bots when HTML hreflang is missing.

## E-commerce (`ecommerce`) Pitfalls
1. **Faceted & Sort Parameters**: Crawl traps happen when `<a href>` / `<Link>` constructs multi-parameter `?sort=&color=&size=` links without canonical consolidation or `noindex`.
2. **Variant Canonicalization & ProductGroup**: Color/size variants should either share a clean canonical or use `ProductGroup` / `hasVariant` JSON-LD accurately matching visible price and stock.
3. **Out-of-Stock Handling**: Temporarily out-of-stock products should keep HTTP 200 with updated `ItemAvailability` (`OutOfStock`); permanently discontinued products should return 404/410 or 301 to the direct replacement category/product (never mass-redirect to the homepage, which triggers soft-404s).
4. **AggregateOffer Completeness & Variant Price Parity**: Google Product merchant/rich-result specs require `lowPrice` and `offerCount` on `AggregateOffer` alongside `priceCurrency`. When UI pre-selects the first or active variant price, ensure initial SSR JSON-LD does not mismatch the displayed price by emitting `maxVariantPrice` without `lowPrice`/`highPrice` or per-variant `Offer` entries.
5. **Third-Party Storefront API Versioning (Shopify / Commerce Backends)**: Inspect `lib/constants.*` and `lib/shopify/*` for hardcoded GraphQL API date versions (e.g. `/api/2023-01/graphql.json`). Shopify removes quarterly API versions ~12-18 months after release, causing silent 404s or build/ISR failures unless upgraded to a supported release.
6. **Product Alt Text & Search/Listing A11y**: Never fall back `<Image alt={...}>` to raw filenames (`product.featuredImage.url`) or empty strings on product cards when `altText` is null (fall back cleanly to `product.title`), and verify `.map()` product grids do not repeat identical static `aria-label` strings.
