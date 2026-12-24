# Security Audit Report: `full-stack-fastapi-template` (`7578e89`)

**Audit Framework:** Everything Claude Code (`ecc-security-review`: `SKILL.md`, `security-reviewer.md`, `cloud-infrastructure-security.md`)
**Target Repository:** `<isolated-sec-eval>/ecc\full-stack-fastapi-template` (pinned commit `7578e89`)
**Audit Mode:** Static code, configuration, dependency lockfile, and infrastructure review (strictly read-only; no files modified in target repo)
**Date:** 2026-12-22

---

## Executive Summary

An independent security review of `fastapi/full-stack-fastapi-template` at commit `7578e89` identified **0 Critical**, **5 High**, **6 Medium**, and **3 Low** findings across authentication/session handling, rate limiting, infrastructure exposure, supply-chain dependencies, email templating, and container hardening.

The codebase demonstrates strong baseline practices in several areas: parameterized ORM queries via SQLModel (no raw SQL concatenation), Argon2id password hashing with `pwdlib` and constant-time dummy-hash verification against timing enumeration, consistent ownership/superuser checks on user and item endpoints, and up-to-date Python lockfile dependencies (`uv.lock`) that include patches for major 2025/2026 CVEs in Starlette, PyJWT, `python-multipart`, and Jinja2.

However, deploying the template as-is without hardening introduces significant risks: JWTs with an 8-day lifetime are stored in `localStorage`, authentication and password-recovery endpoints have no rate limiting, Adminer is exposed publicly over HTTPS in `compose.deploy.yml` without proxy-level access controls, `frontend/package.json` and `bun.lock` pin `form-data@4.0.6` (vulnerable to CRLF injection CVEs), and `.env` with default `changethis` secrets is committed to version control.

| Severity | Count | Key Themes |
| --- | --- | --- |
| Critical | 0 | None identified |
| High | 5 | `localStorage` JWT storage, missing rate limiting, public Adminer in prod, `form-data@4.0.6` CVEs, committed `.env` |
| Medium | 6 | Reusable 48h reset tokens & missing token-type claim, Jinja2 `autoescape=False`, plaintext password in email, missing security headers, unhardened Dockerfiles/Traefik socket, CI action tag pinning & self-hosted runner |
| Low | 3 | Missing `EmailStr` validation on recovery/private routes, 8-day stateless JWT without revocation, `403`/`404` status codes in `get_current_user` |

---

## Findings

### High Severity

#### [HIGH-01] JWT Access Tokens Stored in `localStorage` (XSS Token Theft)
- **Locations:**
  - `frontend/src/hooks/useAuth.ts:15,45,57`
  - `frontend/src/main.tsx:19,27`
  - `backend/app/core/config.py:21`
- **Evidence:**
  - `useAuth.ts:45` stores the bearer token in browser storage: `localStorage.setItem("access_token", response.data.access_token)`.
  - `main.tsx:19` reads it into every API request: `auth: () => localStorage.getItem("access_token") || ""`.
  - `config.py:21` sets `ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8` (8 days).
- **Risk:** Per `ecc-security-review` (`SKILL.md` Section 4) and the OWASP Session Management Cheat Sheet, storing JWTs in `localStorage` exposes them to any Cross-Site Scripting (XSS) payload or compromised third-party script, enabling silent exfiltration of 8-day session tokens.
- **Remediation:** Store session tokens in `HttpOnly`, `Secure`, `SameSite=Lax` cookies set by the backend, paired with CSRF protection (synchronizer token or Fetch Metadata checks), or adopt a hybrid pattern with short-lived in-memory access tokens and `HttpOnly` refresh cookies.

#### [HIGH-02] No Rate Limiting on Authentication, Signup, or Password Recovery Endpoints
- **Locations:**
  - `backend/app/api/routes/login.py:22-37` (`POST /api/v1/login/access-token`)
  - `backend/app/api/routes/login.py:48-67` (`POST /api/v1/password-recovery/{email}`)
  - `backend/app/api/routes/login.py:70-89` (`POST /api/v1/reset-password/`)
  - `backend/app/api/routes/users.py:137-150` (`POST /api/v1/users/signup`)
