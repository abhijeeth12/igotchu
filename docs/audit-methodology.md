# Audit methodology and evidence model

The normative rules live in the skill (`skills/igotchu/references/core/evidence-model.md`
and `references/workflows/audit.md`) and are enforced by `scripts/igc/verify.py`. This page explains
them for humans.

## Three evidence categories

| Part | Evidence | Status in this release |
|---|---|---|
| A: repository/config | source, config, manifests, lockfiles, migrations, tests, CI, git history, local commands | **Implemented**: 175 checks; 110 backed by deterministic detectors (35 detector families), the rest agent-guided with explicit acceptance criteria |
| B: runtime | running app / test environment | **Designed + partly implemented**: 9 checks; `probe auth` (unauthenticated GET against the route inventory) and `probe headers`; any other runtime evidence (integration test output, load tests, migration rehearsals) is recorded with `--evidence-kind runtime` |
| C: external/operational | backups/restores, alerting, rollback drills, on-call, DR, cloud posture, cost | **Designed**: 14 checks with evidence requirements; recorded with `--evidence-kind user` (artifact id + description, date, who); BLOCKED until supplied |

## Lifecycle per check

1. **Applicability** — from discovery signals: any strong signal → applies; only weak (declared-only
   dependency, env-var name) → uncertain; none → not applicable *with the list of indicators searched*.
   Detectors can refine (e.g. "no Kubernetes workload manifests found").
2. **Evidence collection** — detector findings (file:line, redacted excerpt, confidence), positive
   observations, scope statement; agent evidence via `record` (excerpt and file hash captured by code).
3. **Evaluation against acceptance criteria** — each check states its criterion.
4. **Provisional disposition** — by detector (`by: script`), probe, or agent.
5. **Independent verification** — deterministic rules (`verify`) + a reviewer who did not make the claim
   (`igc-verifier` subagent or a fresh session) using `challenge.md` (claims and refs, reasoning omitted).
6. **Final disposition** — computed by `verify`; never narrated.

## Rules enforced by `verify`

| Rule | Effect |
|---|---|
| Evidence reference must exist; line within file; excerpt still present if file changed | otherwise evidence rejected as stale/invalid |
| ISSUE evidence pointing only to unimported example/demo files | excluded from issue evidence; downgrades to UNVERIFIED if nothing remains |
| PASS needs evidence of its Part's kind (A: file/detector/command · B: runtime/command · C: user) | else UNVERIFIED |
| PASS contradicted by undismissed medium/high detector finding | → ISSUE FOUND |
| PASS with undismissed low-confidence findings | → UNVERIFIED |
| Hard depth: agent PASS on mandatory blocker/major check without independent verification | → UNVERIFIED |
| N/A needs reasoning + evidence; signal-based N/A on mandatory blocker/major `confirm` checks needs agent investigation | else UNVERIFIED |
| Uncertain applicability | never PASS/ISSUE; UNVERIFIED with suspected result |
| Low-confidence detector ISSUE not confirmed by agent/verifier | → UNVERIFIED, keeps *suspected severity* |
| Lowering a catalog blocker without `--severity-rationale` | flagged |
| Accepted risk | issue stays ISSUE FOUND with `accepted_risk`; blockers only effective with `release_override`; expired acceptances ignored |
| Secret-shaped strings anywhere in the ledger | redacted, logged |
| HEAD moved since audit | stale-commit warning |

## Disposition (no score)

1. **NOT READY** — a confirmed blocker without an explicit release override.
2. **READINESS NOT ESTABLISHED** — no confirmed blockers, but a suspected blocker or a mandatory
   blocker-severity check is UNVERIFIED/BLOCKED (e.g. backups never restore-tested).
3. **CONDITIONALLY READY** — unaccepted majors, or mandatory major checks UNVERIFIED/BLOCKED.
4. **READY WITHIN AUDITED SCOPE** — none of the above; scope is printed with the report.

Severity (impact if real) and confidence (strength of evidence) are separate fields everywhere.

## Report contents

Disposition and its rules, readiness-by-dimension matrix (Critical Issues, High-Impact Issues, Improvements Available, Partially Verified, Unverified / Blocked, Strong (Part A), Strong) with root-cause deduplication and explicit notation for all-N/A dimensions (such as private `noindex_app` dashboards), state x severity summary, confirmed genuine issues (blocker/major or `--kind issue`, with synthesized practical impact stripped of internal audit debate prefixes, surviving evidence excerpts, recommendations, and accepted-risk status), production-readiness improvements, optional recommendations, unverified requirements (with suspected severity), blocked checks with what is needed (Part B/C deferred items), N/A decisions with what was searched and who decided, passes with scope and "not independently verified" flags, technology profile and convention conflicts, detector coverage (ran / blocked / error, scope), verification log, next actions, and limitations.

## Audit-only guarantee

Audit commands write only to the output directory. `tests/test_evidence_model.py::ReadOnly` hashes
the target tree (including a git repository) before and after audit/verify/report.
