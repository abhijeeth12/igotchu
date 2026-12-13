---
name: security
description: "Igotchu: Security review of a change or area: threat model, mechanical scan, boundary-by-boundary review."
argument-hint: "[change, path or area]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu`

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/security.md

Request: $ARGUMENTS