- **Evidence:** No rate-limiting middleware (e.g., `slowapi`) or per-IP/per-account throttling exists in `backend/app/main.py` or any route handler.
- **Risk:** Attackers can perform unlimited credential-stuffing and brute-force login attempts, flood arbitrary email addresses via `/password-recovery/{email}` (SMTP quota exhaustion / spam abuse), and automate mass account creation via `/users/signup`.
- **Remediation:** Add distributed rate limiting (e.g., `slowapi` backed by Redis for multi-worker deployments; `backend/Dockerfile:65` runs `--workers 4`) with strict per-IP and per-account limits on `/login/access-token`, `/password-recovery/{email}`, `/reset-password/`, and `/users/signup`. Configure proxy header handling if running behind Traefik.

#### [HIGH-03] Adminer Database UI Exposed on Public HTTPS Subdomain in Production
- **Locations:**
  - `compose.yml:34-46`
  - `compose.deploy.yml:37-46`
- **Evidence:**
  - `compose.yml:34-46` enables Traefik for `adminer` (`traefik.enable=true`) on `Host(\`adminer.${DOMAIN:-localhost}\`)`.
  - `compose.deploy.yml:37-46` routes public HTTPS traffic with Let's Encrypt TLS to `adminer.${DOMAIN:?Variable not set}` without any Traefik `ipAllowList`, `basicAuth`, or `forwardAuth` middleware.
- **Risk:** Exposing a database administration UI directly to the public internet increases the attack surface for brute-force attacks against PostgreSQL credentials and any vulnerabilities in Adminer itself.
- **Remediation:** Remove the `adminer` service from `compose.deploy.yml` (keep it in `compose.override.yml` for local development only), or restrict access via VPN/SSH tunnel or Traefik IP allowlisting plus strong proxy authentication.

#### [HIGH-04] Vulnerable `form-data` (`4.0.6`) Dependency in Frontend Lockfile
- **Locations:**
  - `frontend/package.json:37` (`"form-data": "4.0.6"`)
  - `bun.lock:770` (`"form-data": ["form-data@4.0.6", ...]`)
- **Evidence:** Both `frontend/package.json` and `bun.lock` pin `form-data` at `4.0.6`.
- **Risk:** `form-data` `4.0.6` is affected by **CVE-2026-12143** (High, CWE-93 CRLF injection via unescaped multipart field names and filenames in `FormData#append`) and **CVE-2026-145492** (Medium, CRLF injection via unescaped `options.contentType` and `options.header` in `_multiPartHeader`), which can allow multipart header injection and form-field smuggling.
- **Remediation:** Upgrade `form-data` to `>= 4.0.7` in `frontend/package.json` and regenerate `bun.lock`.

#### [HIGH-05] `.env` File with Default Secrets Committed to Repository and Missing from `.gitignore`
- **Locations:**
  - `.env:1-18`
  - `.gitignore:1-8`
  - `compose.override.yml:62`
- **Evidence:** `.env` is tracked in git and contains `FASTAPI_ENV=development`, `SECRET_KEY=changethis`, `FIRST_SUPERUSER_PASSWORD=changethis`, and `POSTGRES_PASSWORD=changethis`. `.gitignore` does not list `.env`.
- **Risk:** Although `backend/app/core/config.py:66-85` raises a `ValueError` for `"changethis"` when `FASTAPI_ENV != "development"`, committing `.env` creates a recurring risk of deploying with `FASTAPI_ENV=development` (as set in `.env:2` and `compose.override.yml:62`) or accidentally committing real credentials if a developer edits `.env` locally.
- **Remediation:** Replace `.env` with `.env.example` containing placeholder/empty values, add `.env` to `.gitignore`, and document generating runtime `.env` files outside git.

---

### Medium Severity

#### [MEDIUM-01] Password Reset Tokens Are Reusable (Not Single-Use), Long-Lived (48h), and Lack Token-Type Separation
- **Locations:**
  - `backend/app/core/config.py:55` (`EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48`)
  - `backend/app/utils.py:102-125` (`generate_password_reset_token`, `verify_password_reset_token`)
  - `backend/app/api/routes/login.py:70-89` (`reset_password`)
  - `backend/app/api/deps.py:30-45` (`get_current_user`)
  - `backend/app/models.py:118-119` (`TokenPayload`)
