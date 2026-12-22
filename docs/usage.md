# Usage and command reference

## Invoking

| Host | How to invoke | Auto-activation |
|---|---|---|
| Claude Code (plugin) | `/igotchu:<command> [args]` | core skill activates from its description for risky work |
| Claude Code (skill only) | `/igotchu <command> [args]` or ask in words | yes |
| Codex | `$igotchu <command>` or `/skills` | yes |
| Cursor / Copilot / OpenCode | `/igotchu` (or the host's skill picker) + the command in words | yes |
| Gemini CLI / Antigravity | the host's skill activation (`/igotchu`, `activate_skill`) | yes |

Outside the Claude Code plugin there are no namespaced commands; say the mode ("igotchu:
plan adding refunds") and the skill routes to the matching workflow.

## Commands

| Command | Purpose | Writes |
|---|---|---|
| `init [repo]` | Discover the project; create `.igotchu/` profile, baseline, decision log, config; ask ≤5 essential questions | `.igotchu/` only |
| `context [what changed]` | Detect drift (new technologies/signals → newly applicable checks); update profile/baseline; supersede decisions via ADR | `.igotchu/` |
| `plan <task>` | Pre-implementation assessment: touched contracts/data/boundaries, missing requirements bucketed (this change / before release / separate / optional), simplest design, verification plan | nothing (ADR if a significant decision) |
| `review [--staged \| --base REF]` | Risk-triaged review of current changes in architectural context; findings with evidence, confidence, fix, verification | nothing |
| `architecture <proposal>` | Options incl. "extend what we have"; trade-offs; recommendation with revisit trigger; ADR | ADR |
| `security [scope]` | Threat sketch, mechanical scan, boundary-by-boundary review, advisory validation | nothing |
| `tests [target]` | Behaviour × failure-mode gap table; writes/runs tests when asked | tests (when asked) |
| `explain <concern \| check id>` | What, why, when, consequences, fix, alternatives, verification | nothing |
| `audit [path]` | Evidence-gated production-readiness audit (focus all, standard depth) | audit output dir only |
| `hard-audit` | Every unverified item reviewed; independent verification required for mandatory blocker/major PASS | audit output dir only |
| `security-audit` | Focus: security, supply chain, compliance, AI safety | audit output dir only |
| `seo-audit` | Focus: SEO (31-check catalog, SEO-critical frontend, research pillars, `probe seo` / optional `probe browser`) | audit output dir only |
| `production-check` | Focus: release (mandatory checks plus architecture, scalability, performance, UX, accessibility, SEO, AI/ML, operations, infrastructure, data, reliability, testing) | audit output dir only |
| `dashboard [path]` | Refresh and open the interactive HTML audit dashboard (`.igotchu/report.html`) from the latest verified ledger | `.igotchu/report.html` & audit dir |

## Toolkit (`python3 skills/igotchu/scripts/igc.py …`)

| Subcommand | Notes |
|---|---|
| `discover <repo> [--json]` | units (monorepo), languages, technologies with strong/declared-only strength, signals, conventions & conflicts, test/lint/type commands, instruction files |
| `triage <repo> [--base REF \| --staged \| --files a,b] [--no-scan] [--json]` | risk `none/low/medium/high/critical` → depth `skip/light/standard/deep`; references to load; matched local RAG cards (`kb_patterns` / `kb_guides`); related checks; detector findings on changed files only |
| `checks [--applicable <repo>] [--domain D] [--part A\|B\|C] [--id ID] [--json]` | catalog browser; `--id` prints the full definition with acceptance criteria |
| `init <repo> [--force]` · `context <repo> [--dry-run]` | profile/baseline scaffolding and drift detection |
| `scan <repo> [--fail-on blocker\|major\|minor\|info\|none] [--focus F] [--online]` | detector-only, exit 1 at threshold; no PASS claims — for CI/pre-commit |
| `audit <repo> [--focus all\|security\|release\|<domain>] [--depth standard\|hard] [--run-tests [CMD]] [--online] [--out DIR]` | ledger.json + review-queue.md |
| `record <ledger> --check ID --state PASS\|ISSUE\|NA\|UNVERIFIED\|BLOCKED --reasoning … --evidence 'path:line::note' [--evidence-kind file\|command\|runtime\|user\|research] [--severity --confidence --kind issue\|improvement] [--severity-rationale] [--dismiss 'id::reason'] [--verify --by NAME]` | validated judgement entry; captures excerpt + file hash |
| `verify <ledger>` | final states, verification log, challenge.md, disposition |
| `report <ledger> [--format both\|md\|html] [--out FILE] [--html-out FILE] [--print]` | `report.md` + interactive `report.html` (syncs `.igotchu/report.html` when `--out`/`--html-out` are omitted) |
| `dashboard [repo] [--ledger L] [--open] [--serve] [--port N]` | refresh and open/serve the interactive HTML audit dashboard |
| `probe headers\|auth\|seo\|browser --base-url http://localhost:PORT [--paths /,/app] [--ledger L] [--allow-host H]` | safe Part B evidence (with per-hop SSRF validation for `seo`; Playwright `browser` DOM parity/overflow stays `BLOCKED` when unavailable) |
| `kb-retrieve <repo> [--focus all\|security\|release\|seo\|<domain>] [--files a,b] [--query Q] [--json]` | retrieve matching local RAG pattern cards, framework guides, and dated standards under `skills/igotchu/kb/` |
| `research-plan <repo> [--focus all\|security\|release\|seo] [--depth standard\|hard] [--init-audit-dir DIR]` | generate architecture inventory, targeted search queries, cross-layer probes, and initialize `research/` workspace |
| `research-verify <audit_dir> <repo> [--json]` | verify research completeness, pillar coverage, source URLs, and freshness before deterministic auditing |
| `validate [--catalog] [--ledger L]` | schema and consistency validation |

## Project files (`.igotchu/`)

| File | Owner | Purpose |
|---|---|---|
| `PROFILE.md` | agent + developer | identity, purpose, units, critical journeys, data sensitivity, assumptions, open questions, risks |
| `BASELINE.md` | agent + developer | project-specific standards; applicable checks by requirement level; applicability to confirm; future considerations |
| `decisions/NNNN-*.md` | team | ADRs for significant decisions and accepted trade-offs |
| `accepted-risks.json` | team | machine-readable accepted trade-offs honoured by audits (`check_id`, `reason`, `accepted_by`, `expires`, `release_override` for blockers) |
| `config.json` | team | `exclude` globs, `hooks.risk_reminders` opt-in, release policy |
| `profile.json` | tool | last discovery snapshot (drift baseline) |
| `audits/<id>/` | tool | ledger.json, review-queue.md, challenge.md, report.md, report.html (git-ignored) |
| `report.html` | tool | latest interactive HTML audit dashboard (git-ignored) |

Commit everything except `audits/` and `report.html`.

## Optional automation (enable only with team agreement)

- Claude Code hook: set `"hooks": {"risk_reminders": true}` in `.igotchu/config.json`.
  After the agent edits a high/critical-risk file it receives a short reminder of related checks and any
  deterministic findings in that file (once per risk category per session).
- CI: `adapters/ci/igotchu-scan.yml` (fails on blocker findings, prints PR triage).
- Pre-commit: `adapters/pre-commit/pre-commit.sh` (blocks high-confidence secrets, warns on the rest).
- Rules: `adapters/cursor/igotchu.mdc`, `adapters/antigravity/igotchu.md`,
  `adapters/agents-md-snippet.md` (for AGENTS.md / CLAUDE.md).

## Example session (abridged)

```
> /igotchu:plan add POST /orders/:id/refund via Stripe
Plan: refund a paid order through Stripe and mark it refunded
Risk: high — money movement, public API, state change
Requirements
| Ownership: the GET /:id pattern never checks order.user_id (BE-AUTHZ-001) | in this change |
| Who may refund? (customer self-service vs staff) | QUESTION |
| Idempotency: key from order id + status check under row lock (PAY-IDEMP-001, BE-CONC-001) | in this change |
| Stripe timeout → unknown outcome: reconcile via webhook charge.refunded (PAY-RECON-001) | before release |
| Audit record of refunds (SEC-AUDIT-001) | in this change |
Verification: tests for non-owner 403/404, double POST → one refund, Stripe 500 → order unchanged
```
