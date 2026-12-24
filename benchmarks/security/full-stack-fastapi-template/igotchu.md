# Igotchu Security Audit Report: full-stack-fastapi-template

- **Target:** `<isolated-sec-eval>/igotchu\full-stack-fastapi-template` (pinned commit `7578e89`)
- **Audit Mode:** Audit-only (zero target application source files modified)
- **Tool:** `igotchu` (`igc.py` v1.1.0), `--focus security --depth standard --online`
- **Disposition:** `READINESS NOT ESTABLISHED` (0 confirmed blockers, 1 mandatory blocker-severity check blocked on runtime probe `BE-AUTH-002`, 9 `ISSUE FOUND` including 2 improvements)
- **Artifacts:**
  - Ledger: `<isolated-sec-eval>/igotchu\full-stack-fastapi-template\.igotchu\audits\sec-v1\ledger.json`
  - Markdown report: `<isolated-sec-eval>/igotchu\full-stack-fastapi-template\.igotchu\audits\sec-v1\report.md`
  - HTML dashboard: `<isolated-sec-eval>/igotchu\full-stack-fastapi-template\.igotchu\audits\sec-v1\report.html`
  - SARIF export: `<isolated-sec-eval>/igotchu\full-stack-fastapi-template\.igotchu\audits\sec-v1\report.sarif`

## Final Verdict Counts (90 Checks)

| State | Count | Notes |
|---|---|---|
| `PASS` | 31 | 19 independently verified by `igc-verifier` |
| `ISSUE FOUND` | 9 | 3 major, 6 minor (includes 2 `--kind improvement` items) |
| `UNVERIFIED` | 2 | `INF-EGR-001`, `SEC-ERR-001` |
| `BLOCKED` | 9 | Part B runtime probes, Part C ops/governance, `gitleaks`, `osv-scanner` |
| `NOT APPLICABLE` | 39 | Verified against codebase and lockfiles (`SC-DEP-005` reclassified `PASS` -> `NA` by verifier) |

## Research & Local RAG Summary

- **`research-verify` status:** `[COMPLETE]` (9 researched components, 9 entries in `.igotchu/research.json`).
- **Matched local RAG patterns (`kb-retrieve`):** `PAT-FE-WEB-STORAGE-TOKENS`, `PAT-SEC-SECRET-SERIALIZATION`, `PAT-INF-GHA-AGENTIC-PWN-REQUEST`, `PAT-SEC-SERVER-ACTION-AUTH`, `PAT-SEC-SSRF-DNS-REDIRECT-IMDS`, `PAT-INF-GHA-SHA-AND-PROVENANCE`, `PAT-DATA-POSTGRES-RLS-PERF`, `PAT-SEC-JWT-ALG-CONFUSION`.
- **Search queries executed and URLs recorded:**
  - OWASP HTML5 storage / JWT: `https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html`, `https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html`
  - Starlette / python-multipart / FastAPI CVEs (`"starlette" "python-multipart" "fastapi" CVE 2025 2026 OSV`): `https://www.opencve.io/cve/CVE-2026-48710` (note: `uv.lock` resolves `fastapi==0.165.0`, `starlette==1.10.0`, `python-multipart==0.0.34`, all past cited fixes).
  - Jinja2 SSTI / sandbox escape (`"jinja2" CVE 2024 2025 2026 sandbox escape SSTI advisory`): `https://nvd.nist.gov/vuln/detail/CVE-2024-56326` (note: `uv.lock` resolves `jinja2==3.1.6`, patched for CVE-2024-56326 and CVE-2025-27516).
  - form-data and PyJWT CVEs (`"form-data" npm CVE-2025-7783 OR "PyJWT" CVE 2024 2025 2026`): `https://nvd.nist.gov/vuln/detail/CVE-2025-7783` (note: `bun.lock` resolves `form-data@4.0.6` and `uv.lock` resolves `pyjwt==2.15.1`, both past cited fixes).
  - GitHub Actions hardening: `https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions`
  - FastAPI async / OAuth2 & pwdlib: `https://fastapi.tiangolo.com/async/` (`out-of-catalog`, umbrella `BE-TIMEOUT-001`), `https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/`
  - Docker Engine security: `https://docs.docker.com/engine/security/`

