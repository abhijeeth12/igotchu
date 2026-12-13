# Evidence model

## Claim types (use in every mode)

| Label | Meaning | Example |
|---|---|---|
| Verified | You executed it or read the decisive code/output in this session | "`pnpm test` passed: 48 tests, 0 skipped" |
| Observed | Present in code/config, effect not executed | "`helmet()` applied at server.ts:12" |
| Recommendation | What should be done | "Add an idempotency key derived from order id" |
| Assumption | Believed, not established; with its implication | "Assuming single-region; if not, sessions need shared storage" |
| Open question | Needs someone else's answer | "Who may issue refunds?" |
| Needs verification | Plausible risk awaiting evidence | "Gateway may rate-limit; confirm config" |

## Evidence categories

- **A — repository/configuration:** source, config, manifests, lockfiles, migrations, tests, CI
  definitions, git history, local command output (lint, type check, tests run locally).
- **B — runtime/application:** behaviour of a running instance or test environment: probes, integration
  and e2e results, query plans on realistic data, load tests, migration rehearsals.
- **C — external/operational:** facts outside the repository: backup restores, alert routing, on-call,
  DR tests, cloud posture, deployment records, incident process. Supplied by people, with provenance.

A PASS must be supported by evidence of its own category (`igc.py verify` enforces: A ← file/detector/
command, B ← runtime/command, C ← user-supplied).

## Audit states

| State | Rule |
|---|---|
| PASS | Evidence satisfies the check's explicit acceptance criterion within stated scope. |
| ISSUE FOUND | Evidence supports a problem. Carries severity and confidence. |
| UNVERIFIED | Evidence insufficient either way. Not a pass. May carry a suspected severity. |
| NOT APPLICABLE | Investigated and shown not to apply; reasoning + what was searched recorded. |
| BLOCKED | A prerequisite (tool, environment, access, user evidence) is unavailable. Not a pass. |

**Strict PASS.** Never from: file existence, dependency presence, documentation claims, a passing unit
test standing in for integration behaviour, config that might be overridden at runtime, or "no matches"
when the detector's scope does not cover the criterion.
**Strict N/A.** Never because something "isn't visible". Look for alternative implementations
(raw HTTP calls instead of an SDK, auth at a gateway, jobs via cron), indirect dependencies and
external services. If applicability cannot be established → UNVERIFIED. Signal-based N/A on mandatory
blocker/major checks marked `na_policy: confirm` requires explicit agent confirmation.
**Uncertain applicability** (only weak signals, e.g. dependency declared, no usage) → UNVERIFIED with the
detector's would-be result noted; never PASS.

## Severity × confidence

Severity = impact if real: blocker (prevents release), major (serious security/correctness/reliability/
data impact), minor, info. Confidence = strength of evidence: high (decisive), medium (likely, not fully
traced), low (pattern match/suspicion). Keep them separate; an uncertain blocker is a *suspected
blocker*, shown prominently, not promoted to confirmed and not hidden.

## Independent verification

Final verification challenges conclusions using a different method or a different reviewer:
re-derive from the acceptance criterion and source rather than re-reading the original reasoning; look
for contradicting evidence; confirm the evidence is current (`verify` rejects stale excerpts); confirm
N/A is justified and severity fits the context. `challenge.md` deliberately omits original reasoning.

## Traceability

Every finding traces to file:line (with captured excerpt and file hash), command output, test results,
research references (URL + date), or user-supplied evidence (artifact id + description). Raw evidence
(excerpt) is stored separately from interpretation (reasoning).

## Extending the catalog

Add checks to `checks/<domain>.json` following `schemas/check.schema.json`: stable new ID (never reuse),
applicability signals (add new signals to discovery with search indicators), A/B/C category, acceptance
criterion, severity, references, limitations, status. Detector-backed checks need a registered
detector in `scripts/igc/detectors.py` and a fixture-based test. `igc.py validate --catalog` enforces
schema, method/category consistency and detector existence.
