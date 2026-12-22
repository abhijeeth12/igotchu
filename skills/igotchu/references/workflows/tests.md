# Workflow: tests — identify missing tests and test important behaviour

Goal: tests that would fail if the important behaviour broke — not coverage inflation.

## Steps

1. **Learn the existing test setup & risk patterns.** From discovery/profile: frameworks, test command, where tests live, fixtures/factories, how the DB/HTTP/time are handled, plus `igc.py kb-retrieve <repo> --focus all --query "testing negative failure paths"` for stack-specific race/webhook/auth failure scenarios. Match it and do not introduce a second framework.
2. **List the behaviours that matter** for the target (feature, module or critical journey from
   PROFILE.md). For each, the failure modes (references/topics/testing.md §Failure-mode matrix):
   invalid/missing input, boundaries, unauthenticated, wrong user/tenant (authz), duplicates/retries,
   concurrency, dependency timeout/failure, partial failure/rollback, backward compatibility.
3. **Map existing tests** to that list (read test names *and* assertions; a test with no meaningful
   assertion covers nothing). Produce a gap table: behaviour × failure mode → covered / missing / weak.
4. **Choose the cheapest test level that gives confidence**: unit for pure logic; integration for DB
   constraints, transactions, queries and auth middleware; contract tests for cross-service/API
   compatibility; e2e only for a few critical journeys; property-based tests for parsers/money/
   invariants; evals for AI behaviour. Avoid mocking the thing under test (e.g. mocking the DB in a
   test of a uniqueness guarantee proves nothing).
5. **Write or propose tests** (write only if asked or in Guardian mode as part of a change). Name tests
   after behaviour ("rejects refund by non-owner"), assert outcomes and side effects, keep them
   deterministic (fixed clock, seeded data, no real network).
6. **Run them** with the project's command. Report: written / executed / passed / failed / skipped /
   not runnable (and why). A test that has not run is not evidence.