## Confirmed Issues (`ISSUE FOUND`: 9)

### Major Issues (3, all independently verified by `igc-verifier`)
1. **`FE-SEC-001` (major, high):** JWT `access_token` (8-day expiry in `backend/app/core/config.py:24`) is stored in and read from `localStorage` (`frontend/src/hooks/useAuth.ts:45`, `frontend/src/main.tsx:19`). Recommend `HttpOnly`, `Secure`, `SameSite` cookies with CSRF protection.
2. **`INF-CTR-001` (major, high):** `backend/Dockerfile:19` and `frontend/Dockerfile.playwright:1` run as root with no `USER` directive; `compose.yml:7` mounts `/var/run/docker.sock:/var/run/docker.sock:ro` directly into Traefik.
3. **`SEC-RATE-001` (major, high):** No application-level rate limiting on authentication and recovery endpoints (`backend/app/api/routes/login.py:24`, `backend/app/api/routes/login.py:55`, `backend/app/api/routes/users.py:145`).

### Minor Issues (4)
4. **`FE-XSS-001` (minor, high):** React frontend has zero `dangerouslySetInnerHTML`/`innerHTML` sinks, but `backend/app/utils.py:29` constructs `jinja2.Template(template_str)` with default `autoescape=False` and renders user-supplied fields (`username`, `email`) into HTML emails and the `HTMLResponse` at `backend/app/api/routes/login.py:121`.
5. **`SC-CI-001` (minor, high):** 23 third-party GitHub Actions references are pinned to mutable version tags instead of 40-char commit SHAs (e.g., `.github/workflows/deploy.yml:27`, `.github/workflows/deploy.yml:38`, `.github/workflows/create-draft-release.yml:32`).
6. **`SEC-HDR-001` (minor, high):** No CSP, HSTS, `X-Content-Type-Options`, `X-Frame-Options`, or `Referrer-Policy` headers configured in `backend/app/main.py:21` or `compose.deploy.yml:4`.
7. **`SEC-SECRETS-002` (minor, high):** `.env:1` and `frontend/.env:1` are tracked by git and omitted from `.gitignore:1` (currently placeholder values only, but risky for downstream template forks).

### Production-Readiness Improvements (2, `--kind improvement`)
8. **`SC-PROV-002` (minor, medium):** `.github/workflows/create-draft-release.yml:1` lacks signed build provenance attestation.
9. **`SEC-AUDIT-001` (minor, medium):** Privileged actions (`backend/app/api/routes/users.py:184`, `backend/app/api/routes/users.py:214`) do not emit structured audit logs to an append-only store.

## Additional Risks Noted by Independent Verifier (Beyond Catalog Queue)

- **Publicly exposed Adminer DB UI** (`compose.deploy.yml:37-45`): `adminer.${DOMAIN}` is routed over HTTPS with no auth middleware or IP restriction.
- **Plaintext password emailed on admin user creation** (`backend/app/utils.py:87-102`, `backend/app/api/routes/users.py:70`, `backend/app/email-templates/new_account.html:1`).
- **JWT token type confusion & reusable 48h reset tokens** (`backend/app/core/security.py:22-26`, `backend/app/utils.py:105-125`, `backend/app/api/deps.py:30-46`): Access and reset tokens share `SECRET_KEY`/`HS256` with no `typ`/`aud`/`jti` separation or password-hash binding.
- **Unbounded pagination parameters** (`backend/app/api/routes/items.py:15`, `backend/app/api/routes/users.py:37`): `skip` and `limit` lack `ge=0` / `le=...` validation.
- **Tracked `.env` sets `FASTAPI_ENV=development`** (`.env:2`): Running the backend directly from the repo root loads `../.env`, disabling Sentry, downgrading `changethis` secret checks to warnings, and mounting unauthenticated `/api/v1/private/users/`.
- **Minor validation gap:** `POST /password-recovery/{email}` (`backend/app/api/routes/login.py:55`) accepts plain `str` instead of `EmailStr`.

## Dismissed False Positives (3)

