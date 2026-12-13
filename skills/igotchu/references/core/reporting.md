# Reporting standards

Concise and actionable. The reader should know what to do next within 30 seconds.

## Single significant concern

**Finding:** Missing idempotency protection in payment creation.
**Why it matters:** Client retries and double-submits can create duplicate charges.
**Evidence:** `src/services/payments.js:6` calls `paymentIntents.create` without `idempotencyKey`;
`POST /orders` (`src/routes/orders.js:15`) retries on network errors in the client.
**Risk:** Major (blocker if retries are confirmed in production) · confidence high.
**Recommendation:** Derive an idempotency key from the order id; persist order→intent mapping with a
unique constraint; return the existing intent on repeat.
**Verify:** Test repeated and concurrent `POST /orders` for one order → one intent; simulate a timeout
then retry.

## Review output

```
Review: <scope> — risk <tier> (<n> files)
Blocker/Major/Minor findings (ordered), each:
  [SEV · confidence] file:line — problem → impact → fix → verify
Tests: <commands run and results>; not run: <why>
Not checked: <areas outside scope or needing runtime evidence>
```
No findings: "No issues found in <scope>; checked <what>; ran <commands>."

## Plan output

See workflows/plan.md template. Requirements table only lists rows that matter.

## Audit output

`igc.py report` renders the full report. When summarizing in chat: disposition + one-line why,
blockers, top majors, suspected blockers, what Part B/C evidence is needed, report path.
Never present a single readiness score; never let a summary hide an unresolved blocker; label
"not independently verified" passes.

## Verification statements

Write exactly what happened: "Ran `pytest -q`: 112 passed, 3 skipped (integration tests need
DATABASE_URL)". Not: "Tests pass." If you did not run something, say so and why.
