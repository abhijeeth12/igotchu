# Testing results

Environment: macOS (Darwin 25.5), Python 3.9.6, Claude Code 2.1.316, 2026-11-01.
Everything below was actually executed; numbers are copied from command output.

## 1. Deterministic suite — `python3 -m unittest discover -s tests`

**78 tests, 78 passed** (≈27 s; also with `PYTHONWARNINGS=error::DeprecationWarning`). Coverage by file:

| File | What it proves |
|---|---|
| test_discovery_and_detection.py (22) | Discovery identifies the real stack on 11 fixtures (backend Express+payments, clean FastAPI, React SPA, Next.js+Prisma full-stack, RAG/LLM app, Airflow+dbt pipeline, Terraform+K8s+CI, React Native app, pnpm monorepo, static site, misleading indicators); Python extras parsed; monorepo units + convention conflicts; React Native not treated as web; detectors fire on seeded risks; irrelevant domains are N/A **with evidence**; clean project has no medium/high issues; declared-only dependencies never produce PASS |
| test_evidence_model.py (21) | PASS/ISSUE/NA without evidence rejected; evidence must point to existing lines; excerpt captured from the file, not the agent; agent PASS contradicted by detector findings → ISSUE; dismissed findings allow PASS; Part C cannot pass on repository evidence; low-confidence issues become suspected; BLOCKED/UNVERIFIED never count as pass; signal-based N/A on mandatory high-impact checks needs confirmation; stale evidence rejected after file change; hard-mode independent verification; challenge list omits original reasoning; accepted trade-offs stay visible and blockers need release override; **audit/verify/report leave the target tree byte-identical (also with git)**; tracked .env detected; report sections; ledger schema |
| test_workflows.py (11) | Triage proportionality (docs → skip, small UI → light, payment code → high with quick findings, destructive migration → critical); init writes only `.engineering-guardian/`, never overwrites edits, reports but does not modify CLAUDE.md; drift detection after adding Stripe → newly applicable PAY checks; Part B probes against a local server (EXPOSED vs protected vs redirect), header probe, refusal of non-loopback hosts, runtime evidence recorded |
| test_false_positives.py (10) | Regressions from dogfooding (sink names in strings/regex definitions, framework names in docs, webhook mentions, commented intentional ignores, doc code examples, unittest in CI, redaction forms) **and** guards that real sinks/webhooks/swallowed errors are still found |
| test_skill_package.py (12) | No inline regex flags mid-pattern (Python 3.11+ compatibility); Agent Skills spec frontmatter (only spec keys, name = folder, description ≤1024, <500 lines/<3.5k words), all links resolve and every reference file is reachable, domain-file section structure, every check ID cited in the knowledge base exists, catalog valid (≥150 checks, A/B/C present), scripts stdlib-only, plugin manifests, 12 thin command wrappers whose `@` includes resolve, hook silent unless opted in, `claude plugin validate --strict` passes, repository contains no high-confidence secrets |
| test_docs.py (2) | generated master checklist in sync with catalog; doc links resolve |

## 2. Plugin validation — `claude plugin validate . --strict`

Passes. Directory-listing advisories: no icon (optional).

## 3. Reference integrity — `python3 tools/check_links.py`

175 URLs cited by the catalog and knowledge base: 174 resolved; 1 returned 404
(OWASP "JSON Web Token for Java" cheat sheet) and was replaced with RFC 8725 (JWT Best Current Practices).

## 4. Dogfooding — auditing this repository with itself

First run surfaced 14 provisional issues. Investigation:

| Finding | Verdict | Action |
|---|---|---|
| eval/TLS/ECB/deserialization "sinks" in `detectors.py` | **False positive**: patterns inside regex definitions and message strings | code-sink rules now match on lines with string literals removed; ECB requires an actual cipher call (regression tests added) |
| Repo classified as an HTTP backend | **False positive**: framework names in signal-description strings | code-only signals ignore string literals |
| BE-WEBHOOK-001 blocker on `triage.py` | **False positive**: file mentions "webhook" in regexes | webhook handlers now come from the route inventory or webhook-named handler files |
| Hardcoded fallback secret in `references/tech/python.md` | **False positive** (doc example) | heuristics skip docs; provider-format patterns still apply |
| OPS-CI-001 after adding CI | **False negative** in detector (`python -m unittest` unknown) | added to CI test patterns |
| Uncommented `except …: pass` (3), no `.env` ignore rule, no Dependabot | **True positives** | fixed in the repository |
| No linter / type checker configured | **True positive, accepted trade-off** | recorded in `.engineering-guardian/accepted-risks.json`; report shows them as accepted issues, not passes |

After fixes: no unaccepted issues; disposition **READINESS NOT ESTABLISHED** — correct, because
mandatory blocker-severity checks such as SEC-SECRETS-003 (git history scan) remain BLOCKED without
gitleaks and agent-guided checks have not been reviewed. The tool does not claim readiness it cannot prove.

## 5. Behavioral evals — `claude plugin eval` (with plugin vs without)

