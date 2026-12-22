# Engineering knowledge taxonomy

## Two layers

**Layer A — universal principles** (`references/principles/universal.md`): naming, readability,
separation of concerns, cohesion/coupling, contracts, error handling, validation and boundaries,
secrets, logging, testability, simplicity/complexity budget, DRY done right, dependencies, async and
resources, typing, defensive programming where justified, backward compatibility, documentation of
non-obvious decisions, technical debt as a recorded trade. Each principle states its purpose and its
typical misapplication (e.g. SRP producing hundreds of files).

**Layer B — domain and technology standards**, applied only when discovery shows they apply:

| Domain file | Applies when (signals) |
|---|---|
| backend.md | http_server, background_jobs, database |
| frontend.md | frontend_web, spa |
| fullstack.md | frontend_web + http_server in one repo/unit |
| data.md | database, migrations, data_pipeline |
| payments-commerce.md | payments |
| ai-ml.md | llm, rag, llm_tools, ml |
| mobile.md | mobile |
| devops-cloud.md | docker, kubernetes, terraform, ci, deploy_config |
| content-seo.md | content_site |
| libraries-cli.md | library |

Cross-cutting topics: `topics/security.md`, `topics/testing.md`, `topics/operations.md`,
`topics/architecture-decisions.md`. Technology footguns: `tech/` (Node/TypeScript, Python,
Next.js/React, PostgreSQL) plus `core/research-protocol.md` for technologies without a file.

**Layer C: local RAG knowledge base (`skills/igotchu/kb/`)** - structured domain Pattern Cards
(`kb/patterns/*.json`), focused Framework Guides (`kb/frameworks/*.md`), and Dated Standards &
Deprecation Timelines (`kb/standards/*.json`) covering security, supply chain, data/Postgres, backend,
frontend, AI/LLM/MCP, payments, infrastructure, mobile, operations, and SEO, retrieved selectively via
`igc.py kb-retrieve` and `igc.py triage` using stack, signal, file-trigger, and domain gating.

## Domain file contract

Every domain file has the same sections, in order (enforced by `tests/test_skill_package.py`):
When this applies · **Commonly overlooked — by task** (the proactive core: questions per task type, each
tied to a check ID) · Standards (Mandatory / Conditionally mandatory / Strongly recommended / Optional)
· Decisions and trade-offs · Don't overengineer (with trigger conditions) · How to verify · References
(primary sources).

## Signals vocabulary (discovery)

`any`, `code`, `http_server`, `frontend_web`, `spa`, `content_site`, `noindex_app`, `database`, `postgres`, `migrations`,
`auth`, `password_auth`, `jwt`, `cookies_session`, `payments`, `webhooks`, `background_jobs`, `cache`,
`file_upload`, `llm`, `rag`, `llm_tools`, `ml`, `mobile`, `docker`, `kubernetes`, `terraform`,
`github_actions`, `ci`, `deploy_config`, `data_pipeline`, `multitenant`, `pii`, `service`, `library`,
`has_tests`, `e2e_tests`. Each has a recorded search description used as N/A evidence
(`scripts/igc/discover.py: SIGNAL_INDICATORS`). Strength: *strong* (observed in code/config) vs *weak*
(declared dependency / env name only).

## Requirement levels

mandatory · conditional (mandatory when a stated condition holds) · recommended · optional · future
consideration (optional + designed). Baselines start from these and are adjusted with project facts.

## Catalog domains and counts

See the generated [master checklist](checklist.md).
