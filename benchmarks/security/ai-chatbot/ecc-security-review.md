# Security Audit Report: `ai-chatbot` (`ecc-security-review`)

- **Target Repository:** `<isolated-sec-eval>/ecc\ai-chatbot` (pinned commit `a8989b5`)
- **Audit Standard:** Everything Claude Code (`ecc-security-review`: `SKILL.md`, `security-reviewer.md`, `cloud-infrastructure-security.md`)
- **Scope:** Full static source code, dependency manifest, configuration, and CI/CD review (repository kept strictly read-only)

---

## Executive Summary

| Severity | Count | Key Areas |
|---|---|---|
| Critical | 1 | Fail-open `auth()` check in file upload route (`next-auth@5.0.0-beta.25`, `CVE-2026-73421`) |
| High | 4 | Vulnerable `next` / `next-auth` versions, spoofable file upload validation + public blob storage, missing CSP/security headers, unvalidated `filePartSchema.url` SSRF surface |
| Medium | 6 | Unhandled null dereference (`DELETE /api/document`), missing auth/upload rate limiting & fail-open Redis limiter, Pyodide CDN script without SRI, weak password/unique email DB constraints, LLM/Streamdown prompt-injection & hardening gaps, CI/CD unpinned GitHub Actions |
| Low / Info | 3 | Detached `innerHTML` usage in ProseMirror helpers, `chat-model` cookie attributes, secrets/.gitignore hygiene (positive) |

---

## Verification & Tooling Status

### Static Checks Run
- `git -C "<isolated-sec-eval>/ecc\ai-chatbot" rev-parse --short HEAD` -> `a8989b5`
- `git -C "<isolated-sec-eval>/ecc\ai-chatbot" status -s` -> clean (0 modified/untracked files)
- `git grep` secret & dangerous-sink scans across all tracked files (excluding `pnpm-lock.yaml` for secrets)

### Checks Not Run / Unavailable
1. **`pnpm audit --audit-level=moderate`**: Failed to execute in this environment because the local `pnpm` shim (`~/AppData\Local\pnpm\.tools\pnpm\12.17.0\bin\..\node_modules\pnpm\pnpm`) could not be resolved. Dependency CVEs were verified via `search_web` against `package.json` pinned versions instead.
2. **`eslint-plugin-security`**: Unavailable. The repository uses Biome/Ultracite (`biome.jsonc`, `package.json:10`) rather than ESLint, with no ESLint config or `security/*` rules enabled.
3. **Runtime / Live Penetration & E2E Tests**: Could not run without a deployed Next.js server, PostgreSQL (`POSTGRES_URL`), Redis (`REDIS_URL`), Vercel Blob (`BLOB_READ_WRITE_TOKEN`), and `AUTH_SECRET` (e.g., live CSRF, cookie flags in HTTP responses, rate-limit enforcement, Playwright suite `tests/e2e/*.test.ts`).

---

## Detailed Findings

### [CRITICAL-01] Fail-Open Authentication Check in File Upload Route (`CVE-2026-73421`)
- **Location:** `app/(chat)/api/files/upload/route.ts:19-23`, `package.json:63`
- **Evidence:**
  ```ts
  // app/(chat)/api/files/upload/route.ts:19-23
  export async function POST(request: Request) {
    const session = await auth();

    if (!session) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }
  ```
- **Risk:** `package.json:63` pins `"next-auth": "5.0.0-beta.25"`, which is affected by **CVE-2026-73421 / GHSA-8fpg-xm3f-6cx3** (CVSS 9.1). Under configuration or initialization errors, `auth()` can return a truthy error-populated object rather than `null`. Because `POST /api/files/upload` checks `if (!session)` instead of `if (!session?.user?.id)`, an unauthenticated request can bypass the check and upload files to public Vercel Blob storage. (Other API routes check `if (!session?.user)`, which mitigates the fail-open on those endpoints.)
- **Remediation:**
  1. Upgrade `next-auth` to `5.0.0-beta.32` or later.
  2. Change `if (!session)` to `if (!session?.user?.id)` in `app/(chat)/api/files/upload/route.ts:21`.

