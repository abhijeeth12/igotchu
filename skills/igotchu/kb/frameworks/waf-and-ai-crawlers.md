# WAF, Bot Protection & AI Crawler Governance Knowledge Pack

Applies when middleware (`proxy.ts`, `middleware.ts`), `robots.txt`/`robots.ts`, or bot-protection SDKs (`@arcjet/next`, Cloudflare, rate limiters) are detected.

## Key Technical Distinctions
1. **Training Bots vs Search Retrieval Bots**:
   - Training opt-out tokens: `GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`, `Applebot-Extended`.
   - Live search / citation tokens: `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`, `Applebot`.
   - User-triggered fetchers: `ChatGPT-User`, `Claude-User`, `Google-Agent`. Note that Google's user-triggered fetchers generally ignore `robots.txt`, so private data must always be protected by server auth, never `robots.txt`.
2. **Arcjet & WAF Middleware Conflicts**:
   - `detectBot({ mode: 'LIVE', allow: ['CATEGORY:SEARCH_ENGINE', 'CATEGORY:PREVIEW', 'CATEGORY:MONITOR'] })` returns HTTP 403 to unlisted crawlers. Verify whether AI search bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot`) are covered by `CATEGORY:SEARCH_ENGINE` or unintentionally blocked.
3. **Initial HTML Visibility**:
   - AI retrieval fetchers and social unfurlers mostly read raw HTTP HTML without running client JavaScript. Core content, metadata, and JSON-LD must exist in SSR/SSG HTML.
4. **No `llms.txt` Myth**:
   - Google Search does not use `llms.txt` for ranking or AI Overviews. Treat it only as an optional documentation tip, never as an issue.
