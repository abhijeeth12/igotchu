# Workflow: audit — evidence-gated production-readiness assessment

Variants share one pipeline, catalog, evidence model and report:

| Command | Flags | Character |
|---|---|---|
| audit / full-scan | `--focus all --depth standard` | Full Part A; review queue limited to non-optional checks |
| hard-audit / full-hard-scan | `--depth hard` | Every UNVERIFIED item reviewed; agent PASS on mandatory blocker/major checks needs independent verification |
| security-audit | `--focus security` | Security, supply-chain, compliance, AI-safety checks |
| seo-audit | `--focus seo` | SEO domain (31 checks), SEO-critical frontend checks, SEO multi-pillar research, and `probe seo` / optional `probe browser` |
| production-check | `--focus release` | Mandatory checks + operations, infrastructure, data, testing, reliability |

**Audit-only.** Do not modify the target application, configuration, databases or deployments. Do not
fix findings. The only files written are the audit output directory. Suggesting patches is fine;
applying them requires the developer to switch to a fixing task explicitly.

## Pipeline (lifecycle per check: applicability → research → evidence → evaluation → provisional → verification → challenge → coverage closure → final)

1. **Scope, Auto-Setup & Permissions.** Confirm the target, focus, and depth. When `/audit` is invoked as a single command, automatically handle setup without requiring manual steps:
   - Ensure the latest `igotchu` is installed/updated (`npx igotchu install` / `igc update` if missing).
   - Run `igc.py init <repo>` (`/init`) automatically if `.igotchu/` is not yet initialized.
   - Enable online research (live web/advisory search in Step 2 and `--online` for OSV/npm dependency checks) by default unless the user explicitly disables network access. Keep `--run-tests` off unless authorized.
   - When the host supports sub-agents, dispatch a fresh, independent sub-agent to execute the full audit workflow in an isolated context.

2. **Project Reconnaissance, Local RAG Retrieval & Mandatory Multi-Stage Research.**
   - Retrieve applicable local knowledge cards, framework guides, and dated standards:
     `python3 SKILL_DIR/scripts/igc.py kb-retrieve <repo> --focus <F>`
   - Reconstruct architecture, components, targeted search queries, and research plan:
     `python3 SKILL_DIR/scripts/igc.py research-plan <repo> --focus <F> --depth <D> --init-audit-dir <out_dir>`
     Initializes `<out_dir>/research/`: `kb-context.md`, `research-plan.md`, `architecture-map.md`, `component-inventory.json`,
     `source-registry.json`, `contradiction-register.md`, `tool-integration-matrix.md`.
   - Scan for applicable emerging threats, novel exploit classes, and Agentic AI hazards:
     `python3 SKILL_DIR/scripts/igc.py horizon-scan <repo>`
   - Query authoritative primary standards (NIST, OWASP, Google Search Central, W3C, CISA):
     `python3 SKILL_DIR/scripts/igc.py sources --category <seo|standards|ai-security|vulnerability-intelligence>`
   - Inspect `.igotchu/research.json` and execute fresh external web research (`search_web` / `WebSearch`) using the generated queries in `research-plan.md` and the methodology in `core/research-protocol.md` across the 7 layers (General, Industry, Stack, Feature, Version, Emerging, Incidents):
     `python3 SKILL_DIR/scripts/igc.py research <repo> --freshness`
     Record findings: `python3 SKILL_DIR/scripts/igc.py research <repo> --component <C> --topic <T> --findings "..." --source-url "..." [--out-of-catalog --umbrella-check <ID> --project-evidence "path:line" --risk-summary "..."]`
   - Audit research completeness & close bidirectional gaps **before** launching `igc.py audit` (never run `research-verify` and `audit` in the same parallel tool batch). On `focus=all`, verify that live `search_web` queries covered every active domain (Security/CVEs, SEO/Content, Data/Payments, Frontend/Ops), not security alone:
     `python3 SKILL_DIR/scripts/igc.py research-verify <out_dir> <repo>`