---

### [HIGH-01] Known High-Severity CVEs in `next@16.2.10` and `next-auth@5.0.0-beta.25`
- **Location:** `package.json:62-63`, `proxy.ts:16-20`, `app/(auth)/api/auth/guest/route.ts:14-18`
- **Evidence:**
  - `package.json:62`: `"next": "16.2.10"`
  - `package.json:63`: `"next-auth": "5.0.0-beta.25"`
  - `proxy.ts:16-20` and `app/(auth)/api/auth/guest/route.ts:14-18` call `getToken({ req: request, secret: process.env.AUTH_SECRET, ... })` without a `try/catch` block.
- **Risk:**
  - `next@16.2.10` is affected by **CVE-2026-64641** (DoS via Server Actions; Server Actions exist in `app/(auth)/actions.ts`, `app/(chat)/actions.ts`, and `artifacts/actions.ts`), **CVE-2026-64645** (SSRF in rewrites), **CVE-2026-64646** (Edge runtime Server Actions DoS), and **CVE-2026-64642** (Middleware/Proxy bypass when using Turbopack with a single `config.i18n.locales` entry; `next.config.ts` does not define `i18n.locales`, so that specific bypass condition is not met).
  - `next-auth@5.0.0-beta.25` is affected by **CVE-2026-73418 / GHSA-xmf8-cvqr-rfgj** (unhandled exception in `getToken()` on malformed `Authorization: Bearer` headers with invalid percent-encoding, enabling per-request DoS in `proxy.ts` and `/api/auth/guest`) and **CVE-2026-73419 / GHSA-7rqj-j65f-68wh** (OAuth/OIDC state/nonce/PKCE binding).
- **Remediation:**
  1. Upgrade `next` to `>= 16.2.11`.
  2. Upgrade `next-auth` to `>= 5.0.0-beta.32` and wrap `getToken()` calls in `try/catch` failing closed.

---

### [HIGH-02] Spoofable File Upload Validation and Public Blob Hosting
- **Location:** `app/(chat)/api/files/upload/route.ts:7-16,44-50`
- **Evidence:**
  ```ts
  const FileSchema = z.object({
    file: z
      .instanceof(Blob)
      .refine((file) => file.size <= 5 * 1024 * 1024, { ... })
      .refine((file) => ["image/jpeg", "image/png"].includes(file.type), { ... }),
  });
  ...
  const filename = (formData.get("file") as File).name;
  const safeName = filename.replace(/[^a-zA-Z0-9._-]/g, "_");
  const fileBuffer = await file.arrayBuffer();
  const data = await put(`${safeName}`, fileBuffer, { access: "public" });
  ```
- **Risk:** `file.type` is client-supplied and trivially spoofed. The server performs no magic-byte inspection (`fileTypeFromBuffer`) and no image decoding/re-encoding (`sharp`). An attacker can upload arbitrary content (such as HTML, SVG, or polyglot files) labeled `image/png` to the public Vercel Blob bucket. Additionally, `safeName` is not randomized with a server-generated UUID, allowing filename collisions or overwrites if `put()` does not enforce random suffixes.
- **Remediation:**
  1. Inspect buffer magic bytes with `fileTypeFromBuffer` and reject non-JPEG/PNG content.
  2. Decode and re-encode uploaded images via `sharp` (with `limitInputPixels` and `.autoOrient()`), storing only the re-encoded buffer under a server-generated UUID filename.

---

### [HIGH-03] Missing Security Headers and Content Security Policy (CSP)
- **Location:** `next.config.ts:1-54`
- **Evidence:** `next.config.ts:48` sets `poweredByHeader: false`, but defines no `headers()` configuration for `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security`, or `Permissions-Policy`.
- **Risk:** Without CSP (`frame-ancestors 'none'`, `object-src 'none'`, strict `script-src`), `X-Frame-Options: DENY`, and `X-Content-Type-Options: nosniff`, the application lacks defense-in-depth against XSS, clickjacking, and MIME-sniffing. This is especially important given client-side Pyodide execution of Python code in `artifacts/code/client.tsx:108-181`.
- **Remediation:** Add a `headers()` configuration in `next.config.ts` setting `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`.

