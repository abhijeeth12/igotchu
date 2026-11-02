# Ecosystem and standards research (verified 2026-11-01)

Sources and verification:
- Repo metadata (license, stars, last push) comes from the GitHub REST API via `gh api`, accessed **2026-11-01**.
- Doc facts come from the linked pages, also accessed **2026-11-01**.
- "**unverified**" means I could not confirm the fact from an official source in this pass.
- "**third-party**" means the fact comes from a non-official source.

---

## A. Comparable projects (10 most relevant)

Our target is a context-aware engineering partner combined with an evidence-gated production-readiness audit. Each project below is assessed against that goal.

| # | Project | What it does | Strengths | Gaps vs. our goal | License | Maintenance signal (2026-11-01) |
|---|---|---|---|---|---|---|
| 1 | **anthropics/claude-plugins-official → `claude-security`** (https://github.com/anthropics/claude-plugins-official/tree/main/plugins/claude-security) | Multi-agent security scan of a whole repo or a diff: maps the architecture, builds a threat model, hunts per component, and **independently verifies every finding**. Can suggest patches. Writes `CLAUDE-SECURITY-RESULTS.md`, `.jsonl` (stable finding IDs), `.sarif` (SARIF 2.1.0) and a revision stamp tied to a commit SHA. Severity follows CVSS v4.0 qualitative bands. | Best-in-class evidence discipline: a verification gate, stable IDs, SARIF, and reports tied to the scanned commit. Scope and effort sizing with up-front cost confirmation. Ignores vendored code. | Security only; no ops, reliability, a11y, migrations or SLOs. Claude Code only. Heavy token cost. Not a day-to-day advisor. | Repo Apache-2.0 (plugin ships its own LICENSE/NOTICE) | Repo pushed 2026-10-31; 45.5k★ |
| 2 | **claude-plugins-official → `security-guidance`** | Three layers: (1) regex warnings for about 25 dangerous patterns on `Edit`/`Write`; (2) an LLM review of the diff on `Stop` that feeds high-severity findings back; (3) an agentic review on `git commit` that traces data flow. | Fully hook-driven and proactive, with no user action needed. Cheap layer 1 plus deep layers 2–3. A good model for our PostToolUse design. | Security only. Needs Python 3.8+ and API credentials for layers 2–3. Opus by default, so costly. Claude Code ≥ v2.1.144 only. | Apache-2.0 (repo) | as above |
| 3 | **claude-plugins-official → `code-review`** | `/code-review [--comment]`: 4 parallel agents (2 check CLAUDE.md compliance, 1 hunts bugs, 1 checks git blame/history), confidence-scored 0–100, **only issues ≥80 reported**. Can post as a PR comment. | A confidence threshold to cut false positives. Uses the repo's own guidelines. Links to the full SHA and line ranges. | PR-diff scoped. No production readiness or deterministic tools. Claude only. | Apache-2.0 | as above |
| 4 | **claude-plugins-official → `pr-review-toolkit`** | 6 specialist agents: comment-analyzer, pr-test-analyzer, silent-failure-hunter, type-design analyzer, code quality, simplifier. | Narrow, high-signal specialists. `silent-failure-hunter` maps directly to reliability concerns. | Review only, no audit artifact or evidence gate. Claude only. | Apache-2.0 | as above |
| 5 | **claude-plugins-official → `feature-dev`** | `/feature-dev`: a 7-phase guided workflow (discovery, codebase exploration, clarifying questions, architecture, implementation, review, summary) with explorer, architect and reviewer agents. | The closest match to the "engineering partner" half: it asks before coding and designs before building. | No production-readiness gate or deterministic scans. Claude only. | Apache-2.0 | as above |
| 6 | **obra/superpowers** (https://github.com/obra/superpowers) | A skills methodology: brainstorming, writing and executing plans, TDD, systematic debugging, **verification-before-completion**, requesting and receiving code review, subagent-driven development, git worktrees. | Very large adoption. Strong process discipline ("evidence before claims"). Multi-host: Claude, Codex, Cursor, Gemini CLI, Copilot CLI, OpenCode, Antigravity (`agy plugin install`). In the official Claude marketplace. | Process and dev-loop focused. No production-readiness domain content (security, observability, migrations, a11y). No tool integration or audit report. | MIT | Pushed 2026-10-29; ~310k★ |
| 7 | **addyosmani/agent-skills** (https://github.com/addyosmani/agent-skills) | "Production-grade engineering skills": 25 skills across DEFINE → PLAN → BUILD → VERIFY → REVIEW → SHIP, including security-and-hardening, observability-and-instrumentation, ci-cd-and-automation, shipping-and-launch, performance-optimization and deprecation-and-migration. Commands: `/spec /plan /build /test /constraints /review /webperf /code-simplify /ship`. Agents: code-reviewer, security-auditor, test-engineer, web-performance-auditor. Has hooks and evals. | **The closest overall competitor.** Broad lifecycle coverage including ship and observability. Packaged for Claude (plugin and marketplace), Codex (`.codex-plugin`), Gemini, OpenCode, Cursor and Antigravity, plus `npx skills`. | Guidance-heavy checklists. No evidence-gated audit with a verifiable artifact, and no deterministic-scanner orchestration found in the README. Repo-level shared `references/` break on per-skill install (issue #361). `/review` collides with the built-in, so it needs a namespace. | MIT | Pushed 2026-10-31; ~112k★ |
| 8 | **trailofbits/skills** (https://github.com/trailofbits/skills) | About 45 security plugins, including differential-review, insecure-defaults (with a refuting verifier per candidate), fp-check (false-positive verification gates), static-analysis (CodeQL, Semgrep, SARIF parsing), supply-chain-risk-auditor, agentic-actions-auditor (GitHub Actions), sharp-edges, and second-opinion (Codex or Antigravity cross-review). | Expert security depth. Explicit FP-verification patterns. Tool-backed (Semgrep, CodeQL). Claude marketplace, and the README claims Codex compatibility via `codex plugin marketplace add trailofbits/skills`. | Security-auditor persona, not a general engineering partner. **CC-BY-SA-4.0 (share-alike)**, so do not copy text into an MIT or Apache project. | CC-BY-SA-4.0 | Pushed 2026-10-28; ~7.9k★ |
| 9 | **getsentry/skills** (https://github.com/getsentry/skills) | Sentry's internal skills: code-review, find-bugs, security-review, gha-security-review, django-perf-review, django-access-review, claude-settings-audit, skill-scanner, iterate-pr, and more. | Real-world, production-team skills. `gha-security-review` and `skill-scanner` are directly relevant. Distributed as a Claude marketplace and through `npx skills`. | Sentry and Django specific in places. Not a unified audit. | Apache-2.0 | Pushed 2026-10-26; ~1.1k★ |
| 10 | **wshobson/agents** (https://github.com/wshobson/agents) | A large "multi-harness agentic plugin marketplace" for Claude Code, Codex, Cursor, OpenCode, Copilot, Antigravity and Pi, with many reviewer and SRE-style agents. | Breadth and multi-harness packaging, a useful reference for adapters. | Breadth over depth. Not evidence-gated. Overlapping personas. | MIT | Pushed 2026-10-30; ~42k★ |

**Also notable (not in the top 10):**
- **anthropics/skills** (https://github.com/anthropics/skills, ~186k★, pushed 2026-10-28). The reference skill repo; most skills are Apache-2.0, while the docx/pdf/pptx/xlsx skills are source-available only. Includes `skill-creator` (evals, trigger tuning) and `webapp-testing`. No review or audit skill. Install with `/plugin marketplace add anthropics/skills`.
- **claude-plugins-official → `hookify`, `plugin-dev`, `skill-creator`**. Authoring aids.
- **VoltAgent/awesome-agent-skills** (MIT, ~37k★). Curated index; useful for discovery.
- **contextosai/skills `harness-audit`** (MIT, 1★). Production-readiness audit with file:line evidence, but negligible adoption (third-party signal).

**Gap we can own (synthesis):**
- No project combines all of:
  - (a) proactive, context-aware engineering advice during normal work;
  - (b) a production-readiness audit across security, reliability, observability, data/migrations, CI/supply chain, accessibility and operability;
  - (c) **evidence gating**: every finding needs file:line plus deterministic tool output or a reproducible check, and a separate verifier pass (as in claude-security, fp-check and code-review's ≥80 threshold);
  - (d) a portable Agent Skills core with thin per-host adapters.
- Patterns worth reusing:
  - SARIF plus stable finding IDs (claude-security).
  - Confidence threshold (code-review).
  - Refuting verifier (trailofbits insecure-defaults and fp-check).
  - Hook-layered cheap → deep checks (security-guidance).
  - "Verification before completion" (superpowers).

---

## B. Deterministic tools to integrate (recommend; do not vendor)

All licenses and latest releases come from the GitHub API (accessed 2026-11-01). JSON flags marked "(README)" were confirmed in the tool's README or docs today. Those marked "(prior knowledge)" are standard, long-stable flags that I did not re-verify in this pass.

| Area | Tool | License | Latest release (date) | Machine-readable invocation | Covers |
|---|---|---|---|---|---|
| Secrets | **gitleaks** | MIT | v8.30.1 (2026-03-21) | `gitleaks git . --report-format json --report-path - --redact` or `gitleaks dir <path> -f json -r out.json`. Also `sarif`, `--baseline-path`, `--exit-code` (README) | Regex and entropy secret detection in git history and directories |
| Secrets | **trufflehog** | **AGPL-3.0** | v3.99.7 (2026-10-24) | `trufflehog git file://. --json --results=verified,unknown` or `trufflehog filesystem <path> --json`. `--sarif` is available (README) | Secret detection with **live credential verification**. Note the AGPL; invoke as an external binary only |
| Dependency vulns | **osv-scanner** | Apache-2.0 | v2.7.0 (2026-10-12) | `osv-scanner scan source -r . --format json` (`scan source -r` from the README; `--format json` from prior knowledge). `--offline --download-offline-databases`, `--licenses` | Multi-ecosystem lockfiles via OSV.dev; container images (`scan image`); license checks |
| Dependency vulns | **npm audit** | (npm CLI, Artistic-2.0, prior knowledge) | bundled with npm | `npm audit --json` (prior knowledge) | npm advisories for the lockfile |
| Dependency vulns | **pip-audit** | Apache-2.0 | v2.10.1 (2026-06-10) | `pip-audit -f json` or `pip-audit -r requirements.txt -f json` (prior knowledge) | PyPI packages via PyPA/OSV advisories |
| Dependency vulns | **govulncheck** | BSD-3-Clause | golang/vuln v1.1.4 (2025-01-13) | `govulncheck -json ./...` or `-format sarif` / `-format openvex` (pkg.go.dev) | Go vulns **with call-graph reachability** |
| SAST | **semgrep** (CE) | LGPL-2.1 (engine) | v1.183.0 (2026-10-29) | `semgrep scan --config <rules> --json` (or `--sarif`) (prior knowledge) | Multi-language pattern SAST. **Caveat:** registry rules are under the Semgrep Rules License, not OSS (prior knowledge; unverified today), and `--config auto` sends metrics. Pin explicit rule packs. **Opengrep** (LGPL-2.1, v1.33.1, 2026-10-29) is an OSS fork |
| SAST | **bandit** | Apache-2.0 | 1.9.4 (2026-02-25) | `bandit -r . -f json` (prior knowledge) | Python security linting |
| IaC / container | **trivy** | Apache-2.0 | v0.76.1 (2026-10-21) | `trivy fs --format json .` / `trivy config --format json .` / `trivy image --format json <img>` (prior knowledge) | Vulns, misconfig (IaC), secrets, SBOM, licenses. **Security note:** CVE-2026-33634 (March 2026). Malicious v0.69.4, and 76/77 `trivy-action` tags plus all `setup-trivy` tags were rewritten (Aqua blog: https://www.aquasec.com/blog/trivy-supply-chain-attack-what-you-need-to-know). Recommend pinning by SHA or digest |
| IaC | **checkov** | Apache-2.0 | 3.4.0 (2026-10-28) | `checkov -d . -o json` (also `-o sarif`) (README mentions `-o sarif`; json from prior knowledge) | Terraform, CloudFormation, K8s, Helm, Dockerfile, GH Actions policies |
| Container | **hadolint** | **GPL-3.0** | v2.15.1 (2026-07-31) | `hadolint -f json Dockerfile` (also `sarif`) (README) | Dockerfile best practices and embedded ShellCheck |
| CI | **actionlint** | MIT | v1.7.12 (2026-03-30) | `actionlint -format '{{json .}}'` (README) | GitHub Actions workflow syntax, expressions, shellcheck, and script-injection basics |
| CI | **zizmor** | MIT | v1.31.1 (2026-10-15) | `zizmor --format json .` (or `sarif`, `github`); `--offline`; `--persona regular\|pedantic\|auditor` (docs.zizmor.sh/usage). Exit codes 11–14 = highest severity informational → high | GitHub Actions **security**: template injection, excessive permissions, unpinned uses, cache poisoning, etc. |
| Postgres migrations | **squawk** | Apache-2.0 | v2.71.0 (2026-10-29) | `squawk --reporter json 'migrations/*.sql'` (reporters: `tty`, `gcc`, `json`, `gitlab`); `--pg-version`; `.squawk.toml` (squawkhq.com/docs/cli) | Unsafe locking DDL: adding NOT NULL, non-concurrent index, column type changes, etc. |
| Postgres migrations (others) | strong_migrations (Rails gem), Eugene (lock-level tracer), Atlas `migrate lint` | various | **unverified** this pass | n/a | Framework-specific or alternative migration safety checks |
| Accessibility | **axe-core** (+ `@axe-core/cli`) | MPL-2.0 | v4.14.0 (core 2026-10-05; npm pkgs 2026-10-15) | `axe <url> --stdout --tags wcag2a,wcag2aa,wcag22aa --exit` or `--save out.json` (cli README; tag names prior knowledge) | WCAG rule engine. The tool and docs say automated checks catch only a subset of WCAG; still requires manual review |
| Accessibility | **pa11y** | LGPL-3.0 | 10.0.0 (2026-08-28) | `pa11y <url> --reporter json --standard WCAG2AA` (README). Runner axe or htmlcs | Page-level a11y via HTML_CodeSniffer or axe |
| Accessibility / perf | **lighthouse** | Apache-2.0 | v13.6.0 (2026-10-27) | `lighthouse <url> --output=json --output-path=./lh.json --only-categories=accessibility,performance,best-practices --chrome-flags="--headless"` (prior knowledge) | A11y (axe subset), performance and best practices |
| Optional | **grype** | Apache-2.0 | v0.121.0 (2026-10-19) | `grype dir:. -o json` (prior knowledge) | SBOM and image vulnerability scanning (alternative to trivy) |

**Integration guidance:**
- Probe for each tool with `command -v`. Never auto-install.
- Treat a missing tool as "not run", never as "pass". Record tool name, version and exit code in the evidence record.
- Normalize to SARIF where the tool supports it (gitleaks, trufflehog, semgrep, checkov, hadolint, zizmor, trivy, govulncheck) so the audit can cite tool output deterministically.
- **Exit codes:** many tools exit non-zero when they find something, e.g. zizmor 11–14 and axe `--exit`. Distinguish "findings" from "tool error".
- **Copyleft:** AGPL (trufflehog) and GPL (hadolint) are fine as external CLIs. Do not bundle or link them.

---

## C. Standards: current versions and status

| Standard | Current version / status | Canonical URL | Notes / evidence |
|---|---|---|---|
| **OWASP ASVS** | **5.0.0** (stable, May 2025). No newer stable release. The GitHub "latest" tag (2026-10-26) is a bleeding-edge build | https://owasp.org/www-project-application-security-verification-standard/ · https://github.com/OWASP/ASVS | Version confirmed via search plus a GitHub release check. Cite requirements with a version prefix, e.g. `v5.0.0-<chapter>.<section>.<req>` (format from prior knowledge; **unverified** today) |
| **OWASP Top 10** | **2025 edition** (8th). Announced at Global AppSec in November 2025; final in January 2026 (third-party dating) | https://top10.owasp.org/2025 (owasp.org/Top10/2025 redirects here) | A01 Broken Access Control · A02 Security Misconfiguration · A03 Software Supply Chain Failures · A04 Cryptographic Failures · A05 Injection · A06 Insecure Design · A07 Authentication Failures · A08 Software or Data Integrity Failures · A09 Security Logging and Alerting Failures · A10 Mishandling of Exceptional Conditions |
| **OWASP API Security Top 10** | **2023** is still the latest shown; no forthcoming edition mentioned | https://api-security.owasp.org/ (owasp.org/API-Security redirects here) | API1 BOLA · API2 Broken Authentication · API3 BOPLA · API4 Unrestricted Resource Consumption · API5 BFLA · API6 Unrestricted Access to Sensitive Business Flows · API7 SSRF · API8 Security Misconfiguration · API9 Improper Inventory Management · API10 Unsafe Consumption of APIs |
| **OWASP Top 10 for LLM Applications** | The official page shows the **2025** edition (LLM01–LLM10). Third-party articles claim a 2026 edition was published in August 2026, but the official page does not show it, so that claim is **unverified** | https://genai.owasp.org/llm-top-10/ | LLM01 Prompt Injection · 02 Sensitive Info Disclosure · 03 Supply Chain · 04 Data & Model Poisoning · 05 Improper Output Handling · 06 Excessive Agency · 07 System Prompt Leakage · 08 Vector & Embedding Weaknesses · 09 Misinformation · 10 Unbounded Consumption |
| **OWASP Top 10 for Agentic Applications** | **2026 edition**, published 2025-12-09 | https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/ | ASI01–ASI10 entry names were not extractable from the page (**unverified**). Relevant if audited projects ship agents |
| **OWASP MASVS** | **v2.1.0** (GitHub release 2024-01-18). **MASTG v2.0.0** released 2026-06-30. MASWE v1.0.0 reportedly August 2026 (third-party, **unverified**) | https://mas.owasp.org/MASVS/ | Control groups: STORAGE, CRYPTO, AUTH, NETWORK, PLATFORM, CODE, RESILIENCE, PRIVACY |
| **NIST SSDF** | **SP 800-218 v1.1 Final (2022-02-03)** is current final. **SP 800-218 Rev. 1 (SSDF v1.2) is still Draft** (2025-12-17; comment period reportedly closed 2026-01-30). **SP 800-218A** (GenAI community profile) Final 2024-07-26 | https://csrc.nist.gov/Projects/ssdf/publications | Cite v1.1 practice IDs (PO/PS/PW/RV). Note v1.2 draft changes as "draft" |
| **SLSA** | **v1.2 – Approved** (current). v1.1 and a working draft are also listed. Tracks: **Build** and **Source** | https://slsa.dev/spec/v1.2/ (index: https://slsa.dev/spec/) | Release date not shown on the page (**unverified**) |
| **WCAG** | **WCAG 2.2** is the current W3C Recommendation (October 2023, prior knowledge). **WCAG 3.0** is still a **Working Draft** (W3C WD and news 2026-03-03; an explainer note dated 2026-09-10 exists). W3C says it is "not expected to be a completed W3C standard for a few more years" | https://www.w3.org/TR/WCAG22/ · https://www.w3.org/TR/wcag-3.0/ · https://www.w3.org/WAI/news/2026-03-03/wcag3 | Audit against WCAG 2.2 AA. Do not audit against WCAG 3. ISO/IEC 40500 status for 2.2 is **unverified** |
| **OpenTelemetry** | Spec status: **Tracing** API/SDK/OTLP Stable; **Metrics** API and OTLP Stable, SDK Mixed; **Logs** Bridge API, SDK and OTLP Stable; **Baggage** Stable; **Profiles** OTLP in Development. Spec release v1.62.0 (2026-10-22). **Semantic conventions v1.44.0** (2026-08-04). **GenAI semconv moved to a separate repo** | https://opentelemetry.io/docs/specs/status/ · https://opentelemetry.io/docs/specs/semconv/ · https://opentelemetry.io/status/ | Per-language SDK maturity varies. For example, logs are still Development in JS and Python, and Release candidate in Go. HTTP semconv has been stable since 2023 (prior knowledge). DB, RPC, messaging and GenAI stability levels are **unverified** today; check each area's page |
| **Google SRE books** | *Site Reliability Engineering* (2016), *The Site Reliability Workbook* (2018), *Building Secure & Reliable Systems* (2020). All free online (prior knowledge; not re-fetched) | https://sre.google/books/ | Use for SLO, error-budget, alerting-on-symptoms and postmortem guidance |
| **The Twelve-Factor App** | Canonical site. Open-sourced and community-maintained (heroku/12factor, MIT, last push 2026-07-04) | https://12factor.net/ · https://github.com/heroku/12factor | Content revision status after open-sourcing is **unverified** |

---

## D. Key implications for Engineering Guardian
1. **Differentiate on evidence:**
   - Every audit finding carries a location (`file:line`), evidence (tool output or a reproducible command, recorded with tool version), a standard mapping (ASVS 5.0.0, OWASP Top 10:2025 or API 2023, SSDF 1.1, SLSA 1.2, WCAG 2.2) and a confidence score.
   - A separate verifier step must confirm each finding before it is reported.
   - Export Markdown plus SARIF 2.1.0 with stable finding IDs, following the claude-security pattern.
2. **Breadth beyond security:**
   - The competitor gap is production readiness: observability (OTel stable signals), SLOs and alerting (SRE), migrations (squawk), CI supply chain (zizmor, actionlint, SHA pinning), a11y (axe, pa11y) and config/12-factor.
3. **Tool policy:**
   - Detect and run tools; never install or vendor them.
   - Report tools that were not run.
   - Flag pinning of security tools themselves, given the March 2026 Trivy incident.
4. **Licensing:**
   - Do not copy text from trailofbits/skills (CC-BY-SA-4.0) or from Anthropic's source-available document skills.
   - MIT and Apache sources (superpowers, addyosmani, sentry, claude-plugins-official) can be referenced, but write our own content and attribute ideas.
