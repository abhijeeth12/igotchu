# Testing results

Environment: Windows 11, Python 3.13.6, Node v22.18.0, PowerShell 7.6.11, WSL Ubuntu-22.04, Chrome 149.0.0.0 (2026-12-20). Historical baseline (2026-11-01): macOS Darwin 25.5, Python 3.9.6, Claude Code 2.1.316.
Everything below was actually executed; numbers reflect actual command outputs.

## 1. Deterministic suite (`python -m unittest discover -s tests`)

**246 tests across 20 test modules** (run with `PYTHONWARNINGS=error::DeprecationWarning`, zero errors, 1 environment-conditional skip when Playwright/Chromium runtime is checked). Coverage by file:

| File | What it proves |
|---|---|
| test_coverage.py (5) | Bidirectional route, migration, schema, CI, and SEO surface coverage across live discovery and persisted ledgers |
| test_dashboard.py (7) | HTML + Markdown generation, script breakout redaction, apostrophe safety, delegated DOM handlers, and `node --check` JS syntax validation |
| test_discovery_and_detection.py (27) | Stack discovery across all fixtures, monorepo unit isolation, React Native separation, detectors, and clean N/A evidence |
| test_docs.py (2) | Generated master checklist (`docs/checklist.md`) in sync with catalog; doc links resolve |
| test_evidence_model.py (27) | Evidence validation, redaction, hard-mode independent verification, accepted risks, and read-only target guarantee |
| test_export_sarif.py (7) | SARIF 2.1.0 schema/structure, effective state precedence, accepted/absorbed/downgraded/dismissed semantics, fingerprints, and metadata parity |
| test_false_positives.py (13) | Regressions preventing string/doc/comment/agent-meta/sidecar false positives while keeping real sinks active |
| test_hard_audit_evidence.py (3) | Adversarial challenge questions, 14-point attribute capture, and vague reasoning rejection |
| test_multi_domain_rag_and_detectors.py (5) | Multi-domain local RAG isolation across all 12 domains, targeted research query generation, triage KB integration, and hardened false-positive regression tests |
| test_release_hardening.py (49) | Production hardening regressions across auth, SSRF, caching, research completeness gates, monorepo isolation, and VitePress/framework detection |
| test_research.py (4) | Research ledger initialization, source registry, freshness evaluation, and markdown summarization |
| test_research_intelligence.py (9) | Research planning, component reconstruction, token filtering, horizon scan, contradictions, and completeness |
| test_seo_catalog_and_detectors.py (9) | 31 SEO checks, route-group isolation, shared-package resolution, JS/JSX/TS detector precision, error templates, and robots/sitemap checks |
| test_seo_foundation.py (14) | Authoritative public/private monorepo isolation, applicability rules, archetypes, static HTML, and triage routing |
| test_seo_probe.py (9) | Part B HTTP/headers/SEO probes, NAT64/IPv6 SSRF guards, proxy env isolation, BOM/500/loop/disconnect handling, and real Chromium SSRF isolation |
| test_seo_rag_and_detectors.py (7) | Local SEO RAG stack filtering (`kb-retrieve`), API/MDX research query planning, CLI `verified_at` and check inference, MDX corpus/link probes, and UI accessibility depth |
| test_seo_research.py (9) | Multi-pillar SEO completeness, anti-gaming validation (URL/freshness/pinning/boilerplate), and research-only ISSUE rejection |
| test_seo_verification_and_reporting.py (7) | Cross-domain root-cause grouping, root dismissal across Markdown/HTML/SARIF, and verification reasoning precedence |
| test_skill_package.py (22) | Regex compatibility, Agent Skills frontmatter, catalog validation (218 checks), stdlib-only scripts, Node/PowerShell/POSIX transactional installer rollback, and secret scan |
| test_workflows.py (11) | Triage proportionality, init isolation, drift detection, and local probe execution |

## 2. Plugin validation (`claude plugin validate . --strict`)

Historical baseline check passed when Claude Code CLI was present (optional icon directory-listing advisory only; Claude CLI not installed on the current Windows validation host).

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
| No linter / type checker configured | **True positive, accepted trade-off** | recorded in `.igotchu/accepted-risks.json`; report shows them as accepted issues, not passes |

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

`claude -p "/igotchu:security-audit . …" --plugin-dir <this repo>` on a git copy of the
`backend-express-payments` fixture (tools limited to `python3`, `git`, `ls`, Read/Glob/Grep/Agent/Skill;
budget cap $5). Result: success, 22 turns, **$2.29**, 7.6 minutes.

- The agent ran `igc.py audit --focus security`, worked the review queue with `record`, ran `verify`,
  dispatched the **igc-verifier subagent** on `challenge.md`, re-ran `verify`, and rendered the report.
- Disposition **NOT READY**: 7 confirmed blockers (unauthenticated refund route, SQL injection, IDOR on
  `GET /orders/:id`, unprotected admin route, client-controlled amount, raw card data handling,
  committed secrets) + 7 majors. **19 claims independently verified**; the verifier changed several of
  the first agent's calls (two N/A → PASS, two severities lowered), and `verify` flagged that two
  severity changes lacked a `--severity-rationale`.
- The agent also reported problems **outside the catalog** that it found while reading code: an
  undefined `req` in `payments.js` that crashes the process on every order (unhandled async error), and
  a migration that drops a column that never existed.
- **Read-only guarantee held:** all 14 application files byte-identical before/after (sha1); the only
  new path was `.igotchu/audits/<id>/`.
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

- Native macOS and standalone non-WSL BSD/Linux hosts were not executed on this machine (POSIX installer was tested under WSL Ubuntu-22.04; macOS/BSD runtime behavior relies on POSIX `install.sh` conformance and remains unverified natively here).
- Claude Code, Codex, Cursor, Copilot, Gemini CLI, Antigravity, OpenCode host runtimes were not invoked end to end on this run (`claude` CLI is not installed on this Windows host).
- External optional scanners (`gitleaks`, `osv-scanner`, `lighthouse`) were not installed on this host; related detectors/checks report `BLOCKED` cleanly rather than claiming `PASS`.
- Python 3.9 and 3.12 compatibility matrices run in GitHub Actions (Python 3.13.6 ran locally).

## 8. Defect found by CI (Python 3.12)

The first CI run failed on Python 3.12 at import time: three regexes used inline flags (`(?i)`, `(?m)`)
after the start of the pattern, which Python 3.9 tolerates with a DeprecationWarning but 3.11+ rejects.
Fixed; CI now runs the suite with `PYTHONWARNINGS=error::DeprecationWarning`, and
`test_no_inline_regex_flags_mid_pattern` scans every string literal in the toolkit so this cannot
regress even when only Python 3.9 is available.