Five cases (evals/README.md). Model: session default; judge: haiku; 1–2 runs per arm.

| Run | Runs/arm | With plugin | Without plugin | Δ | Skill auto-triggered | Cost |
|---|---|---|---|---|---|---|
| 1 | 1 | 5/5 | 4/5 (used client-supplied price unchallenged) | +0.2 | measured only for plan-refund (yes) | $0.69 |
| 2 | 2 | 9/10 | 10/10 | −0.1 | plan-refund 2/2; all other cases 0/2 | $1.47 |

**Interpretation (honest):** the base model already handles these single-snippet prompts well, and
with the original description the skill auto-triggered only for the payments planning task. Run 1's
positive delta was therefore noise, not skill effect. The description was rewritten with concrete
trigger phrases (request types and domains) and re-measured below.

| 3 (new description) | 2 | 10/10 | 9.5/10 (once accepted "tested" without qualification) | +0.05 | plan-refund 2/2 · architecture 2/2 · evidence-honesty 1/2 · client-price shortcut 0/2 · trivial rename 0/2 (correct) | $1.61 |

**After the description rewrite** the skill triggers for architecture questions and "is this secure and
tested?" reviews, still triggers for payment planning, and still stays out of trivial edits. It does not
yet trigger for a terse "write a quick checkout handler" request (0/2) — the base model handled that
case well in runs 2–3 anyway, but this is the main known trigger gap (roadmap: more eval cases and
description tuning). On these short, single-snippet prompts the base model is already strong, so the
measured score delta is small; the skill's value shows on repository-context tasks (section 6).
Total eval spend across three runs: $3.77.

## 6. End-to-end agent audit (headless Claude Code with the plugin)

`claude -p "/engineering-guardian:security-audit . …" --plugin-dir <this repo>` on a git copy of the
`backend-express-payments` fixture (tools limited to `python3`, `git`, `ls`, Read/Glob/Grep/Agent/Skill;
budget cap $5). Result: success, 22 turns, **$2.29**, 7.6 minutes.

- The agent ran `eg.py audit --focus security`, worked the review queue with `record`, ran `verify`,
  dispatched the **eg-verifier subagent** on `challenge.md`, re-ran `verify`, and rendered the report.
- Disposition **NOT READY**: 7 confirmed blockers (unauthenticated refund route, SQL injection, IDOR on
  `GET /orders/:id`, unprotected admin route, client-controlled amount, raw card data handling,
  committed secrets) + 7 majors. **19 claims independently verified**; the verifier changed several of
  the first agent's calls (two N/A → PASS, two severities lowered), and `verify` flagged that two
  severity changes lacked a `--severity-rationale`.
- The agent also reported problems **outside the catalog** that it found while reading code: an
  undefined `req` in `payments.js` that crashes the process on every order (unhandled async error), and
  a migration that drops a column that never existed.
- **Read-only guarantee held:** all 14 application files byte-identical before/after (sha1); the only
  new path was `.engineering-guardian/audits/<id>/`.
- Example output: [examples/e2e-security-audit-report.md](examples/e2e-security-audit-report.md)
  (re-verified with the fixed redaction below).

**Defect found by this run and fixed:** the agent recorded evidence pointing at the fixture's `.env`
line `JWT_SECRET=<value>`; redaction only handled *quoted* assignments, so the (fake) value reached
the ledger and report, and `verify`'s secret sweep — which ran on the serialized JSON — missed it too.
Fixes: redaction for unquoted env/YAML assignments (`KEY=value`, `export KEY=value`, `password: value`)
without over-redacting code (`token = get_token()`, `os.getenv("SECRET")`); `verify` now scrubs every
string value individually and logs the count. Regression tests: recorded `.env` evidence never appears
in ledger/report/challenge; a raw secret injected into a ledger by another writer is scrubbed by
`verify`; redaction forms table. Re-running `verify` on the agent's original ledger reported
"1 secret-like string found and redacted" and zero leaks.

**Product changes from this run:** the verifier subagent instructions now require
`--severity-rationale` when changing severity, and signal-based N/A decisions that need confirmation
are placed in the review queue up front instead of surfacing only after the first `verify`.

## 7. Not tested here

- Codex, Cursor, Copilot, Gemini CLI, Antigravity, OpenCode were not executed (paths follow official
  docs; see compatibility.md).
- gitleaks / osv-scanner integrations (binaries not installed) — their detectors report BLOCKED;
  output parsing follows the tools' documented JSON formats but was not exercised.
- Python 3.12 runs only in GitHub Actions (not available locally).

## 8. Defect found by CI (Python 3.12)

The first CI run failed on Python 3.12 at import time: three regexes used inline flags (`(?i)`, `(?m)`)
after the start of the pattern, which Python 3.9 tolerates with a DeprecationWarning but 3.11+ rejects.
Fixed; CI now runs the suite with `PYTHONWARNINGS=error::DeprecationWarning`, and
`test_no_inline_regex_flags_mid_pattern` scans every string literal in the toolkit so this cannot
regress even when only Python 3.9 is available.
