# Workflow: architecture — evaluate a proposed architectural or technology decision

Goal: decide whether a design fits the actual requirements, team and risk — saying plainly when it is
more than needed, and when the simple option is not enough.

## Steps

1. **State the decision and the forces.** What is proposed, what problem it solves, and the concrete
   requirements: functional needs, expected scale (numbers, not adjectives), latency/availability
   expectations, data consistency needs, team size and skills, deployment platform, budget, timeline,
   regulatory constraints. Unknown forces → ask (≤3 questions) or state assumptions.
2. **Read the current architecture & stack constraints** (PROFILE, decisions/, entry points, and `igc.py kb-retrieve <repo> --focus all --query "<proposed choice>"`). A new choice must coexist with what exists; surface framework/database scaling traps and migration cost upfront.
3. **Generate 2–3 real options**, always including "extend what we have" and the simplest workable
   option. Use references/topics/architecture-decisions.md for the standard trade-offs (monolith vs
   services, sync vs async, SQL vs document, caching, queues, SSR vs CSR, build vs buy, model hosting).
4. **Evaluate each option** on: fit to requirements, complexity introduced, operational overhead (who
   runs it at 3 a.m.?), failure modes and blast radius, security surface, cost, reversibility, team
   capability, testability, migration path. Use a short table.
5. **Recommend** one option with the conditions under which you would revisit it ("Revisit when
   write volume exceeds ~1k/s or a second team owns billing"). Be direct:
   - "Technically possible, but it adds a broker, DLQ handling and eventual consistency for a workload
     a Postgres-backed job table handles today."
   - "A single synchronous call is not enough here: the provider times out under load and payments
     need a durable retry with idempotency — use the outbox pattern."
6. **Record** an ADR (template in `.igotchu/decisions/0000-template.md` or SKILL_DIR/templates/adr.md)
   when the decision is significant or hard to reverse. Include alternatives and "revisit when".

## Red flags to call out

Microservices without independent scaling/ownership needs; event-driven designs without idempotent
consumers and replay strategy; caches without invalidation story; distributed transactions; "we'll
shard later" schemas with no tenant key; shared databases across services; new datastore for one
feature; framework migrations bundled with feature work; AI agents given write access without
approval gates.
