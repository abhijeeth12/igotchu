---
name: igc-audit
description: "Igotchu: Full multi-domain evidence-gated production-readiness audit (auto-init, RAG + online research, independent verification, interactive report). Audit-only."
argument-hint: "[path] [--depth standard|hard] [--focus all|<domain>] [--run-tests] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu` (in hosts that do not expand `${CLAUDE_PLUGIN_ROOT}`, resolve the sibling `../igotchu` skill directory in the installed skills root or `skills/igotchu` in the repository).

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md

Audit variant for this command: **focus=all, depth=standard** (override with `--depth hard` or `--focus <domain>` if specified in `$ARGUMENTS`).

## One-Command Autonomous Execution

When invoked, execute the full pipeline automatically in one pass without asking the user to run manual setup steps:
1. Run `igc.py init <repo>` if `.igotchu/PROFILE.md` or `.igotchu/BASELINE.md` is missing, then run `igc.py kb-retrieve <repo> --focus all` and `igc.py research-plan <repo> --focus all --init-audit-dir <out_dir>`.
2. Enable online research (`--online` and targeted `search_web` queries from `research-plan.md` / `kb-context.md`) automatically unless the user explicitly forbids network access; record findings via `igc.py research` and pass `igc.py research-verify <out_dir> <repo>`.
3. When the host supports sub-agents, run in a fresh independent sub-agent: `igc.py audit <repo> --online`, `record`, `verify`, blind `igc-verifier` challenge, `coverage`, and `report`.

Request: $ARGUMENTS
