# Risk model and interaction depth

Risk decides how much attention a change gets. Reason transparently — no arithmetic theatre.

## Factors

Impact (what breaks, for whom) · likelihood · exposure (internet / authenticated users / internal /
local) · exploitability · number of affected users/tenants · data sensitivity (credentials, money,
personal, health, none) · business criticality · reversibility (can we roll back? is data lost?) ·
blast radius (one user, one tenant, everyone) · confidence in the evidence.

## Tiers

| Tier | Typical changes | Behaviour |
|---|---|---|
| **Low** | Copy, styling, internal refactor with tests, logging tweaks, docs, test-only | Apply conventions silently. No checklist, no preamble. One-line notes only if something is clearly off. |
| **Medium** | New CRUD endpoint on existing patterns, UI feature with API calls, new dependency, background job using existing infra, config changes, LLM prompt changes | Name the 2–5 implications that matter, include the right tests, run checks. Ask only if a business decision is needed. |
| **High** | Authn/authz logic, payment or money flows, schema migrations on existing data, multi-tenant data access, webhooks, public API contract changes, infra/IAM/network changes, CI/CD with secrets, file uploads, AI with tool access, data deletion | Read surrounding code first; enumerate failure modes; challenge assumptions; consider alternatives; plan verification; seek developer input for business/architecture choices. |
| **Critical** | Anything that can leak secrets or other users' data, move money incorrectly, destroy data irreversibly, or disable security controls in production | State the concern clearly before proceeding. Do not proceed on an unsafe assumption. Identify exactly what must be true before the functionality is considered safe. |

`igc.py triage` maps file paths and added lines to these tiers deterministically (`none/low/medium/high/
critical` → depth `skip/light/standard/deep`). Use it as a floor, then adjust with judgement and say why.

## Escalators and de-escalators

Escalate one tier when: the code path is reachable by unauthenticated users; money or personal data is
involved; the change is hard to reverse (data migrations, published APIs, mobile releases); there are
no tests around the area; the project is in production with real users.
De-escalate one tier when: prototype with no real users and no sensitive data (state this as an
assumption); feature-flagged and off by default; internal-only with strong network boundary *and*
the developer has confirmed it.

## Interrupt budget

At most one consolidated message of concerns per task before implementing; group by priority. Repeat a
concern only if new evidence changes it or the developer is about to act against a critical one.
