# Security Benchmark Scorecard: `usememos/memos` (Redacted Summary)

> **Coordinated Disclosure Notice:** Unpatched `file:line` paths have been redacted pending coordinated maintainer remediation (reported privately to `dev@usememos.com` on `2026-12-24`).

| Metric | Igotchu v3 | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---:|---:|---:|
| **Confirmed Genuine Issues** | **11** (5 Major, 6 Minor) + 2 Improvements | 11 (1 Med, 4 Low, 6 Info) | 16 (4 High, 6 Med, 6 Low) |
| **False Positives Dismissed** | **73 static hits dismissed** (`0` FP) | 15+ invalidated candidates dropped (`0` FP) | Not quantified |
| **Go Route Coverage** | **80.0%** (60/75 routes) | Manual unit breakdown | Broad pass |
| **Exclusive High-Signal Catch** | **MCP localhost-protection bypass** (missed by both CF and ECC) | Missed | Missed |
