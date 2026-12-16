---
name: audit
description: "Igotchu: Evidence-gated production-readiness audit (Part A implemented; Part B/C evidence requested). Audit-only: never modifies the project."
argument-hint: "[path] [--run-tests] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu`

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md

Audit variant for this command: **focus=all, depth=standard**.

## One-Command Autonomous Execution

When the user invokes `/audit`, handle the entire setup and execution automatically in one pass without asking the user to run manual setup steps:

1. **Ensure latest `igotchu`:** Verify `igotchu` is installed and up to date in the environment/repo (if missing or outdated, run `npx igotchu install` or `igc update`).
2. **Auto-initialize:** If `.igotchu/PROFILE.md` or `.igotchu/BASELINE.md` does not exist in the target repository, run `igc.py init <repo>` (the `/init` workflow) first.
3. **Enable full pipeline + online research:** Enable online advisory lookups (`--online`) and live web/docs research (Step 2 in `workflows/audit.md`) automatically unless the user explicitly forbids network access.
4. **Fresh independent sub-agent execution:** When the host supports sub-agents, launch a fresh independent sub-agent to execute the audit (including `/init` if needed, Step 2 online research, deterministic `audit --online`, `record`, `verify`, `igc-verifier` challenge, `coverage`, and `report`) so the audit runs in a clean, unbiased context.

Request: $ARGUMENTS
