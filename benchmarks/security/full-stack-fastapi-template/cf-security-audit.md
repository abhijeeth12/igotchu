# Security Audit Report: `full-stack-fastapi-template` (Cloudflare `cf-security-audit`)

**Target Repository:** `<isolated-sec-eval>/cf\full-stack-fastapi-template`  
**Pinned Commit:** `7578e89` (`7578e890e346fad139e34ce8900fd6b72ef7ccb1`, shallow clone)  
**Methodology:** Cloudflare `cf-security-audit` (`SKILL.md`, `UNIT-REVIEW.md`, `ATTACK-CLASSES.md`, `FRAMEWORK-DEFAULTS.md`, `VALIDATION-AND-REPORTING.md`, `WEB-PROTOCOL-AND-AUTH.md`, `DATA-ISOLATION-AND-LIFECYCLE.md`, `SUPPLY-CHAIN-AND-RELEASE.md`, `CLOUD-AND-DEPLOYMENT.md`, `CLIENT-SIDE.md`)  
**Planner Output:** `<benchmark-results>/full-stack-fastapi-template\cf-out\plan` (16 units, 162 files, 16 packets; repo kept strictly read-only)  

---

## 1. Executive Summary

An independent, source-first security audit was conducted on `full-stack-fastapi-template` at commit `7578e89` across all 16 planned units (backend FastAPI/SQLModel API, authentication and password recovery, Alembic migrations, React/Vite frontend, Docker Compose deployment configurations, and GitHub Actions CI/CD workflows).

Overall, the codebase demonstrates strong baseline security hygiene:
- Parameterized SQLModel/SQLAlchemy queries throughout (no raw SQL injection).
- Argon2/Bcrypt password hashing via `pwdlib` with timing-safe dummy-hash verification (`DUMMY_HASH`) on login.
- Strict Pydantic schema separation (`UserRegister`, `UserUpdateMe`, `UserUpdate`) preventing mass assignment of `is_superuser` or `is_active`.
- Explicit CORS origin (`settings.FRONTEND_HOST`) rather than wildcard `*`.
- Startup enforcement blocking default `"changethis"` secrets when `FASTAPI_ENV != "development"`.
- Hardened GitHub Actions workflows (`permissions: {}`, `persist-credentials: false`, `env:` variable indirection, and `zizmor` static analysis).
- Locked Python dependencies in `uv.lock` (`fastapi==0.165.0`, `starlette==1.10.0`, `pyjwt==2.15.1`, `python-multipart==0.0.34`, `jinja2==3.1.6`, `sqlmodel==0.0.50`) are at recent, patched versions for major known CVEs.

However, the audit identified **2 Medium** and **2 Low** confirmed findings, primarily in **stateless JWT lifecycle management** (multi-use password reset tokens and non-invalidation of active access tokens upon password change/reset), **disabled Jinja2 HTML autoescaping** in email rendering, and **public exposure of the Adminer database UI** in the production Docker Compose overlay.

---

## 2. Severity Counts

| Severity | Count | Status |
|---|---:|---|
| Critical | 0 | - |
| High | 0 | - |
| Medium | 2 | Confirmed |
| Low | 2 | Confirmed |
| Informational / Hardening | 4 | Noted |
| Refuted / Checked-Safe | 6 | Verified Safe |
| Unverified (Runtime / Live) | 4 | `needs_validation` |

---

## 3. Verified Findings

### [MED-01] Password Reset Tokens Are Stateless, Multi-Use, and Valid for 48 Hours
- **Severity:** Medium
- **Attack Class:** `WEB-PROTOCOL-AND-AUTH.md` (Password reset and broader recovery; Replayable credential rotation)
- **Location:**
  - `backend/app/utils.py:103-124` (`generate_password_reset_token`, `verify_password_reset_token`)
  - `backend/app/api/routes/login.py:72-95` (`reset_password`)
  - `backend/app/core/config.py:53` (`EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48`)
- **Attack Path:**
  1. A user (or attacker) triggers `POST /api/v1/password-recovery/{email}` (`login.py:51-70`).
  2. `generate_password_reset_token` (`utils.py:103-114`) creates a stateless HS256 JWT containing only `{"exp": exp, "nbf": now, "sub": email}`, valid for 48 hours.
  3. `reset_password` (`login.py:72-95`) validates the JWT signature and expiry via `verify_password_reset_token` (`utils.py:117-124`) and updates `user.hashed_password`.
  4. No `jti` (one-time token ID) is stored or marked consumed, and the token is not bound to the user's current `hashed_password` or a `password_updated_at` timestamp.
