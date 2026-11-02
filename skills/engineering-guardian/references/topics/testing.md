# Testing and verification engineering

Tests exist to make changes safe. Select test types by architecture, risk and failure consequences —
not by a checklist.

## Choose the level

| Level | Best for | Watch out |
|---|---|---|
| Unit | Pure logic, calculations (money, dates), parsers, state machines | Over-mocking; asserting implementation details |
| Integration | DB constraints/transactions/queries, auth middleware, repositories, external clients against fakes | Shared mutable test DB state; slow suites — use transactions/containers |
| API / component | Request→response contracts, status codes, validation, UI component behaviour | Testing the framework instead of your code |
| Contract | Producer/consumer compatibility across services, mobile clients, public APIs | Contracts drifting from reality — run against real producers |
| End-to-end | 3–10 critical journeys (sign-up, checkout, core workflow) | Flakiness; using e2e for edge cases |
| Property-based | Invariants: money totals, serialization round-trips, permission matrices | Poor generators |
| Mutation | Measuring whether tests can fail on critical modules | Cost; use selectively |
| Performance/load | Capacity vs targets, regressions in hot paths | Unrealistic data; testing prod without authorization |
| Security | Authz matrix, injection payloads on own endpoints, dependency scans | Never against systems you don't own |
| Accessibility | axe/pa11y on rendered pages + keyboard walkthrough | Tools find only a subset |
| AI/ML evaluation | Prompt/model regression on representative + adversarial sets | Asserting exact strings from non-deterministic output |
| Migration | Up/down on copies of realistic data; app compatibility before/after | Empty-DB-only migration tests |

## Failure-mode matrix (for each critical behaviour, consider)

Happy path · invalid input · missing input · boundaries (0, max, empty, unicode) · unauthenticated ·
wrong user/tenant (authorization) · duplicate request / retry · concurrent requests · dependency
timeout / error / malformed response · partial failure and rollback · ordering (out-of-order events) ·
backward compatibility (old client, old data) · resource limits (large payloads, many items).

## Quality rules

- Name tests by behaviour; one reason to fail per test; assert outcomes *and* side effects (row
  written once, email queued once, no charge on failure).
- Deterministic: fixed clock, seeded randomness, no real network; isolate state per test.
- Do not mock what you are testing; prefer real DB in integration tests (containers/transactions) for
  data-integrity guarantees.
- Coverage is a smell detector, not a goal; 100 % coverage with no failure-path assertions is weak.
- A test file is not evidence; an executed, passing run is. Report: written / executed / passed /
  failed / skipped / unavailable / behaviour not covered.

## Verify after meaningful changes

Run the project's formatter check, linter, type checker, build and the relevant tests (commands from
discovery/profile). If something cannot run (missing services, credentials), say exactly what and
why, and what risk remains. Never claim success from partial output.