---

### [HIGH-04] Unvalidated `filePartSchema.url` Passed to Model Conversion Pipeline (SSRF Surface)
- **Location:** `app/(chat)/api/chat/schema.ts:8-13`, `app/(chat)/api/chat/route.ts:198`
- **Evidence:**
  ```ts
  // app/(chat)/api/chat/schema.ts:8-13
  const filePartSchema = z.object({
    mediaType: z.enum(["image/jpeg", "image/png"]),
    name: z.string().min(1).max(100),
    type: z.enum(["file"]),
    url: z.url(),
  });
  ```
- **Risk:** `filePartSchema.url` accepts any valid URL (`z.url()`) without restricting the scheme to `https:` or the host to trusted blob storage (e.g., `*.public.blob.vercel-storage.com`). When `convertToModelMessages(uiMessages)` (`app/(chat)/api/chat/route.ts:198`) or downstream providers process file parts, arbitrary external or internal URLs supplied by a client can trigger server-side or gateway-side fetches (SSRF / external tracking / IP disclosure). (Note: `ai@7.0.15` is newer than the `CVE-2026-8768` vulnerable `@ai-sdk/provider-utils` range, but application-level URL allowlisting is still missing.)
- **Remediation:** Validate `filePartSchema.url` against an explicit `https:` scheme and an allowlist of trusted storage hostnames (such as the configured Vercel Blob host).

---

### [MEDIUM-01] Unhandled Null Dereference (`500` Error) in `DELETE /api/document`
- **Location:** `app/(chat)/api/document/route.ts:132-136`
- **Evidence:**
  ```ts
  const documents = await getDocumentsById({ id });
  const [document] = documents;
  if (document.userId !== session.user.id) {
  ```
- **Risk:** Unlike `GET /api/document` (`app/(chat)/api/document/route.ts:41-43`), `DELETE /api/document` does not check `if (!document)` before dereferencing `document.userId`. Requesting `DELETE /api/document?id=<non-existent-uuid>&timestamp=...` throws an unhandled `TypeError` and returns HTTP `500`.
- **Remediation:** Add `if (!document) { return new ChatbotError("not_found:document").toResponse(); }` before the ownership check.

---

### [MEDIUM-02] Missing Auth/Upload Rate Limiting, Fail-Open IP Limiter, and Off-by-One Quota
- **Location:** `app/(auth)/actions.ts:18-83`, `app/(chat)/api/files/upload/route.ts:19-66`, `lib/ratelimit.ts:20-47`, `app/(chat)/api/chat/route.ts:108`, `proxy.ts:24-28`
- **Evidence:**
  - `login` (`app/(auth)/actions.ts:18-41`) and `register` (`app/(auth)/actions.ts:48-83`) have no rate limiting, and `register` returns `status: "user_exists"` (line 66), enabling credential stuffing and email enumeration.
  - `POST /api/files/upload` has no rate limit.
  - `checkIpRateLimit` (`lib/ratelimit.ts:20-47`) silently returns without limiting if `!isProductionEnvironment`, `!ip`, `!redis?.isReady`, or if Redis errors. Meanwhile `proxy.ts:24-28` auto-provisions unlimited guest accounts via `/api/auth/guest` when no token is present.
  - `app/(chat)/api/chat/route.ts:108` uses `messageCount > entitlementsByUserType[userType].maxMessagesPerHour` (`>` instead of `>=`), allowing 11 messages when the configured cap is `10` (`lib/ai/entitlements.ts:9,12`).
- **Remediation:** Add rate limiting to `/api/auth/*` (login/register/guest) and `/api/files/upload`, fail closed or fall back to an in-memory/secondary limiter when Redis is unavailable in production, and change `>` to `>=` at `app/(chat)/api/chat/route.ts:108`.

---

### [MEDIUM-03] Third-Party Pyodide Script Loaded Without Subresource Integrity (SRI)
- **Location:** `app/(chat)/layout.tsx:15-18`
- **Evidence:**
  ```tsx
  <Script
    src="https://cdn.jsdelivr.net/pyodide/v0.23.4/full/pyodide.js"
    strategy="lazyOnload"
  />
  ```
