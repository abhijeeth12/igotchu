---
name: production-check
description: "Igotchu: Release-readiness audit focused on mandatory, operational, data, infrastructure and testing checks. Audit-only."
argument-hint: "[path] [--run-tests]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu`

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md

Audit variant for this command: **focus=release (pass `--focus release`)**.

## Autonomous Release-Readiness Execution

Execute the release pipeline automatically in an isolated sub-agent (when supported):
1. Run `igc.py init <repo>` if `.igotchu/` is missing, then run `igc.py kb-retrieve <repo> --focus release` and `igc.py research-plan <repo> --focus release --init-audit-dir <out_dir>`.
2. Run targeted `search_web` queries for migrations, connection pooling, concurrency races, shutdown/health probes, and CI/infra reliability; record and pass `igc.py research-verify <out_dir> <repo>`.
3. Run `igc.py audit <repo> --focus release --online`, work `review-queue.md`, `record`, `verify`, blind `igc-verifier` challenge, `coverage`, and `report`.

Request: $ARGUMENTS
