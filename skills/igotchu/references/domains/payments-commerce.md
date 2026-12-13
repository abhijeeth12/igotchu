# Payments and commerce engineering

Money movement, orders, subscriptions, refunds and inventory — flows where a duplicate, a lost event or a rounding error is a financial incident, not a bug report.

## When this applies

- Discovery signal `payments` is **strong**: a payment SDK is imported (Stripe, Razorpay, PayPal, Braintree, Adyen, Square, Paddle, Mollie, Lemon Squeezy) or provider API hosts are called directly.
- Order/checkout/invoice/subscription/wallet/ledger models in the schema; webhook handlers for payment events.
- Also applies to non-card money: credits, wallets, payouts, marketplace splits, usage billing.
- Does NOT apply when the SDK is only declared or only an env var name exists (weak) — confirm with the developer before applying.

## Commonly overlooked — by task

### Create a payment / checkout
- Amount, currency and line items computed server-side from the catalog/order, never from the request. [PAY-AMOUNT-001]
- Idempotency key derived from a stable business id (order id + attempt), reused on retry — not a fresh UUID per call. [PAY-IDEMP-001]
- Order created in `pending` before calling the provider; fulfilment only on verified success. [PAY-STATE-001]
- Double-click / client retry: one order, one intent. [BE-IDEMP-001]
- Provider timeout = **unknown outcome**: do not mark failed; reconcile by querying the provider. [PAY-RECON-001]
- No card numbers/CVV in your forms, logs, or DB — use hosted fields/elements. [PAY-SEC-001, OPS-LOG-002]
- Who can pay for whose order? Ownership check on order id. [BE-AUTHZ-001]

### Payment webhook handler
- Verify signature over the raw body with the endpoint secret. [BE-WEBHOOK-001]
- Dedupe by event id (persisted); reprocessing is a no-op. [BE-WEBHOOK-002]
- Events arrive out of order and late: transitions guarded (`succeeded` must not be overwritten by a late `processing`). [PAY-STATE-001]
- Fetch the object from the provider if the payload might be stale or partial.
- Respond 2xx quickly; heavy work async. Handle the event types you rely on explicitly; log and ignore the rest.

### Refund / cancellation
- Privileged: who may refund, up to what amount? Ask — it is a business policy. [PAY-REFUND-001, BE-AUTHZ-002]
- Refund ≤ captured − already refunded; idempotent; audited (actor, reason, amount). [PAY-REFUND-001, SEC-AUDIT-001]
- Partial refunds, refunds after dispute, cancellation before capture vs after.
- Restock inventory/credits consistently with the refund state.

### Subscriptions / recurring billing
- Source of truth is provider events; local status derived and reconciled. [PAY-STATE-001, PAY-RECON-001]
- Proration, trials, failed renewals (dunning), grace periods, plan downgrades — product decisions; ask.
- Entitlement checks read local state that is kept in sync; define behaviour while sync lags.

### Inventory / limited stock / seats
- Atomic reservation or conditional decrement (`UPDATE … SET stock = stock - 1 WHERE stock > 0`). [PAY-INV-001, BE-CONC-001]
- Reservation expiry and release on payment failure/abandonment.
- Oversell policy decided by the business (block vs backorder).

### Prices, tax, currency
- Integer minor units or DECIMAL; never float in schema or arithmetic. [PAY-MONEY-001, DATA-SCHEMA-002]
- Currency stored with every amount; zero-decimal and three-decimal currencies; rounding rule explicit and applied once.
- Tax/discount computation order documented; totals recomputed server-side.

### Payouts / marketplace / wallets
- Double-entry ledger (debits = credits) for balances rather than a mutable balance column alone.
- Balance changes atomic and append-only; no negative balances unless policy allows. [BE-CONC-001, DATA-SCHEMA-001]
- Payout idempotency and reconciliation against provider transfers. [PAY-IDEMP-001, PAY-RECON-001]

### Testing payment flows
- Decline, duplicate request, duplicate webhook, out-of-order webhook, timeout/unknown, partial refund. [PAY-TEST-001, TEST-004]

