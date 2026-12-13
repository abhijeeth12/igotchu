# Production readiness and operational engineering

Requirements most often postponed until after the first incident. Concepts: Google SRE (SLOs, golden
signals, cascading failures, incident management), OpenTelemetry (traces, metrics, logs — stable
signals), 12-factor (config, disposability, logs). Configuration or documentation is never proof that
monitoring or recovery works.

## By stage (scale requirements to the project's actual stage — see PROFILE.md)

| Concern | Prototype / internal | MVP with real users | Production with commitments |
|---|---|---|---|
| Config & secrets | env vars, documented | validated at startup [OPS-ENV-001/002], secret manager | rotation procedure, per-env isolation |
| Errors | logs | error tracking with alert on new errors [OPS-OBS-001] | + SLO-based alerting [OPS-ALERT-001, OPS-SLO-001] |
| Observability | structured logs | + request ids, key business metrics | + traces on critical paths [OPS-OBS-002] |
| Health | — | health endpoint [BE-HEALTH-001] | readiness checks deps; probes [INF-K8S-003] |
| Deploy | manual ok | automated from VCS [OPS-DEPLOY-001] | progressive delivery, smoke checks gate promotion [OPS-SMOKE-001] |
| Rollback | redeploy previous | documented + migration-compatible [OPS-ROLLBACK-001] | practised; instant rollback |
| Data safety | — | automated backups | restore tested on schedule [DATA-BACKUP-001], DR objectives [OPS-DR-001] |
| Ownership | the author | named owner, alert routing | on-call, runbooks, incident process [OPS-RUNBOOK-001] |
| Capacity & cost | — | limits/timeouts everywhere | load-tested peak [BE-LOAD-001], budgets [INF-COST-001] |

## Reliability mechanics

- **Timeouts** on every network call, sized below the caller's own deadline [BE-TIMEOUT-001].
- **Retries** only for idempotent operations, bounded, exponential backoff with jitter; never retry at
  every layer [BE-RETRY-001].
- **Circuit breakers / load shedding** only when a dependency's failure can exhaust your resources and
  there is a meaningful degraded mode.
- **Graceful shutdown**: stop accepting, drain in-flight work, close pools within the platform's grace
  period [BE-SHUT-001]. Workers must not lose or double-process jobs.
- **Queues**: monitor depth and age, dead-letter with alerting and replay [BE-JOB-002].
- **Resource limits** on containers and pools; bounded concurrency and payload sizes.
- **Migrations** backward compatible with the running release (expand/contract) [DATA-MIG-001].
- **External dependencies**: define behaviour when each is down (fail closed for auth/payments,
  degrade for recommendations) — a product decision; ask.

## Minimum before first real users (unless the developer accepts the risk explicitly)

1. Secrets out of the repo; config validated; debug off.
2. Error tracking + one alert on the critical journey's error rate.
3. Health endpoint and automated deploy with a known rollback.
4. Backups enabled for production data (restore test scheduled).
5. Tests for critical journeys run in CI.

## Evidence

Part A shows configuration and code. Part B (staging probes, smoke tests, load tests) shows behaviour.
Part C (alert exports, restore drill records, on-call schedule, deployment history) shows operations.
Ask for C; never infer it.
