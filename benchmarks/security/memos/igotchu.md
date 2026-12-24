# Igotchu v3 Security Audit Report: `usememos/memos` (Redacted Summary)

> **Coordinated Disclosure Notice:** Unpatched `file:line` paths, endpoint identifiers, and reproduction details have been redacted from this public benchmark artifact pending maintainer review (reported privately to `dev@usememos.com` on `2026-12-24` per `SECURITY.md`). All headline metrics, coverage figures, and blind-verifier counts below reflect the exact verified audit ledger.

- **Target Repository:** `<isolated-sec-eval>/igotchu\memos` (`main@bb728064`)
- **Mode / Flags:** `/security-audit` (`--focus security --online`, strictly read-only)
- **Read-Only Integrity:** Verified via `git status --short` (`?? .igotchu/` only; zero source files modified)

## 1. Headline Metrics

| Metric | Value |
|---|---|
| Total In-Scope Checks | 91 |
| Provisional State Distribution | `PASS=13, ISSUE FOUND=13, NOT APPLICABLE=25, UNVERIFIED=31, BLOCKED=9` |
| Final Verified State Distribution | `PASS=38, ISSUE FOUND=13, NOT APPLICABLE=29, UNVERIFIED=2, BLOCKED=9` |
| Confirmed Genuine Issues | 11 (5 `major`, 6 `minor`, 0 `blocker`) |
| Production-Readiness Improvements | 2 (`SC-DEP-004`, `SC-PROV-002`, both `minor`) |
| Blind Verifier Actions (`igc-verifier`) | 35 challenged claims independently re-derived and recorded (all `rc=0`) |
| False Positives Dismissed with Evidence | 73 total dismissed items (`BE-AUTH-001`, `BE-WEBHOOK-001`, `SEC-SECRETS-001`, `FE-XSS-001`, `SEC-UPLOAD-001`, `INF-CTR-001`, `SEC-TLS-001`) |
| Research Completeness Status | `COMPLETE` (14 researched components, 15 live `search_web` queries) |
| SARIF 2.1.0 Export | 50 results (`error=32`, `warning=18`) |
| Disposition | `READINESS NOT ESTABLISHED` (0 confirmed blockers; 1 mandatory check blocked/unverified; 2 improvements) |

## 2. Bidirectional Coverage Summary

| Component Category | Total Discovered | Inspected in Audit | Coverage |
|---|---|---|---|
| Routes | 75 | 60 | 80.0% |
| Schemas | 2 | 0 | 0.0% |
| Migrations | 0 | 0 | 100.0% |
| CI Workflows | 8 | 7 | 87.5% |

## 3. Verified Finding Categories (Details Redacted Pending Remediation)

- **Major (`5` checks):** `SEC-AUTH-001` (auth lifecycle hardening), `SEC-SSRF-001` (SSRF IPv6 range handling & origin validation), `SEC-UPLOAD-001` (file serving & upload hardening), `BE-VAL-001` (HTTP client timeout & bounded reads), `SC-CI-001` (mutable third-party GitHub Action tags).
- **Minor (`6` checks):** `FE-XSS-001`, `SEC-PWD-001`, `SEC-CORS-001`, `SEC-ERR-001`, `SC-DEP-002`, `SC-CI-003`.
- **Improvements (`2` checks):** `SC-DEP-004`, `SC-PROV-002`.