- **Risk:** Loading executable JavaScript from a third-party CDN without an `integrity` hash and `crossOrigin="anonymous"` exposes the application origin to arbitrary code execution if the CDN or package is compromised.
- **Remediation:** Add `integrity` (SHA-384/SHA-512) and `crossOrigin="anonymous"`, or self-host the Pyodide assets.

---

### [MEDIUM-04] Weak Password Policy and Missing DB Unique Constraint on `User.email`
- **Location:** `app/(auth)/actions.ts:11`, `lib/db/schema.ts:15,22`, `lib/db/migrations/0000_initial.sql:3`
- **Evidence:**
  - `authFormSchema` (`app/(auth)/actions.ts:11`) only requires `z.string().min(6)` with no maximum length (bcrypt truncates at 72 bytes) or complexity/breached-password checks.
  - `User.email` (`lib/db/schema.ts:15`, `lib/db/migrations/0000_initial.sql:3`) has no `UNIQUE` constraint. `register()` (`app/(auth)/actions.ts:63-69`) checks `getUser()` then calls `createUser()`, creating a TOCTOU race condition that can insert duplicate email rows.
- **Remediation:** Enforce a stronger password policy (e.g., `min(12).max(72)` or `min(8).max(72)`) and add a `UNIQUE` index on `"User"("email")`.

---

### [MEDIUM-05] AI/LLM Prompt Injection, Streamdown Hardening, and Error Detail Exposure
- **Location:** `components/ai-elements/message.tsx:333-342`, `lib/ai/prompts.ts:103-114`, `lib/ai/tools/request-suggestions.ts:56`, `lib/errors.ts:62-64`
- **Evidence:**
  - `MessageResponse` (`components/ai-elements/message.tsx:333-342`) renders `<Streamdown>` with default settings without restricting `rehype-harden` (`allowedImagePrefixes`, `allowedOrigin`) or `skipHtml`. Prompt-injected markdown can embed external tracking pixel images (`![](https://attacker.example/...)`) or malicious external links.
  - `updateDocumentPrompt` (`lib/ai/prompts.ts:103-114`) and `requestSuggestions` (`lib/ai/tools/request-suggestions.ts:56`) interpolate `document.content` directly into `instructions` / `prompt` without structured delimiters, enabling indirect prompt injection from document content.
  - `ChatbotError.toResponse()` (`lib/errors.ts:62-64`) serializes `cause` into JSON responses for all non-`database` surfaces, which can leak internal details if an Error cause string is passed.
- **Remediation:** Configure `Streamdown` / `rehype-harden` to restrict allowed image/link origins, wrap untrusted `document.content` in explicit data delimiters, and omit `cause` from client-facing error responses in production.

---

### [MEDIUM-06] CI/CD Supply Chain Hardening Gaps
- **Location:** `.github/workflows/lint.yml:12,14`, `.github/workflows/playwright.yml:22,25,32,44`, `package.json`, `biome.jsonc:12-19`
- **Evidence:**
  - GitHub Actions (`actions/checkout@v4`, `pnpm/setup@v3`, `actions/cache@v3`, `actions/upload-artifact@v4`) are pinned by mutable version tags rather than full commit SHAs.
  - Neither workflow declares minimal `permissions:` (e.g., `contents: read`), nor runs dependency auditing (`pnpm audit`) or secret scanning (e.g., TruffleHog).
  - `biome.jsonc:12-19` excludes `components/ai-elements`, `components/ui`, `lib/utils.ts`, and `hooks/use-mobile.ts` from linting.
- **Remediation:** Pin all GitHub Actions to full commit SHAs, add explicit minimal `permissions`, add `pnpm audit` and secret scanning to CI, and add an `audit` script to `package.json`.

---