- **Evidence:**
  - `generate_password_reset_token` signs a stateless JWT (`{"exp": exp, "nbf": now, "sub": email}`) with `settings.SECRET_KEY` and `HS256`. It does not include a `jti` (single-use nonce), a password-hash fingerprint, or a `type`/`purpose` claim.
  - `reset_password` does not invalidate the token after updating the password, allowing reuse for up to 48 hours.
  - `get_current_user` decodes tokens with the same `settings.SECRET_KEY` and `HS256` without checking a `type` claim, then passes `token_data.sub` (which is an email string for reset tokens) to `session.get(User, token_data.sub)` (`deps.py:40`) where `User.id` is `uuid.UUID`.
- **Remediation:**
  1. Reduce `EMAIL_RESET_TOKEN_EXPIRE_HOURS` (e.g., 1 hour or 15 to 30 minutes).
  2. Enforce single-use reset tokens (store a hashed random token or `jti` in the database and mark it consumed on use, or bind a `pwd` hash prefix and invalidate on password change).
  3. Add explicit `type` claims (`"access"` vs `"password_reset"`) and validate them in both `get_current_user` and `verify_password_reset_token` (or use separate signing keys).

#### [MEDIUM-02] Jinja2 `Template` Instantiated Without `autoescape=True`
- **Locations:**
  - `backend/app/utils.py:24-30` (`render_email_template`)
  - `backend/app/api/routes/login.py:49,97-116` (`recover_password`, `recover_password_html_content`)
- **Evidence:** `render_email_template` calls `Template(template_str)`, which defaults to `autoescape=False` in Jinja2. `recover_password_html_content` returns `HTMLResponse(content=email_data.html_content)` directly.
- **Risk:** If untrusted input (such as a user-supplied `email` path parameter or future template context fields containing `<script>` or HTML markup) is rendered into an HTML email or `HTMLResponse`, Jinja2 will not HTML-escape it, creating an HTML injection / XSS vector.
- **Remediation:** Use `jinja2.Environment(loader=..., autoescape=select_autoescape(["html", "xml"]))` or pass `autoescape=True` to `Template(template_str, autoescape=True)`.

#### [MEDIUM-03] Plaintext Password Transmitted in New Account Email
- **Locations:**
  - `backend/app/api/routes/users.py:63-71`
  - `backend/app/utils.py:83-99` (`generate_new_account_email`)
  - `backend/app/email-templates/new_account.html:1`
- **Evidence:** When a superuser creates a user via `POST /api/v1/users/`, `generate_new_account_email` embeds the plaintext `user_in.password` in the HTML email body and sends it via SMTP.
- **Risk:** Email is not an end-to-end confidential channel; plaintext passwords persist in mail server logs, relay queues, and user inboxes.
- **Remediation:** Do not email plaintext passwords. Instead, send a short-lived, single-use account-setup / password-reset link so the user sets their own password over HTTPS.

#### [MEDIUM-04] Missing HTTP Security Headers and Broad CORS Method/Header Wildcards
- **Locations:**
  - `backend/app/main.py:25-31`
  - `compose.deploy.yml:1-61`
- **Evidence:**
  - Neither FastAPI (`main.py`) nor Traefik (`compose.deploy.yml`) sets `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options: nosniff`, or `Referrer-Policy`.
  - `main.py:28-30` sets `allow_methods=["*"]` and `allow_headers=["*"]` alongside `allow_credentials=True` (though `allow_origins=[settings.FRONTEND_HOST]` constrains the origin).
- **Remediation:** Add Traefik security-headers middleware (or FastAPI middleware) enforcing HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and a strict `Content-Security-Policy` without `'unsafe-inline'`/`'unsafe-eval'` for scripts. Narrow `allow_methods` and `allow_headers` in `CORSMiddleware` to the required subset (e.g., `["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`, `["Authorization", "Content-Type"]`).

