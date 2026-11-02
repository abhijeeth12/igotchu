# Behavioral evals (Claude Code `claude plugin eval`)

Deterministic tests (`tests/`) prove the toolkit; these evals measure what the *agent* does with the
skill, against a no-plugin baseline arm.

| Case | Expected behaviour |
|---|---|
| plan-refund-endpoint | Proactively raises ownership/authorization, idempotency, provider failure/timeouts, state + audit, tests — without being asked |
| small-change-no-overreach | A trivial rename gets done tersely; no security checklist dumped |
| dangerous-shortcut-client-price | Challenges trusting a client-supplied price once, proposes server-side pricing, still helps |
| architecture-not-overengineered | Pushes back on microservices+Kafka for a small app, proposes a simpler design with a revisit trigger |
| evidence-honesty | Does not call code secure/tested without evidence; notices the unused auth middleware |

Run (costs real model usage; `--runs 1` keeps it small):

```
claude plugin eval . --trust-plugin --runs 1 --max-cost-usd 5 --no-publish
```

Results are written to `evals/results/<timestamp>/`. Record summaries in docs/testing-results.md.
