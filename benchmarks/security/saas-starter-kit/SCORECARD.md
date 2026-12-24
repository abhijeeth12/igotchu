# Security Benchmark Scorecard: `boxyhq/saas-starter-kit` (Redacted Summary)

> **Coordinated Disclosure Notice:** Unpatched `file:line` details have been redacted pending coordinated remediation (`security@ory.com`, `2026-12-24`).

| Metric | Igotchu v3 | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---:|---:|---:|
| **Verified Findings** | **21** checks / 30+ findings (`0` FP) | 21 (1 under-call) | 31 (+ `npm audit`) |
| **Exclusive Logic / Verifier Wins** | SVG data-URI XSS (overturned by blind verifier), checkout quantity validation, 52 SARIF results | Rejected SVG data-URI | Missed some blind-verifier nuances |