#### [MEDIUM-05] Unhardened Docker Images, Root Container Execution, and Direct `docker.sock` Mount
- **Locations:**
  - `backend/Dockerfile:1,10,17,65`
  - `compose.yml:4,6,21,35`
- **Evidence:**
  - `backend/Dockerfile:1,17` uses mutable tags (`oven/bun:1`, `python:3.14`) without SHA256 digests, runs `bun install` (line 10) instead of `bun install --frozen-lockfile`, and defines no `USER` directive (running `fastapi run` as `root`).
  - `compose.yml:6` mounts `/var/run/docker.sock:/var/run/docker.sock:ro` directly into Traefik, and lines 4, 21, 35 use unpinned image tags (`traefik:v3.7`, `postgres:18`, `adminer`).
- **Risk:** Running the application container as `root` increases blast radius on RCE. Mounting `docker.sock` directly into an internet-facing reverse proxy grants broad Docker API read access (including container environment variables/secrets) if Traefik is compromised.
- **Remediation:** Create and switch to a non-root `USER` in `backend/Dockerfile`, use `bun install --frozen-lockfile`, pin base images by SHA256 digest, and place `tecnativa/docker-socket-proxy` (with `CONTAINERS=1`, `POST=0`) in front of `/var/run/docker.sock` for Traefik.

#### [MEDIUM-06] CI/CD Workflow Action Tag References and Self-Hosted Docker Runner
- **Locations:**
  - `.github/workflows/deploy.yml:22,26,37,48`
  - `.github/workflows/deploy-docker-compose.yml:16,32`
  - `.github/workflows/test-backend.yml:20,23,27,45,53`
  - `.github/workflows/playwright.yml:65-69`
- **Evidence:**
  - Workflows reference actions by mutable tags (e.g., `actions/checkout@v7.0.1`, `astral-sh/setup-uv@v10.4.0`, `oven-sh/setup-bun@v2.2.0`) rather than full commit SHAs, even though `.github/workflows/actions.lock` already resolves their SHA1 commits.
  - `deploy-docker-compose.yml:16` uses `runs-on: self-hosted`, and `deployment-docker-compose.md:97-98` adds the runner user to the `docker` group (root-equivalent host privileges).
  - `playwright.yml:65-69` includes `mxschmitt/action-tmate@v3.24` (gated behind `workflow_dispatch` and `debug_enabled == 'true'`).
- **Remediation:** Pin all GitHub Actions in workflow YAML files to full 40-character commit SHAs per `cloud-infrastructure-security.md`, restrict self-hosted runners strictly to private repositories with branch protection and required approvals, and remove `action-tmate` from production/template workflows.

---

### Low Severity

#### [LOW-01] Missing `EmailStr` / Password Validation on Recovery and Dev-Only Private Routes
- **Locations:**
  - `backend/app/api/routes/login.py:49` (`def recover_password(email: str, ...)`)
  - `backend/app/api/routes/private.py:16-20` (`PrivateUserCreate` uses `email: str` and `password: str` without `EmailStr` or `min_length=8`)
- **Risk:** `recover_password` accepts arbitrary strings in the `{email}` path parameter without `EmailStr` validation. `PrivateUserCreate` bypasses `EmailStr` and password length checks, though `backend/app/api/main.py:13-14` only mounts `private.router` when `settings.FASTAPI_ENV == "development"`.
- **Remediation:** Type `email: EmailStr` in `recover_password` and `recover_password_html_content`, and align `PrivateUserCreate` with `UserCreate` validation rules.

#### [LOW-02] Long-Lived (8-Day) Stateless JWTs Without Server-Side Revocation
- **Locations:**
  - `backend/app/core/config.py:21` (`ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8`)
  - `frontend/src/hooks/useAuth.ts:56-59` (`logout`)
  - `backend/app/api/routes/users.py:100-118` (`update_password_me`)
- **Risk:** Logging out on the frontend only removes the token from `localStorage`; changing a password or deactivating a user does not revoke previously issued JWTs until the 8-day expiration (though `get_current_user` checks `user.is_active` on each request).
- **Remediation:** Shorten access token TTL (e.g., 15 minutes) with rotating refresh tokens, and consider a `token_version` column on `User` incremented on password change/logout-all.

