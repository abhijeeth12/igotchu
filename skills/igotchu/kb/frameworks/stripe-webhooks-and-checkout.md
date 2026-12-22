# Stripe Payments, Webhooks & Checkout Knowledge Pack

Applies when `stripe` or payment checkout/webhook handlers are detected (`PAY-*`, `BE-WEBHOOK-001`, `BE-WEBHOOK-002`).

## High-Signal Pitfalls
1. **Webhook raw body & replay tolerance**: Verify `stripe.webhooks.constructEvent(rawBody, sig, secret)` on raw request bytes BEFORE `express.json()` parses or re-serializes JSON, enforce timestamp tolerance (default 300s, never infinite), reject fail-open env skips (`VERCEL !== '1'`), and deduplicate `event.id` in persistent storage.
2. **Async checkout fulfillment**: Never grant access solely from the `/success` redirect page. Handle BOTH `checkout.session.completed` (checking `session.payment_status !== 'unpaid'`) AND `checkout.session.async_payment_succeeded` (plus `async_payment_failed`), and track subscription lifecycle/dispute webhooks.
3. **Idempotency keys on retries**: Never generate a fresh `randomUUID()` inside the retry loop or SDK options directly; derive or persist one deterministic idempotency key per business operation (`orderId:attempt`) before retrying transient network failures.
4. **Client pricing & minor units**: Compute amounts, discounts, and currency server-side from immutable product/price records. Store money in integer minor units (`BIGINT` cents) or `NUMERIC` / `Decimal`, never IEEE-754 float/FloatField.
5. **SDK modernity & keys**: Prefer `new Stripe(...)` / `StripeClient` instances over deprecated global `stripe.api_key = ...`, use restricted keys (`rk_`) over full `sk_` where supported, and omit `payment_method_types` outside Terminal (`card_present`) flows to enable dynamic payment methods.
