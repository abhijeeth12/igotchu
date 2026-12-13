# Engineering Baseline

> What good engineering means for THIS project, and what every developer and coding agent must
> consistently consider. Generated 2026-10-31T20:22:03+00:00 from the check catalog and repository evidence;
> the agent and developer refine it. Material changes are recorded as ADRs in `decisions/`.
> Check definitions: `igc.py checks --id <ID>` (acceptance criteria, evidence, references).

## 1. Project-specific implementation standards

Fill each applicable area with concrete, repo-specific rules (cite the file that shows the pattern).
Delete areas that do not apply. Prefer "follow `src/x.ts` pattern" over generic advice.

- Architecture & module boundaries: the core skill folder must be self-contained (per-skill installers copy only it); host-specific files live outside it. Detectors live in `scripts/igc/detectors.py`, registered with `@detector`.
- Naming & organization (observed convention): Python snake_case modules; check IDs `<PREFIX>-<AREA>-NNN`, never reused.
- Input validation & DTO boundaries: everything read from a target repo is untrusted; never execute target code except via explicit `--run-tests`.
- Authentication & authorization: n/a (local CLI). `probe` must refuse non-loopback hosts without `--allow-host`.
- Data access & transactions: ledger writes are atomic (`write_json` via temp file + rename).
- Error handling & API error contract: a failing detector reports `status: error`, never a pass; intentional ignores carry a comment.
- Logging & observability: no secrets in any output; excerpts pass through `redact()`.
- Configuration & secrets: no secrets in the repo; fixtures use `{{FAKE_*}}` placeholders materialized at test time.
- Testing expectations: every detector change adds a positive and a negative fixture/test; every new check validates (`igc.py validate --catalog`) and regenerates docs/checklist.md; FP fixes add regression tests.
- Performance budgets / limits: files >1 MB are skipped; hook must stay fast (lazy imports) and silent unless opted in.
- Deployment & migration rules: Python 3.9 stdlib only; ledger `schema_version` bumps on breaking changes.
- Documentation expectations: claims about host compatibility only when executed (docs/compatibility.md).

## 2. Applicable checks by requirement level

### Mandatory

| Check | Severity at stake | Part | Status |
|---|---|---|---|
| BE-WEBHOOK-001 Inbound webhooks verify signatures | blocker | A | implemented |
| BE-WEBHOOK-002 Webhook processing handles replays, duplicates and ordering | major | A | agent-guided |
| OPS-CI-001 CI runs automated checks on every change | major | A | implemented |
| OPS-LOG-002 Logs do not contain secrets or sensitive personal data | major | A | implemented |
| SEC-SECRETS-001 No hardcoded secrets in tracked files | blocker | A | implemented |
| SEC-SECRETS-002 Environment files are not committed and are git-ignored | major | A | implemented |
| SEC-INJ-002 No OS command injection | blocker | A | implemented |
| SEC-INJ-003 No dynamic code evaluation of untrusted data | blocker | A | implemented |
| SEC-DESER-001 No unsafe deserialization | blocker | A | implemented |
| SEC-TLS-001 TLS certificate verification is not disabled | major | A | implemented |
| SEC-CRYPTO-001 Security tokens use a CSPRNG and modern primitives | major | A | implemented |
| SC-DEP-001 Lockfiles are committed for every package manager | major | A | implemented |
| SC-DEP-002 No dependencies with known vulnerabilities in affected, used ranges | major | A | implemented |
| SC-CI-002 No pull_request_target workflow checks out untrusted code | blocker | A | implemented |
| SC-CI-004 No script injection from untrusted event fields | major | A | implemented |
| UNI-ERR-001 Errors are not silently swallowed | minor | A | implemented |
| UNI-VAL-001 Inputs are validated at trust boundaries | major | A | agent-guided |
| TEST-001 Automated tests exist | major | A | implemented |
| TEST-003 Tests were executed and pass | major | A | implemented |
| TEST-004 Critical paths have failure-mode tests | major | A | agent-guided |

### Conditionally mandatory

_None._

### Strongly recommended

| Check | Severity at stake | Part | Status |
|---|---|---|---|
| SEC-SECRETS-003 Git history is free of secrets | major | A | implemented |
| SC-DEP-003 Dependency versions are not floating or unpinned | minor | A | implemented |
| SC-DEP-004 Automated dependency update monitoring is configured | minor | A | implemented |
| SC-CI-001 Third-party CI actions are pinned to a commit SHA | minor | A | implemented |
| SC-CI-003 Workflow token permissions are least-privilege | minor | A | implemented |
| UNI-DOC-001 README explains purpose, setup, run and test | minor | A | implemented |
| UNI-LINT-001 Linting/formatting is configured | info | A | implemented |
| UNI-TYPE-001 Static type checking is enabled where the language supports it | minor | A | implemented |
| UNI-ASYNC-001 Asynchronous work is awaited or explicitly detached | minor | A | agent-guided |
| TEST-002 A single test command is defined | minor | A | implemented |

### Optional

| Check | Severity at stake | Part | Status |
|---|---|---|---|
| UNI-DEBT-001 Known debt markers are inventoried | info | A | implemented |

## 3. Applicability to confirm

Only weak indicators exist for these. Confirm with the developer, then move them into a level
above or record why they do not apply.

| Check | Severity at stake | Part | Status | Why uncertain |
|---|---|---|---|---|
| BE-PAGE-001 List queries are bounded (pagination/limits) | major | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The project queries collections. |
| BE-TXN-001 Multi-step writes are atomic | major | A | agent-guided | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: Handlers perform more than one write. |
| BE-CONC-001 Read-modify-write sequences are safe under concurrency | major | A | agent-guided | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: Counters, balances, inventory, quotas o |
| DATA-MIG-003 Schema changes are versioned and applied by tooling | major | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The project owns a relational schema. |
| DATA-SCHEMA-001 Invariants are enforced by database constraints | major | A | agent-guided | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The project owns a schema. |
| DATA-SCHEMA-002 Monetary values use exact types | major | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: Schemas store prices, amounts, balances |
| DATA-IDX-001 Foreign keys and frequent filters are indexed | minor | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: Relational schema with relations. |
| DATA-QUERY-001 No N+1 query patterns in request paths | minor | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The project queries a database. |
| DATA-POOL-001 Connection usage is pooled and bounded | major | A | agent-guided | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The service connects to a database. |
| DATA-BACKUP-001 Backups exist and restoration has been tested | blocker | C | designed | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: Production data is stored. |
| SEC-INJ-001 Database queries are parameterized | blocker | A | implemented | Only weak indicators for database (declared dependency / env name without observed usage). Confirm whether this applies: The project queries a database. |
| SEC-MT-001 Tenant isolation is enforced on every data access | blocker | A | agent-guided | Only weak indicators for multitenant (declared dependency / env name without observed usage). Confirm whether this applies: Data belongs to tenants/organization |
| SEC-MT-002 Cross-tenant access is rejected at runtime | blocker | B | designed | Only weak indicators for multitenant (declared dependency / env name without observed usage). Confirm whether this applies: Multi-tenant data. |

## 4. Future considerations

Relevant later, not justified for the current stage.

_None._

## 5. Accepted trade-offs

Recorded in `accepted-risks.json` (machine-readable, used by audits) and explained in an ADR when
significant. Accepted issues remain visible in audits; blockers need an explicit release override.