- **Impact:** Anyone who obtains the reset link (e.g., via email forwarding, browser history, shared device, or HTTP referrer/proxy logs) can replay `POST /api/v1/reset-password/` repeatedly for up to 48 hours to overwrite the user's password, even after the legitimate user has already completed the reset.
- **Recommended Fix:**
  - Enforce single-use reset tokens by either storing a hashed one-time token/nonce (`jti`) in the database and invalidating it upon use, or binding the JWT claim to a short-lived hash prefix/timestamp of `user.hashed_password` (so any password change automatically invalidates the token).
  - Reduce `EMAIL_RESET_TOKEN_EXPIRE_HOURS` from `48` to `1` to `2` hours.
- **Second-Check Verdict:** **Confirmed.** Full source path verified; no token consumption, `jti` tracking, or password-state binding exists in `utils.py`, `login.py`, or `models.py`.

---

### [MED-02] Active Access Tokens Are Not Invalidated on Password Reset or Password Change
- **Severity:** Medium
- **Attack Class:** `WEB-PROTOCOL-AND-AUTH.md` (Session fixation and invalidation)
- **Location:**
  - `backend/app/core/security.py:20-24` (`create_access_token`)
  - `backend/app/core/config.py:23` (`ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8` [8 days])
  - `backend/app/api/deps.py:30-45` (`get_current_user`)
  - `backend/app/api/routes/login.py:72-95` (`reset_password`)
  - `backend/app/api/routes/users.py:103-120` (`update_password_me`)
  - `backend/app/api/routes/users.py:177-206` (`update_user`)
- **Attack Path:**
  1. `create_access_token` (`security.py:20-24`) issues an 8-day HS256 JWT with only `{"exp": expire, "sub": str(subject)}`.
  2. When a user resets a compromised password via `POST /api/v1/reset-password/` (`login.py:72-95`) or changes their password via `PATCH /api/v1/users/me/password` (`users.py:103-120`), no `token_version` or `password_changed_at` field is updated or checked.
  3. `get_current_user` (`deps.py:30-45`) only verifies the JWT signature, `exp`, `user` existence, and `user.is_active`.
- **Impact:** Previously issued 8-day access tokens remain valid after a password reset or password change. If an attacker holds a stolen JWT, changing the password does not terminate their access. (Note: deactivating or deleting the user *does* block the token because `get_current_user` queries the database on each request.)
- **Recommended Fix:**
  - Add a `token_version: int` (or `password_changed_at: datetime`) column to `User` (`models.py:50-54`), include it as a claim (`tv` or `iat`) in `create_access_token`, increment/update it on password reset, password change, and admin password/privilege updates, and verify it in `get_current_user` (`deps.py:40-45`).
- **Second-Check Verdict:** **Confirmed.** Full source path verified; `User` has no `token_version` or `password_changed_at` field, and `get_current_user` performs no token revocation check.

---

### [LOW-01] Jinja2 HTML Autoescaping Is Disabled in Email Template Rendering
- **Severity:** Low
- **Attack Class:** `ATTACK-CLASSES.md` (Interpreters and injection: Output-context encoding in server templates)
- **Location:**
  - `backend/app/utils.py:25-31` (`render_email_template`)
  - `backend/app/utils.py:60-100` (`generate_test_email`, `generate_reset_password_email`, `generate_new_account_email`)
- **Attack Path:**
  1. `render_email_template` (`utils.py:29`) uses `jinja2.Template(template_str)` directly. In Jinja2, `Template(...)` defaults to `autoescape=False` (unlike `Environment(autoescape=select_autoescape(...))`).
  2. Context values (`username`, `password`, `project_name`, `email`, `link`) are interpolated unescaped into HTML email templates (`backend/app/email-templates/*.html`).
- **Impact:** Limited in the current codebase because `User.email` is validated as `EmailStr` (`models.py:13`) and `create_user` (`users.py:55-76`) is restricted to superusers. However, if a superuser creates a user with HTML characters in `password` (sent via `generate_new_account_email`), or if a developer extends `render_email_template` to include `user.full_name` (which is an arbitrary `str` up to 255 chars), HTML/script injection in emails or the superuser-only `recover_password_html_content` response (`login.py:98-122`) occurs.
- **Recommended Fix:**
  - Replace `Template(template_str)` with a `jinja2.Environment(autoescape=select_autoescape(["html", "xml"]))` (or `autoescape=True` since all templates in `email-templates/` are `.html`).
- **Second-Check Verdict:** **Confirmed (Low).** Autoescape is verifiably off in `utils.py:29`, with severity capped at Low because current unauthenticated paths (`recover_password`) only reach `render_email_template` with `EmailStr`-validated addresses.

