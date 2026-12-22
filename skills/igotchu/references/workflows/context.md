# Workflow: context — review or update the engineering profile and baseline

Use when: the developer asks to review the profile, a new technology/service/integration appears,
architecture changes, a business-critical feature is added, an assumption is invalidated, a
requirement changes explicitly, or an incident revealed a missing safeguard.

## Steps

1. `python3 SKILL_DIR/scripts/igc.py context <repo>` — compares current discovery with the stored
   `profile.json`, prints added/removed/strengthened signals, new technologies and newly applicable
   checks, then refreshes profile.json (use `--dry-run` to only look).
2. For each change, decide what it means for the baseline:
   - New domain (e.g. `payments` now strong) → load that domain file and run `igc.py kb-retrieve <repo> --focus <domain>`; add its mandatory standards to
     BASELINE.md; record an ADR if a design choice was made (provider, state model, tenancy).
   - Removed technology → remove stale rules; do not delete decision history.
   - Weak → strong signal → the feature is now real; confirm applicability items.
3. Re-validate assumptions and open questions in PROFILE.md; mark resolved ones with the answer
   and its source (developer, doc, code).
4. Changing an established decision: never edit it silently. Write a new ADR that supersedes it,
   stating what changed and why. Mention the change to the developer.
5. Incident-driven update: add the safeguard to BASELINE.md, add a test/check that would have caught
   it, and consider whether a catalog check should be added (references/core/evidence-model.md §Extending).

Keep PROFILE.md and BASELINE.md short; they are loaded often. Move detail into decisions/.