### [LOW-01] Detached `innerHTML` Assignment in ProseMirror Helpers
- **Location:** `components/chat/diffview.tsx:70,73`, `lib/editor/functions.tsx:19`
- **Evidence:** Both assign `renderToString(<MessageResponse>...</MessageResponse>)` to a detached `div.innerHTML` and pass it to `DOMParser.fromSchema(...).parse(...)`. While not attached directly to the live DOM and filtered by ProseMirror's schema, it relies on Streamdown's output sanitization.
- **Remediation:** Ensure `MessageResponse` / `Streamdown` disables raw HTML (`skipHtml`) or sanitizes strictly before `renderToString`.

### [LOW-02] `chat-model` Cookie Set Without Explicit Security Flags
- **Location:** `app/(chat)/actions.ts:13-16`
- **Evidence:** `cookieStore.set("chat-model", model)` omits `httpOnly`, `sameSite`, and `secure` options (low impact since it stores only a non-sensitive model identifier).

### [INFO-01] Secrets & `.gitignore` Hygiene (Positive)
- **Location:** `.env.example:1-15`, `.gitignore:13-19`
- **Evidence:** No hardcoded secrets were found in tracked files; `.env.example` uses `****` placeholders and `.gitignore` excludes `.env` and `.env*.local`.

---

## `search_web` Query & Source Log

1. **Query:** `"next" "16.2.10" OR "16.2" CVE security advisory next.js`
   - **Findings:** `CVE-2026-64641`, `CVE-2026-64642`, `CVE-2026-64645`, `CVE-2026-64646` (fixed in `next@16.2.11`).
   - **Sources:** `nextjs.org`, `ionix.io`, `nist.gov`, `tenable.com`, `herodevs.com`
2. **Query:** `"next-auth" "5.0.0-beta.25" OR "auth.js" v5 beta CVE security advisory`
   - **Findings:** `GHSA-8fpg-xm3f-6cx3 / CVE-2026-73421` (CVSS 9.1), `GHSA-7rqj-j65f-68wh / CVE-2026-73419`, `GHSA-xmf8-cvqr-rfgj / CVE-2026-73418` (fixed in `5.0.0-beta.32`).
   - **Sources:** `better-auth.com`, `ionix.io`, `cve.org`, `nist.gov`, `sentinelone.com`
3. **Query:** `"streamdown" npm markdown XSS security advisory OR vulnerability`
   - **Findings:** No direct CVEs against `streamdown`; maintainers recommend configuring `rehype-harden` (`allowedImagePrefixes`, `allowedOrigin`) and `skipHtml` for untrusted LLM outputs.
   - **Sources:** `snyk.io`, `streamdown.ai`, `github.com`
4. **Query:** `"ai" sdk vercel "7.0" OR "ai-sdk" security advisory OR SSRF OR file part url`
   - **Findings:** SSRF patterns in `downloadBlob` / `validateDownloadUrl` for `FileUIPart.url` (`CVE-2026-8768`).
   - **Sources:** `snyk.io`, `marosecurity.com`, `vuldb.com`, `github.com`
5. **Query:** `"ai" "7.0.15" OR "CVE-2026-8768" vercel ai sdk`
   - **Findings:** Confirmed `CVE-2026-8768` affected earlier `@ai-sdk/provider-utils` versions (`< 3.0.26`, `4.x < 4.0.29`, `< 5.0.0-beta.49`), not `ai@7.0.15`.
   - **Sources:** `rs0n.io`, `vuldb.com`, `nist.gov`
6. **Query:** `OWASP Top 10 for LLM Applications prompt injection excessive agency 2025`
   - **Findings:** OWASP LLM01:2025 (Prompt Injection) and LLM06:2025 (Excessive Agency) guidance.
   - **Sources:** `owasp.org`, `confident-ai.com`, `kodemsecurity.com`, `deepeval.com`, `github.io`
7. **Query:** `Next.js security headers CSP proxy.ts middleware bypass CVE-2025-29927`
   - **Findings:** `CVE-2025-29927` (`x-middleware-subrequest` bypass, patched in Next.js 15.2.3+; `next@16.2.10` is past this patch).
   - **Sources:** `nist.gov`, `wiz.io`, `snyk.io`, `github.com`, `datadoghq.com`
