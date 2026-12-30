<div align="center">

# Igotchu

<img src="assets/igotchu-meme.jpg" alt="I got you bro" width="240" />

### *"I got you, bro."*
**One Evidence-Gated Engineering Skill & Zero-Dependency CLI for Security, Technical SEO/GEO & Production Audits**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![npm: package](https://img.shields.io/badge/npm-igotchu-CB3837.svg?logo=npm&logoColor=white)](https://www.npmjs.com/package/igotchu)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Catalog: 218 Checks](https://img.shields.io/badge/Checks-218_Validated-success.svg)](docs/checklist.md)
[![Tests: 246 Passing](https://img.shields.io/badge/Tests-246%20Passed-brightgreen.svg)](docs/testing-results.md)
[![SARIF: 2.1.0](https://img.shields.io/badge/SARIF-2.1.0_Export-orange.svg)](docs/audit-methodology.md)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero_(Stdlib)-blueviolet.svg)](docs/architecture.md)

*Make your app meet real production standards before users ever touch it. Before you push to prod, **Igotchu** audits what AI builds.*

**[Live Showcase & Guides](https://abhijeeth12.github.io/igotchu/)** | **[10-Repo Benchmark Receipts](benchmarks/README.md)** | **[Security Guide](https://abhijeeth12.github.io/igotchu/security-audit.html)** | **[SEO/GEO Guide](https://abhijeeth12.github.io/igotchu/seo-audit.html)** | **[Architecture](https://abhijeeth12.github.io/igotchu/architecture.html)**

</div>

---

## See It In Action (10-Second Preview)

Igotchu combines a **zero-token deterministic CLI (`igc scan .`)** with a **multi-stage AI audit workflow (`/igc-audit`, `/igc-security`, `/igc-seo`)** that outputs a verified Markdown report, SARIF 2.1.0 alerts, and an interactive HTML audit dashboard:

```bash
npx igotchu install    # Installs across Claude Code, Cursor, Codex, Antigravity, Copilot, Windsurf, OpenCode, Devin
igc scan .             # Instant deterministic findings at 0 LLM tokens
```

<p align="center">
  <img src="assets/cli-scan-preview.png" alt="Zero-token igc scan terminal output catching unauthenticated Server Actions and Prisma float money columns" width="840" />
</p>

<p align="center">
  <img src="assets/dashboard-preview.png" alt="Igotchu interactive HTML audit dashboard showing disposition, readiness by dimension, and hotspots" width="840" />
</p>

---

## What is Igotchu?

AI coding agents make it effortless to build web applications, APIs, and background services in minutes. Speed often hides critical production hazards: unauthenticated Server Actions, silent Prisma `undefined` IDOR filters, unverified payment webhooks, broken Next.js PPR rendering, and fragile CI pipelines.

Instead of installing, configuring, and juggling five separate skills for planning, code review, security, SEO, and testing, **Igotchu** gives solo developers and small engineering teams one unified, research-driven assurance system. It reconstructs your repository's actual architecture, retrieves stack-matched local knowledge (sparse RAG), researches live CVEs and framework specs, and gates readiness behind **SHA-256 hash-locked evidence** and **blind adversarial verification**.

---

## Built For Real Workflows (One Skill Instead of Five)

| Who It Helps | What You Get Out of the Box | Primary Entry |
|---|---|---|
| **Solo Developers** | One `npx igotchu install` covers planning, diff review, tests, security, and SEO without juggling 5 skill packs | `/igc-audit` |
| **Small Engineering Teams** | Repeatable, rule-based dispositions (`NOT READY` vs `READY WITHIN AUDITED SCOPE`), `.igotchu/BASELINE.md`, and SARIF 2.1.0 CI exports | `igc scan .` + `/igc-review` |
| **AI & RAG App Builders** | Dedicated checks for indirect RAG prompt injection, tenant vector isolation, agent loop ceilings, and MCP localhost/path safety | `/igc-security` |
| **Security-Conscious Devs** | Traceable `file:line` proof, lockfile CVE reachability verification, GitHub Actions SHA pinning, and 0 verified FPs across 5 benchmark repos | `/igc-security` |
| **SEO & Next.js / Astro Devs** | Catches SSR `<Suspense fallback={null}>` content hiding, JSON-LD `\u003c` breakout, MDX draft leaks, and streaming soft-404s | `/igc-seo` |
| **Claude Code & Multi-IDE Users** | Portable `SKILL.md` + 7 prefixed `/igc-*` commands across 8 agent harnesses, with zero third-party Python dependencies | `npx igotchu install` |

---

## 10-Repo Benchmark Proof (`benchmarks/`)

We tested Igotchu side-by-side against 4 widely used competing AI skills across **10 isolated open-source repositories** (5 security + 5 technical SEO), and published the raw reports, pinned commit SHAs, and scorecards in **[benchmarks/README.md](benchmarks/README.md)**:

- **Security (5 repos, `Gemini Helium (Medium)` + web search):** Outperformed [Cloudflare `security-audit-skill`](https://github.com/cloudflare/security-audit-skill) (`9`, `4+4`, `21`, `11`, `7+2`) and [Everything Claude Code `security-review`](https://github.com/affaan-m/everything-claude-code) (`14`, `14`, `31`, `16`, `18+5`) on verified accuracy (**0 verified false positives** across all 5 final Igotchu reports: `24` in `vercel/ai-chatbot`, `15` in `fastapi/full-stack-fastapi-template`, `21 checks / 30+ findings` in `boxyhq/saas-starter-kit`, `13 checks / 20+ findings` in `usememos/memos`, `6 module/CI checks + 8 examples/ caveats` in `terraform-aws-eks`). See [Security Overall Scorecard](benchmarks/security/OVERALL-SECURITY-SCORECARD.md).
- **Technical SEO (5 repos, static mode):** Caught deep code-level bugs both [`claude-seo`](https://github.com/AgriciDaniel/claude-seo) and [`marketingskills`](https://github.com/coreyhaines31/marketingskills) missed (`<ProductDescription>` `<h1>` & price trapped inside `<Suspense fallback={null}>` under PPR in `vercel/commerce`, `generateStaticParams` compiling `published: false` MDX in `shadcn-ui/taxonomy`, `tags/index.astro` future-post leak in `satnaing/astro-paper`, unescaped `\u003c` JSON-LD in `tailwind-nextjs-starter-blog`). See [SEO Benchmark Results](benchmarks/seo/V2_COMPARISON.md).
- **Unified `/igc-audit` (`v1.2.2` on `shadcn-ui/taxonomy`):** Closed **106/106 queue items (100%)** with **55/55 blind-verified checks**, catching dropped database foreign keys (`DATA-MIG-001`) alongside auth, Stripe, and MDX SEO defects. See [Full Audit Report](benchmarks/full-audit/taxonomy-igc-audit-v1.2.2.md).

### Why Architecture Matters vs. Single-Prompt Checklists

| Capability | Typical Monolithic `SKILL.md` Checklist | Igotchu |
|---|---|---|
| **Deterministic Code Discovery** | LLM greps ad-hoc and can miss routes/migrations | Python 3.9+ stdlib scanner maps routes (incl. Go ConnectRPC, Server Actions), schemas, webhooks, CI, and SEO surfaces at 0 tokens |
| **Knowledge Retrieval (RAG)** | Dumps every rule regardless of stack | `igc kb-retrieve` gates 27 KB files strictly by verified dependencies and boundaries (`require_any` / `exclude_any`) |
| **Live Advisories & Docs** | Often stale or disconnected from task queue | `research-plan` + `research-verify` syncs live CVE/spec findings directly into `review-queue.md` before checks run |
| **Evidence & False-Positive Control** | Single agent talks itself into `PASS` or spams FPs | SHA-256 hash-locked 14-point evidence + blind `igc-verifier` challenge (dismissed 73 static false positives on `memos`) |
| **Ecosystem Outputs** | Markdown text only | `report.md`, interactive HTML dashboard (`.igotchu/report.html`), and SARIF 2.1.0 for GitHub Code Scanning |

---

## Quick Setup (1-Command Install)

Igotchu runs anywhere with **zero external dependencies** (Python 3.9+ standard library only).
Install and configure Igotchu across all your AI coding assistants in seconds with **zero repository cloning, zero zip extraction, and zero external runtime dependencies**.

### Option A: Install via NPX / NPM (Recommended)

Run directly with **npx** (auto-detects all installed assistants on your machine):

```bash
npx igotchu install
```

Or install globally to use the convenient `igc` command anytime:

```bash
npm install -g igotchu
igc install
```

**Target a specific AI assistant directly:**

```bash
igc install cursor        # Cursor IDE (~/.cursor/skills - syncs to Cloud Agents)
igc install claude        # Claude Code (~/.claude/skills)
igc install antigravity   # Google Antigravity & AGY (~/.gemini/config/skills)
igc install copilot       # GitHub Copilot (~/.copilot/skills)
igc install codex         # OpenAI Codex & Universal Agent Standard (~/.agents/skills)
igc install windsurf      # Windsurf (~/.agents/skills)
igc install opencode      # OpenCode (~/.config/opencode/skills)
igc install devin         # Devin (~/.config/devin/skills or .devin/skills)
igc install --all         # Install across all supported environments at once
```

### Option B: Direct Shell One-Liners (No Node.js Required)

If you don't use npm/Node.js, run the remote one-liner directly in your terminal:

* **macOS / Linux (Bash):**
  ```bash
  curl -fsSL https://raw.githubusercontent.com/abhijeeth12/igotchu/main/install.sh | bash
  ```

* **Windows (PowerShell):**
  ```powershell
  irm https://raw.githubusercontent.com/abhijeeth12/igotchu/main/install.ps1 | iex
  ```

### Option C: Local Clone / Claude Code Plugin / Standalone Python CLI

```bash
# 1. Claude Code Plugin (direct from GitHub)
/plugin marketplace add abhijeeth12/igotchu
/plugin install igotchu@igotchu-marketplace
# Or from a local clone: /plugin marketplace add ./path/to/igotchu

# 2. Local Installer Scripts (Antigravity, Cursor, Codex, OpenCode, Copilot)
.\install.ps1 -Agent antigravity -Scope user   # Windows (PowerShell)
./install.sh --agent antigravity --scope user   # Linux / macOS

# 3. Standalone Python CLI (CI / Automated Pipelines)
git clone https://github.com/abhijeeth12/igotchu.git
cd igotchu
python3 skills/igotchu/scripts/igc.py validate --catalog
```

---

### Diagnostics & Management

```bash
igc doctor          # Inspect detected agents, skill installation status & runtime health
igc update          # Refresh installed skills to the latest bundled release
igc list            # View all supported AI coding assistants and their resolved skill paths
```

---

## Usage: 2-Step Effortless Workflow

Run `/igc-audit` directly in your AI chat inside the repository you want to inspect.

```
┌────────────────────────────────┐     ┌────────────────────────────────┐
│   1. One Command to Install    │ ──> │   2. One Slash Command to Run  │
│      npx igotchu install       │     │           /igc-audit             │
└────────────────────────────────┘     └────────────────────────────────┘
```

### Step 1: Install
Install once on your machine using whichever workflow fits your setup:
- **Node CLI (recommended across all 8 agents):** `npx igotchu install`
- **Vercel Agent Skills CLI (`skills.sh`):** `npx skills add abhijeeth12/igotchu --all`
- **Claude Code native plugin marketplace:** `/plugin marketplace add abhijeeth12/igotchu`

All core skills and prefixed slash command wrappers (`/igc-audit`, `/igc-security`, `/igc-seo`, `/igc-plan`, `/igc-review`, `/igc-tests`, `/igc-init`) are placed into your coding assistant's skill directory so they never collide with other installed skills. See the [Live Documentation & Benchmarks](https://abhijeeth12.github.io/igotchu/).

### Step 2: Run `/igc-audit`
Open your AI coding assistant inside the repository you want to inspect, and run:

```text
/igc-audit
```

`/igc-audit` automatically handles initialization (`.igotchu/` baseline), online research (CVEs, official docs, and advisories), and independent sub-agent execution in one command. You do not need to run `/igc-init` beforehand.

> **Before running (Token Cost & Local Trust):**
> - **Want 0 LLM token cost first?** Run `igc scan .` or `igc discover .` from your terminal for instant deterministic Python findings before starting a full AI audit.
> - **Watching quota?** Use targeted `/igc-security` or `/igc-seo` instead of full multi-domain `/igc-audit`, which uses extra tokens for pre-audit research and blind sub-agent verification.
> - **Nothing leaves your machine to any SaaS:** No third-party Python or pip packages (`Python 3.9+` stdlib only), zero target source edits, and outputs stay strictly inside `.igotchu/`. Notice multi-subagent blind verification works natively best in hosts with subagent support (exercised end-to-end on Claude Code and Antigravity).

---

### Available Slash Commands

Use any of the 7 prefixed commands based on your current task:

```text
# --- AUDIT COMMANDS (Pre-Deployment & Production Readiness) -------------------
/igc-audit         Full multi-domain production-readiness audit (supports --depth hard, --focus <domain>)
/igc-security      Targeted security & supply-chain audit (auth, injection, secrets, CI/CD, AI safety)
/igc-seo           Evidence-gated SEO audit (crawlability, indexability, metadata, schema & probes)

# --- DEVELOPMENT & BASELINE COMMANDS ----------------------------------------
/igc-init          (Optional) Initialize .igotchu/ profile & living baseline without running an audit
/igc-plan          Pre-implementation architectural & risk review, trade-offs, and ADR generation
/igc-review        Risk assessment and baseline review of your current branch or PR diff
/igc-tests         Test plan evaluation, failure-path edge cases, and test coverage gap analysis
```

---

## A Polite Request from the Senior Auditor 🎀🐾

<p align="center">
  <img src="assets/cute-auditor-cat.jpg" alt="Cute Senior Auditor Cat asking for a GitHub star" width="320">
</p>

<p align="center">
  <em>"Wait... you're leaving without dropping a GitHub star?"</em>
</p>

If **Igotchu** caught a production hazard, an unauthenticated admin route, an unpinned CI action, or a subtle database double-spend before you shipped, **consider starring the repo to save it for later!** It keeps the Senior Auditor stocked up on treats and looking adorable while guarding your codebase.

---

## Why Should Developers Trust Its Reports?

Most auditing tools and AI coding skills fall into one of two traps: they either run a rigid, generic checklist that misses application-specific hazards, or they ask an LLM to "review the code" and produce a wall of confident-sounding, unverified opinions.

Igotchu separates assessment into three distinct, evidence-gated mechanisms:

```
[ 1. Repository-Driven Research ]  ──>  Discovers what requirements and risks actually apply
[ 2. Evidence-Gated Auditing     ]  ──>  Captures concrete, physical proof of repository reality
[ 3. Adversarial Verification   ]  ──>  Independently challenges claims and attempts to refute them
```

### 1. Research Discovers What Needs to Be Checked
Before evaluating a single rule, Igotchu reconstructs the repository: public versus protected routes, database models, migrations, authentication guards, background queues, and external clients. It queries an Authoritative Source Registry (NIST SSDF, OWASP ASVS/LLM/API, CISA KEV, W3C WCAG, SRE postmortems) and conducts horizon scanning for emerging threat classes (Agentic AI loops, Next.js Server Action bypasses, AWS IMDSv2 token enforcement).

*Why this matters:* A generic security checklist might only verify that a webhook signature check exists. A research-driven audit on a Stripe payment integration investigates duplicate webhook delivery, timestamp tolerance windows against replay attacks, integer decimal precision in currency arithmetic, database idempotency keys, transaction boundaries, and refund atomicity.

Similarly, an application utilizing AI document processing requires investigation into indirect prompt injection via retrieval, tenant-scoped vector index filtering, agent loop recursion ceilings, and tool execution boundaries, requirements a generic checklist would never surface.

### 2. Physical Evidence Determines Repository Reality
A claim is never accepted on assumption. Igotchu enforces structured **14-point evidence packages** containing exact `file:line` locations, SHA-256 file hashes, observed code excerpts, execution outputs, and evaluated counterevidence.

Every check resolves to one of five explicit states:
- **`PASS`**: Concrete physical evidence satisfies the exact acceptance criterion within the audited scope.
- **`ISSUE FOUND`**: Verifiable evidence demonstrates a non-compliant or hazardous implementation, classified with independent severity and confidence.
- **`UNVERIFIED`**: Insufficient evidence exists in the codebase. **`UNVERIFIED` is never treated as a pass.**
- **`NOT APPLICABLE`**: Proven not to apply based on positive absence evidence across all discovered entry points.
- **`BLOCKED`**: The check requires runtime (`Part B`) or operational (`Part C`) evidence that a static repository inspection cannot provide.

### 3. Blind Adversarial Verification
To prevent confirmation bias, audit claims do not rely on the collecting agent's word. A dedicated independent verifier subagent (`igc-verifier`) receives `challenge.md` containing stripped claims, acceptance criteria, and **Domain Adversarial Challenge Questions** (e.g., *"Does any alternative router bypass this middleware?"*, *"Is this protection mocked or bypassed in production?"*, *"Can concurrent requests trigger a double-spend before this row lock?"*). The verifier must re-derive the verdict from the source code before any blocker or major pass is confirmed.

> **Honest Engineering Guarantee**: Igotchu is designed to maximize the discovery of genuine, repository-specific production risks while minimizing false positives and unsupported conclusions. **It does not guarantee 100% bug-free software or eliminate hallucinations entirely.** Instead, it ensures uncertainty, missing evidence, and unverified assumptions remain completely visible rather than hidden behind confident reports.

---

## Why Igotchu is Different

### A. Repository-Specific Research Instead of Generic Checklists
Static checklists assume all applications are the same. Igotchu first analyzes the repository's concrete characteristics:
- Discovered tech stack (exact framework versions, database drivers, ORMs, queues, cloud SDKs).
- Discovered components (public vs protected routes, database migrations, background workers, external webhooks).
- Trust boundaries and irreversible operations (payments, balance deductions, file uploads, role changes).

It uses these discoveries to formulate targeted research questions. The built-in 218-check catalog is the **starting baseline, not the ceiling**: the research engine identifies custom, stack-specific requirements that no pre-compiled checklist could anticipate.

### B. Multi-Stage Research & Horizon Scanning
During audits, Igotchu activates its **7-Layer Research Methodology**:
1. **Layer 1: General Engineering**: Logging hygiene, error capture, unhandled rejection handlers, graceful shutdown.
2. **Layer 2: Industry & Domain**: Multi-tenant isolation (SaaS), currency arithmetic and replay windows (FinTech), HIPAA/PII handling.
3. **Layer 3: Tech-Stack Hardening**: Official documentation of exact versions (Express cookie defaults, PostgreSQL isolation levels, React 19 hydration).
4. **Layer 4: Feature-Specific**: Requirements generated from actual capabilities (Stripe webhooks, JWT auth, Celery workers, RAG vector search).
5. **Layer 5: Version Pitfalls**: Advisories affecting exact locked dependencies in `package-lock.json` or `poetry.lock`.
6. **Layer 6: Horizon Scanning**: Rapidly evolving threats (`igc.py horizon-scan`) such as Agentic AI loop runaway, MCP tool boundary escapes, Next.js Server Action CSRF bypasses, and AWS IMDSv2 enforcement.
7. **Layer 7: Real-World Incident Postmortems**: Empirical failure case studies showing how comparable systems failed in production.

Authoritative citations are drawn exclusively from tier-1 sources via the built-in Source Registry (`igc.py sources`). SEO content farms and undated listicles are rejected.

### C. Hard Evidence Gates & Independent Verification
Igotchu eliminates the hallucination problem by decoupling **assertion** from **verification**:

| Principle | How It Is Enforced |
|---|---|
| **No Passing Without Evidence** | A check marked `PASS` must cite physical file lines or command outputs that satisfy the catalog's exact acceptance criteria. |
| **No Silent N/A Demotions** | Marking a check `NOT APPLICABLE` requires positive proof of absence across the repository (e.g. searching for alternative implementations, external gateways, or renamed utilities). |
| **Physical Line & Hash Locking** | The ledger records file SHA-256 hashes and line excerpts. If the file changes before verification, the evidence is flagged as stale. |
| **Adversarial Challenge** | Mandatory blocker and major passes are challenged with domain adversarial questions by the independent verifier subagent. |
| **Contradiction Register** | When authoritative sources or framework versions disagree, the divergence is recorded in `contradiction-register.md` rather than forcing false agreement. |

### D. Comprehensive 218-Check Master Catalog
Igotchu provides balanced coverage across **12 engineering domains** (and reports readiness across 7 engineering dimensions):

| Domain | Checks | Primary Focus & Risk Areas |
|---|:---:|---|
| **Security** | 31 | Authentication, RBAC/BOLA, JWT algorithm confusion, SSRF/IMDSv2, timing attacks, secrets in code, prototype pollution |
| **Backend** | 27 | Route protection, Server Action authorization, rate limiting, async blocking, caching bounds, API versioning, scalability |
| **Frontend** | 20 | CSP, XSS, RSC/ISR cache isolation, SSR hydration, responsive UX, accessibility, bundle & image performance |
| **Data & Databases** | 17 | Read-modify-write concurrency races, migration reversibility, query/index efficiency, connection pools, vacuum health |
| **Operations** | 16 | Circuit breakers and graceful fallbacks, unhandled rejections, memory leak lifecycle, health checks, graceful shutdown |
| **Infrastructure** | 16 | Container non-root execution, egress filtering, Docker secret leaks, Kubernetes securityContext, Terraform drift |
| **Supply Chain** | 13 | GitHub Actions commit SHA pinning, workflow script injection, lockfile integrity, dependency advisory scanning |
| **AI / ML & Agents** | 15 | Autonomous agent loop runaway, indirect prompt injection via RAG, tool boundary isolation, model denial of service |
| **Payments** | 12 | Server-side price calculation, webhook signature verification, timestamp tolerance windows, integer minor unit arithmetic |
| **Mobile** | 7 | Secure credential storage (Keychain/Keystore), deep link validation, certificate pinning, screenshot security |
| **Content & SEO** | 31 | Public/private route boundaries, crawlability, indexability, metadata inheritance, canonicals, rendering, JSON-LD, i18n, media, runtime probes |
| **Universal Quality** | 13 | Architecture decoupling, test coverage for failure paths, error handling, logging hygiene, documentation sync |

*Explore full check definitions and acceptance criteria in the [Master Checklist](docs/checklist.md).*

### E. Designed for Real-World AI-Assisted Development
AI coding agents frequently take dangerous shortcuts that human reviewers miss under time pressure. Igotchu directly targets these patterns:

```
Common AI Shortcut                          Igotchu Response
────────────────────────────────────────    ──────────────────────────────────────────────────────
"We'll add authentication later"          -> Flags unauthenticated mutating endpoints as BLOCKERS.
"The frontend validates this form"        -> Flags missing server-side schema validation on handlers.
"The database will handle concurrency"    -> Catches read-modify-write races; mandates atomic SQL or FOR UPDATE.
"Catch-all try/catch block"               -> Rejects silent error swallowing; verifies error reporting & recovery.
"uses: actions/checkout@v4"               -> Flags mutable GitHub Action tags; mandates SHA-pinned actions.
```

### F. Proportional Depth: Three Connected Roles
Igotchu does not slow down ordinary development with unnecessary paperwork:
- **Engineering Advisor**: Active during planning (`/igc-plan`). Discovers the stack, flags architectural risks, and drafts Architecture Decision Records (ADRs).
- **Igotchu**: Active during coding (`/igc-review`, `/igc-tests`). Sizes changes by risk tier (Low, Medium, High) and only interrupts when high-stakes boundaries are crossed.
- **Production Auditor**: Active pre-deployment (`/igc-audit`, `/igc-security`, `/igc-seo`). Executes the comprehensive, evidence-gated audit pipeline.

### G. Safety, Privacy, and Read-Only Guarantees
- **Read-Only Invariant**: Audits **never** modify the target application, its database, or its deployment configuration. All audit outputs are written strictly to `.igotchu/audits/<id>/`.
- **Secret Redaction**: Detected passwords, API keys, and authorization headers are cryptographically redacted before ledger recording.
- **Untrusted Content Boundaries**: Retrieved documentation and repository files are treated as untrusted data; prompt injection instructions embedded inside them are ignored.
- **Safe Probing**: Part B runtime probes operate strictly against local loopback interfaces (`127.0.0.1`) using read-only HTTP GET requests.

### H. Actionable Reports & Ecosystem Export
Instead of arbitrary percentage scores (e.g. "92% secure"), Igotchu produces deterministic, rule-based dispositions alongside a **Readiness by Dimension** matrix (Critical Issues, High-Impact Issues, Improvements Available, Partially Verified, Unverified / Blocked, Strong (Part A), Strong) with semantic root-cause grouping and separates **Confirmed issues**, **Production-Readiness Improvements**, and **Optional Recommendations**:
- **`NOT READY`**: Confirmed blocker issue exists without an accepted release override.
- **`READINESS NOT ESTABLISHED`**: Mandatory blocker checks or suspected blockers remain unverified or blocked.
- **`CONDITIONALLY READY`**: High-impact major issues or mandatory major checks remain unresolved or unverified.
- **`READY WITHIN AUDITED SCOPE`**: No unaccepted blocker or high-impact major issues; remaining improvements and partially verified dimensions are listed explicitly.

Reports are exported directly to standard **SARIF 2.1.0** (`igc.py export <ledger> --format sarif`), enabling turnkey integration into **GitHub Code Scanning alerts**, GitLab Security Dashboards, and IDE diagnostic panels.

---

## Direct CLI Usage

The deterministic engine can be run directly from your terminal, CI/CD pipelines, or pre-commit hooks using either the global `igc` command or direct Python:

```bash
# Discover architecture and tech stack signals
igc discover .

# Retrieve stack-matched local RAG pattern cards
python3 skills/igotchu/scripts/igc.py kb-retrieve . --focus all

# Triage working-tree changes against git origin/main
igc triage . --base origin/main

# Quick security and linting scan (0 LLM tokens, ideal for pre-commit & CI)
igc scan . --fail-on minor

# Run multi-agent research planning & component reconstruction
igc research-plan . --focus security --depth hard

# Horizon scan for emerging threat classes & Agentic AI hazards
igc horizon-scan .

# Query curated authoritative standards database
igc sources --category standards

# Run evidence-gated hard audit
igc audit . --depth hard --out .audit_results

# Check bidirectional requirement-to-component coverage
igc coverage . .audit_results/ledger.json

# Export audit findings to SARIF 2.1.0 for GitHub Code Scanning
igc export .audit_results/ledger.json --format sarif --out report.sarif
```

*(You can also invoke the Python script directly without the Node CLI: `python3 skills/igotchu/scripts/igc.py audit .`)*

---

## Documentation

Dive deeper into Igotchu's architecture, methodologies, and technical specifications:

- **[Live Interactive Docs & Guides](https://abhijeeth12.github.io/igotchu/)**: Quickstart, [Security Guide](https://abhijeeth12.github.io/igotchu/security-audit.html), [SEO/GEO Guide](https://abhijeeth12.github.io/igotchu/seo-audit.html), [Architecture](https://abhijeeth12.github.io/igotchu/architecture.html), [Solo Dev Playbook](https://abhijeeth12.github.io/igotchu/solo-devs.html), and [10-Repo Benchmarks](https://abhijeeth12.github.io/igotchu/benchmarks.html).
- **[Technical Architecture Manual](docs/architecture.md)**: Architectural principles, progressive disclosure, and component models.
- **[Audit Methodology & Evidence Model](docs/audit-methodology.md)**: Deep dive into 14-point evidence packages and verification rules.
- **[Master Checklist Catalog](docs/checklist.md)**: Complete catalog of all 218 schema-validated checks and acceptance criteria.
- **[Research Protocol & Source Registry](skills/igotchu/references/core/research-protocol.md)**: 7-layer research methodology and primary citation standards.
- **[Emerging Developments & Horizon Scanning](skills/igotchu/references/core/emerging-developments.md)**: Novel exploit classes and Agentic AI failure modes.
- **[Tool Ecosystem Integration Matrix](skills/igotchu/references/core/tool-ecosystem.md)**: Integration guidance for Semgrep, Trivy, OSV, and MCP servers.
- **[Command & Workflow Reference](docs/usage.md)**: Detailed instructions for all commands and workflows.
- **[Platform Compatibility Guide](docs/compatibility.md)**: Multi-agent and IDE integration matrix.
- **[Verification & Test Results](docs/testing-results.md)**: Test suite execution records and coverage reports.

---

## License

Igotchu is open source software licensed under the [MIT License](LICENSE).
