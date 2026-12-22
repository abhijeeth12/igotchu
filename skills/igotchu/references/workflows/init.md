# Workflow: init — discover the project and establish its engineering baseline

Goal: a short, accurate, project-specific profile and baseline that every later task reuses, so
nobody has to rediscover the stack or re-argue settled decisions.

## Steps

1. **Discover mechanically.** `python3 SKILL_DIR/scripts/igc.py init <repo>`.
   It writes only `.igotchu/` (profile.json, PROFILE.md, BASELINE.md, decisions/,
   accepted-risks.json, config.json, .gitignore for audits/). Existing files are never overwritten
   without `--force`; if they exist, this is a refresh → use workflows/context.md instead.
2. **Verify discovery against the code.** Discovery is pattern-based. Open the entry points
   (server bootstrap, routers, app layout, workers, IaC roots) and confirm:
   - the architecture (what talks to what, sync vs async, where state lives);
   - how authentication and authorization are actually enforced (global middleware? per route? none?);
   - data access pattern (ORM, repositories, raw SQL), transaction usage, migration tool;
   - error handling, logging, configuration and testing conventions actually in use;
   - weak signals (declared-only dependencies): used indirectly, dead, or planned?
   Correct PROFILE.md where discovery was wrong. Note intentional conventions vs accidental drift
   (the "Convention conflicts" list) — ask only if the difference matters for upcoming work.
3. **Fill purpose and context from evidence, not imagination.** Use README, docs, ADRs, issue
   templates, route names, schema. Anything you cannot establish stays `QUESTION` or `ASSUMPTION`
   (with its implication). Ask the developer **at most 3–5 questions**, only those that change
   architecture, safety or standards. Good: "Is this used by external customers or only staff?",
   "Does the API have consumers outside this repo (mobile app, partners)?", "Do you handle personal or
   payment data?", "What is the deployment target?" Bad: a 30-item questionnaire.
4. **Make the baseline project-specific.** In BASELINE.md §1 write concrete rules derived from the
   repo ("Validate request bodies with the zod schemas in `src/schemas/`; never pass `req.body` to Prisma
   directly"; "All routes are protected by `app.use(requireAuth)` in `server.ts:14`; public routes are
   registered before it and listed in `PUBLIC_ROUTES`"). Run `igc.py kb-retrieve <repo> --focus all` and load matching domain files to seed critical stack-specific rules there. Adjust the generated requirement levels (§2) when project facts justify it, and move
   §3 "Applicability to confirm" items once confirmed.
5. **Record significant existing decisions** as ADRs only when they constrain future work (e.g.
   "Single Postgres, no queue: background work via pg-boss", "Auth delegated to Clerk"). Skip trivia.
6. **Offer integration, do not impose it.** Print (do not write) the suggested snippet for CLAUDE.md/
   AGENTS.md from the init output and ask whether to add it. Mention optional automation (hook, CI
   scan, pre-commit) from the project README; enable only with consent
   (`.igotchu/config.json` → `"hooks": {"risk_reminders": true}`).
7. **Summarize** for the developer in ≤15 lines: what the project is, units, top 3–5 risks or gaps
   already visible (from a quick look or `igc.py scan`), open questions, and what you recorded.

## Monorepos

Write one PROFILE.md with a section per unit; keep unit-specific standards under unit headings in
BASELINE.md. Shared packages inherit the strictest consumer's requirements for their public API.

## Done when

PROFILE.md has no wrong facts, unknowns are explicit, BASELINE.md §1 contains at least the rules that
the next feature will need, and the developer has seen the open questions.
