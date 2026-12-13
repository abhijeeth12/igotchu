# Security engineering (cross-cutting)

Integrate into ordinary work; use the threat model in workflows/security.md for depth. Standards
baseline: OWASP ASVS 5.0 (verification requirements), OWASP Top 10 2025 (risk awareness), OWASP API
Security Top 10 2023, OWASP LLM Top 10 2025 / Agentic Top 10 2026, NIST SSDF SP 800-218 v1.1.
The presence of a security library is never proof of protection — confirm it is applied to the paths
that matter.

## Checklist by boundary (raise only what applies)

**Authentication** — proven library/IdP; credential storage with argon2id/scrypt/bcrypt [SEC-PWD-001];
MFA for privileged users where expected; login, reset and OTP rate-limited [SEC-RATE-001]; reset tokens
single-use, short-lived, random (CSPRNG) [SEC-CRYPTO-001]; account enumeration considered.
**Sessions & tokens** — HttpOnly/Secure/SameSite cookies [SEC-SESS-001]; rotation on login and privilege
change; server-side invalidation on logout/password change; JWTs verified with pinned algorithm,
issuer, audience and expiry [SEC-AUTH-001]; short-lived access + revocable refresh tokens; tokens out of
web storage where XSS risk exists [FE-SEC-001].
**Authorization** — default deny; function-level checks on privileged operations [BE-AUTHZ-002];
object-level checks/ownership-scoped queries on every id [BE-AUTHZ-001]; tenant isolation centrally
enforced (RLS or scoped repository) [SEC-MT-001]; server actions/loaders included [FS-AUTH-001]; UI
hiding is not authorization [FE-SEC-002]; mass assignment blocked by allow-listed fields [BE-VAL-001].
**Input & output** — schema validation at boundaries [UNI-VAL-001]; parameterized queries
[SEC-INJ-001]; no shell with interpolation [SEC-INJ-002]; no eval of data [SEC-INJ-003]; safe
deserialization [SEC-DESER-001]; context-aware output encoding, sanitized raw HTML [FE-XSS-001];
path canonicalization [SEC-PATH-001]; SSRF allow-lists and private-range blocking [SEC-SSRF-001];
uploads size/type/storage controls [SEC-UPLOAD-001].
**Browser** — CSRF defence for cookie auth [SEC-CSRF-001]; restrictive CORS (no reflected origins with
credentials) [SEC-CORS-001]; CSP, HSTS, nosniff, frame-ancestors, Referrer-Policy [SEC-HDR-001/002].
**Secrets & config** — no secrets in repo/history/images/client bundles [SEC-SECRETS-001..004,
INF-CTR-003]; debug off in production [SEC-CFG-001]; secrets rotated after exposure (deleting the
commit is not enough).
**Crypto** — vetted libraries only; TLS verification on [SEC-TLS-001]; AES-GCM/ChaCha20-Poly1305 for
encryption, HMAC for integrity, constant-time comparison for secrets; keys from a KMS/secret store.
**Errors, logging, privacy** — generic client errors [SEC-ERR-001]; no secrets/PII in logs
[OPS-LOG-002]; audit trail for privileged actions [SEC-AUDIT-001]; retention/deletion defined with the
owner [SEC-PRIV-001, DATA-RET-001].
**Abuse & resource limits** — rate limits, payload size limits, pagination caps [BE-PAGE-001],
timeouts [BE-TIMEOUT-001], LLM spend limits [AI-COST-001].
**Supply chain** — lockfiles [SC-DEP-001]; advisories validated against usage [SC-DEP-002]; no floating
versions [SC-DEP-003]; update automation [SC-DEP-004]; CI hardening: SHA-pinned actions,
least-privilege tokens, no `pull_request_target` checkout of PR code, no script injection
[SC-CI-001..004]. Pin security tools themselves by SHA/digest (tool compromises happen — e.g. the 2026
Trivy release/tag compromise).
**AI features** — see domains/ai-ml.md: untrusted text never gains instruction authority
[AI-PI-001]; model output is untrusted [AI-OUT-001]; tools least-privilege with approval [AI-TOOL-001];
retrieval access-controlled [AI-RAG-001].

## Code-level vs runtime vs external

Report which kind of evidence you have. Code shows intent (Part A). Effective behaviour needs runtime
evidence (Part B: probes, integration tests). WAF, API gateway auth, IAM, network policies and
org-level settings are external (Part C) — UNVERIFIED until evidenced.

## Established tools (recommend; do not reimplement)

Secrets history: gitleaks (MIT) · dependency advisories: osv-scanner (Apache-2.0), npm audit,
pip-audit, govulncheck · SAST: semgrep/opengrep (check rule licensing), bandit (Python) · CI:
zizmor, actionlint · containers/IaC: trivy (pin by digest), checkov, hadolint (GPL: run as binary) ·
Postgres migrations: squawk. Exact JSON invocations: docs/research/ecosystem-and-standards.md.

## Never

Run intrusive tests without authorization · paste secrets into prompts, tickets or reports · weaken a
control "temporarily" without an expiry and tracking · treat "internal" as "trusted".
