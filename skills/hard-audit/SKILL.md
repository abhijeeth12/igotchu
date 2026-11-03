---
name: hard-audit
description: "Engineering Guardian: Stricter audit: every unverified item reviewed and blocker/major passes independently verified. Audit-only."
argument-hint: "[path] [--run-tests] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Engineering Guardian skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian` (or sibling `engineering-guardian/` directory)

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/references/workflows/audit.md

Audit variant for this command: **focus=all, depth=hard (pass `--depth hard` to eg.py audit)**.

Request: $ARGUMENTS
