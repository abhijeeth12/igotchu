# Igotchu 10-Repository Benchmark Receipts

This directory contains side-by-side audit outputs, scorecards, and methodology notes comparing **Igotchu** against 4 widely adopted AI auditing skills across **10 real open-source repositories** (5 security benchmarks + 5 technical SEO benchmarks), plus our `v1.2.2` unified `/igc-audit` validation run.

Every file here is exported directly from our isolated benchmark runs (with local machine folder prefixes replaced by conceptual paths).

---

## Experimental Setup & Fairness Controls

- **Isolation:** Every competing skill ran on its own clean, identical clone pinned to the exact commit SHA below so no skill could read another skill's files or artifacts.
- **Model & Web Search:** All 5 security comparisons used the same model (`Gemini Helium (Medium)`) with live web search enabled.
- **Competing Skills Benchmarked:**
  - **Security:** [Cloudflare `security-audit-skill`](https://github.com/cloudflare/security-audit-skill) (`cf-security-audit`) and [Everything Claude Code `security-review`](https://github.com/affaan-m/everything-claude-code) (`ecc-security-review`)
  - **SEO:** [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) (`v3.0.0`) and [`coreyhaines31/marketingskills`](https://github.com/coreyhaines31/marketingskills) (`seo-audit` `v2.3.1`)

---

## 1. Security Benchmark Results (5 Repositories)

Full table and cross-repo breakdown: [security/OVERALL-SECURITY-SCORECARD.md](security/OVERALL-SECURITY-SCORECARD.md)

| # | Repository (Pinned Commit) | Igotchu Final | Cloudflare `security-audit-skill` | ECC `security-review` | Scorecard & Raw Reports |
|---|---|---|---|---|---|
| 1 | `vercel/ai-chatbot` (`a8989b5`) | **24 findings** (0 FP) | 9 (0 FP) | 14 (0 FP) | [ai-chatbot](security/ai-chatbot/SCORECARD.md) |
| 2 | `fastapi/full-stack-fastapi-template` (`7578e89`) | **15 findings** (0 FP) | 4 + 4 Info (0 FP) | 14 (0 FP) | [full-stack-fastapi-template](security/full-stack-fastapi-template/SCORECARD.md) |
| 3 | `boxyhq/saas-starter-kit` (`abc9b68`) | **21 checks / 30+ findings** (8 Blocker, 52 SARIF, 0 FP) | 21 (1 under-call on SVG URI) | 31 (+ `npm audit`) | [saas-starter-kit](security/saas-starter-kit/SCORECARD.md) |
| 4 | `usememos/memos` (`bb72806`) | **13 checks / 20+ findings** (0 FP, 73 static hits dismissed; 80.0% ConnectRPC routes) | 11 (0 FP) | 16 (0 FP) | [memos](security/memos/SCORECARD.md) |
| 5 | `terraform-aws-modules/terraform-aws-eks` (`f057d60`) | **6 module/CI checks** (10+ sub-findings) + 8 `examples/` caveats (0 FP) | 7 + 2 examples (9 total) | 18 + 5 examples (23 total) | [terraform-aws-eks](security/terraform-aws-eks/SCORECARD.md) |

### Key Verified Security Findings Missed by Competitors
- `usememos/memos`: MCP localhost-protection bypass paired with `Host`-fallback DNS rebinding (reported privately; exact file/line redacted pending maintainer fix; Cloudflare marked `/mcp` mitigated; ECC missed it).
- `boxyhq/saas-starter-kit`: `data:image/svg+xml` XSS (rejected by Cloudflare's second check), global cross-tenant SCIM collision, and checkout `quantity = z.number()` tampering (reported privately; exact file/line redacted pending maintainer fix).
- `vercel/ai-chatbot`: weak PRNG (`Math.random()`) guest password seeding, `renderToString` -> `.innerHTML` XSS, cursor lookup missing `userId` filter, Server Action Zod validation gaps, and `katex@0.17.0` / `prosemirror-view@1.42.0` CVEs (reported privately; exact file/line redacted pending maintainer fix).
- `fastapi/full-stack-fastapi-template`: Traced `form-data@4.0.6` (`CVE-2026-145492`) as unreachable in the browser SPA and calibrated it to Minor (ECC flagged High without checking reachability), while catching `action-tmate@v3.24` (`playwright.yml:64`) and `runs-on: self-hosted` missed by Cloudflare.
- `terraform-aws-modules/terraform-aws-eks`: Surfaced `CVE-2026-122266` (AWS VPC CNI `< 1.22.3` NetworkPolicy bypass) and `HCSEC-2026-64` alongside module IAM role attachment and Karpenter confused-deputy defaults.

---

## 2. Technical SEO Benchmark Results (5 Repositories, Static Source Mode)

V1 vs V2 comparison summary: [seo/V2_COMPARISON.md](seo/V2_COMPARISON.md)

| # | Repository (Pinned Commit) | Latest Igotchu Run | Claude SEO `v3.0.0` | MarketingSkills `v2.3.1` | Receipts |
|---|---|---|---|---|---|
| 1 | `vercel/commerce` (`f7521d5`) | **v3: 10 grouped issues** (v2: 17) | 22 itemized | 16 itemized | [vercel-commerce](seo/vercel-commerce/SCORECARD.md) / [v3](seo/vercel-commerce/igotchu-v3.md) |
| 2 | `shadcn-ui/taxonomy` (`298a885`) | **v3: 11 grouped issues** (v2: 13) | 24 itemized | 21 itemized | [taxonomy](seo/taxonomy/SCORECARD.md) / [v3](seo/taxonomy/igotchu-v3.md) |
| 3 | `timlrx/tailwind-nextjs-starter-blog` (`b45bef6`) | **v3: 12 grouped issues** (v2+v3) | 29 itemized (printed 61/100 without live CWV) | 15 itemized | [tailwind-nextjs-starter-blog](seo/tailwind-nextjs-starter-blog/SCORECARD.md) |
| 4 | `satnaing/astro-paper` (`217c4e3`) | **v2: 10 grouped issues** (v1: 9) | 21 itemized | 16 itemized | [astro-paper](seo/astro-paper/SCORECARD.md) / [v2](seo/astro-paper/igotchu-v2.md) |
| 5 | `ixartz/Next-js-Boilerplate` (`bdb82ed`) | **v2: 14 grouped issues** (v1: 13 + 2 imp) | 24 itemized | 22 itemized | [nextjs-boilerplate](seo/nextjs-boilerplate/SCORECARD.md) / [v2](seo/nextjs-boilerplate/igotchu-v2.md) |

*(Why raw counts differ: Igotchu intentionally groups shared root causes, skips outdated SEO myths like strict 50-60 / 140-160 character cutoffs, and marks runtime CWV/HTTP header checks `BLOCKED` without a live `--base-url` rather than guessing scores.)*

### Key Verified SEO Findings Missed by Both Competitors
- `vercel/commerce`: `<ProductDescription>` (`<h1>`, price, copy) wrapped inside `<Suspense fallback={null}>` with `experimental.ppr: true` (`app/product/[handle]/page.tsx:91`, caught in v2), `filterHiddenProducts=false`, `/api/revalidate` HTTP 200 `{status:401}`, and staging `X-Robots-Tag: noindex`.
- `shadcn-ui/taxonomy`: `generateStaticParams` compiling `published: false` MDX entries (`CONTENT-001`) and `editor/[postId]/page.tsx` calling `notFound()` inside `loading.tsx` streaming boundaries.
- `timlrx/tailwind-nextjs-starter-blog`: `JSON.stringify` missing `\u003c` escape in JSON-LD (`app/blog/[...slug]/page.tsx:112`), broken `/android-chrome-96x96.png` path in `site.webmanifest:5`, and missing `aria-expanded` on `MobileNav.tsx:29`. *(Honest note: on this repo, both competitors caught unfiltered `draft: true` RSS entries and `#` H1 headings inside MDX bodies.)*
- `satnaing/astro-paper`: `src/pages/tags/index.astro:13` filtering `!data.draft` instead of `postFilter()`, exposing scheduled future posts on tag pages.

---

## 3. Unified `/igc-audit` Parity (`v1.2.2` on `shadcn-ui/taxonomy`)

Full report: [full-audit/taxonomy-igc-audit-v1.2.2.md](full-audit/taxonomy-igc-audit-v1.2.2.md)

After closing unified multi-domain parity in `v1.2.2` (up from `29/101` closure with 0 blind verification in `v1.2.1`):
- **Closure & Verification:** **106/106 review queue closure (100.0%)**, **55/55 blind verifier claims verified**, **64 `ISSUE FOUND`** (5 confirmed blockers, 18 major, 36 improvements, 5 minor), **52 `PASS`**, **79 `NOT APPLICABLE`**, **19 `BLOCKED`** (live Part B/C probes), **4 `UNVERIFIED`**.
- **Cross-Domain Advantage:** Unified `/igc-audit` caught dropped database foreign key constraints in `prisma/migrations/20221118173244_add_stripe_columns/migration.sql` (`DATA-MIG-001` / `DATA-SCHEMA-001`) and a 3-post free-plan TOCTOU race (`DATA-RACE-001`) alongside the auth, Stripe idempotency, and MDX SEO bugs.

---

## Fair Caveats & Limitations Observed

1. **Static Repo Mode for `claude-seo`:** `claude-seo` bundles optional live Lighthouse / Playwright runtime tools that were unavailable in static repo-only evaluations.
2. **Token & Time Overhead:** Multi-stage research + repository discovery + blind verification uses significantly more LLM tokens and time than a single prompt. For quota-sensitive checks or quick sanity scans, run `igc scan .` or `igc discover .` directly via CLI (0 LLM tokens) or scope with `/igc-security` / `/igc-seo`.
3. **Runtime Checks Stay `BLOCKED` Without `--base-url`:** Live HTTP headers, CDN/WAF behavior, and Core Web Vitals require running probes against a live server (`--base-url`).
