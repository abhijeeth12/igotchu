# Workflow: review — review current changes against the project baseline

Goal: catch what matters in the changed code *in its architectural context*, with evidence, at a
depth proportional to risk. Not a style lint; not a full-repo audit.

## Steps

1. **Scope the diff & local RAG.** `python3 SKILL_DIR/scripts/igc.py triage <repo>` (working tree), `--staged`,
   or `--base origin/main` for a branch/PR. It returns risk, categories, references to load,
   matched local RAG pattern cards (`kb_patterns` / `kb_guides` with false-positive guards),
   related checks and deterministic findings on changed files.
   - `skip` (docs/tests only): confirm tests still make sense; done.
   - `light`: read the diff; check conventions, obvious bugs, missing tests. ≤5 lines of output.
   - `standard` / `deep`: continue.
2. **Read the change in context.** For each changed unit read the callers and callees that the diff
   relies on: middleware/guards, validation schemas, data access layer, transaction helpers, error
   handler, config. A route "without auth" may be protected by a router-level guard — check before
   reporting; an "authorized" route may be missing an ownership filter — check that too.
3. **Evaluate** using the related checks (`igc.py checks --id <ID>` gives acceptance criteria) and the
   domain files' overlooked lists. Look specifically for:
   - broken trust boundaries (authz, validation, injection, secrets, SSRF, XSS);
   - data integrity (transactions, idempotency, races, migrations, money);
   - failure handling (timeouts, retries, partial failure, error contracts, swallowed errors);
   - contract changes (API/event/schema compatibility, client skew);
   - deviations from BASELINE/conventions, duplicated logic that already exists, unnecessary
     dependencies or abstractions;
   - missing or meaningless tests for the behaviour changed (references/topics/testing.md).
4. **Confirm each finding before reporting.** Re-read the code path and trace source to sink; apply the
   false-positive guards from `kb_patterns` and try to disprove it (is there centralized middleware/auth?
   is the input server-controlled config or trusted? is an exploit chain needed?). Drop it if disproved;
   mark confidence honestly if not fully traced.
5. **Verify.** Run the project's lint/type/test commands for the affected units when feasible and
   report actual results.
6. **Report** (core/reporting.md "Review"): findings ordered by severity, each with file:line, evidence,
   impact, fix, verification step, confidence. Then: tests run/results, what was not checked.
   No findings → say so in one line, with what was checked.

## Rules

- Comment on the diff and what it directly affects; note pre-existing issues separately and briefly.
- Do not propose broad refactors unrelated to the change; suggest a follow-up instead.
- Preferences (naming taste, formatting the linter allows) are not findings.
- Never fix during a review unless the developer asked for fixes.
