---
name: audit
description: "Engineering Guardian: Evidence-gated production-readiness audit (Part A implemented; Part B/C evidence requested). Audit-only: never modifies the project."
argument-hint: "[path] [--run-tests] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Engineering Guardian skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian`

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/references/workflows/audit.md

Audit variant for this command: **focus=all, depth=standard**.

Request: $ARGUMENTS
