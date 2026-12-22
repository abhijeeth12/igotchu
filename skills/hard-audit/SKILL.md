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

## Autonomous Hard-Audit Execution

Execute the complete pipeline end-to-end in an isolated sub-agent (when supported) with deep verification:
1. Run `igc.py init <repo>` if `.igotchu/` is missing, then run `igc.py kb-retrieve <repo> --focus all --top-k 12` and `igc.py research-plan <repo> --focus all --depth hard --init-audit-dir <out_dir>`.
2. Dispatch targeted `search_web` queries from `research-plan.md` across all 7 layers, run domain cross-layer probes, record via `igc.py research`, and close gaps with `igc.py research-verify <out_dir> <repo>`.
3. Run `igc.py audit <repo> --focus all --depth hard --online`, work all `review-queue.md` checks, `verify`, run independent `igc-verifier` challenge on every item in `challenge.md`, re-verify, `coverage`, and `report`.

Request: $ARGUMENTS