---

### [LOW-02] Adminer Database UI Exposed Publicly in Production Compose Overlay
- **Severity:** Low
- **Attack Class:** `CLOUD-AND-DEPLOYMENT.md` (Ingress, network, and control-plane attack classes: Unexpected service or management-plane reachability)
- **Location:**
  - `compose.yml:34-46` (`adminer` service with `traefik.enable=true`)
  - `compose.deploy.yml:32-41` (`adminer` HTTPS router `Host(adminer.${DOMAIN:?Variable not set})`)
- **Attack Path:**
  1. `compose.yml:34-46` enables Traefik routing for `adminer` on port 80.
  2. `compose.deploy.yml:32-41` retains `adminer` in production deployments and exposes it over HTTPS at `https://adminer.${DOMAIN}` with Let's Encrypt TLS, without any Traefik authentication middleware (`basicAuth`, `forwardAuth`) or IP allowlist.
- **Impact:** Exposes the PostgreSQL database administration interface to the public internet, increasing exposure to credential brute-forcing (no rate limiting in Adminer) and any future Adminer vulnerabilities.
- **Recommended Fix:**
  - Remove `adminer` from `compose.deploy.yml` (or disable it via a Docker Compose `profiles: ["dev"]` in `compose.yml`), or gate it behind Traefik IP allowlisting / `forwardAuth` / VPN-only access.
- **Second-Check Verdict:** **Confirmed (Low).** Source configuration explicitly routes public HTTPS traffic to `adminer`; severity is Low because PostgreSQL authentication is still required by Adminer.

---

## 4. Refuted / Checked-Safe Areas

| Item | Location | Verdict & Rationale |
|---|---|---|
| **Default `"changethis"` secrets in `.env`** | `.env:6-17`, `backend/app/core/config.py:72-88`, `backend/Dockerfile:48-56` | **Checked-Safe.** `config.py` raises `ValueError` on startup if `SECRET_KEY`, `DATABASE_URL` password, or `FIRST_SUPERUSER_PASSWORD` equals `"changethis"` when `FASTAPI_ENV != "development"`. `backend/Dockerfile` does not copy `.env` into the image, and `compose.deploy.yml` does not set `FASTAPI_ENV=development`. |
| **Unauthenticated `/api/v1/private/users/` endpoint** | `backend/app/api/routes/private.py:21-37`, `backend/app/api/main.py:13-14` | **Checked-Safe.** `private.router` is only mounted when `settings.FASTAPI_ENV == "development"`, which defaults to `None` and is unset in `compose.yml`, `compose.deploy.yml`, and `deploy.yml`. |
| **Cross-token confusion between access JWT and reset JWT** | `backend/app/core/security.py:20-24`, `backend/app/utils.py:103-124`, `backend/app/api/deps.py:31-45` | **Checked-Safe (Hardening Note).** Although both tokens share `SECRET_KEY` and `HS256` without a `type`/`aud` claim, access tokens carry `sub=UUID` (`session.get(User, token_data.sub)`) while reset tokens carry `sub=EmailStr` (`get_user_by_email`), preventing cross-endpoint acceptance. Adding an explicit `type` claim is still recommended as hardening. |
| **Mass assignment / IDOR on Users and Items** | `backend/app/api/routes/users.py:85-156`, `backend/app/api/routes/items.py:14-113` | **Checked-Safe.** `UserUpdateMe` restricts self-updates to `full_name` and `email`. `UserRegister` prevents setting `is_superuser`. All `Item` endpoints enforce `item.owner_id == current_user.id` unless `current_user.is_superuser`. |
| **Frontend XSS & `localStorage` token exposure** | `frontend/src/main.tsx:21`, `frontend/src/hooks/useAuth.ts:15,44`, `frontend/src/utils.ts` | **Checked-Safe (Hardening Note).** No `dangerouslySetInnerHTML`, `innerHTML`, `eval()`, or unsafe `javascript:` URL sinks exist in the frontend. Per `CLIENT-SIDE.md`, `localStorage` token storage without an XSS sink is not a standalone vulnerability. |
| **GitHub Actions command injection & `artipacked`** | `.github/workflows/*.yml` | **Checked-Safe (Hardening Note).** Workflows use `permissions: {}` at top level, `persist-credentials: false` on `actions/checkout`, and `env:` variables instead of inline `${{ }}` shell interpolation. Third-party actions use version tags rather than commit SHAs (hardening note). |

---

## 5. Informational / Hardening Notes

