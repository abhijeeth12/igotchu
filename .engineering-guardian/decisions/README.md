# Decision log

Architecture Decision Records for significant, hard-to-reverse choices: architecture style,
data store, auth model, tenancy model, sync vs async processing, major dependencies, accepted
risks that affect security or correctness. Not for routine implementation choices.

- Copy `0000-template.md` to `NNNN-short-title.md`.
- Never edit an accepted decision's substance; supersede it with a new record.
- Accepted risks that audits should honour also go in `../accepted-risks.json`:

```json
[{"check_id": "FE-A11Y-003", "reason": "internal tool; keyboard support planned", "accepted_by": "name",
  "date": "YYYY-MM-DD", "expires": "YYYY-MM-DD", "adr": "decisions/0003-a11y-scope.md"}]
```

Blocker-severity issues are only treated as accepted for release when the entry also has
`"release_override": true`; they stay listed as blockers in every report.
