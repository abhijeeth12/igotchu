# Security Benchmark Scorecard: `full-stack-fastapi-template` (`7578e89`)

Side-by-side verified comparison of **Igotchu (`/security-audit` v1 & v2)**, **Cloudflare (`cf-security-audit`)**, and **Everything Claude Code (`ecc-security-review`)** on `fastapi/full-stack-fastapi-template`.

Raw reports:
- [igotchu.md](igotchu.md) (v1) / [igotchu-v2.md](igotchu-v2.md) (v2)
- [cf-security-audit.md](cf-security-audit.md)
- [ecc-security-review.md](ecc-security-review.md)

---

## 1. Headline Numbers

| Metric | Igotchu v1 | Igotchu v2 (Upgraded RAG + Research) | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---|---|---|---|
| Total Findings | 9 (3 Major, 6 Minor) | **15** (1 Blocker, 5 Major, 9 Minor) | 4 Confirmed (2 Med, 2 Low) + 4 Info | 14 (0 Crit, 5 High, 6 Med, 3 Low) |
| Live `search_web` Queries | 7 | **6+** (exact lockfile CVEs) | 5 | 4 |
| `research-verify` Status | `[COMPLETE]` | **`[COMPLETE]` (0 warnings)** | N/A | N/A |
| Blind Verifier Challenge | 31/31 verified | **34/34 verified** (3 downgrades, 2 refutations) | Second-check pass (all 4) | Single-pass review |
| False Positives Dismissed | 3 (`private.router`, `PrivateUserCreate`, `changethis`) | **Preserved + `form-data` reachability downgrade** | 6 checked-safe | 0 |

---

## 2. Finding-by-Finding Comparison

| Verified Security Issue (Confirmed in Source) | Igotchu v1 | Igotchu v2 | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---|---|---|---|
| JWT `access_token` (8-day TTL) stored in `localStorage` (`useAuth.ts`, `main.tsx`) | Major (`FE-SEC-001`) | **Major (`FE-SEC-001`)** | Checked-Safe (Hardening note) | High (HIGH-01) |
| No rate limiting on `/login/access-token`, `/password-recovery`, `/reset-password`, `/signup` | Major (`SEC-RATE-001`) | **Major (`SEC-RATE-001`)** | Info (#1) | High (HIGH-02) |
| Public `adminer` DB UI in `compose.deploy.yml` without Traefik auth/IP allowlist | Verifier note only | **Major (`INF-CTR-001`)** | Low (LOW-02) | High (HIGH-03) |
| Root containers (`backend/Dockerfile`) + `docker.sock` mount (`compose.yml:7`) | Major (`INF-CTR-001`) | **Major (`INF-CTR-001`)** | Info (#2, root only) | Med (MEDIUM-05) |
| `form-data@4.0.6` 2026 CRLF CVE (`CVE-2026-145492` / `12143`) + SPA reachability check | **MISSED** | **Minor (`SC-DEP-002` + verified unreachable in SPA)** | **MISSED** | High (HIGH-04, flagged without SPA reachability check) |
| Stateless 48h multi-use reset JWT + no access-token invalidation on password change/reset | Verifier note only | **Minor (`SEC-AUTH-001`, verifier-calibrated)** | Med (MED-01, MED-02) | Med/Low (MEDIUM-01, LOW-02) |
| `jinja2.Template()` with `autoescape=False` (`utils.py:29` + `HTMLResponse` `login.py:121`) | Minor (`FE-XSS-001`) | **Minor (`FE-XSS-001`)** | Low (LOW-01) | Med (MEDIUM-02) |
| Plaintext password emailed on admin user creation (`utils.py:87-102`) | Verifier note only | **Noted (`FE-XSS-001` / `utils.py`)** | **MISSED** | Med (MEDIUM-03) |
| Tracked `.env` with `changethis` defaults (`FASTAPI_ENV=development`) | Minor (`SEC-SECRETS-002`) | **Minor (`SEC-SECRETS-001/002`)** | Checked-Safe (`config.py` guard) | High (HIGH-05) |
| Missing HTTP security headers (CSP/HSTS/XFO) + wildcard CORS methods/headers | Minor (`SEC-HDR-001`) | **Minor (`SEC-HDR-001`, `SEC-CORS-001`)** | Unverified runtime (#1) | Med (MEDIUM-04) |
| 23 tag-pinned GitHub Actions (vs `.github/workflows/actions.lock` SHAs) | Minor (`SC-CI-001`) | **Major (`SC-CI-001`)** | Info (#4) | Med (MEDIUM-06) |
| `action-tmate@v3.24` (`playwright.yml:64`) & `runs-on: self-hosted` (`deploy-docker-compose.yml:17`) | **MISSED** | **CAUGHT (`SC-CI-004`, `SC-CI-002` + verifier context)** | **MISSED** | Med (MEDIUM-06) |
| Unmasked `SecretStr` fields (`config.py`) & missing audit trail (`SEC-AUDIT-001`) | `SEC-AUDIT-001` | **Minor (`OPS-LOG-002`)** | **MISSED** | **MISSED** |
| Dev-only `private.router` & `changethis` startup guard false-positive dismissal | **Dismissed cleanly** | **Dismissed cleanly** | **Checked-Safe** | Low (`PrivateUserCreate` only) |

---

## 3. Verdict on `full-stack-fastapi-template` (v1 -> v2)

**Igotchu v2 closed every major gap identified against Cloudflare and ECC on Repo #2:**
- `kb-retrieve` stopped leaking Next.js Server Action and Supabase RLS patterns into this FastAPI + React repo.
- Exact lockfile CVE query generation caught `form-data@4.0.6` (`CVE-2026-145492`), and the blind verifier accurately checked actual imports (`bodySerializer.gen.ts:43` uses browser native `new FormData()`) to downgrade it from Major to Minor rather than over-reporting an unreachable SPA risk.
- Caught Traefik-exposed `adminer` (`compose.deploy.yml`), 48h multi-use reset JWT + missing `token_version` invalidation (`SEC-AUTH-001`), `action-tmate` + `self-hosted` runner (`SC-CI-004`/`002`), and `jinja2.Template()` `autoescape=False`.
- **One minor polish observed in v2:** When the blind verifier refutes the *catalog check name* of a real detector hit (like `SC-CI-002` `pull_request_target` vs `runs-on: self-hosted`, or `SC-CI-004` script injection vs `action-tmate`), the final ledger still marks the check `ISSUE FOUND` unless the detector finding is either mapped to its exact check (`SC-CI-001` / `SC-CI-002` operational isolation) or dismissed with a note. Keeping `action-tmate` under `SC-CI-004` (or `SC-CI-001`) with an accurate message ("`action-tmate` interactive debug shell") avoids confusing the verifier!
