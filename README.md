# Engineering Guardian

**Repository-Aware Engineering Assurance & Evidence-Gated Production Auditing for AI-Built Software**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Catalog: 189 Checks](https://img.shields.io/badge/Checks-189_Validated-success.svg)](docs/checklist.md)
[![Tests: 97 Passing](https://img.shields.io/badge/Tests-97%20Passed-brightgreen.svg)](docs/testing-results.md)
[![SARIF: 2.1.0](https://img.shields.io/badge/SARIF-2.1.0_Export-orange.svg)](docs/audit-methodology.md)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero_(Stdlib)-blueviolet.svg)](docs/architecture.md)

*New here? Start with [Quick Setup](#quick-setup) and [Available Slash Commands](#available-slash-commands). Want to understand why its reports are trustworthy? Read [Why Should Developers Trust Its Reports?](#why-should-developers-trust-its-reports) and explore [Why Engineering Guardian is Different](#why-engineering-guardian-is-different).*

---

## What is Engineering Guardian?

AI coding agents allow developers to build websites, APIs, background services, and entire SaaS applications in minutes. However, building quickly does not make software production-ready—critical hazards involving authentication boundaries, database concurrency, unhandled failure paths, external API resilience, and deployment configurations frequently go unnoticed.

Engineering Guardian was created primarily to solve this challenge. Rather than forcing developers to search for separate linters, scanners, and generic checklists, it provides a unified, research-driven engineering assurance system that first reconstructs the application's actual architecture, independently discovers the requirements that matter to that specific stack, and gates release readiness behind deterministic physical evidence and blind adversarial verification.

---

## Why Should Developers Trust Its Reports?

Most auditing tools and AI coding skills fall into one of two traps: they either run a rigid, generic checklist that misses application-specific hazards, or they ask an LLM to "review the code" and produce a wall of confident-sounding, unverified opinions.

Engineering Guardian separates assessment into three distinct, evidence-gated mechanisms:

```
[ 1. Repository-Driven Research ]  ──>  Discovers what requirements and risks actually apply
[ 2. Evidence-Gated Auditing     ]  ──>  Captures concrete, physical proof of repository reality
[ 3. Adversarial Verification   ]  ──>  Independently challenges claims and attempts to refute them
```

### 1. Research Discovers What Needs to Be Checked
Before evaluating a single rule, Engineering Guardian reconstructs the repository: public versus protected routes, database models, migrations, authentication guards, background queues, and external clients. It queries an Authoritative Source Registry (NIST SSDF, OWASP ASVS/LLM/API, CISA KEV, W3C WCAG, SRE postmortems) and conducts horizon scanning for emerging threat classes (Agentic AI loops, Next.js Server Action bypasses, AWS IMDSv2 token enforcement).

*Why this matters:* A generic security checklist might only verify that a webhook signature check exists. A research-driven audit on a Stripe payment integration investigates duplicate webhook delivery, timestamp tolerance windows against replay attacks, integer decimal precision in currency arithmetic, database idempotency keys, transaction boundaries, and refund atomicity. 

Similarly, an application utilizing AI document processing requires investigation into indirect prompt injection via retrieval, tenant-scoped vector index filtering, agent loop recursion ceilings, and tool execution boundaries—requirements a generic checklist would never surface.

### 2. Physical Evidence Determines Repository Reality
A claim is never accepted on assumption. Engineering Guardian enforces structured **14-point evidence packages** containing exact `file:line` locations, SHA-256 file hashes, observed code excerpts, execution outputs, and evaluated counterevidence.

Every check resolves to one of five explicit states:
- **`PASS`**: Concrete physical evidence satisfies the exact acceptance criterion within the audited scope.
- **`ISSUE FOUND`**: Verifiable evidence demonstrates a non-compliant or hazardous implementation, classified with independent severity and confidence.
- **`UNVERIFIED`**: Insufficient evidence exists in the codebase. **`UNVERIFIED` is never treated as a pass.**
- **`NOT APPLICABLE`**: Proven not to apply based on positive absence evidence across all discovered entry points.
- **`BLOCKED`**: The check requires runtime (`Part B`) or operational (`Part C`) evidence that a static repository inspection cannot provide.

### 3. Blind Adversarial Verification
To prevent confirmation bias, audit claims do not rely on the collecting agent's word. A dedicated independent verifier subagent (`eg-verifier`) receives `challenge.md` containing stripped claims, acceptance criteria, and **Domain Adversarial Challenge Questions** (e.g., *"Does any alternative router bypass this middleware?"*, *"Is this protection mocked or bypassed in production?"*, *"Can concurrent requests trigger a double-spend before this row lock?"*). The verifier must re-derive the verdict from the source code before any blocker or major pass is confirmed.

> **Honest Engineering Guarantee**: Engineering Guardian is designed to maximize the discovery of genuine, repository-specific production risks while minimizing false positives and unsupported conclusions. **It does not guarantee 100% bug-free software or eliminate hallucinations entirely.** Instead, it ensures uncertainty, missing evidence, and unverified assumptions remain completely visible rather than hidden behind confident reports.

---

## Quick Setup

Engineering Guardian is free, open source, and built with **zero external runtime dependencies** (Python 3.9+ standard library only).

Choose your AI coding environment below:

```bash
# ------------------------------------------------------------------------------
# 1. Claude Code (Official Plugin with Namespaced Commands & eg-verifier Subagent)
# ------------------------------------------------------------------------------
/plugin marketplace add ./path/to/engineering-guardian
/plugin install engineering-guardian@engineering-guardian-marketplace
# Commands available as /engineering-guardian:init, :plan, :review, :audit, etc.

# ------------------------------------------------------------------------------
# 2. Antigravity (Google AGY / Gemini CLI)
# ------------------------------------------------------------------------------
# Windows (PowerShell):
.\install.ps1 -Agent antigravity -Scope user
# Linux / macOS:
./install.sh --agent antigravity --scope user
# Installs core engine + all 12 specialized slash commands (/hard-audit, /audit, etc.)

# ------------------------------------------------------------------------------
# 3. Cursor IDE
# ------------------------------------------------------------------------------
# Windows: .\install.ps1 -Agent cursor -Scope user
# Linux/macOS: ./install.sh --agent cursor --scope user
# Automatically syncs to ~/.cursor/skills and Cloud Agents; copies rules to .cursor/rules/

# ------------------------------------------------------------------------------
# 4. OpenAI Codex & Agent Skills Hosts
# ------------------------------------------------------------------------------
# Windows: .\install.ps1 -Agent codex -Scope user
# Linux/macOS: ./install.sh --agent codex --scope user

# ------------------------------------------------------------------------------
# 5. OpenCode & GitHub Copilot
# ------------------------------------------------------------------------------
# OpenCode: ./install.sh --agent opencode --scope user
# Copilot:  ./install.sh --agent copilot --scope user

# ------------------------------------------------------------------------------
# 6. Direct Python CLI (Standalone / CI / Headless Environments)
# ------------------------------------------------------------------------------
git clone https://github.com/abhijeeth12/engineering-guardian.git
cd engineering-guardian
python3 skills/engineering-guardian/scripts/eg.py validate --catalog
```

---

## Available Slash Commands

Engineering Guardian operates with **proportional depth**. Daily development commands remain lightweight and fast, while comprehensive multi-agent research is triggered by the specialized audit commands.

```text
# --- COMPREHENSIVE PRODUCTION AUDITING (Deep Research & Verification) ---------
/hard-audit [path] [--run-tests] [--online]   # Deepest audit: full multi-agent research, 14-point evidence, blind adversarial verification
/audit [path]                                # Standard production-readiness audit across all 12 domains
/security-audit [path]                       # Targeted security audit: threat modeling, attack surface, supply-chain, AI safety
/production-check [path]                     # Release-readiness audit: operational runbooks, DB concurrency, infra, recovery

# --- ACTIVE DEVELOPMENT & GUARDIAN WORKFLOWS (Lightweight & Proportional) ------
/plan [feature description]                  # Pre-implementation architectural planning, risk tiering, ADR drafting
/review [files | diff]                       # Architectural and risk review of current working tree or PR diff
/architecture [topic]                        # Evaluation of architectural choices, trade-offs, and failure blast radius
/security [topic]                            # Security-focused checklist and trust boundary review
/tests [module]                              # Test plan review, edge-case discovery, and test coverage planning
/explain [topic]                             # Plain-English explanation of an engineering decision, standard, or risk

# --- LIVING REPOSITORY BASELINE & ONBOARDING -----------------------------------
/init [path]                                 # Discover tech stack, establish living baseline, create .engineering-guardian/
/context [path]                              # Detect drift in technology signals or stale research in the living baseline
```

---

## Why Engineering Guardian is Different

### A. Repository-Specific Research Instead of Generic Checklists
Static checklists assume all applications are the same. Engineering Guardian first analyzes the repository's concrete characteristics:
- Discovered tech stack (exact framework versions, database drivers, ORMs, queues, cloud SDKs).
- Discovered components (public vs protected routes, database migrations, background workers, external webhooks).
- Trust boundaries and irreversible operations (payments, balance deductions, file uploads, role changes).

It uses these discoveries to formulate targeted research questions. The built-in 189-check catalog is the **starting baseline, not the ceiling**—the research engine identifies custom, stack-specific requirements that no pre-compiled checklist could anticipate.

### B. Multi-Stage Research & Horizon Scanning
During audits, Engineering Guardian activates its **7-Layer Research Methodology**:
1. **Layer 1 — General Engineering**: Logging hygiene, error capture, unhandled rejection handlers, graceful shutdown.
2. **Layer 2 — Industry & Domain**: Multi-tenant isolation (SaaS), currency arithmetic and replay windows (FinTech), HIPAA/PII handling.
3. **Layer 3 — Tech-Stack Hardening**: Official documentation of exact versions (Express cookie defaults, PostgreSQL isolation levels, React 19 hydration).
4. **Layer 4 — Feature-Specific**: Requirements generated from actual capabilities (Stripe webhooks, JWT auth, Celery workers, RAG vector search).
5. **Layer 5 — Version Pitfalls**: Advisories affecting exact locked dependencies in `package-lock.json` or `poetry.lock`.
6. **Layer 6 — Horizon Scanning**: Rapidly evolving threats (`eg.py horizon-scan`) such as Agentic AI loop runaway, MCP tool boundary escapes, Next.js Server Action CSRF bypasses, and AWS IMDSv2 enforcement.
7. **Layer 7 — Real-World Incident Postmortems**: Empirical failure case studies showing how comparable systems failed in production.

Authoritative citations are drawn exclusively from tier-1 sources via the built-in Source Registry (`eg.py sources`). SEO content farms and undated listicles are rejected.

### C. Hard Evidence Gates & Independent Verification
Engineering Guardian eliminates the hallucination problem by decoupling **assertion** from **verification**:

| Principle | How It Is Enforced |
|---|---|
| **No Passing Without Evidence** | A check marked `PASS` must cite physical file lines or command outputs that satisfy the catalog's exact acceptance criteria. |
| **No Silent N/A Demotions** | Marking a check `NOT APPLICABLE` requires positive proof of absence across the repository (e.g. searching for alternative implementations, external gateways, or renamed utilities). |
| **Physical Line & Hash Locking** | The ledger records file SHA-256 hashes and line excerpts. If the file changes before verification, the evidence is flagged as stale. |
| **Adversarial Challenge** | Mandatory blocker and major passes are challenged with domain adversarial questions by the independent verifier subagent. |
| **Contradiction Register** | When authoritative sources or framework versions disagree, the divergence is recorded in `contradiction-register.md` rather than forcing false agreement. |

### D. Comprehensive 189-Check Master Catalog
Engineering Guardian provides deep coverage across **12 engineering domains**:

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
AI coding agents frequently take dangerous shortcuts that human reviewers miss under time pressure. Engineering Guardian directly targets these patterns:

```
Common AI Shortcut                          Engineering Guardian Response
────────────────────────────────────────    ──────────────────────────────────────────────────────
"We'll add authentication later"          → Flags unauthenticated mutating endpoints as BLOCKERS.
"The frontend validates this form"        → Flags missing server-side schema validation on handlers.
"The database will handle concurrency"    → Catches read-modify-write races; mandates atomic SQL or FOR UPDATE.
"Catch-all try/catch block"               → Rejects silent error swallowing; verifies error reporting & recovery.
"uses: actions/checkout@v4"               → Flags mutable GitHub Action tags; mandates SHA-pinned actions.
```

### F. Proportional Depth: Three Connected Roles
Engineering Guardian does not slow down ordinary development with unnecessary paperwork:
- **Engineering Advisor**: Active during planning (`/plan`, `/architecture`). Discovers the stack, flags architectural risks, and drafts Architecture Decision Records (ADRs).
- **Engineering Guardian**: Active during coding (`/review`, `/security`, `/tests`). Sizes changes by risk tier (Low, Medium, High) and only interrupts when high-stakes boundaries are crossed.
- **Production Auditor**: Active pre-deployment (`/audit`, `/hard-audit`). Executes the comprehensive, evidence-gated audit pipeline.

### G. Safety, Privacy, and Read-Only Guarantees
- **Read-Only Invariant**: Audits **never** modify the target application, its database, or its deployment configuration. All audit outputs are written strictly to `.engineering-guardian/audits/<id>/`.
- **Secret Redaction**: Detected passwords, API keys, and authorization headers are cryptographically redacted before ledger recording.
- **Untrusted Content Boundaries**: Retrieved documentation and repository files are treated as untrusted data; prompt injection instructions embedded inside them are ignored.
- **Safe Probing**: Part B runtime probes operate strictly against local loopback interfaces (`127.0.0.1`) using read-only HTTP GET requests.

### H. Actionable Reports & Ecosystem Export
Instead of arbitrary percentage scores (e.g. "92% secure"), Engineering Guardian produces deterministic, rule-based dispositions:
- **`NOT READY`**: Confirmed blocker issue exists without an accepted release override.
- **`READINESS NOT ESTABLISHED`**: Mandatory blocker or major checks remain unverified.
- **`CONDITIONALLY READY`**: Major issues exist but team has documented mitigation.
- **`READY WITHIN AUDITED SCOPE`**: All in-scope checks satisfy acceptance criteria with physical evidence.

Reports are exported directly to standard **SARIF 2.1.0** (`eg.py export <ledger> --format sarif`), enabling turnkey integration into **GitHub Code Scanning alerts**, GitLab Security Dashboards, and IDE diagnostic panels.

---

## Direct CLI Usage

The deterministic Python toolkit (`scripts/eg.py`) can be integrated into CI/CD pipelines, pre-commit hooks, or terminal workflows:

```bash
# Discover architecture and tech stack signals
python3 skills/engineering-guardian/scripts/eg.py discover .

# Triage working-tree changes against git origin/main
python3 skills/engineering-guardian/scripts/eg.py triage . --base origin/main

# Run multi-agent research planning & component reconstruction
python3 skills/engineering-guardian/scripts/eg.py research-plan . --focus security --depth hard

# Horizon scan for emerging threat classes & Agentic AI hazards
python3 skills/engineering-guardian/scripts/eg.py horizon-scan .

# Query curated authoritative standards database
python3 skills/engineering-guardian/scripts/eg.py sources --category standards

# Run evidence-gated hard audit
python3 skills/engineering-guardian/scripts/eg.py audit . --depth hard --out .audit_results

# Check bidirectional requirement-to-component coverage
python3 skills/engineering-guardian/scripts/eg.py coverage . .audit_results/ledger.json

# Export audit findings to SARIF 2.1.0 for GitHub Code Scanning
python3 skills/engineering-guardian/scripts/eg.py export .audit_results/ledger.json --format sarif --out report.sarif
```

---

## An Important Note from the Senior Auditor 🐾

<p align="center">
  <img src="assets/guardian-cat.svg" alt="Engineering Guardian Senior Auditor Cat" width="480">
</p>

The Senior Auditor spent 109 seconds running 97 unit tests, evaluating 189 catalog checks, and tracking down concurrency races so your users don't discover them in production.

If Engineering Guardian saved you from a 2:00 AM production outage, an unauthenticated admin route, an unpinned CI action, or a subtle database double-spend, **please consider starring the repository on GitHub!** It keeps the auditor well-supplied with treats and purring contentedly.

---

## Documentation

Dive deeper into Engineering Guardian's architecture, methodologies, and technical specifications:

- **[Technical Architecture Manual](docs/architecture.md)** — Architectural principles, progressive disclosure, and component models.
- **[Audit Methodology & Evidence Model](docs/audit-methodology.md)** — Deep dive into 14-point evidence packages and verification rules.
- **[Master Checklist Catalog](docs/checklist.md)** — Complete catalog of all 189 schema-validated checks and acceptance criteria.
- **[Research Protocol & Source Registry](skills/engineering-guardian/references/core/research-protocol.md)** — 7-layer research methodology and primary citation standards.
- **[Emerging Developments & Horizon Scanning](skills/engineering-guardian/references/core/emerging-developments.md)** — Novel exploit classes and Agentic AI failure modes.
- **[Tool Ecosystem Integration Matrix](skills/engineering-guardian/references/core/tool-ecosystem.md)** — Integration guidance for Semgrep, Trivy, OSV, and MCP servers.
- **[Command & Workflow Reference](docs/usage.md)** — Detailed instructions for all 12 operational modes.
- **[Platform Compatibility Guide](docs/compatibility.md)** — Multi-agent and IDE integration matrix.
- **[Verification & Test Results](docs/testing-results.md)** — Test suite execution records and coverage reports.

---

## License

Engineering Guardian is open source software licensed under the [MIT License](LICENSE).
