# Extending Engineering Guardian

All extension points are data or small functions; nothing requires restructuring.

## Add a check

1. Pick the domain file in `skills/engineering-guardian/checks/` (or create `<domain>.json` with
   `domain`, `description`, `checks`).
2. Add an entry following `schemas/check.schema.json`: new stable ID (`<PREFIX>-<AREA>-NNN`, never
   reused), title, category, description, `applies.signals` (+ `when`, optional `na_policy: confirm`),
   requirement, evidence_category A/B/C, evidence, method, acceptance, severity, references (https),
   limitations, status.
   - Part B → `method: runtime`; Part C → `method: external` (validated).
   - `pass_on_clean: true` only if a clean detector run fully decides the acceptance criterion within
     the detector's stated scope.
3. `python3 skills/engineering-guardian/scripts/eg.py validate --catalog` and
   `python3 tools/gen_checklist.py`.
4. Cite the ID from the relevant domain file's "Commonly overlooked" list (test enforces IDs exist).

## Add a detector

1. In `scripts/eg/detectors.py` write `@detector("name") def d_name(ctx, res): ...`.
   Use `res.finding(check, file, line, message, confidence, excerpt)`, `res.observe(check, note, file,
   line, satisfies=bool)`, `res.na[check] = reason` (only with evidence of absence),
   `res.inconclusive[check] = reason` (scope incomplete), and set `res.coverage`.
   For simple line patterns add a tuple to `RULES` instead.
2. Never return PASS-like conclusions on partial scope; never read outside the repo; never execute
   project code unless an explicit option (like `--run-tests`) asked for it.
3. Add a fixture under `tests/fixtures/` (use `{{FAKE_*}}` placeholders for secrets) and assertions in
   `tests/test_discovery_and_detection.py`, including a negative (clean) case.

## Add a signal

Add detection in `scripts/eg/discover.py` (dependency map `TECH` + `CATEGORY_SIGNALS`, or a code/file
pattern) **and** an entry in `SIGNAL_INDICATORS` describing what is searched (used as N/A evidence).

## Add a domain or technology knowledge file

Domain: create `references/domains/<name>.md` with the standard sections (see knowledge-taxonomy.md),
link it from SKILL.md's knowledge routing table, cite only existing check IDs. Technology: create
`references/tech/<tech>.md` (Use when · Footguns · Project conventions to detect · Verification commands
· References) and list it in `references/tech/README.md`. Tests enforce reachability and structure.

## Add an external tool integration

Wrap it as a detector that runs only when the binary exists (else `status = blocked` with an install
hint), parses machine-readable output, maps results to check IDs, and redacts output. If the tool sends
data off-machine, gate it behind an explicit flag like `--online`.

## Add a platform adapter

Keep the core untouched. Add files under `adapters/<platform>/` (rules, manifests) and an `install.sh`
target if the platform has a skill directory. Document verified vs unverified behaviour in
docs/compatibility.md; do not claim support you have not tested.

## Organization-wide standards

Ship an organization profile by adding checks (new domain file, e.g. `checks/org.json`), a team
baseline template, and `accepted-risks.json` conventions. Teams can pin a version of the skill and
override via `.engineering-guardian/config.json` (`exclude`, release policy).
