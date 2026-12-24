# Security Benchmark Scorecard: `vercel/ai-chatbot` (Redacted Summary)

> **Coordinated Disclosure Notice:** Unpatched `file:line` details have been redacted pending remediation under Vercel HackerOne Report `#4357073` (submitted `2026-12-24`).

| Metric | Igotchu v2 | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
|---|---:|---:|---:|
| **Verified Findings** | **24** (0 FP) | 9 (0 FP) | 14 (0 FP) |
| **Blind Verifier Catches** | **3 PASS->ISSUE flips** (PRNG seeding, AI loop cap, Server Action validation) | Missed | Missed |
| **Additional Exclusive Coverage** | Cursor scoping, HTML rendering sinks, locked parser CVEs | Partial | Partial |
