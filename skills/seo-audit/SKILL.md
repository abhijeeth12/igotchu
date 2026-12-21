---
name: seo-audit
description: "Igotchu: Evidence-gated SEO audit (public vs private boundaries, crawlability, indexability, metadata, canonicals, rendering, schema, i18n, media, runtime probes). Audit-only."
argument-hint: "[path] [--base-url URL] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu` (in hosts that do not expand `${CLAUDE_PLUGIN_ROOT}`, resolve the sibling `../igotchu` skill directory in the installed skills root or `skills/igotchu` in the repository).

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow and SEO domain guide together:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md
@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/domains/content-seo.md

Audit variant for this command: **focus=seo (pass `--focus seo` to `igc.py research-plan` and `igc.py audit`)**.
Orchestrate public/private discovery, multi-pillar SEO research (and out-of-catalog discoveries), static detection, optional `igc.py probe seo` / Playwright `igc.py probe browser` DOM parity checks (keeping missing Playwright/Chromium/Lighthouse tools `BLOCKED`), blind `igc-verifier` challenge (or a fresh-session / disciplined source-first second pass in non-Claude hosts), and non-scored reporting with explicit Part B/C limitations.

Request: $ARGUMENTS
