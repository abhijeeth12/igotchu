---
name: plan
description: "Engineering Guardian: Assess a feature or task before implementation: missing requirements, risks, design fit and verification plan."
argument-hint: "<feature or task>"
disable-model-invocation: true
---

This command is a thin entry point into the Engineering Guardian skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian`

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/engineering-guardian/references/workflows/plan.md

Request: $ARGUMENTS