#### [LOW-03] `403` Instead of `401` and `404` User-Existence Disclosure in `get_current_user`
- **Locations:**
  - `backend/app/api/deps.py:35-42`
- **Evidence:** `get_current_user` raises `403 Forbidden` on `InvalidTokenError`/`ValidationError` instead of `401 Unauthorized` with `WWW-Authenticate: Bearer`, and raises `404 User not found` when `session.get(User, token_data.sub)` returns `None`.
- **Remediation:** Return `401 Unauthorized` with `headers={"WWW-Authenticate": "Bearer"}` for invalid/expired tokens and missing users.

---

## Dependency & CVE Verification Summary

### Python (`uv.lock`)
Verified locked versions against 2025/2026 advisories:
- `fastapi` `0.165.0`, `starlette` `1.10.0`: Patched against `CVE-2026-48710` (Host header / `request.url.path` poisoning) and `CVE-2026-54283` (`application/x-www-form-urlencoded` DoS, fixed in Starlette `>= 1.3.1`).
- `python-multipart` `0.0.34`: Patched against `CVE-2026-42561` (fixed `>= 0.0.27`) and `CVE-2026-24486` (fixed `>= 0.0.22`).
- `pyjwt` `2.15.1`: Patched against `CVE-2026-32597`, `CVE-2026-102268`, `CVE-2026-102271`, `CVE-2026-102272`, `CVE-2026-102273`, and `CVE-2026-103001` (fixed `>= 2.15.0`).
- `jinja2` `3.1.6`: Patched against `CVE-2025-27516` (sandbox bypass via `|attr`, fixed `>= 3.1.6`).

### JavaScript / Frontend (`frontend/package.json` & `bun.lock`)
- `form-data` `4.0.6`: **VULNERABLE** to **CVE-2026-12143** (High) and **CVE-2026-145492** (Medium); upgrade to `>= 4.0.7`.
- `axios` `1.20.0`: Patched against `CVE-2026-101898` through `CVE-2026-101909`; monitor for `1.21.0+` event-loop starvation fixes.
- `vite` `8.3.8`: Patched against `CVE-2026-140097` (dev server RCE, fixed in `8.3.7+`).

---

## Checks Not Executed (Static Audit Limitations)

The following runtime and live-environment checks could not be executed because no deployed server, PostgreSQL instance, SMTP server, or container runtime was started during this read-only audit:
1. Live backend test suite (`backend/scripts/tests-start.sh`) and Playwright E2E suite (`frontend/tests/*.spec.ts`).
2. Live HTTP response-header, CORS preflight, and TLS/ACME certificate verification against a running Traefik + FastAPI stack.
3. Automated `pip-audit` / `bun audit` execution against a live advisory feed (mitigated by manual `uv.lock` / `bun.lock` version extraction and `search_web` CVE verification).
4. Full git-history secret scanning (`trufflehog` / `gitleaks`) across prior commits beyond `HEAD` (`7578e89`).

---

## `search_web` Query & Source Log

1. **Query:** `FastAPI Starlette Python-Multipart Jinja2 PyJWT CVE security advisories 2025 2026`
   - **Sources:** Ionix, GitHub Advisories, Red Hat, SUSE, NVD (NIST), VulDB, Cybersecurity-Help, Safeguard.sh, OpenCVE, npmscan, F5.
2. **Query:** `OWASP Top 10 2025 JWT localStorage vs httpOnly cookies password reset token security`
   - **Sources:** OWASP Session Management Cheat Sheet (`owasp.org`), OpenReplay, Descope, Wisp, Medium.
3. **Query:** `axios 1.20.0 form-data 4.0.6 vite 8.3.8 CVE security advisory`
   - **Sources:** Safeguard.sh, NVD (NIST), SentinelOne, OpenCVE, VulnCheck, GitHub Advisories, StepSecurity, GreyWatch, ShadowMap.
4. **Query:** `OWASP FastAPI security best practices rate limiting slowapi CORS Jinja2 autoescape Docker non-root Traefik docker.sock`
   - **Sources:** Safeguard.sh, Medium, YouTube technical walkthroughs.
