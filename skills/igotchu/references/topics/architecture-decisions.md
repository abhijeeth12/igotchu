# Architecture decision guidance

Evaluate every option against: functional fit · expected scale (numbers) · team size/skills ·
complexity · operational overhead · cost · failure modes/blast radius · security surface ·
maintainability · reversibility · future change. Default to the simplest option that meets real
requirements; name the trigger that would justify the next step up.

| Decision | Default | Choose the alternative when | Cost of the alternative |
|---|---|---|---|
| Monolith vs microservices | Modular monolith with enforced module boundaries | Independent scaling or deploy cadence is required, separate teams own domains, fault isolation is worth network hops | Distributed failures, contracts, observability, data consistency, platform work |
| Layered vs hexagonal/clean | Simple layers (transport → service → data) | Many adapters for one core (multiple channels/providers), long-lived complex domain | Indirection, more files; overkill for CRUD |
| Sync vs async processing | Synchronous request/response | Work is slow (>~1–2 s), retried, bursty, or must survive caller disconnect; fan-out | Idempotency, retries, DLQ, visibility, eventual consistency UX |
| Queue/broker choice | DB-backed jobs (pg-boss, Graphile Worker, Celery+existing Redis) | Throughput, ordering or fan-out beyond the DB; multiple consumers/services | New infrastructure to run and monitor |
| Event-driven integration | Direct calls + transactional outbox for side effects | Many independent consumers; decoupled domains | Replays, ordering, schema evolution of events, debugging |
| Relational vs document | Relational (Postgres) | Truly schemaless, document-shaped, single-aggregate access with no cross-document invariants | Lost constraints/joins; consistency in application code |
| Caching | None; fix queries/indexes first | Measured hot reads with tolerable staleness | Invalidation bugs, cross-user leakage, stampedes |
| API style | REST/JSON (or tRPC within one TS repo) | GraphQL: many clients with divergent needs; gRPC: internal high-throughput service mesh | Query cost control & authz per field (GraphQL); tooling/browsers (gRPC) |
| Rendering | SSR/SSG for public/indexable pages; CSR acceptable for authenticated apps | Highly interactive app behind login → CSR/SPA; mostly static → SSG | Hydration cost and complexity; server cost |
| State management | Server-state library + local component state | Complex cross-cutting client state | Boilerplate, global coupling |
| Shared libraries in monorepo | Shared package for types/contracts/pure utils | — | Shared runtime code couples deploys; version and ownership needed |
| Build vs buy (auth, payments, search, email) | Buy/managed for undifferentiated, security-critical capabilities | Strict data residency, cost at scale, unique requirements | Vendor lock-in, outages (plan fallback), data processing terms |
| Multi-tenancy | Shared schema + tenant_id + enforced scoping (RLS) | Strong isolation/compliance per customer → schema/db per tenant | Migrations × tenants, connection management |
| Cloud/deployment | Managed platform (PaaS/serverless/managed containers) | Special networking, cost at scale, compliance | Kubernetes/IaC expertise and on-call |
| AI inference | Hosted model API with timeouts, limits, evals | Data residency, cost at volume, latency, offline → self-hosted/open weights | GPU ops, model updates, safety tuning yourself |
| AI agents | Fixed workflow with LLM steps | Open-ended tasks needing tool choice | Excessive agency risks; approvals, sandboxing, evals |

## Sanity questions

- What exactly breaks if we keep the current design for 12 more months?
- Who will operate the new component, and how will they know it is unhealthy?
- What is the migration path, and can it be done incrementally behind a flag?
- Can we reverse this decision cheaply? If not, it deserves an ADR and a second opinion.
