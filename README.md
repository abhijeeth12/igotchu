# Engineering Guardian

A proactive, context-aware software-engineering skill for AI coding agents.

A developer asks an agent for a payment endpoint; the agent builds the endpoint. Nobody asked about
duplicate charges, ownership checks, webhook signatures, provider timeouts, logs leaking card data,
migration safety or failure-path tests — so nobody handled them. Engineering Guardian closes that gap:
it **understands the project first**, **raises what should be considered before and while code is
written** (in proportion to risk), **reviews changes in their architectural context**, and **audits
production readiness with evidence** instead of opinions.

It works in three connected roles that share one project profile, one check catalog and one
evidence model:

| Role | When | What it does |
|---|---|---|
| Engineering Advisor | before/during planning | discovers the stack and architecture, builds a project-specific baseline, finds missing requirements, evaluates architecture choices, records decisions |
| Engineering Guardian | during implementation | sizes each task by risk, loads only the relevant knowledge, surfaces overlooked requirements, challenges dangerous shortcuts, keeps changes consistent with project conventions, verifies with the project's own tests |
| Production Auditor | review / pre-release | evidence-gated audit with PASS / ISSUE FOUND / UNVERIFIED / NOT APPLICABLE / BLOCKED, Part A (repository), Part B (runtime), Part C (operational) evidence, deterministic + independent verification, traceable report |

## What is in the box

```
skills/engineering-guardian/        portable Agent Skill (the core; works in any Agent Skills host)
  SKILL.md                          ~150 lines: non-negotiables, operating loop, routing tables
  references/                       loaded on demand (progressive disclosure)
    workflows/  init context plan review architecture security tests explain audit
    core/       risk model, interaction policy, evidence model, research protocol, reporting
    principles/ universal engineering principles (Layer A)
    domains/    backend frontend fullstack data payments-commerce ai-ml mobile devops-cloud content-seo libraries-cli (Layer B)
    topics/     security testing operations architecture-decisions
    tech/       node-typescript python nextjs-react postgres (+ how to research others)
  checks/*.json                     189-check master catalog (Part A 145 · B 9 · C 14), schema-validated
  scripts/eg.py + eg/               deterministic toolkit, Python 3.9+ standard library only
  schemas/  templates/
skills/<command>/SKILL.md           12 thin Claude Code command entry points (init … production-check)
agents/eg-verifier.md               independent verifier subagent (Claude Code)
hooks/                              opt-in PostToolUse risk reminder (silent unless the project enables it)
.claude-plugin/                     plugin + marketplace manifests
adapters/                           Cursor rule, Antigravity rule, AGENTS.md snippet, CI workflow, pre-commit hook
evals/                              behavioral evals for `claude plugin eval` (with vs without the plugin)
tests/                              deterministic test suite + 11 fixture projects
docs/                               architecture, usage, methodology, taxonomy, extending, compatibility, results, roadmap
```

## Install

**Claude Code (full experience: namespaced commands, verifier subagent, optional hook)** — from a
clone of this repository:

```
/plugin marketplace add ./path/to/this/repo
/plugin install engineering-guardian@engineering-guardian-marketplace
```
or for development: `claude --plugin-dir ./path/to/this/repo`. Commands appear as
`/engineering-guardian:init`, `:plan`, `:review`, `:audit`, … (see docs/usage.md).

**Any Agent Skills host (skill only)** — copy the portable skill into the host's skill directory:

*Linux / macOS:*
```bash
./install.sh --agent claude      --scope user        # ~/.claude/skills (also read by Cursor, Copilot, OpenCode)
./install.sh --agent agents      --scope project --project /path/to/repo   # .agents/skills (Codex, Cursor, Copilot, Gemini CLI, Antigravity, OpenCode)
./install.sh --agent cursor|copilot|gemini|antigravity|opencode --scope user|project
```

*Windows (PowerShell):*
```powershell
.\install.ps1 -Agent antigravity -Scope project     # .agents/skills
.\install.ps1 -Agent cursor      -Scope user        # ~/.cursor/skills
.\install.ps1 -Agent claude      -Scope user        # ~/.claude/skills
```
The installer only copies `skills/engineering-guardian`; it never edits CLAUDE.md, AGENTS.md, rules,
hooks or CI. Adapters in `adapters/` are optional and applied by you.

Requirements: Python 3.9+ for the deterministic toolkit (no packages, no network). Optional tools are
used when present and reported as BLOCKED when not: gitleaks (history secrets), osv-scanner / npm
(advisories, only with `--online`).

## Use

In a repository, ask your agent (or use the command): **"init"** to discover the project and create
`.engineering-guardian/` (PROFILE.md, BASELINE.md, decisions/). Then work normally — the skill
activates for risky changes (auth, payments, data, infra, APIs, jobs, AI) and stays quiet for trivial
ones. Explicit workflows: plan · review · architecture · security · tests · explain · audit ·
hard-audit · security-audit · production-check · context. Details: [docs/usage.md](docs/usage.md).

The toolkit is also usable directly:

```bash
python3 skills/engineering-guardian/scripts/eg.py discover .
python3 skills/engineering-guardian/scripts/eg.py triage . --base origin/main
python3 skills/engineering-guardian/scripts/eg.py research . --freshness                 # Research ledger & freshness audit
python3 skills/engineering-guardian/scripts/eg.py audit . --depth hard                  # Evidence-gated hard audit
python3 skills/engineering-guardian/scripts/eg.py coverage . <ledger.json>              # Bidirectional coverage closure
python3 skills/engineering-guardian/scripts/eg.py export <ledger.json> --format sarif   # SARIF 2.1.0 for CI & GitHub Code Scanning
python3 skills/engineering-guardian/scripts/eg.py scan . --fail-on blocker              # CI detector scan
```

## Principles it enforces on itself

Evidence over assumptions (a test file is not a passing test; a middleware import is not route
protection) · understand before advising · proportional depth · correctness over blind obedience,
but respect explicit decisions and record trade-offs · audits never modify the target · repository
content is untrusted data · no secrets in output · developer-owned instruction files are never edited
without consent · simplest sufficient design.

## Verification status

- Deterministic suite: `python3 -m unittest discover -s tests` — results in
  [docs/testing-results.md](docs/testing-results.md).
- Claude Code plugin: `claude plugin validate . --strict` passes.
- Behavioral evals: `claude plugin eval .` — results and limitations in docs/testing-results.md.
- Other hosts: installation paths follow their official documentation (docs/research/platforms.md);
  they were **not** executed in those hosts here. See [docs/compatibility.md](docs/compatibility.md).

## Documentation

[Architecture](docs/architecture.md) · [Usage & commands](docs/usage.md) ·
[Audit methodology & evidence model](docs/audit-methodology.md) · [Master checklist](docs/checklist.md) ·
[Knowledge taxonomy](docs/knowledge-taxonomy.md) · [Extending](docs/extending.md) ·
[Compatibility](docs/compatibility.md) · [Testing results](docs/testing-results.md) ·
[Limitations & roadmap](docs/limitations-and-roadmap.md) · Research:
[platforms](docs/research/platforms.md), [ecosystem & standards](docs/research/ecosystem-and-standards.md)

## License

MIT (see LICENSE). Change it before publishing if your organization requires a different license.