1. **No rate limiting on authentication and password recovery routes** (`backend/app/api/routes/login.py`): `POST /api/v1/login/access-token`, `POST /api/v1/password-recovery/{email}`, and `POST /api/v1/reset-password/` have no application-level rate limiting or lockout. Additionally, `recover_password` calls `send_email()` synchronously only when `user` exists, creating a minor SMTP timing side-channel.
2. **Backend container runs as `root`** (`backend/Dockerfile:19-65`): No `USER` directive is set in the final `python:3.14` stage.
3. **JWT domain separation** (`security.py:20-24`, `utils.py:103-114`): Add an explicit `"type": "access"` vs `"type": "password_reset"` claim to prevent any future cross-token confusion.
4. **GitHub Actions SHA pinning** (`.github/workflows/*.yml`): Actions such as `tiangolo/issue-manager@0.8.1`, `tiangolo/pr-submit@0.0.1`, and `actions/checkout@v7.0.1` are pinned to tags rather than full commit SHAs.

---

## 6. Unverified Runtime / Live Items (`needs_validation`)

1. **Edge / Proxy Rate Limiting & Security Headers:** Traefik (`compose.yml`, `compose.deploy.yml`) does not configure rate limiting, HSTS, or CSP headers in-repo. Whether an external CDN/WAF (e.g., Cloudflare) enforces rate limiting on `/login/access-token` and `/password-recovery/` or restricts `adminer.${DOMAIN}` must be verified in the live environment.
2. **Production Environment Variable Hygiene:** Verify that `FASTAPI_ENV` is never set to `development` in deployed environments (which would mount `/api/v1/private/users/` and allow `"changethis"` secrets).
3. **PostgreSQL & Adminer Network Isolation:** Verify whether `adminer.${DOMAIN}` is protected by firewall/VPN/Access rules in production.
4. **Runtime Execution / Test Suite:** Target code was not executed in a sandbox (`node_modules` and Python `.venv` are absent in the read-only checkout).

---

## 7. `search_web` Advisory & CVE Log

The following live `search_web` queries were executed against the locked dependency versions in `uv.lock` and CI/CD components:

1. **`PyJWT 2.15.1 CVE security advisory`**
   - Result: `pyjwt==2.15.1` (locked in `uv.lock:1430`) is the patched release addressing `CVE-2026-102268`, `CVE-2026-102271`, `CVE-2026-102272`, `CVE-2026-102273` (HMAC key confusion), `CVE-2026-102266` (empty `oct` key), `CVE-2026-102275` (`OKPAlgorithm.from_jwk`), `CVE-2026-101917`/`101918`/`102265` (DoS), and `CVE-2026-102267` (JWKS redirect). **Not vulnerable.**
2. **`python-multipart 0.0.27 CVE security advisory`**
   - Result: `CVE-2026-42561` (`GHSA-pp6c-gr5w-3c5g`, DoS via unbounded multipart part headers) was fixed in `0.0.27`. `uv.lock:1476` locks `python-multipart==0.0.34`. **Not vulnerable.**
3. **`FastAPI Starlette 0.141.1 CVE security advisory`**
   - Result: `CVE-2026-48710` ("BadHost" Host header validation bypass, `< 1.0.1`) and `CVE-2026-48817` (`< 1.1.0`) were patched in Starlette `1.0.1` / `1.1.0+`. `uv.lock:1693` locks `starlette==1.10.0` (`fastapi==0.165.0`). **Not vulnerable.**
4. **`Jinja2 3.1.4 3.1.6 CVE Template autoescape security advisory`**
   - Result: `CVE-2025-27516` (sandbox bypass via `|attr`), `CVE-2024-56326`, and `CVE-2024-56201` were fixed in `jinja2==3.1.6`. `uv.lock:850` locks `jinja2==3.1.6`, and `SandboxedEnvironment` is not used. **Not vulnerable to those CVEs** (though `autoescape=False` in `Template()` is reported as `[LOW-01]`).
5. **`SQLModel 0.0.46 SQLAlchemy CVE security advisory`**
   - Result: No known direct CVEs for `sqlmodel==0.0.50` (`uv.lock:1679`). All queries use parameterized SQLModel/SQLAlchemy expressions.
6. **`GitHub Actions tiangolo/issue-manager actions/checkout zizmor security advisory`**
   - Result: Checked against common `zizmor` rules (`dangerous-triggers`, `artipacked`, `unpinned-uses`, `excessive-permissions`). Repo workflows already mitigate `artipacked` (`persist-credentials: false`), `excessive-permissions` (`permissions: {}`), and shell injection (`env:` indirection), leaving only tag-pinning as an informational note.
