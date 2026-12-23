# Security engineering (cross-cutting)

Integrate into ordinary work; use the threat model in workflows/security.md for depth. Standards
baseline: OWASP ASVS 5.0 (verification requirements), OWASP Top 10 2025 (risk awareness), OWASP API
Security Top 10 2023, OWASP LLM Top 10 2025 / Agentic Top 10 2026, NIST SSDF SP 800-218 v1.1.
The presence of a security library is never proof of protection: confirm it is applied to all paths
that matter.

## Checklist by boundary (raise only what applies)

**Authentication**: proven library/IdP; credential storage with argon2id/scrypt/bcrypt with <=72-byte guards
and dummy-hash timing equalization on missing users [SEC-PWD-001]; self-service password/email changes
require current password or step-up auth (CWE-620); MFA for privileged users; login, reset, signup,
and RPC auth siblings rate-limited [SEC-RATE-001]; reset tokens single-use, purpose-typed, short-lived,
and CSPRNG [SEC-CRYPTO-001]; email/domain allowlists checked after Unicode NFKC normalization and case folding.
**Sessions & tokens**: HttpOnly/Secure/SameSite cookies with consistent `__Secure-` clearing on signout
[SEC-SESS-001]; rotation on login and privilege change; server-side invalidation on logout, suspension,
or password change (never trust stale JWT claims without DB status/version checks on writes); JWTs
verified with pinned algorithm, issuer, audience and expiry [SEC-AUTH-001]; short-lived access plus
revocable/expiring PATs and refresh tokens; tokens out of web storage where XSS exists [FE-SEC-001].
**Authorization & Multi-Tenancy**: default deny; function-level checks on privileged operations [BE-AUTHZ-002];
object-level checks/ownership-scoped queries on every ID [BE-AUTHZ-001]; tenant isolation centrally
enforced without `undefined` ORM filter collapse (e.g. `teamId: session?.user?.teamId`), `{ ...req.query, ...req.body }`
spread overrides, fail-open `if (!entity) return;` guards, or global SCIM email collisions [SEC-MT-001];
server actions/loaders and ConnectRPC/gRPC interceptors included [FS-AUTH-001]; UI hiding is not
authorization [FE-SEC-002]; mass assignment blocked by allow-listed fields [BE-VAL-001].
**Input, Control Flow & Output**: schema validation at boundaries [UNI-VAL-001]; parameterized queries
[SEC-INJ-001]; no shell with interpolation [SEC-INJ-002]; no eval of data [SEC-INJ-003]; safe
deserialization including XML/SAML signature parsers (`@xmldom/xmldom`, `fast-xml-parser`) [SEC-DESER-001];
verify early `return;` after `res.status(4xx)` rejections and fail-closed catch blocks around sanitizers
(never fall back to raw unstripped EXIF/SVG bytes); context-aware output encoding, sanitized raw HTML
and `.innerHTML` SVG sinks [FE-XSS-001]; path canonicalization [SEC-PATH-001]; SSRF allow-lists and
private/CGNAT/NAT64 blocking with bounded `io.LimitReader` and no internal IP leaks [SEC-SSRF-001];
uploads checked with parsed `mime.ParseMediaType`, blocking inline `image/svg+xml` [SEC-UPLOAD-001].
**Browser & Edge**: CSRF defence for cookie auth (no GET mutations) [SEC-CSRF-001]; restrictive CORS (no
reflected origins with credentials, scheme-aware host checks, trust forwarding headers only from known proxies)
[SEC-CORS-001]; CSP, HSTS, nosniff, frame-ancestors, Referrer-Policy [SEC-HDR-001/002].
**Secrets & config**: no secrets in repo/history/images/client bundles or broad ORM returns (`select`/`omit`)
[SEC-SECRETS-001..004, INF-CTR-003]; debug off in production [SEC-CFG-001]; secrets rotated after exposure.
**Crypto**: vetted libraries only; TLS verification on [SEC-TLS-001]; AES-GCM/ChaCha20-Poly1305 for
encryption, HMAC for integrity, constant-time comparison for secrets; keys from a KMS/secret store.
**Errors, logging, privacy**: generic client errors without non-numeric `err.code` status crashes [SEC-ERR-001];
no secrets/PII in logs [OPS-LOG-002]; audit trail for privileged actions [SEC-AUDIT-001]; retention/deletion
defined with the owner [SEC-PRIV-001, DATA-RET-001].
**Abuse, Cloud & IaC**: rate limits across REST and RPC siblings, payload size limits, pagination caps
[BE-PAGE-001], timeouts [BE-TIMEOUT-001], LLM spend limits [AI-COST-001]; EKS IRSA `StringEquals` (no `StringLike`
wildcards), non-global API CIDRs, IMDSv2 hop-limit 1, admission webhooks safe for `kube-system` [INF-TF-001, INF-K8S-001].
**Supply chain**: lockfiles [SC-DEP-001]; advisories validated against usage [SC-DEP-002]; no floating
versions [SC-DEP-003]; update automation [SC-DEP-004]; CI hardening: SHA-pinned actions, least-privilege
tokens, no `pull_request_target` checkout of PR code, no script injection [SC-CI-001..004].
**AI & MCP features**: see domains/ai-ml.md: untrusted text never gains instruction authority
[AI-PI-001]; model output is untrusted [AI-OUT-001]; tools least-privilege with approval and localhost/DNS
rebinding protections (`DisableLocalhostProtection`) [AI-TOOL-001]; retrieval access-controlled [AI-RAG-001].

## Code-level vs runtime vs external

Report which kind of evidence you have. Code shows intent (Part A). Effective behaviour needs runtime
evidence (Part B: probes, integration tests). WAF, API gateway auth, IAM, network policies and
org-level settings are external (Part C: UNVERIFIED until evidenced).

## Established tools (recommend; do not reimplement)

Secrets history: gitleaks (MIT) · dependency advisories: osv-scanner (Apache-2.0), npm audit,
pip-audit, govulncheck · SAST: semgrep/opengrep (check rule licensing), bandit (Python) · CI:
zizmor, actionlint · containers/IaC: trivy (pin by digest), checkov, hadolint (GPL: run as binary) ·
Postgres migrations: squawk. Exact JSON invocations: docs/research/ecosystem-and-standards.md.

## Never

Run intrusive tests without authorization · paste secrets into prompts, tickets or reports · weaken a
control "temporarily" without an expiry and tracking · treat "internal" as "trusted".
