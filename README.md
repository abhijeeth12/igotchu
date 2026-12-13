<div align="center">

# Igotchu

<img src="assets/igotchu-meme.jpg" alt="I got you bro" width="260" />

### *"I got you, bro."*
**Repository-Aware Engineering Assurance & Evidence-Gated Production Auditing for AI-Built Software**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![npm: package](https://img.shields.io/badge/npm-igotchu-CB3837.svg?logo=npm&logoColor=white)](https://www.npmjs.com/package/igotchu)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Catalog: 189 Checks](https://img.shields.io/badge/Checks-189_Validated-success.svg)](docs/checklist.md)
[![Tests: 101 Passing](https://img.shields.io/badge/Tests-101%20Passed-brightgreen.svg)](docs/testing-results.md)
[![SARIF: 2.1.0](https://img.shields.io/badge/SARIF-2.1.0_Export-orange.svg)](docs/audit-methodology.md)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero_(Stdlib)-blueviolet.svg)](docs/architecture.md)

*AI coding agents let you ship applications in minutes—but fast code is rarely production-ready. Before you push to prod, **Igotchu** audits what AI builds.*

</div>

---

## What is Igotchu?

AI coding agents make it effortless to build web applications, APIs, and background services in minutes. But speed often hides critical production hazards: missing authentication checks, subtle database race conditions, unhandled failure paths, and fragile deployment configurations.

**Igotchu** solves this problem. It is a unified, research-driven engineering assurance system for AI coding agents. Instead of relying on rigid linting checklists or ungrounded LLM code reviews, Igotchu reconstructs your repository's actual architecture, independently discovers the requirements specific to your stack, and gates release readiness behind **verifiable physical evidence** and **blind adversarial verification**.

---

## Quick Setup
## Quick Setup (1-Command Install)

Igotchu runs anywhere with **zero external dependencies** (Python 3.9+ standard library only).
Install and configure Igotchu across all your AI coding assistants in seconds with **zero repository cloning, zero zip extraction, and zero external runtime dependencies**.

Choose your AI coding environment:
### Option A: Install via NPX / NPM (Recommended)

Run directly with **npx** (auto-detects all installed assistants on your machine):

```bash
# -----------------------------------------------------------------------------
# 1. Claude Code
# -----------------------------------------------------------------------------
/plugin marketplace add ./path/to/igotchu
/plugin install igotchu@igotchu-marketplace
npx igotchu install
```

# -----------------------------------------------------------------------------
# 2. Antigravity (Google AGY / Gemini CLI)
# -----------------------------------------------------------------------------
# Windows (PowerShell):
.\install.ps1 -Agent antigravity -Scope user
# Linux / macOS:
./install.sh --agent antigravity --scope user
Or install globally to use the convenient `eg` command anytime:

# -----------------------------------------------------------------------------
# 3. Cursor IDE
# -----------------------------------------------------------------------------
# Windows (PowerShell):
.\install.ps1 -Agent cursor -Scope user
# Linux / macOS:
./install.sh --agent cursor --scope user
```bash
npm install -g igotchu
igc install
```

# -----------------------------------------------------------------------------
# 4. OpenAI Codex & Agent Skills Hosts
# -----------------------------------------------------------------------------
# Windows (PowerShell):
.\install.ps1 -Agent codex -Scope user
# Linux / macOS:
./install.sh --agent codex --scope user
**Target a specific AI assistant directly:**
```bash
igc install cursor        # Cursor IDE (~/.cursor/skills - syncs to Cloud Agents)
igc install claude        # Claude Code (~/.claude/skills)
igc install antigravity   # Google Antigravity & AGY (~/.gemini/config/skills)
igc install copilot       # GitHub Copilot (~/.copilot/skills)
igc install codex         # OpenAI Codex & Universal Agent Standard (~/.agents/skills)
igc install windsurf      # Windsurf (~/.agents/skills)
igc install opencode      # OpenCode (~/.config/opencode/skills)
igc install --all         # Install across all supported environments at once
```

# -----------------------------------------------------------------------------
# 5. OpenCode & GitHub Copilot
# -----------------------------------------------------------------------------
# Windows (PowerShell):
.\install.ps1 -Agent opencode -Scope user
# Linux / macOS:
./install.sh --agent opencode --scope user
---

# -----------------------------------------------------------------------------
# 6. Standalone Python CLI (CI / Automated Pipelines)
# -----------------------------------------------------------------------------
git clone https://github.com/abhijeeth12/igotchu.git
cd igotchu
python3 skills/igotchu/scripts/igc.py validate --catalog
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

---

### Diagnostics & Management

```bash
igc doctor          # Inspect detected agents, skill installation status & runtime health
igc update          # Refresh installed skills to the latest bundled release
igc list            # View all supported AI coding assistants and their resolved skill paths
```

---

## Usage
## 3-Step Effortless Workflow

Run these commands directly in your AI chat inside the repository you want to inspect.
```
┌────────────────────────────────┐     ┌────────────────────────────────┐     ┌────────────────────────────────┐
│   1. One Command to Install    │ ──> │ 2. One Slash Command to Init   │ ──> │  3. One Slash Command to Audit │
│   npx igotchu     │     │             /init              │     │          /hard-audit           │
└────────────────────────────────┘     └────────────────────────────────┘     └────────────────────────────────┘
```

### Step 1: Initialize Your Repository with `/init`
### Step 1: Install
Run `npx igotchu install` once on your machine. All core skills and top-level slash command wrappers (`/init`, `/hard-audit`, `/audit`, `/security`, `/plan`, etc.) are placed into your coding assistant's skill directory.

Before running audits or reviews on a new project, run `/init` once:
### Step 2: Initialize with `/init`
Open your AI coding assistant inside the repository you want to inspect, and run:

```text
/init
```

**Why run `/init` first?**  
`/init` inspects your codebase to detect your exact tech stack (frameworks, databases, auth providers, queues, and cloud SDKs) and creates a `.igotchu/` living baseline. This gives the Guardian the architectural context it needs so all subsequent checks and audits are tailored specifically to your project rather than generic best practices.
*(Or run `igc init` directly in your terminal).*

### Step 2: Available Slash Commands
**What `/init` does:**  
It inspects your codebase to detect your exact tech stack (frameworks, databases, auth providers, queues, and cloud SDKs) and creates a `.igotchu/` living baseline. This gives the Guardian the architectural context it needs so all subsequent checks and audits are tailored specifically to your project rather than generic best practices.

Once initialized, use any of the specialized commands based on your current task:
### Step 3: Run Evidence-Gated Audits with `/hard-audit`

Execute your first audit:

```text
/hard-audit
```

Igotchu runs comprehensive architecture checks, gathers concrete physical proof of repository reality, and verifies release readiness.

---

### Available Slash Commands

Once installed, use any of the specialized commands based on your current task:

```text
# --- AUDIT COMMANDS (Pre-Deployment & Production Readiness) -------------------
/hard-audit        Deepest multi-agent audit: full research, evidence ledger & adversarial verification
/audit             Standard comprehensive production-readiness audit across all 12 domains
/security-audit    Targeted security audit: threat modeling, attack surface, supply chain & AI safety
/production-check  Operational release check: runbooks, database concurrency, infrastructure & recovery

# --- DEVELOPMENT COMMANDS (Everyday Engineering Workflows) --------------------
/plan              Pre-implementation architectural review, risk tiering & ADR generation
/review            Risk assessment and checklist review of your current branch or PR diff
/architecture      Evaluation of architectural decisions, component coupling & failure blast radius
/security          Trust boundary review, input validation & security checklist enforcement
/tests             Test plan evaluation, failure-path edge cases & test coverage gap analysis
/explain           Plain-English breakdown of an engineering standard, pattern, or risk

# --- LIVING BASELINE COMMANDS -------------------------------------------------
/init              Discover tech stack, establish living baseline & create .igotchu/
/context           Check for drift in project dependencies or stale research in the baseline
```

---

## An Important Note from the Senior Auditor 🐾

<p align="center">
  <img src="assets/guardian-cat.png" alt="Igotchu Senior Auditor Meme Cat" width="520">
</p>

The Senior Auditor spent 109 seconds running 97 unit tests, evaluating 189 catalog checks, and tracking down concurrency races so your users don't discover them in production.

If Igotchu saved you from a 2:00 AM production outage, an unauthenticated admin route, an unpinned CI action, or a subtle database double-spend, **please consider starring the repository on GitHub!** It keeps the auditor well-supplied with treats and purring contentedly.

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

Similarly, an application utilizing AI document processing requires investigation into indirect prompt injection via retrieval, tenant-scoped vector index filtering, agent loop recursion ceilings, and tool execution boundaries—requirements a generic checklist would never surface.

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

It uses these discoveries to formulate targeted research questions. The built-in 189-check catalog is the **starting baseline, not the ceiling**—the research engine identifies custom, stack-specific requirements that no pre-compiled checklist could anticipate.

### B. Multi-Stage Research & Horizon Scanning
During audits, Igotchu activates its **7-Layer Research Methodology**:
1. **Layer 1 — General Engineering**: Logging hygiene, error capture, unhandled rejection handlers, graceful shutdown.
2. **Layer 2 — Industry & Domain**: Multi-tenant isolation (SaaS), currency arithmetic and replay windows (FinTech), HIPAA/PII handling.
3. **Layer 3 — Tech-Stack Hardening**: Official documentation of exact versions (Express cookie defaults, PostgreSQL isolation levels, React 19 hydration).
4. **Layer 4 — Feature-Specific**: Requirements generated from actual capabilities (Stripe webhooks, JWT auth, Celery workers, RAG vector search).
5. **Layer 5 — Version Pitfalls**: Advisories affecting exact locked dependencies in `package-lock.json` or `poetry.lock`.
6. **Layer 6 — Horizon Scanning**: Rapidly evolving threats (`igc.py horizon-scan`) such as Agentic AI loop runaway, MCP tool boundary escapes, Next.js Server Action CSRF bypasses, and AWS IMDSv2 enforcement.
7. **Layer 7 — Real-World Incident Postmortems**: Empirical failure case studies showing how comparable systems failed in production.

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

### D. Comprehensive 189-Check Master Catalog
Igotchu provides deep coverage across **12 engineering domains**:

| Domain | Checks | Primary Focus & Risk Areas |
|---|:---:|---|
| **Security** | 31 | Authentication, RBAC/BOLA, JWT algorithm confusion, SSRF/IMDSv2, timing attacks, secrets in code, prototype pollution |
| **Backend** | 24 | Route protection, Server Action authorization, rate limiting, GraphQL query depth, distributed locks, input validation |
| **Frontend** | 18 | Content Security Policy, XSS, RSC/ISR cache poisoning, SSR hydration mismatch, client storage security, sensitive data in bundle |
| **Data & Databases** | 16 | Read-modify-write concurrency races, migration reversibility, connection pool limits, vacuum health, missing transaction boundaries |
| **Operations** | 16 | Circuit breakers on external HTTP, unhandled promise rejections, memory leak lifecycle, health check validity, graceful shutdown |
| **Infrastructure** | 16 | Container non-root execution, egress filtering, Docker secret leaks, Kubernetes securityContext, Terraform drift |
| **Supply Chain** | 13 | GitHub Actions commit SHA pinning, workflow script injection, lockfile integrity, dependency advisory scanning |
| **AI / ML & Agents** | 15 | Autonomous agent loop runaway, indirect prompt injection via RAG, tool boundary isolation, model denial of service |
| **Payments** | 12 | Server-side price calculation, webhook signature verification, timestamp tolerance windows, integer minor unit arithmetic |
| **Mobile** | 10 | Secure credential storage (Keychain/Keystore), deep link validation, certificate pinning, screenshot security |
| **Content & SEO** | 8 | Canonical tags, robots.txt, Open Graph meta tags, structured data validation, sitemap generation |
| **Universal Quality** | 9 | Test coverage for failure paths, error message leakage, logging hygiene, documentation sync |

*Explore full check definitions and acceptance criteria in the [Master Checklist](docs/checklist.md).*

### E. Designed for Real-World AI-Assisted Development
AI coding agents frequently take dangerous shortcuts that human reviewers miss under time pressure. Igotchu directly targets these patterns:

```
Common AI Shortcut                          Igotchu Response
────────────────────────────────────────    ──────────────────────────────────────────────────────
"We'll add authentication later"          → Flags unauthenticated mutating endpoints as BLOCKERS.
"The frontend validates this form"        → Flags missing server-side schema validation on handlers.
"The database will handle concurrency"    → Catches read-modify-write races; mandates atomic SQL or FOR UPDATE.
"Catch-all try/catch block"               → Rejects silent error swallowing; verifies error reporting & recovery.
"uses: actions/checkout@v4"               → Flags mutable GitHub Action tags; mandates SHA-pinned actions.
```

### F. Proportional Depth: Three Connected Roles
Igotchu does not slow down ordinary development with unnecessary paperwork:
- **Engineering Advisor**: Active during planning (`/plan`, `/architecture`). Discovers the stack, flags architectural risks, and drafts Architecture Decision Records (ADRs).
- **Igotchu**: Active during coding (`/review`, `/security`, `/tests`). Sizes changes by risk tier (Low, Medium, High) and only interrupts when high-stakes boundaries are crossed.
- **Production Auditor**: Active pre-deployment (`/audit`, `/hard-audit`). Executes the comprehensive, evidence-gated audit pipeline.

### G. Safety, Privacy, and Read-Only Guarantees
- **Read-Only Invariant**: Audits **never** modify the target application, its database, or its deployment configuration. All audit outputs are written strictly to `.igotchu/audits/<id>/`.
- **Secret Redaction**: Detected passwords, API keys, and authorization headers are cryptographically redacted before ledger recording.
- **Untrusted Content Boundaries**: Retrieved documentation and repository files are treated as untrusted data; prompt injection instructions embedded inside them are ignored.
- **Safe Probing**: Part B runtime probes operate strictly against local loopback interfaces (`127.0.0.1`) using read-only HTTP GET requests.

### H. Actionable Reports & Ecosystem Export
Instead of arbitrary percentage scores (e.g. "92% secure"), Igotchu produces deterministic, rule-based dispositions:
- **`NOT READY`**: Confirmed blocker issue exists without an accepted release override.
- **`READINESS NOT ESTABLISHED`**: Mandatory blocker or major checks remain unverified.
- **`CONDITIONALLY READY`**: Major issues exist but team has documented mitigation.
- **`READY WITHIN AUDITED SCOPE`**: All in-scope checks satisfy acceptance criteria with physical evidence.

Reports are exported directly to standard **SARIF 2.1.0** (`igc.py export <ledger> --format sarif`), enabling turnkey integration into **GitHub Code Scanning alerts**, GitLab Security Dashboards, and IDE diagnostic panels.

---

## Direct CLI Usage

The deterministic Python toolkit (`scripts/igc.py`) can be integrated into CI/CD pipelines, pre-commit hooks, or terminal workflows:
The deterministic engine can be run directly from your terminal, CI/CD pipelines, or pre-commit hooks using either the global `eg` command or direct Python:

```bash
# Discover architecture and tech stack signals
python3 skills/igotchu/scripts/igc.py discover .
igc discover .

# Triage working-tree changes against git origin/main
python3 skills/igotchu/scripts/igc.py triage . --base origin/main
igc triage . --base origin/main

# Quick security and linting scan (ideal for pre-commit & CI)
igc scan . --fail-on minor

# Run multi-agent research planning & component reconstruction
python3 skills/igotchu/scripts/igc.py research-plan . --focus security --depth hard
igc research-plan . --focus security --depth hard

# Horizon scan for emerging threat classes & Agentic AI hazards
python3 skills/igotchu/scripts/igc.py horizon-scan .
igc horizon-scan .

# Query curated authoritative standards database
python3 skills/igotchu/scripts/igc.py sources --category standards

# Run evidence-gated hard audit
python3 skills/igotchu/scripts/igc.py audit . --depth hard --out .audit_results
igc audit . --depth hard --out .audit_results

# Check bidirectional requirement-to-component coverage
python3 skills/igotchu/scripts/igc.py coverage . .audit_results/ledger.json
igc coverage . .audit_results/ledger.json

# Export audit findings to SARIF 2.1.0 for GitHub Code Scanning
python3 skills/igotchu/scripts/igc.py export .audit_results/ledger.json --format sarif --out report.sarif
igc export .audit_results/ledger.json --format sarif --out report.sarif
```

*(You can also invoke the Python script directly without the Node CLI: `python3 skills/igotchu/scripts/igc.py audit .`)*

---

## Documentation

Dive deeper into Igotchu's architecture, methodologies, and technical specifications:

- **[Technical Architecture Manual](docs/architecture.md)** — Architectural principles, progressive disclosure, and component models.
- **[Audit Methodology & Evidence Model](docs/audit-methodology.md)** — Deep dive into 14-point evidence packages and verification rules.
- **[Master Checklist Catalog](docs/checklist.md)** — Complete catalog of all 189 schema-validated checks and acceptance criteria.
- **[Research Protocol & Source Registry](skills/igotchu/references/core/research-protocol.md)** — 7-layer research methodology and primary citation standards.
- **[Emerging Developments & Horizon Scanning](skills/igotchu/references/core/emerging-developments.md)** — Novel exploit classes and Agentic AI failure modes.
- **[Tool Ecosystem Integration Matrix](skills/igotchu/references/core/tool-ecosystem.md)** — Integration guidance for Semgrep, Trivy, OSV, and MCP servers.
- **[Command & Workflow Reference](docs/usage.md)** — Detailed instructions for all 12 operational modes.
- **[Platform Compatibility Guide](docs/compatibility.md)** — Multi-agent and IDE integration matrix.
- **[Verification & Test Results](docs/testing-results.md)** — Test suite execution records and coverage reports.

---

## License

Igotchu is open source software licensed under the [MIT License](LICENSE).
