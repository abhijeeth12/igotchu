# Workflow: plan — assess a feature or task before implementation

Goal: before code is written, surface the requirements nobody stated, decide what belongs in this
change, and agree how it will be verified. Output is a short plan, not an essay.

## Steps

1. **Restate the task** in one or two sentences and name what is changing: modules/services, public
   contracts (API, events, DB schema, UI routes), data read or written, trust boundaries crossed.
2. **Rate risk** (core/risk-model.md). Low → skip to step 6 with a 3-line plan.
3. **Load context & local RAG**: PROFILE/BASELINE, relevant decisions, only the domain files for touched areas, and run `python3 SKILL_DIR/scripts/igc.py kb-retrieve <repo> --focus <domain|all> --query "<task keywords>"` to pull matching pattern cards, framework guides, and dated standards timelines before designing. Skim existing code paths you will extend so the plan fits the current architecture.
4. **Find what is missing.** From each domain file's "Commonly overlooked — by task", keep only items
   that apply here. Typical high-yield questions:
   - Who may do this, to which objects? (authn, function- and object-level authz, tenant scoping)
   - What if it runs twice, concurrently, or partially? (idempotency, transactions, locking, retries)
   - What inputs are untrusted and how are they validated? What output encoding is needed?
   - What external calls can fail or hang? Timeouts, fallbacks, user-visible behaviour on failure.
   - Data: constraints, migration safety on existing rows, backfill, backward compatibility, indexes.
   - Operability: logs/metrics/alerts needed to know it works in production; rollback path.
   - Tests: which behaviours and failure modes prove it works.
5. **Classify each requirement** and be explicit:
   | Requirement | Why (condition) | Bucket |
   |---|---|---|
   Buckets: **in this change** · **before release** (create a tracked follow-up) · **separate task** ·
   **optional**. A blocker/major security or data-integrity item cannot be "optional" or silently
   "later"; if the developer defers it, record it as an accepted risk.
6. **Choose the simplest design** that satisfies the in-scope requirements. If you are considering new
   infrastructure (queue, cache, service, lock), justify it against workflows/architecture.md; otherwise
   use what the project already has.
7. **Questions.** Ask only what needs a business decision (retention, refund policy, who can see
   what, failure UX, availability). For everything else state the assumption you are proceeding on.
8. **Verification plan.** List the tests (happy path + named failure modes) and commands that will be
   run, plus any manual/runtime verification needed later (Part B) and who must provide it.

## Output template

```
Plan: <one line>
Risk: <tier> because <reason>
Touches: <modules / contracts / data>
Requirements: <table from step 5, only rows that matter>
Design: <3–6 bullets; existing patterns reused: file refs>
Assumptions: <bullets>   Questions: <≤3>
Verification: <tests + commands>
```

Record an ADR if the plan makes a significant, hard-to-reverse decision.
