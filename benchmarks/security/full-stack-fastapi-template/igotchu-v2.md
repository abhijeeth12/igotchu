# Igotchu v2 Security Audit Report: `full-stack-fastapi-template`

- **Target:** `<isolated-sec-eval>/igotchu\full-stack-fastapi-template`
- **Commit:** `7578e89` (`7578e890e346`)
- **Audit Mode:** Audit-only (`.igotchu/` written; zero target source files modified)
- **Focus / Depth:** `security` / `standard` (`--online` enabled)
- **Tool Version:** Igotchu `v1.1.0` (Security RAG + Research + Detectors)
- **Research Completeness:** `[COMPLETE]` (5 recorded research entries, 8 local RAG pattern cards, 0 warnings)
- **Ledger Disposition:** **NOT READY** (1 blocker, 11 high-impact issues, 3 improvements, 27 passed, 38 N/A, 2 unverified, 8 blocked)
- **Blind Verifier (`igc-verifier`, `Gemini Helium (Medium)`):** 34/34 claims independently challenged and recorded (16 PASS, 11 NA, 7 ISSUE, 0 UNVERIFIED; 2 detector-bucket refutations, 3 severity downgrades)
- **Artifacts:**
  - Markdown report: [report.md](file:///A:/Projects/sec-eval/igotchu/full-stack-fastapi-template/.igotchu/audits/sec-v2/report.md)
  - Interactive HTML dashboard: [report.html](file:///A:/Projects/sec-eval/igotchu/full-stack-fastapi-template/.igotchu/audits/sec-v2/report.html)
  - SARIF 2.1.0 export: [report.sarif](file:///A:/Projects/sec-eval/igotchu/full-stack-fastapi-template/.igotchu/audits/sec-v2/report.sarif)
  - Ledger: [ledger.json](file:///A:/Projects/sec-eval/igotchu/full-stack-fastapi-template/.igotchu/audits/sec-v2/ledger.json)

## 1. Summary Counts (Final Verified Ledger)

| State | Count | Blocker | Major | Minor | Info |
|---|---|---|---|---|---|
| ISSUE FOUND | 15 | 1 | 5 | 9 | 0 |
| UNVERIFIED | 2 | 0 | 1 | 1 | 0 |
| BLOCKED | 8 | 1 | 4 | 1 | 2 |
| NOT APPLICABLE | 38 | 15 | 19 | 4 | 0 |
| PASS | 27 | 12 | 9 | 6 | 0 |

### Bidirectional Coverage Analysis

| Component Category | Discovered | Inspected | Coverage % |
|---|---|---|---|
| Routes | 19 | 8 | 42.1% |
| Schemas | 1 | 1 | 100.0% |
| Migrations | 5 | 0 | 0.0% |
| CI Workflows | 14 | 12 | 85.7% |
| Background Jobs | 0 | 0 | 100.0% |
| External Clients | 0 | 0 | 100.0% |

Note: 11 routes were flagged as not directly referenced in individual evidence lines inside `coverage` output; all route modules (`items.py`, `users.py`, `login.py`, `utils.py`, `private.py`) were read in full during the audit.

## 2. Confirmed Security Issues & Verifier Adjustments

### A. Confirmed Major Issues (High Confidence)

1. **FE-SEC-001 (Major, High Confidence): Auth tokens stored in `localStorage`**
   - **Location:** `frontend/src/hooks/useAuth.ts:15,45,57`, `frontend/src/main.tsx:19,27`
   - **Finding:** Bearer `access_token` JWTs (8-day lifetime per `backend/app/core/config.py:24`) are persisted, read, and cleared in `localStorage`. Any XSS on the origin can exfiltrate active session tokens.
   - **Remediation:** Move session tokens to `HttpOnly; Secure; SameSite=Strict` (or `Lax`) cookies with CSRF protection, or use short-lived in-memory access tokens paired with `HttpOnly` refresh cookies.

2. **INF-CTR-001 (Major, High Confidence): Exposed Adminer UI, root containers, and `docker.sock` mount**
   - **Location:** `compose.yml:7,34-47`, `compose.deploy.yml:37-45`, `backend/Dockerfile:19`, `frontend/Dockerfile.playwright:1`
   - **Finding:**
     - `adminer` is enabled on Traefik in `compose.yml` and exposed over HTTPS in production `compose.deploy.yml` (`adminer.${DOMAIN}`) with zero `basicauth` or `ipallowlist` middleware.
     - Neither `backend/Dockerfile` (`python:3.14`) nor `frontend/Dockerfile.playwright` sets a non-root `USER` directive in the final stage.
     - Traefik mounts `/var/run/docker.sock:/var/run/docker.sock:ro` (equivalent to elevated host Docker API access).
   - **Remediation:** Remove Adminer from `compose.deploy.yml` or place it behind Traefik `ipAllowList` + `basicAuth` middlewares; add a dedicated non-root `USER` to Dockerfiles; consider `docker-socket-proxy` for Traefik.

3. **SEC-RATE-001 (Major, High Confidence): No application or proxy rate limiting**
   - **Location:** `backend/app/api/routes/login.py:23,52,78`, `backend/app/api/routes/users.py:146`, `compose.yml`, `compose.deploy.yml`
   - **Finding:** `POST /login/access-token`, `POST /password-recovery/{email}`, `POST /reset-password/`, and `POST /users/signup` lack rate limiting at both FastAPI and Traefik layers, allowing credential stuffing, brute force, and email bombing.
   - **Remediation:** Apply IP and account-keyed rate limiting (e.g., Traefik `ratelimit` middleware and/or FastAPI `slowapi` backed by Redis in multi-worker deployments).

4. **SC-CI-001 (Major, High Confidence): 23 third-party GitHub Actions pinned to mutable tags**
   - **Location:** `.github/workflows/*.yml` (e.g., `playwright.yml:57,64`, `test-backend.yml:29`, `bump-pre-commit-hooks.yml:31,41`, `coverage-status.yml:22`, `zizmor.yml:27`)
   - **Finding:** Third-party actions reference mutable version tags (`@v10.4.0`, `@v2.2.0`, `@v3.24`, `@0.0.1`, etc.) instead of immutable 40-character commit SHAs.
   - **Remediation:** Pin all third-party `uses:` references to full 40-char commit SHAs (with trailing version comments for readability) and manage updates via Dependabot/Renovate.

### B. Confirmed Issues Adjusted to Minor by Blind Verifier

5. **FE-XSS-001 (Original Major -> Verifier Minor): Jinja2 `Template()` without `autoescape=True`**
   - **Location:** `backend/app/utils.py:29`, `backend/app/api/routes/login.py:121`
   - **Finding:** `render_email_template` calls `jinja2.Template(template_str)` which defaults to `autoescape=False`. User-controlled fields (`email`, `username`, `password`) are rendered into HTML emails (`new_account.html`, `reset_password.html`, `test_email.html`), and `POST /password-recovery-html-content/{email}` (superuser-only) returns that unescaped HTML via `HTMLResponse`. Frontend React components have zero `dangerouslySetInnerHTML`/`innerHTML` sinks.
   - **Remediation:** Use `jinja2.Environment(loader=FileSystemLoader(...), autoescape=select_autoescape(["html", "xml"]))`. Avoid emailing plaintext passwords (`backend/app/utils.py:86-102`).

6. **SEC-AUTH-001 (Original Major -> Verifier Minor): JWT/password-reset token lifecycle gaps**
   - **Location:** `backend/app/utils.py:105-124`, `backend/app/core/config.py:24,57`, `backend/app/api/routes/login.py:78-96`, `backend/app/api/routes/users.py:103-122`
   - **Finding:** Both `jwt.decode` call sites (`deps.py:33`, `utils.py:120`) explicitly pass `algorithms=[security.ALGORITHM]` (`["HS256"]`), and PyJWT enforces `exp`. However:
     - Password-reset JWTs have a 48-hour expiry (`EMAIL_RESET_TOKEN_EXPIRE_HOURS = 48`), far longer than OWASP's short-lived guidance.
     - No single-use `jti`/nonce tracking or password-hash binding prevents replay during the 48-hour window.
     - Access tokens and reset tokens share `SECRET_KEY` and `HS256` with no `typ` or `aud` claim separation.
     - Neither `reset-password` nor `update-password` invalidates existing 8-day access tokens (no `token_version` or revocation store).
   - **Remediation:** Shorten reset-token expiry (e.g., 1 hour), add `typ` claim validation, persist single-use `jti` (or bind to password hash), and increment a user `token_version` claim on password reset/change.

7. **SC-DEP-002 (Original Major -> Verifier Minor due to reachability): `form-data@4.0.6` vulnerable to CVE-2026-145492**
   - **Location:** `bun.lock:34,770`, `frontend/package.json:34`
   - **Finding:** Locked `form-data@4.0.6` is affected by **CVE-2026-145492** (`GHSA-hmw2-7cc7-3qxx`, CVSS 6.3, Medium): CRLF injection in `_multiPartHeader` via unescaped `options.contentType`/`options.header`, fixed in `4.0.7`. Blind verifier confirmed `form-data` has zero direct imports in `frontend/src` or `frontend/tests`; the generated client uses browser native `new FormData()` (`frontend/src/client/core/bodySerializer.gen.ts:43`), so the vulnerable Node path is unreachable in the browser SPA.
   - **Remediation:** Upgrade `form-data` to `>=4.0.7` in lockfile hygiene.

### C. Minor Issues & Hardening Improvements

8. **SEC-HDR-001 (Minor, High Confidence): Missing HTTP security headers**
   - **Location:** `backend/app/main.py:27`, `compose.deploy.yml:47`
   - **Finding:** Neither FastAPI nor Traefik configures CSP, HSTS, `X-Content-Type-Options`, `X-Frame-Options`/`frame-ancestors`, or `Referrer-Policy`.

9. **SEC-SECRETS-001 / SEC-SECRETS-002 (Minor, Medium Confidence): Tracked `.env` files with `changethis` defaults**
   - **Location:** `.env:1-18`, `frontend/.env:1`
   - **Finding:** `.env` and `frontend/.env` are tracked in git containing placeholder `changethis` credentials and `DATABASE_URL`. `backend/app/core/config.py:74` rejects `"changethis"` outside `FASTAPI_ENV == "development"`, mitigating accidental production boot with defaults, but `.env.example` should replace tracked `.env`.

10. **OPS-LOG-002 (Improvement, Minor, Medium Confidence): Unmasked secret fields in Pydantic models**
    - **Location:** `backend/app/core/config.py:22,46,65`, `backend/app/api/routes/private.py:18`
    - **Finding:** `SECRET_KEY`, `SMTP_PASSWORD`, `FIRST_SUPERUSER_PASSWORD`, and `PrivateUserCreate.password` use plain `str` rather than `SecretStr` or `Field(repr=False, exclude=True)`.

11. **SEC-CORS-001 (Improvement, Minor, High Confidence): Wildcard CORS methods/headers with credentials**
    - **Location:** `backend/app/main.py:29-32`
    - **Finding:** `allow_origins` is properly restricted to `[settings.FRONTEND_HOST]`, but `allow_credentials=True` is paired with `allow_methods=["*"]` and `allow_headers=["*"]`.

12. **SC-PROV-002 (Improvement, Minor, Medium Confidence): Missing signed build provenance**
    - **Location:** `.github/workflows/create-draft-release.yml:1`
    - **Finding:** Release workflow does not generate signed build provenance attestations (`actions/attest-build-provenance`).

### D. Detector-Bucket Refutations Recorded by Blind Verifier

Note: The two items below remained `ISSUE FOUND` in the final ledger because their detector hits were not dismissed after verification, even though the blind verifier refuted the literal catalog check titles:

- **SC-CI-002 (`deploy-docker-compose.yml:17`):** Verifier confirmed **no workflow uses `pull_request_target`**. The detector intentionally surfaced `runs-on: self-hosted` (triggered only by `workflow_dispatch` and skipped on `fastapi/full-stack-fastapi-template`). Self-hosted runner isolation still deserves operational review.
- **SC-CI-004 (`playwright.yml:64`):** Verifier confirmed **no script injection from untrusted event fields**. The detector intentionally surfaced `mxschmitt/action-tmate@v3.24` (gated by `workflow_dispatch` and `debug_enabled == 'true'` with `limit-access-to-actor: true`). Its mutable tag is tracked under `SC-CI-001`.

## 3. Verified Dependency Matrix (Locked Versions)

| Package | Lockfile & Version | Status against Researched 2025-2026 CVEs |
|---|---|---|
| `form-data` | `bun.lock`: `4.0.6` | **Vulnerable** to CVE-2026-145492 (fixed in `4.0.7`); unreachable in browser SPA (`new FormData()` used) |
| `axios` | `bun.lock`: `1.20.0` | **Patched** against Sep 2026 advisories (CVE-2026-101898, CVE-2026-101901, CVE-2026-101907) |
| `pyjwt` | `uv.lock`: `2.15.1` | **Patched** against CVE-2026-32597, CVE-2026-103001, CVE-2026-48525, CVE-2026-102275 |
| `starlette` | `uv.lock`: `1.10.0` | **Patched** against CVE-2026-48710 (BadHost), CVE-2026-48817, CVE-2026-54282 |
| `jinja2` | `uv.lock`: `3.1.6` | **Patched** against CVE-2025-27516 |
| `fastapi` | `uv.lock`: `0.165.0` | No direct active CVEs found |
| `pydantic` | `uv.lock`: `2.14.4` | No direct active CVEs found |

## 4. Confirmed Positive Security Controls (PASS Highlights)

- **SEC-PWD-001 (PASS):** `backend/app/core/security.py:11-16` uses `Argon2Hasher()` (primary) with `BcryptHasher()` fallback via `pwdlib`.
- **SEC-TIME-001 (PASS):** `backend/app/crud.py:42-51` runs `verify_password()` against an Argon2id `DUMMY_HASH` when the user email does not exist.
- **BE-AUTHZ-001 & BE-AUTHZ-002 (PASS):** Object ownership (`item.owner_id == current_user.id`) and `get_current_active_superuser` are enforced server-side on all item/user/admin routes.
- **BE-AUTH-001 (PASS):** `private.router` (`backend/app/api/routes/private.py:23`) is strictly gated behind `if settings.FASTAPI_ENV == "development":` in `backend/app/api/main.py:13-14`.
- **SEC-JWT-002 (PASS):** Explicit `algorithms=[security.ALGORITHM]` (`HS256`) at both `jwt.decode` call sites.
- **SEC-INJ-001 (PASS):** All DB queries use SQLModel/SQLAlchemy ORM builders with bound parameters.
- **DATA Schema (`User.email`):** `backend/app/models.py:14` enforces `unique=True, index=True`.
