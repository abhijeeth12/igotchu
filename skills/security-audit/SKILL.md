---
name: security-audit
description: "Igotchu: Security-focused evidence-gated audit (security, supply chain, compliance, AI safety). Audit-only."
argument-hint: "[path] [--online]"
disable-model-invocation: true
---

This command is a thin entry point into the Igotchu skill. All logic, rules and
knowledge live in the core skill so every command shares one context, catalog and evidence model.

SKILL_DIR for this run: `${CLAUDE_PLUGIN_ROOT}/skills/igotchu`

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/SKILL.md

Now follow this workflow exactly:

@${CLAUDE_PLUGIN_ROOT}/skills/igotchu/references/workflows/audit.md

Audit variant for this command: **focus=security (pass `--focus security`)**.

## Autonomous Security-Audit Execution

Execute the complete security pipeline automatically in an isolated sub-agent (when supported):
1. Run `igc.py init <repo>` if `.igotchu/` is missing, then run `igc.py kb-retrieve <repo> --focus security` and `igc.py research-plan <repo> --focus security --init-audit-dir <out_dir>`.
2. Run targeted `search_web` queries (OWASP, exact locked dependency CVEs from `package.json`/`package-lock.json`/`pnpm-lock.yaml`/`bun.lock`/`go.mod`/`uv.lock`, auth lifecycle, CI/GHA, IMDSv2/IRSA, MCP/RAG), record via `igc.py research`, and confirm `igc.py research-verify <out_dir> <repo>`.
3. Run `igc.py audit <repo> --focus security --online`, trace auth/tenant/control-flow chains (stale JWTs, CWE-620 password changes, Prisma `undefined` filters, missing early returns/fail-open catches, `{ ...req.query, ...req.body }`, SCIM/SAML collisions, Go ConnectRPC interceptors, SVG/MIME differentials, EKS IRSA/webhooks), then apply `igc-verifier`, `record`, `verify`, `coverage`, and `report`.

Request: $ARGUMENTS
