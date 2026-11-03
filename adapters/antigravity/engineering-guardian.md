---
trigger: model_decision
description: Apply when planning or changing auth, payments, database migrations, infrastructure/CI, secrets, public APIs, background jobs or AI features, or when asked to review, audit, check production readiness, or research technology standards.
---

Use the `engineering-guardian` skill (`.agents/skills/engineering-guardian` or `~/.gemini/config/skills/engineering-guardian`) for these tasks:
- **Planning & Architecture (Advisor)**: Read `.engineering-guardian/PROFILE.md` and `BASELINE.md`. Perform targeted project research (`eg.py research`) and surface overlooked requirements in proportion to risk before writing code.
- **In-Flight Coding (Guardian)**: Challenge dangerous shortcuts (e.g. "auth later", "just trust the frontend", "read-modify-write without lock"). Enforce failure-mode tests.
- **Pre-Release Audit (Auditor)**: Run evidence-gated audits (`eg.py audit` / `eg.py full-hard-scan`). Require 14-point structured evidence packages, verify coverage completeness (`eg.py coverage`), and independently challenge claims with adversarial questions before release.
- **Exporting Results**: Export findings to SARIF 2.1.0 (`eg.py export <ledger.json> --format sarif`) for CI/CD integration.
