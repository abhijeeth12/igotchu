# Igotchu v3 Security Audit Report: `boxyhq/saas-starter-kit` (Redacted Summary)

> **Coordinated Disclosure Notice:** Exact `file:line` locations and exploit details have been redacted from this public benchmark artifact pending maintainer remediation (reported privately to `security@ory.com` on `2026-12-24`). All counts, coverage figures, and blind-verifier overturns below reflect the verified audit ledger.

- **Target Repository:** `<isolated-sec-eval>/igotchu\saas-starter-kit` (`main@abc9b686`)
- **Audit Profile:** `/security-audit --focus security --online` (read-only)
- **Disposition:** **NOT READY** (`21` `ISSUE FOUND`: `8` blockers, `8` major, `5` minor; `28` `PASS`; `33` `NOT APPLICABLE`; `9` `BLOCKED`)
- **Blind Verifier (`igc-verifier`):** `18` challenged claims reviewed; `FE-XSS-001` overturned `PASS -> ISSUE (major)`, `10` static false positives dismissed.
- **OSV Online Advisories:** `84` advisories inspected against `package-lock.json`
- **SARIF 2.1.0 Export:** `52` results (`error=41`, `warning=11`)

## Bidirectional Coverage

| Component Category | Total Discovered | Inspected in Audit | Coverage % |
|---|---:|---:|---:|
| Routes | 73 | 56 | 76.7% |
| Schemas | 15 | 4 | 26.7% |
| Migrations | 11 | 0 | 0.0% |
| CI Workflows | 1 | 1 | 100.0% |

## Verified Finding Categories (Details Redacted Pending Remediation)

- **Blockers (`8` checks):** `SEC-MT-001`, `SEC-AUTH-001`, `BE-AUTH-001`, `BE-AUTHZ-001`, `BE-VAL-001`, `BE-WEBHOOK-001`, `PAY-TIME-001`, `SC-DEP-002`.
- **Major (`8` checks):** `BE-AUTHZ-002`, `SEC-SESS-001`, `SEC-TIME-001`, `PAY-AMOUNT-001`, `FE-XSS-001`, `UNI-VAL-001`, `SEC-RATE-001`, `SC-CI-003`.
- **Minor (`5` checks):** `SEC-HDR-001`, `SEC-ERR-001`, `SEC-SECRETS-001`, `SEC-SSRF-001`, `FE-FORM-001`.
