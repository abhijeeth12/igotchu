# Igotchu v2 Security Audit Report: `vercel/ai-chatbot` (Redacted Summary)

> **Coordinated Disclosure Notice:** Exact `file:line` locations and exploit specifics have been redacted pending coordinated remediation under Vercel HackerOne Report `#4357073` (submitted `2026-12-24`). All counts and blind-verifier metrics below are unchanged from the verified audit ledger.

- **Target:** `<isolated-sec-eval>/igotchu\ai-chatbot` (`a8989b522fa3`)
- **Focus / Depth:** `security` / `standard` (`--online`)
- **Blind Verifier (`igc-verifier`):** 34/34 claims independently challenged and recorded (3 PASS->ISSUE overturns, 5 severity recalibrations).

## Summary Counts (Final Verified Ledger)

| State | Count | Blocker | Major | Minor | Info |
|---|---:|---:|---:|---:|---:|
| ISSUE FOUND | 24 | 0 | 9 | 15 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |
| BLOCKED | 9 | 1 | 5 | 1 | 2 |
| NOT APPLICABLE | 34 | 15 | 14 | 5 | 0 |
| PASS | 23 | 10 | 12 | 1 | 0 |

*(Note: Primary online CVE lookup flagged 2 Critical/Blocker items in `SC-DEP-002` and `FS-AUTH-001`, recalibrated to `major`/`minor` during offline blind verification.)*

## Bidirectional Coverage Analysis

| Component Category | Discovered | Inspected | Coverage % |
|---|---|---|---|
| Routes | 19 | 15 | 78.9% |
| Schemas | 7 | 5 | 71.4% |
| Migrations | 1 | 0 | 0.0% |
| CI Workflows | 2 | 2 | 100.0% |

## Verified Finding Categories (Details Redacted Pending Remediation)

- **Major (`9` checks):** `SC-DEP-002`, `SEC-UPLOAD-001`, `SEC-RATE-001`, `SEC-HDR-001`, `BE-VAL-001`, `UNI-VAL-001`, `SEC-SSRF-001`, `AI-OUT-001`, `FE-XSS-001`.
- **Minor & Improvements (`15` checks):** `SEC-CRYPTO-001`, `FS-AUTH-001`, `BE-ACT-001`, `BE-AUTHZ-001`, `SEC-SESS-001`, `SEC-PWD-001`, `AI-LOOP-001`, `AI-PI-001`, `FE-FORM-001`, `SEC-ERR-001`, `SC-CI-001`, `SC-CI-003`, `SC-DEP-004`, `SEC-AUDIT-001`, `SEO-INDEX-001`.
