---
name: production-check
description: "Engineering Guardian: Release-readiness audit focused on mandatory, operational, data, infrastructure and testing checks. Audit-only."
argument-hint: "[path] [--run-tests]"
disable-model-invocation: true
---

This command is a thin entry point into the Engineering Guardian skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian`

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/references/workflows/audit.md

Audit variant for this command: **focus=release (pass `--focus release`)**.

Request: $ARGUMENTS
