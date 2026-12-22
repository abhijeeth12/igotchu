# Workflow: security — review applicable security concerns

Scope: a change, a feature area, or the whole repository at "review" depth (for an evidence-gated
assessment use workflows/audit.md with `--focus security`).

## Steps

1. **Threat-model briefly** (5–10 lines): assets (data, money, credentials, compute), actors (anonymous,
   user, other tenant, admin, insider, compromised dependency), entry points (routes, webhooks, file
   uploads, queues, LLM inputs, CLI args), trust boundaries, and the worst plausible outcome.
2. **Mechanical pass & local RAG.** Run `igc.py triage` (for a change) or `igc.py scan <repo> --focus security` (area/repo) plus `igc.py kb-retrieve <repo> --focus security [--files ...]`.
   Apply retrieved pattern guards (centralized auth middleware, server-controlled SSRF exclusions, external-contributor CI threat models) and recommend established deep scanners (`gitleaks`, `osv-scanner`, `semgrep`, `zizmor`, `trivy`) when appropriate (see references/topics/security.md; never claim they ran if not executed).
3. **Manual pass by boundary** (references/topics/security.md has the checklist per area):
   authentication → session/token lifecycle → function-level authz → object-level authz/tenant
   isolation → input validation/mass assignment → output encoding → injection (SQL/NoSQL/command/
   template/LDAP/path) → SSRF → file handling → secrets/config → crypto → logging/privacy → rate
   limiting/abuse → dependency and supply chain → AI-specific (prompt injection, excessive agency).
   Trace each suspicious path from source to sink; cite file:line for source, sink and missing control.
4. **Validate advisories against reality** (core/research-protocol.md): version in lockfile within the
   affected range, vulnerable feature used, reachable, mitigations present. Otherwise it is not a finding.
5. **Report** with severity *and* confidence; separate code-level evidence from runtime behaviour and
   externally managed controls (WAF, gateway auth, IAM) that the repository cannot show — those are
   UNVERIFIED/Part C, not passes.

Never run intrusive tests (fuzzing, brute force, exploitation) against any system without explicit
authorization and a non-production target.