## Standards

**Mandatory**
- Server-side amounts. [PAY-AMOUNT-001]
- Idempotency keys on every money-moving provider call. [PAY-IDEMP-001]
- Persisted payment state machine; fulfilment only on verified success. [PAY-STATE-001]
- Webhook signature verification and event dedupe. [BE-WEBHOOK-001, BE-WEBHOOK-002]
- Exact money types. [PAY-MONEY-001, DATA-SCHEMA-002]
- No raw card data (keeps PCI scope minimal, typically SAQ A/A-EP). [PAY-SEC-001]
- Failure-path tests. [PAY-TEST-001]
- No payment secrets in code or client bundles. [SEC-SECRETS-001, SEC-SECRETS-004]

**Conditionally mandatory**
- Refunds authorized, bounded, idempotent, audited — when refunds exist. [PAY-REFUND-001]
- Atomic inventory reservation — when stock/seats are limited. [PAY-INV-001]
- Audit trail for money-affecting admin actions. [SEC-AUDIT-001]

**Strongly recommended**
- Scheduled reconciliation job and handling of "unknown" outcomes. [PAY-RECON-001]
- Alerting on webhook failures, reconciliation mismatches and payment error rate. [OPS-ALERT-001]
- Rate limiting on checkout and card-testing-prone endpoints. [SEC-RATE-001]

**Optional / later**
- Independent security testing before launch for high volume. [SEC-PENTEST-001]
- Full double-entry ledger — required once you hold balances/payouts; optional for pure card checkout.

## Decisions and trade-offs

- **Provider-hosted checkout vs embedded elements vs raw API.** Default: hosted checkout or provider elements (smallest PCI scope, SCA handled). Custom UI with elements when branding requires; never raw card fields unless PCI DSS Level 1 is planned.
- **Webhooks vs polling as source of truth.** Default: webhooks + periodic reconciliation. Polling alone adds latency and rate-limit pressure; webhooks alone miss events.
- **Integer minor units vs DECIMAL.** Default: integer minor units with an ISO currency column. DECIMAL when sub-minor-unit precision (FX, usage pricing) is needed; still round once at charge time.
- **Mutable balance vs ledger.** Default: append-only ledger entries with a derived/cached balance when money is held. A single balance column is acceptable only for non-withdrawable credits with atomic updates.
- **Synchronous fulfilment vs event-driven.** Default: fulfil on the verified webhook, show "processing" UX meanwhile. Synchronous fulfilment on client redirect is unsafe (redirect can be forged or lost).

## Don't overengineer

- No custom payment orchestration/multi-provider routing until a second provider is a business requirement.
- No in-house fraud scoring before using the provider's (Radar, etc.).
- No saga framework for a single provider call — a state machine + outbox + reconciliation suffices.
- No ledger microservice; a ledger table with constraints in the main DB is enough until scale proves otherwise.

## How to verify

- Same create request twice and 10 in parallel → one order, one provider intent (inspect provider test dashboard/logs).
- Tampered amount in request body → charged amount unchanged.
- Webhook with bad signature → 400, no state change; same event twice → one transition; `succeeded` then late `processing` → stays succeeded.
- Provider stub times out → order stays pending/unknown; reconciliation resolves it.
- Refund over captured amount rejected; refund by non-privileged user 403; refund retried → one refund.
- Concurrent purchase of last item → exactly one succeeds.
- `igc.py audit --focus payments` and `igc.py triage` on payment changes surface PAY-* and BE-WEBHOOK-* findings.

## References

- https://docs.stripe.com/api/idempotent_requests
- https://docs.stripe.com/webhooks#verify-events
- https://docs.stripe.com/webhooks#handle-duplicate-events
- https://docs.stripe.com/payments/paymentintents/lifecycle
- https://docs.stripe.com/currencies
- https://docs.stripe.com/refunds
- https://docs.stripe.com/reports/payout-reconciliation
- https://docs.stripe.com/testing
- https://www.pcisecuritystandards.org/
- https://www.postgresql.org/docs/current/explicit-locking.html
- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