3. **Run the deterministic stage.**
   `python3 SKILL_DIR/scripts/igc.py audit <repo> [--focus F] [--depth D] [--run-tests] [--online] [--out DIR]`
   → `ledger.json`, `review-queue.md`, and domain-sharded worklists `<out_dir>/queues/index.md` + `queues/*.md` (kept under 36 KB each so nothing truncates on `read_file`).

4. **Work the review queue (Domain-Sharded Execution & 14-Point Evidence Packages).**
   - Always inspect `<out_dir>/queues/index.md` and read every `queues/*.md` shard rather than reading a huge `review-queue.md` in one call.
   - When `focus=all` (or whenever multiple non-empty shards exist) and the host supports sub-agents, dispatch parallel domain auditor sub-agents (`TypeName="self"` or equivalent) across each shard (`security`, `seo-frontend`, `data-payments`, `backend-ops`), instructing each worker to read its assigned `queues/<shard>.md`, load the shard's domain reference files, inspect every cited path directly in source code, and call `igc.py record` (protected by cross-process file locking).
   - Do not advance to reporting while non-optional checks remain unreviewed; target 100% queue closure (`Queue closure: 100%`).
   For each check: read the cited code yourself (detector text is a pointer, not evidence), search beyond
   the pointer for alternative implementations, and record a structured evidence package:
   ```
   igc.py record LEDGER --check ID --state PASS|ISSUE|NA|UNVERIFIED \
     --reasoning "<how evidence meets/violates the criterion>" \
     --evidence "path:line::what it shows" [--evidence ...] \
     [--severity S --confidence C] \
     [--counterevidence "<counterevidence or alternative explanations considered>"] \
     [--scope-searched "path/to/searched/dir"] \
     [--limitations "<testing limitations or remaining uncertainty>"] \
     [--dismiss "<finding id>::<why false positive>"]
   ```
   `record` captures the actual file line and SHA-256 hash itself, rejects nonexistent files/lines,
   rejects vague statements ("looks fine"), requires reasoning, requires evidence for PASS/NA/ISSUE,
   and requires severity+confidence for ISSUE.
   - **PASS** only when the evidence satisfies the acceptance criterion (`igc.py checks --id ID`).
   - **N/A** only after investigating alternative implementations, external services, and indirect
     dependencies; cite what was searched. Unsure → UNVERIFIED.
   - **ISSUE** with honest confidence, `--kind issue|improvement`, and clear practical impact in the reasoning:
     1. `--kind issue` (*Genuine Issue*): actual bug, vulnerability, concurrency race, broken UX, or production failure. Use `--severity blocker|major|minor`.
     2. `--kind improvement` (*Meaningful Improvement*): valuable SEO/discoverability, UX/a11y, performance, scalability, maintainability, or research-backed refinement (reported under *Production-Readiness Improvements*, separate from *Confirmed issues*).
     3. *Exclude Low-Value, Example & Intentional Dev Items:* Do not record trivial style preferences, unnecessary refactors, unimported example/demo files, or creator-intended configurable defaults / strictly `NODE_ENV === "development"` dev convenience guards as `ISSUE`. Dismiss those detector hits with an explicit reason (`--dismiss "<id>::<reason>"`) and record `PASS` or `NA` as appropriate. Keep `--reasoning` concise and user-facing (never prefix with internal audit debate labels such as `Refuted PASS:` or `Altered from`).
     4. Uncertain but potentially critical -> `ISSUE` with low confidence or `UNVERIFIED` with the suspected severity in the reasoning; never silently drop it.
   - Dismissed false positives require an explicit reason; undismissed findings contradict PASS at verification.

