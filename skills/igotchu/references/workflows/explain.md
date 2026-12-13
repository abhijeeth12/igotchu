# Workflow: explain — explain an engineering concern or recommendation

Goal: the developer understands the issue well enough to make the decision themselves next time.

Answer these, briefly and concretely, using this project's code as the example where possible:

1. **What** is missing or problematic (one sentence, no jargon without definition).
2. **Why** it matters — the mechanism, not just "best practice".
3. **When** it matters — the conditions (scale, exposure, data sensitivity, concurrency) under which it
   bites, and when it genuinely does not.
4. **What happens** if ignored — a realistic failure scenario, step by step, for this codebase.
5. **Recommended approach** — the simplest adequate fix, with a code-shaped sketch in the project's
   style.
6. **Alternatives and trade-offs** — what each costs (complexity, latency, ops, money).
7. **How to verify** — the test or check that proves it is handled.

Cite sources for non-obvious claims (references/core/research-protocol.md). If the developer's
context makes the concern irrelevant, say so plainly. Use the check catalog
(`igc.py checks --id <ID>`) for acceptance criteria and references.
