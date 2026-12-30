# Known limitations and roadmap

## Current baseline (`v1.2.4`)

Capabilities shipped since `0.1.0`:
- Unified Node installer and CLI wrapper (`npx igotchu install`, `igc <command>`) across 8 agent ecosystems plus standalone shell installers (`install.sh`, `install.ps1`) and Vercel Agent Skills (`npx skills add abhijeeth12/igotchu --all`).
- 218 schema-validated checks across 12 engineering domains (including a 31-check Content & SEO / GEO domain) and 7 readiness dimensions.
- Sparse BM25-style local knowledge base (`igc kb-retrieve`), 7-layer pre-audit research orchestration (`research-plan`, `research`, `research-verify`), and `horizon-scan`.
- Domain-sharded review queues (`queues/*.md`), cross-process file locking, blind adversarial verification (`igc-verifier`), SARIF 2.1.0 export (`igc export --format sarif`), interactive HTML audit dashboard (`igc dashboard`), and Go ConnectRPC / Prisma / HCL IAM / Playwright DOM parity detectors and probes.

## Remaining limitations

**Activation and automation**
- A skill is loaded on demand. Nothing guarantees it inspects every change in every session; the model decides from the description. For deterministic coverage use the opt-in hook (Claude Code), the CI scan (`adapters/ci/igotchu-scan.yml`), or the pre-commit hook.
- Multi-agent blind verification runs natively where subagents are supported (exercised end-to-end on Claude Code and Antigravity). Other hosts fall back to a fresh session or disciplined second pass.

**Deterministic detectors**
- Pattern- and heuristic-based (plus Python `ast` checks), not full cross-file compiler data-flow graphs. They establish candidates and presence/absence facts; judgement-based checks stay `UNVERIFIED` until the agent inspects code and records evidence.
- Route inventory covers Express/Koa/Fastify/Hono, NestJS, FastAPI, Flask, Go (`net/http`, Gin, Echo, ConnectRPC, gRPC-Gateway), and Next.js App/Pages Router plus Server Actions; Django URLconfs, Rails, Spring, and Laravel rely further on agent inspection.
- TOML/YAML parsing is regex-based (Python 3.9+ stdlib constraint); exotic multi-line manifests may require agent confirmation.
- Secrets: built-in patterns scan the working tree; full git commit history scanning requires `gitleaks` (`SEC-SECRETS-003` reports `BLOCKED` otherwise).
- Dependency advisories use `--online` plus `osv-scanner` or `npm audit`, supplemented by lockfile extraction (`package-lock.json`, `pnpm-lock.yaml`, `bun.lock`, `go.mod`, `uv.lock`, `poetry.lock`, `requirements.txt`) during pre-audit web research; `pip-audit` and `govulncheck` are recommended as external tools.
- Monorepo audits isolate per-unit signals in discovery, while audit ledgers remain repository-wide with unit attribution through file paths.

**Evidence model**
- Part B runtime probes are limited to safe `GET`/`HEAD` checks on loopback (or explicitly allowed `--allow-host`) targets, with strict per-hop SSRF validation. Live Core Web Vitals and production CDN headers stay `BLOCKED` without `--base-url`.
- Part C operational evidence (backup restore drills, alert routing, DR drills) is user-attested (`--evidence-kind user`) and stays `BLOCKED` until provided.

## Roadmap

1. Per-unit ledgers and baselines for large multi-service monorepos.
2. Deeper AST / tree-sitter optional backend (with pure-stdlib fallback) plus Django, Rails, Spring, and Laravel route extractors.
3. Optional external runner adapters for `pip-audit`, `govulncheck`, `zizmor`, `squawk`, `checkov`, and `semgrep` with reachability correlation.
4. Authenticated multi-role Part B authz-matrix probes (account A vs account B) and disposable migration rehearsal runners.
5. GitHub PR comment integration and expanded behavioral eval fixtures (paired buggy vs clean canary false-positive tests).

## Sustainability without charging for the core

The core skill, 218-check catalog, local RAG knowledge base, and zero-dependency toolkit remain MIT-licensed and free. Optional separate offerings (hosted audit history trends, regularly re-verified enterprise compliance packs, or team onboarding) could fund long-term maintenance without gating any core engine capability.