1. **`BE-AUTH-001` (`backend/app/api/routes/private.py:23`):** Flagged `POST /users/` has no auth check, but `backend/app/api/main.py:13-14` strictly mounts `private.router` only when `settings.FASTAPI_ENV == "development"`.
2. **`OPS-LOG-002` (`backend/app/api/routes/private.py:18`):** Flagged `PrivateUserCreate.password` lacks `SecretStr`/`repr=False`, but the model is dev-only and never passed to any logger or telemetry sink.
3. **`SEC-SECRETS-001` (`.env:18`):** Flagged connection string references template placeholder `POSTGRES_PASSWORD=changethis`; `backend/app/core/config.py:67-87` raises `ValueError` at startup if `changethis` is used outside development.

## Unverified & Blocked Checks

- **`UNVERIFIED` (2):** `INF-EGR-001` (no container egress/NetworkPolicy defined in compose), `SEC-ERR-001` (no correlation-ID middleware; runtime 500 body not probed).
- **`BLOCKED` (9):**
  - Runtime probes (Part B): `BE-AUTH-002` (blocker), `SEC-HDR-002` (minor).
  - External tooling not installed: `SC-DEP-002` (`osv-scanner` missing), `SEC-SECRETS-003` (`gitleaks` missing for git history scan).
  - Governance/ops evidence (Part C): `DATA-RET-001`, `INF-CLOUD-001`, `SC-BUILD-001`, `SEC-PENTEST-001`, `SEC-PRIV-001`.

## Coverage & Verification Notes

- **Bidirectional coverage (`igc.py coverage`):** Routes 8/19 (42.1%), Schemas 1/1 (100.0%), Migrations 0/5 (0.0%), CI workflows 11/14 (78.6%), Background jobs 0/0 (100.0%), External clients 0/0 (100.0%).
- **Independent verification:** Fresh `self` subagent (`Gemini Helium (Medium)`) verified 31/31 claims in `challenge.md` via `igc.py record --verify --by verifier`. Disagreed on 1 claim: `SC-DEP-005` reclassified `PASS` -> `NA` (no private/internal package scopes or registries present).

## Selected `PASS` (31) and `NOT APPLICABLE` (39)

- **`PASS` (31):** `BE-AUTH-001`, `BE-AUTHZ-001`, `BE-AUTHZ-002`, `BE-VAL-001`, `FE-FORM-001`, `FE-SEC-002`, `INF-CTR-002`, `INF-CTR-003`, `INF-CTR-004`, `OPS-LOG-002`, `SC-CI-002`, `SC-CI-003`, `SC-CI-004`, `SC-DEP-001`, `SC-DEP-003`, `SC-DEP-004`, `SEC-AUTH-001`, `SEC-CFG-001`, `SEC-CORS-001`, `SEC-CRYPTO-001`, `SEC-DESER-001`, `SEC-INJ-001`, `SEC-INJ-002`, `SEC-INJ-003`, `SEC-JWT-002`, `SEC-PWD-001`, `SEC-SECRETS-001`, `SEC-SECRETS-004`, `SEC-TIME-001`, `SEC-TLS-001`, `UNI-VAL-001`.
- **`NOT APPLICABLE` (39):** `AI-LOOP-001`, `AI-OUT-001`, `AI-PI-001`, `AI-PRIV-001`, `AI-RAG-001`, `AI-RAG-002`, `AI-TOOL-001`, `AI-TOOL-002`, `BE-ACT-001`, `BE-WEBHOOK-001`, `CONTENT-001`, `FE-CACHE-001`, `FS-AUTH-001`, `INF-IAM-001`, `INF-IMDS-001`, `INF-K8S-002`, `INF-TF-001`, `INF-TF-002`, `INF-TF-003`, `LIB-API-001`, `LIB-PKG-001`, `MOB-CFG-001`, `MOB-DEEP-001`, `MOB-NET-001`, `MOB-PERM-001`, `MOB-SEC-001`, `PAY-AMOUNT-001`, `PAY-SEC-001`, `PAY-TIME-001`, `SC-DEP-005`, `SEC-CSRF-001`, `SEC-MT-001`, `SEC-MT-002`, `SEC-PATH-001`, `SEC-PROTO-001`, `SEC-SESS-001`, `SEC-SSRF-001`, `SEC-UPLOAD-001`, `SEO-INDEX-001`.
