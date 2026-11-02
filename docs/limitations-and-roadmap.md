# Known limitations and roadmap

## Limitations (current release 0.1.0)

**Activation and automation**
- A skill is loaded on demand. Nothing guarantees it inspects every change in every session; the model
  decides from the description. For deterministic coverage use the opt-in hook (Claude Code), the CI
  scan or the pre-commit hook.
- Only Claude Code was exercised end to end. Other hosts are supported by following their documented
  skill locations (see compatibility.md).

**Deterministic detectors**
- Pattern- and heuristic-based (no AST or data-flow analysis). They find candidates and presence/absence
  facts; judgement-based checks stay UNVERIFIED until the agent reviews them. Sink-complete checks (eval,
  shell exec, unsafe deserializers) cover JS/TS, Python, PHP and Go; other languages make them UNVERIFIED.
- Route inventory recognises Express/Koa/Fastify/Hono, NestJS, FastAPI, Flask, Go routers and Next.js
  route handlers/server actions; Django URLconfs, Rails, Spring and others rely on the agent.
- TOML/YAML parsing is regex-based (stdlib constraint); exotic manifests may be misread.
- Secrets: built-in patterns scan the working tree only; history needs gitleaks (BLOCKED otherwise).
- Dependency advisories need `--online` plus osv-scanner or npm; pip-audit/govulncheck are recommended
  but not wired in.
- Monorepo audits are repository-wide with unit attribution through file paths, not one ledger per unit.

**Evidence model**
- Independent verification depends on the host: in Claude Code a separate subagent; elsewhere a fresh
  session or a disciplined second pass. The tool enforces rules on evidence, not the reviewer's honesty.
- Part B probes are limited to safe GET/HEAD checks on loopback (or explicitly allowed) hosts.
- Part C evidence is user-attested (artifact id + description); the tool cannot authenticate it.

**Knowledge**
- Written as of 2026-11; framework specifics age. The research protocol tells agents when and how to
  re-verify; there is no automatic refresh.

## Roadmap

1. Per-unit ledgers and baselines for large monorepos; SARIF export (for code-scanning UIs).
2. More route/auth extractors (Django, Rails, Spring, Laravel, ASP.NET); optional tree-sitter backend
   when available, falling back to regex.
3. Wire pip-audit, govulncheck, zizmor, squawk, checkov, semgrep as optional detectors with
   reachability validation guidance.
4. Part B: authenticated authz-matrix probe from a declarative role/route map in a test environment;
   migration rehearsal runner against disposable databases; axe/Lighthouse runner.
5. Part C: structured evidence bundles (alert exports, restore drill templates) with expiry and owners.
6. Host adapters once verifiable end to end: Codex plugin + hooks, Cursor hooks, Agent Plugins 1.0.
7. PR integration: post review findings as PR comments via the host's GitHub tooling.
8. Organization standards packs (shared baselines, policy-as-data), incident-driven check authoring.
9. Larger behavioral eval suite (trigger rate, false-positive rate, proportionality) run in CI.

## Sustainability without charging for the core

The core skill, catalog and toolkit stay free and open. Optional, separate offerings could fund
maintenance without forking the methodology: hosted audit history and trend dashboards for teams;
curated, regularly re-verified technology packs (framework footguns, advisory validation guides);
organization standards packs and policy management; compliance evidence mapping (SOC 2, ISO 27001,
PCI DSS) built on Part C bundles; support and onboarding for teams. None of these belong in the
core architecture; they would consume the same ledger and catalog formats.
