# SEO Structured Data, Content Trust & AI Search (GEO)

Covers Schema.org JSON-LD implementation safety, rich-result eligibility, transparent editorial/commerce trust signals, and AI crawler governance (`SEO-SD-001`, `SEO-SD-002`, `SEO-EEAT-001`, `SEO-AI-001`, `CONTENT-001`).

---

## 1. JSON-LD Structured Data & Security Overlap (`SEO-SD-001`, `SEO-SD-002`)

1. **Rich-Result Eligibility vs. Ranking Myth:**
   - Schema.org JSON-LD clarifies entity meaning and unlocks Google Search Gallery rich results (`Article`, `Product`, `Organization`, `LocalBusiness`, `BreadcrumbList`, `VideoObject`). It is **not** a direct algorithmic ranking factor.
   - Deprecated/restricted types (`HowTo`, `Sitelinks Searchbox` retired Nov 2024, commercial `FAQPage`) do **not** incur search penalties. Flag deprecated schema only as low-priority informational notes to avoid wasted engineering effort, never as major defects.
2. **Script-Breakout XSS in `dangerouslySetInnerHTML` (`SEO-SD-002` + `FE-XSS-001`):**
   - Rendering `<script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }} />` with untrusted CMS, product, or review text allows `</script><script>...` injection if `<` is not escaped.
   - **Verified Remediation:** Replace `<` characters cleanly during serialization (`JSON.stringify(data).replace(/</g, '\\u003c')`) and verify static JSON-LD blocks parse cleanly without syntax errors.

---

## 2. E-E-A-T Framing Without Myths (`SEO-EEAT-001`)

- **Confirmed Search Reality:** Google Search Central clarifies that E-E-A-T (Experience, Expertise, Authoritativeness, Trustworthiness) is a human Search Quality Rater evaluation concept, **not** an isolated ranking score or `<meta>` tag. Similarly, external rubrics like "CITE" are editorial best-practice guides, not search-engine specifications.
- **Concrete Codebase Checks:** Scope `SEO-EEAT-001` strictly to editorial blogs, documentation, YMYL (health/finance), and e-commerce storefronts (`--kind improvement`). Look for concrete structural disclosures: author attribution (`byline` / `Person`), `datePublished`/`dateModified` matching visible dates, reachable trust pages (`/about`, `/contact`, `/privacy`, `/terms`, returns/shipping policy), and aligned `Article` / `Organization` JSON-LD. Do not demand blog bylines on B2B SaaS marketing landing pages.

---

## 3. AI Search & Crawler Governance (`SEO-AI-001`)

1. **Separate Training vs. Live Search Retrieval Bots:**
   - AI platforms operate distinct user-agents:
     - **Model Training Crawlers:** `GPTBot` (OpenAI training), `ClaudeBot` (Anthropic), `Google-Extended` (Gemini training opt-out), `CCBot` (Common Crawl).
     - **Live Search & Citation Bots:** `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`.
   - Blanket `User-agent: GPTBot` blocks protect training datasets without preventing search visibility, whereas blocking `OAI-SearchBot` and `PerplexityBot` removes search/answer citations. Intentional blocking of all AI crawlers is a valid business choice: confirm preference cleanly without calling it a defect.
2. **Initial HTML Visibility & Snippet Directives:**
   - AI retrieval fetchers predominantly inspect initial HTTP HTML without full client JS execution (`SEO-RENDER-001` overlap). Server-rendered HTML with clean semantic headings, JSON-LD, and tables maximizes compatibility.
   - Verify unintended `nosnippet` or broad `data-nosnippet` attributes do not suppress snippets/AI Overviews on public marketing/docs content.
3. **`llms.txt` Reality Check:**
   - Google Search representatives have confirmed Google Search and AI Overviews ignore `llms.txt`, while coding assistants occasionally read it on developer API documentation sites. **Never** report missing `llms.txt` as an SEO defect or lower severity gate; mention it at most as an `info` tip for developer documentation repositories.

---

## Authoritative References

- Google Structured Data Search Gallery: https://developers.google.com/search/docs/appearance/structured-data/search-gallery
- Next.js JSON-LD Security Escaping: https://nextjs.org/docs/app/guides/json-ld
- Creating Helpful, People-First Content: https://developers.google.com/search/docs/fundamentals/creating-helpful-content
- OpenAI Official Crawler Specs: https://platform.openai.com/docs/bots
- Google Robots Meta & `nosnippet`: https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag
