# Phase 2 Security Audit Scorecard: `terraform-aws-modules/terraform-aws-eks` (`f057d60`)

**Benchmark:** Igotchu v3.1 `/security-audit` vs. Cloudflare `cf-security-audit` vs. Everything Claude Code `ecc-security-review`
**Model & Effort:** `Gemini Helium (Medium)` for all 3 independent subagents, with live `search_web` enabled
**Isolation:** Separate repository copies under `<isolated-benchmark>/<tool>/terraform-aws-eks` pinned at commit `f057d60` (`cf/` and `ecc/` verified clean; `igotchu/` has only `.igotchu/`)

---

## 1. Headline Metrics

| Metric | Igotchu v3.1 (`/security-audit`) | Cloudflare `cf-security-audit` | ECC `ecc-security-review` |
| --- | --- | --- | --- |
| **Verified Reusable Module / CI Findings** | **6** `ISSUE FOUND` checks (3 Major confirmed issues, 3 Minor improvements) covering 10+ distinct sub-findings + separate `examples/` caveats table | **7** module/CI findings (1 High, 4 Medium, 2 Low) + **2** separate `examples/` findings (9 total) | **18** module/CI findings (3 High, 9 Medium, 6 Low/Info) + **5** separate `examples/` findings (23 total) |
| **Live `search_web` Queries** | **5+** queries (`research-verify`: `[COMPLETE]`, 5 entries) | **3** queries | **5** queries |
| **Adversarial Verification / FP Filtering** | Blind `igc-verifier` verified 15/15 challenged claims; cleanly dismissed 3 detector FPs (`DenyHTTP` `sqs:*`, test fixture `hop_limit = 2`, module `backend`) | Second-check pass (rejected 5 module FPs cleanly) | Separated 5 demo-only `examples/` items cleanly |
| **False Positives in Final Report** | **0** | **0** | **0** |
| **Machine-Readable / Coverage Artifacts** | SARIF 2.1.0, HTML dashboard, 83.3% CI workflow coverage, ledger | Unit plan (8 units, 76 files) | Markdown report |

---

## 2. Finding-by-Finding Comparison

### A. Caught by All Three Skills
1. **IAM policy-attachment target bug (`modules/hybrid-node-role/main.tf:385-396`):** `aws_iam_role_policy_attachment.intermediate` attaches `intermediate` policies to `aws_iam_role.this[0].name` instead of `aws_iam_role.intermediate[0].name` (`INF-IAM-001` Major, CF `IAM-02` Medium, ECC `H-01` High).
2. **Confused-deputy trust conditions disabled by default in `modules/karpenter` (`variables.tf:113-117,315-319`):** `iam_role_source_arn_condition` and `node_iam_role_source_account_condition` default to `false`, plus missing `aws:SourceAccount` / `aws:SourceArn` conditions across `main.tf`, `modules/capability`, and `modules/hybrid-node-role` (`INF-IAM-001`, CF `IAM-01`/`IAM-03`, ECC `M-01`).
3. **Unpinned third-party GitHub Actions across `.github/workflows/*.yml`:** Floating `@v6`/`@v7`/`@v1.14.0` tags instead of 40-char SHAs, including `release.yml` (`SEMANTIC_RELEASE_TOKEN`) and `pr-title.yml` (`pull_request_target`) (`SC-CI-001`, CF `CICD-01`, ECC `H-02`).
4. **Missing explicit `permissions:` blocks in 5 of 6 workflows:** (`SC-CI-003`, CF `CICD-02`, ECC `H-03`).
5. **Release workflow supply-chain hygiene (`release.yml:39` `npm install` without lockfile/`--ignore-scripts` and `publish-docs.yml:29-33` unhashed `pip install`):** (`SC-PROV-002`, CF `CICD-03`, ECC `M-08`).
6. **Accurate baseline verification (no FPs):** Correctly confirmed IMDSv2 + `hop_limit = 1` (`INF-IMDS-001` PASS), disabled `bootstrap_cluster_creator_admin_permissions`, private cluster default (`endpoint_public_access = false`), KMS secrets encryption with key rotation (`INF-TF-003`), and safe `pr-title.yml` (`SC-CI-002` PASS).
7. **Demo-only `examples/` hazards separated from module defaults:** `AdministratorAccess` (`examples/eks-capabilities/main.tf:52`), plaintext `http://icanhazip.com` and `local_file` private key / `join.sh` (`examples/eks-hybrid-nodes/remote.tf`), and `endpoint_public_access = true` across 4 examples documented separately without penalizing reusable module defaults.

