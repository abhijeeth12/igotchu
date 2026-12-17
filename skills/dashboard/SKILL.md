---
name: dashboard
description: "Igotchu: Refresh and open the interactive HTML audit dashboard from the latest verified audit ledger."
argument-hint: "[path] [--serve]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu`

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/dashboard.md

Request: $ARGUMENTS

