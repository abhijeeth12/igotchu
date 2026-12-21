# Community Feedback & Improvement Notes

Actionable engineering suggestions collected from developer discussions across Reddit (`r/LLMDevs`, `r/AI_Agents`, `r/PromptEngineering`) during the initial **Igotchu** launch.

## 1. Verifier & Anti-Sycophancy (`challenge.md`)
* **Explicit falsification targets** (`r/PromptEngineering`, `u/TicketLegal9253`, `u/Bulky-Challenge8117`):
  * Instead of neutral yes/no verification questions (*"Check whether route X is protected"* or *"is this safe"*), give the verifier a concrete falsification task (*"Find one working exploit"* or *"Find a request path that reaches handler X without passing middleware Y; if none exists in the provided files, return `UNVERIFIED`"*).
* **Canary false-positive evals** (`r/PromptEngineering`, `u/renattoman`):
  * Seed deliberate false-positive canary claims in test/eval runs to verify the second-pass refuter actually rejects bad claims instead of rubber-stamping the first pass.

## 2. Runtime Probes & Executable Reproducers
* **Two-account cross-tenant IDOR probe** (`r/AI_Agents`, `u/CartoonistCold6571`):
  * Extend `probe auth` beyond unauthenticated checks to support a two-account baseline test (account A fetching account B's resource) so misplaced guards (e.g., UI-only admin checks or trusting `user_id` from a payload) are caught via live requests.
* **Duplicate webhook replay & raw failing traces** (`r/LLMDevs`, `u/horizonrootodyssey`, `u/Resident-Log-4754`; `r/AI_Agents`, `u/Ok_Substance1895`):
  * Auto-emit minimal reproducer tests/requests (such as replaying a signed webhook twice with the same event ID in an isolated test environment) and store raw failing traces alongside findings.

## 3. Repeatability & Audit Diffing
* **Pin doc/OWASP versions and log advisory IDs** (`r/LLMDevs`, `u/ianreboot`):
  * Pin retrieved framework docs and OWASP reference versions per stack and log the exact advisory IDs pulled in each run ledger so subsequent audits of the same repo diff deterministically against the prior run.

## 4. Benchmarks, Precision Metrics & Governance
* **Paired buggy vs. clean benchmark fixtures** (`r/AI_Agents`, `u/RafsInstinct`; `r/LLMDevs`, `u/novai-max`):
  * Build paired test fixtures (e.g., idempotent vs. non-idempotent webhook handlers) and publish catch rate vs. false-positive rate separately on human-labelled samples (reporting numerator, population, and sampling method).
* **Explicit exclusions & `ACCEPTED_RISK` ownership** (`r/LLMDevs`, `u/novai-max`, `u/Resident-Log-4754`):
  * Document explicit scope exclusions upfront, track developer override rates, and tie `ACCEPTED_RISK` entries to an owner and code region.
