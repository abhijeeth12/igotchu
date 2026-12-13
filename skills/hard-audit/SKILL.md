---
name: hard-audit
description: "Igotchu: Stricter audit: every unverified item reviewed and blocker/major passes independently verified. Audit-only."
argument-hint: "[path] [--run-tests] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu` (or sibling `igotchu/` directory)

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md

Audit variant for this command: **focus=all, depth=hard (pass `--depth hard` to igc.py audit)**.

Request: $ARGUMENTS
