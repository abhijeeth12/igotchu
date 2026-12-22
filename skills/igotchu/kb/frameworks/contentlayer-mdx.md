# Contentlayer & MDX Corpus SEO Knowledge Pack

Applies when `contentlayer`, `contentlayer2`, `next-contentlayer`, `@next/mdx`, `velite`, or `content/` Markdown/MDX collections are present.

## High-Signal Pitfalls
1. **Unfinished Copy-Pasted Placeholder MDX Bodies**: Teams frequently scaffold `/docs/...` or `/guides/...` MDX files by duplicating another page's prose or leaving Lorem Ipsum inside legal pages (`/privacy`, `/terms`). Hash normalized MDX bodies (excluding frontmatter and fenced code) to catch verbatim duplicates and placeholder text.
2. **Duplicate Frontmatter Titles Within a Collection**: Multiple `.md`/`.mdx` files sharing the same `title` produce colliding `<title>` tags or confusing doc navigation entries unless intentionally differentiated.
3. **Broken Internal Docs Links & Disabled Pagination**: Docs `<Card href="/docs/...">`, Markdown `[text](/docs/...)` links, and prev/next pagers (`DocsPager` / `docsConfig.sidebarNav`) often reference unbuilt routes or have `disabled: true` items that break internal crawl paths or confuse users.
4. **Canonical Base URL Fallback (`localhost:3000`) & Missing `metadataBase`**: Dynamic `getBaseUrl()` / `absoluteUrl()` helpers and `generateMetadata()` in `(marketing)` / `(docs)` routes must set `metadataBase` and resolve a real production URL instead of falling back to `http://localhost:3000`.
5. **Unmaintained Dependencies (`contentlayer`) & Missing `not-found.tsx`**: Contentlayer v0.3.x is unmaintained and sensitive to Next.js upgrades; also confirm MDX layouts validate slug existence before rendering and provide `not-found.tsx`.
6. **Accessible MDX Custom Images & Headings**: Custom MDX `<Image>` components sometimes default to `alt="Image"` or rely on raw `<h3>` tags in sidebars after an `<h1>`, skipping `<h2>` and hurting screen-reader navigation.
