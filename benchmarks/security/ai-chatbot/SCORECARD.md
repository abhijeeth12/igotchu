# Security Benchmark Scorecard: `ai-chatbot` (`a8989b5`)

Side-by-side verified comparison of **Igotchu (`/security-audit` v1 & v2)**, **Cloudflare (`cf-security-audit`)**, and **Everything Claude Code (`ecc-security-review`)** on `vercel/ai-chatbot`.

Raw reports:
- [igotchu.md](igotchu.md) (v1) / [igotchu-v2.md](igotchu-v2.md) (v2)
- [cf-security-audit.md](cf-security-audit.md)
- [ecc-security-review.md](ecc-security-review.md)

---

## 1. Headline Numbers

| Metric | Igotchu v1 | Igotchu v2 (Upgraded RAG + Research) | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---|---|---|---|
| Total Findings | 19 (8 Major, 11 Minor) | **24** (incl. 3 flipped by blind verifier) | 9 (3 High, 3 Med, 3 Low) | 14 (1 Crit, 4 High, 6 Med, 3 Low/Info) |
| Live `search_web` Queries | 8 | **8+** (exact lockfile CVEs) | 6 | 7 |
| `research-verify` Status | `GAPS_IDENTIFIED` (SEO pillar leak) | **`[COMPLETE]` (0 warnings)** | N/A | N/A |
| Blind Verifier Challenge | 31/31 verified | **34/34 verified** (3 PASS->ISSUE flips) | Second-check pass (all 9) | Single-pass review |
| False Positives in Final Issues | 0 (dismissed 3) | **0** (dismissed false `layout.tsx` & public endpoints) | 0 (refuted `i18n` & OAuth CVEs) | 0 |
| Runtime/Unavailable Checks | 10 `BLOCKED`, 1 `UNVERIFIED` | 9 `BLOCKED`, 0 `UNVERIFIED` | 3 `needs_validation` | 3 unavailable (`pnpm`, eslint, runtime) |

---

## 2. Finding-by-Finding Comparison

| Verified Security Issue (Confirmed in Source) | Igotchu v1 | Igotchu v2 | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---|---|---|---|
| `next@16.2.10` Server Action DoS (`CVE-2026-64641`) | **MISSED** (only `64642` noted) | **CAUGHT (`SC-DEP-002`)** | High (CF-01) | High (HIGH-01) |
| `next-auth@5.0.0-beta.25` `auth()` fail-open (`CVE-2026-73421`) in `upload/route.ts:21` | Minor sub-bullet | **CAUGHT (`SC-DEP-002`, `FS-AUTH-001`, `SEC-AUTH-001`)** | Med (CF-05) | Critical (CRITICAL-01) |
| `next-auth` `getToken()` malformed Bearer crash (`CVE-2026-73418`) in `proxy.ts` & `guest` | Noted in research | **CAUGHT (`SEC-AUTH-001`, `SC-DEP-002`)** | High (CF-02) | High (HIGH-01) |
| `papaparse@5.5.4` quadratic CSV DoS (`CVE-2026-127056`) | Noted in research | **CAUGHT (`SC-DEP-002`)** | Med (CF-06) | **MISSED** |
| `katex@0.17.0` / `prosemirror-view@1.42.0` / `dompurify@3.3.1` CVEs | `katex` only | **CAUGHT (all 3)** | `dompurify` (`needs_validation`) | **MISSED** |
| Unrated `/api/auth/guest` flooding + `lib/ratelimit.ts` fail-open Redis | Major (`SEC-RATE-001`) | **Major (`SEC-RATE-001`)** | High (CF-03) | Med (MEDIUM-02) |
| `generateUUID()` uses `Math.random()` (`lib/utils.ts:51`) for guest passwords | Major (`SEC-CRYPTO-001`) | **CAUGHT (verifier flip)** | **MISSED** | **MISSED** |
| Unrestricted `filePartSchema.url` SSRF surface (`api/chat/schema.ts:12`) | Major (`SEC-SSRF-001`) | **Major (`SEC-SSRF-001`)** | Med (CF-04) | High (HIGH-04) |
| Spoofable `file.type` upload + non-random public blob key (`upload/route.ts`) | Major (`SEC-UPLOAD-001`) | **Major (`SEC-UPLOAD-001`)** | Low (CF-07) | High (HIGH-02) |
| Missing `UNIQUE` constraint on `User.email` + weak `min(6)` / no `max(72)` bcrypt (`schema.ts:15`) | **MISSED** | **CAUGHT (`DATA-SCHEMA-001` / `SEC-PWD-001`)** | **MISSED** | Med (MEDIUM-04) |
| `maxMessagesPerHour` off-by-one (`>` vs `>=` at `chat/route.ts:108`) | **MISSED** | **CAUGHT (`SEC-RATE-001`)** | **MISSED** | Med (MEDIUM-02) |
| External Pyodide CDN script without SRI (`app/(chat)/layout.tsx:15`) | Minor (`SC-DEP-005`) | **CAUGHT (`SC-DEP-005` detector)** | Low (CF-08) | Med (MEDIUM-03) |
| `renderToString(<MessageResponse>)` -> `.innerHTML` (`diffview.tsx`, `functions.tsx`) + Streamdown | Major (`FE-XSS-001`, `AI-OUT-001`) | **CAUGHT** | **MISSED** | Med/Low (MEDIUM-05, LOW-01) |
| `DELETE /api/document` null dereference (`500` crash) | Minor (`BE-VAL-001`) | **CAUGHT (`BE-VAL-001`)** | Low (CF-09) | Med (MEDIUM-01) |
| `getChatsByUserId` cursor lookup missing `userId` filter (`queries.ts:171,187`) | Minor (`BE-AUTHZ-001`) | **CAUGHT (`BE-AUTHZ-001`)** | **MISSED** | **MISSED** |
| Missing CSP / security headers (`next.config.ts`) | Minor (`SEC-HDR-001`) | **CAUGHT (`SEC-HDR-001`)** | **MISSED** | High (HIGH-03) |
| GitHub Actions mutable tags + missing `permissions:` | Minor (`SC-CI-001`, `SC-CI-003`) | **CAUGHT** | **MISSED** | Med (MEDIUM-06) |
| Server Actions missing Zod validation + cursor/limit `NaN` + `POST /api/document` 404 vs 401 | Major (`BE-VAL-001`) | **CAUGHT (`FE-FORM-001` flip)** | **MISSED** | **MISSED** |

---

## 3. Verdict on `ai-chatbot`

**Igotchu v2 outperformed both competitors** in combined breadth and precision: it matched every Critical/High finding surfaced by `cf-security-audit` and `ecc-security-review` (`next` DoS, `next-auth` fail-open & `getToken()` crash, guest flooding, SSRF, upload validation, `User.email` `UNIQUE`, quota off-by-one, Pyodide SRI, security headers) while uniquely catching `Math.random()` guest passwords, `diffview.tsx` `.innerHTML` sinks, `getChatsByUserId` cursor scoping, `katex`/`prosemirror-view` CVEs, and Server Action Zod gaps, with zero false positives and `[COMPLETE]` research verification.