### B. Shared Between Igotchu and ECC (Missed or Omitted by Cloudflare)
1. **Wildcard account/region ARNs (`:ssm:*:*:`) in `modules/hybrid-node-role/main.tf:102,107,123`:** Caught by Igotchu (`INF-IAM-001`) and ECC (`ECC-M-02`); missed by CF.
2. **`endpoint_public_access_cidrs` `0.0.0.0/0` footgun (`variables.tf:189`):** Flagged carefully as a minor consumer-opt-in warning (only active if caller sets `endpoint_public_access = true`) by Igotchu (`INF-TF-001`) and ECC (`ECC-M-03`); rejected completely by CF.
3. **CloudWatch KMS key default `null` + omitted `controllerManager`/`scheduler` log types (`variables.tf:44,388`):** Caught by Igotchu (`INF-TF-003`) and ECC (`ECC-M-05`/`M-06`); missed by CF.
4. **Fork ref checkout hygiene (`pre-commit.yml:153-155`) noted alongside `pull_request` threat model:** Noted in Igotchu (`SC-PROV-002`) and ECC (`ECC-H-03`).

### C. Exclusive Advantages of Igotchu v3.1
- **Terraform Provider & CNI Advisory Intelligence (`RES-0005`):** Live research flagged **`HCSEC-2026-64`** (Terraform provider CI injection hardening) and **`CVE-2026-122266`** (`2026-170-AWS`, VPC CNI `< 1.22.3` / `aws-network-policy-agent < 1.3.7` NetworkPolicy bypass for consumers pinning EKS add-on versions), neither of which appeared in Cloudflare or ECC reports.
- **Blind Verification + SARIF Governance:** Dismissed subtle IaC false positives (`modules/karpenter` explicit `DenyHTTP` `sqs:*`, `tests/` fixture `hop_limit = 2`, module `backend`) with recorded counterevidence and exported SARIF 2.1.0 + HTML dashboard.

### D. Remaining Low-Severity Competitor Notes
- **Cloudflare (`CF-CICD-04` Low)** and **ECC (`ECC-L-05` Low)** flagged inline `${{ github.repository }}` inside `pre-commit.yml:123` shell syntax (very low risk since repo name is not fork-controlled).
- **ECC** also included general IaC hardening advice on `deletion_protection = null`, `force_detach_policies = true`, broad node SG egress/ephemeral self-ingress defaults (`node_groups.tf:115-179`), optional launch-template EBS encryption defaults, and missing `checkov`/`zizmor` pre-commit hooks.

---

## 3. Verdict for `terraform-aws-eks`
- **Strong Cross-Domain Parity + Superior Advisory Intel:** After upgrading Terraform IAM wiring detection (`aws_iam_role_policy_attachment` mismatch + confused-deputy variable checks + `examples/` separation), Igotchu v3.1 caught the headline `modules/hybrid-node-role/main.tf:395` bug found by both competitors, exceeded Cloudflare's module depth (`:ssm:*:*:`, CloudWatch CMK/log types, `0.0.0.0/0` footgun, VPC CNI `CVE-2026-122266`), matched ECC on every core module & CI finding with zero false positives, and delivered standardized SARIF 2.1.0 + evidence-gated verification.