5. **Part B (runtime) & Part C (external/operational).**
   - *Part B (runtime)* — only with an environment the developer controls and authorizes:
     `igc.py probe auth --base-url http://localhost:PORT --ledger LEDGER`, `igc.py probe headers ...`,
     `igc.py probe seo --base-url http://localhost:PORT --ledger LEDGER` (for `SEO-B-001`: live robots/sitemap, hop-checked redirects, headers, initial HTML, 404 canary), and optionally
     `igc.py probe browser --base-url http://localhost:PORT --ledger LEDGER` (for `SEO-B-002`: raw-vs-rendered DOM parity and horizontal overflow when Playwright and Chromium exist; Lighthouse/CWV metrics must be run externally and imported via `igc.py record --evidence-kind runtime`; keep missing browser tools `BLOCKED`, never fake PASS).
     Other runtime evidence (integration test output, load test summary) is recorded with `--evidence-kind runtime`.
     Never probe non-local hosts without explicit authorization (`--allow-host`), never use mutating requests.
     Never claim browser probes establish Search Console coverage, live index count, crawl budget, backlinks, or real-user CrUX field data; those require Part C evidence.
   - *Part C (external/operational)* — ask the team for evidence: backup restore drill record, alert
     routing exports, rollback rehearsal, on-call rotation docs. Record with `--evidence-kind user --evidence "<artifact id>::<what it shows>"`.
     Without external evidence, Part C checks stay BLOCKED.

6. **Verify deterministically.**
   `python3 SKILL_DIR/scripts/igc.py verify LEDGER`
   Re-checks every evidence reference (file exists, line in range, excerpt still present → else stale),
   rejects PASS without the required evidence kind for its Part, turns PASS contradicted by open detector
   findings into ISSUE, downgrades unconfirmed low-confidence detector issues to UNVERIFIED, requires
   investigation for signal-based N/A on mandatory high-impact checks, applies accepted risks (blockers
   need `release_override: true`), redacts secrets, and writes `challenge.md`.

7. **Blind Adversarial Independent Challenge (Mandatory when `challenge.md` is non-empty).**
   Read `challenge.md` and check `Blind challenge` count printed by `igc.py verify`. Whenever `challenge.md` lists open claims, they MUST be re-derived by a reviewer that did not make them using the domain adversarial challenge questions (never skip this step):
   - Claude Code / Antigravity subagent: dispatch an independent verifier subagent (`TypeName="self"` when `igc-verifier` is not a registered built-in type, using [core/verifier-protocol.md](../core/verifier-protocol.md) or `agents/igc-verifier.md` instructions) with the ledger path and `challenge.md` check list.
     The verifier inspects source code fresh without reading original reasoning in `ledger.json` first and records directly with `igc.py record ... --verify --by igc-verifier`.
   - Other hosts: a fresh session or a disciplined second pass where claims are re-derived from source.
   After recording verification verdicts, re-run `igc.py verify` so `challenge.md` and final dispositions update cleanly before running `coverage` and `report`.

8. **Coverage Closure, Report & SARIF Export.**
   - Audit bidirectional completeness:
     `python3 SKILL_DIR/scripts/igc.py coverage <repo> LEDGER`
     Confirms every discovered route, model, and background worker has received audit evaluation.
   - Render consolidated reports (`report.md`, interactive `report.html`, and `.igotchu/report.html` when `--out`/`--html-out` are omitted):
     `python3 SKILL_DIR/scripts/igc.py report LEDGER`
     Passing `--out FILE` or `--html-out FILE` writes only the specified path(s) without overwriting `.igotchu/report.html` (run `igc.py dashboard` to update it explicitly).
   - Export for CI/CD and Code Scanning:
     `python3 SKILL_DIR/scripts/igc.py export LEDGER --format sarif --out LEDGER_DIR/report.sarif`
   - Summarize to developer in ≤15 lines: disposition, blockers, top majors, missing evidence, Markdown report path, and a clickable link to `.igotchu/report.html` (or remind them they can run `/dashboard` anytime).

## Severity guidance

Use the catalog severity unless project context justifies a change; lowering a blocker requires
`--severity-rationale`. Severity (impact if real) and confidence (strength of evidence) are
independent; a low-confidence blocker is still shown as a suspected blocker.
