# Engineering Baseline

> What good engineering means for THIS project, and what every developer and coding agent must
> consistently consider. Generated {generated} from the check catalog and repository evidence;
> the agent and developer refine it. Material changes are recorded as ADRs in `decisions/`.
> Check definitions: `igc.py checks --id <ID>` (acceptance criteria, evidence, references).

## 1. Project-specific implementation standards

Fill each applicable area with concrete, repo-specific rules (cite the file that shows the pattern).
Delete areas that do not apply. Prefer "follow `src/x.ts` pattern" over generic advice.

- Architecture & module boundaries:
- Naming & organization (observed convention):
- Input validation & DTO boundaries:
- Authentication & authorization (where enforced, default-deny?):
- Data access & transactions:
- Error handling & API error contract:
- Logging & observability (logger, correlation ids, what never to log):
- Configuration & secrets:
- Testing expectations (what each kind of change must include):
- Performance budgets / limits:
- Deployment & migration rules:
- Documentation expectations:

## 2. Applicable checks by requirement level

{sections}

## 3. Applicability to confirm

Only weak indicators exist for these. Confirm with the developer, then move them into a level
above or record why they do not apply.

{uncertain}

## 4. Future considerations

Relevant later, not justified for the current stage.

{future}

## 5. Accepted trade-offs

Recorded in `accepted-risks.json` (machine-readable, used by audits) and explained in an ADR when
significant. Accepted issues remain visible in audits; blockers need an explicit release override.
