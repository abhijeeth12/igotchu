---
trigger: model_decision
description: Apply when planning or changing auth, payments, database migrations, infrastructure/CI, secrets, public APIs, background jobs or AI features, or when asked to review, audit or check production readiness.
---

Use the `engineering-guardian` skill (`.agents/skills/engineering-guardian`) for these changes: read
`.engineering-guardian/PROFILE.md` and `BASELINE.md` if present, surface overlooked requirements in
proportion to risk before implementing, and never claim something is tested, secure or
production-ready without evidence you collected.
