# Universal engineering principles

Technology-independent. Each principle states its purpose, when it applies, and how it is misapplied —
principles are tools for a goal (correct, changeable, operable software), not rules to maximise.
Match the project's established conventions before applying your own taste.

## Naming and readability
- Name by domain meaning and role, not type or implementation (`overdueInvoices`, not `list2`/`data`).
  Functions are verbs that state the effect (`reserveStock`, not `handle`); booleans read as predicates.
- Consistency beats perfection: follow the repository's casing, file naming and vocabulary (discovery
  reports mixed styles — mixed styles per area may be intentional; ask before "fixing").
- Misapplication: renaming widely in an unrelated change; abbreviations only you understand.

## Separation of concerns, cohesion and coupling
- Keep transport (HTTP/CLI/queue), business rules and persistence separable enough that the rules can
  be tested without the transport. Things that change together live together.
- Depend on stable things; isolate volatile integrations (payment provider, LLM vendor) behind a
  narrow interface *when there is a real second implementation or test need*.
- Misapplication: "single responsibility" producing dozens of one-function files; layers that only
  pass data through; abstractions with one implementation and no test seam benefit.

## Interfaces and contracts
- Make contracts explicit at boundaries: types/schemas for inputs and outputs, documented error cases,
  units (cents vs dollars, ms vs s), time zones (store UTC), nullability.
- Prefer additive change; breaking a contract needs a version or a migration path (consumers, mobile
  clients, persisted data, events already in queues).
- Avoid hidden side effects: a function named `getX` must not write; import-time work must be trivial.

## Error handling
- Fail loudly at the right level: handle where you can do something meaningful; otherwise propagate
  with context. Never swallow (`catch {}`), never log-and-continue past broken invariants.
- Distinguish expected errors (validation, not found, conflict) from unexpected ones (bugs, outages);
  map them to stable client-facing contracts without leaking internals.
- Partial failure is the default in distributed work: decide compensation, retry or surfacing for each
  side effect.

## Input validation and boundaries
- Validate once at each trust boundary (requests, webhooks, files, queues, env/config, third-party
  responses, LLM output) with an allow-list schema; inside the boundary use typed, trusted values.
- Check boundaries: empty, max length/size, zero/negative, overflow, unicode, time-zone edges,
  duplicates, ordering. Enforce limits (size, count, rate, time) on everything an outsider controls.

## Secrets and sensitive data
- Secrets come from the environment/secret manager, never source, logs, URLs, error messages, client
  bundles or analytics. Minimise collection of personal data; know where it flows.

## Logging and debuggability
- Log events with structured fields and correlation ids at boundaries and decisions, not every line.
  Logs are for operators: actionable, no secrets/PII, levels used consistently.

## Testability and tests
- Design so behaviour can be tested deterministically: inject time, randomness, network and storage
  at the edges. Tests assert behaviour and failure modes, not implementation details or coverage numbers.
  See references/topics/testing.md.

## Simplicity and complexity budget
- Choose the simplest design that meets actual functional, operational and risk requirements. Every
  new component (service, queue, cache, framework, abstraction) must pay for its operational cost.
- DRY targets knowledge, not text: duplicate two similar snippets rather than couple unrelated
  concepts; extract on the third real use or when a rule must change in one place.
- Dependency injection, patterns and generics are tools for variation and testing, not defaults.

## Dependencies
- Add a dependency when it is maintained, widely used, appropriately licensed and cheaper than owning
  the code; pin via lockfile; avoid for trivial helpers. Check what it pulls in transitively.

## Asynchronous work and resources
- Every async operation is awaited or deliberately detached with error handling and lifecycle
  guarantees (serverless functions end when the response returns). Bound concurrency.
- Acquire/release resources deterministically (connections, files, locks, subscriptions); set
  timeouts on everything that waits.

## Types and static analysis
- Use the strongest typing the stack offers at module boundaries (TS `strict`, Python type hints +
  checker, schema-derived types). Avoid escape hatches (`any`, `# type: ignore`) without a comment.

## Defensive programming — where justified
- Assert invariants that would corrupt data or money if violated; trust validated internal values
  elsewhere. Defensive code everywhere hides bugs and adds noise.

## Backward compatibility
- Data outlives code: migrations must work with the previous and next release (expand → migrate →
  contract). Feature flags and versioned contracts make rollback possible.

## Documentation and explicit assumptions
- Document the non-obvious *why*: invariants, trade-offs, units, security assumptions, "this looks
  wrong but…". Comments that restate code are noise. Record decisions as ADRs.

## Technical debt
- Debt is a conscious trade with a payoff date. Record it (issue/ADR/accepted risk) with the trigger
  for repayment. Unrecorded shortcuts in security, money or data paths are defects, not debt.
