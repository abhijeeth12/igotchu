# Igotchu v3 Security Audit Report: `terraform-aws-eks`

- **Repository:** `<isolated-sec-eval>/igotchu\terraform-aws-eks` (`terraform-aws-modules/terraform-aws-eks`)
- **Commit:** `f057d60777dc`
- **Audit Mode:** Read-only, `/security-audit` (`--focus security --online`, depth `standard`)
- **Audit ID:** `20261223T045724Z`
- **Tool Version:** Igotchu v1.1.0
- **Artifacts Generated:**
  - Ledger: `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v3\ledger.json`
  - Report (Markdown): `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v3\report.md`
  - Report (HTML): `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v3\report.html`
  - SARIF 2.1.0: `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v3\report.sarif`
  - Research Ledger: `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\research.json`

## Executive Summary

- **Disposition:** **CONDITIONALLY READY**
- **Blockers:** 0
- **Confirmed Issues:** 4 (3 Major, 1 Minor)
- **Production-Readiness Improvements:** 2 (Minor)
- **Passed Checks:** 7 (4 Blocker, 2 Major, 1 Minor catalog severity)
- **Blocked Checks:** 1 (`SEC-SECRETS-003`: `gitleaks` not installed; git history not scanned)
- **Unverified Checks:** 0
- **Not Applicable Checks:** 77
- **Verification Notes Remaining:** 0 (14 challenged claims independently verified by `igc-verifier`)
- **Research Completeness:** `COMPLETE` (5 live web research entries + 5 local RAG pattern cards)

This repository is a reusable Terraform module (`terraform-aws-modules/terraform-aws-eks`), not a live deployed environment stack. The root module enforces strong baseline security defaults (`endpoint_public_access = false`, `bootstrap_cluster_creator_admin_permissions = false` hardcoded, `enable_cluster_creator_admin_permissions = false`, KMS Secrets envelope encryption with automatic key rotation enabled, control plane `audit`/`api`/`authenticator` logging enabled, and IMDSv2 with `http_put_response_hop_limit = 1` enforced via `nullable = false` in both node group submodules).

The verified security gaps concentrate in two areas:
1. **IAM confused-deputy hardening in submodules** (`INF-IAM-001`, Major).
2. **GitHub Actions CI/CD supply-chain hardening** (`SC-CI-001` Major, `SC-CI-003` Major, `SC-PROV-002` Minor improvement).

## Summary Metrics

| State | Count | Blocker | Major | Minor | Info |
|---|---:|---:|---:|---:|---:|
| ISSUE FOUND | 6 | 0 | 3 | 3 | 0 |
| PASS | 7 | 4 | 2 | 1 | 0 |
| BLOCKED | 1 | 0 | 1 | 0 | 0 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 0 |
| NOT APPLICABLE | 77 | 26 | 38 | 11 | 2 |

*Note: Within the 6 `ISSUE FOUND` entries, 4 are classified as confirmed issues (`--kind issue`) and 2 are classified as production-readiness improvements (`--kind improvement`).*

### Bidirectional Coverage Analysis

| Component Category | Total Discovered | Inspected in Audit | Coverage |
|---|---:|---:|---|
| Routes | 0 | 0 | 100.0% |
| Schemas | 0 | 0 | 100.0% |
| Migrations | 0 | 0 | 100.0% |
| CI Workflows | 6 | 5 | 83.3% |
| Background Jobs | 0 | 0 | 100.0% |
| External Clients | 0 | 0 | 100.0% |

*All 6 workflow files under `.github/workflows/` (`lock.yml`, `pr-title.yml`, `pre-commit.yml`, `publish-docs.yml`, `release.yml`, `stale-actions.yaml`) were manually read in full during the audit; `publish-docs.yml` did not trigger a detector finding and therefore did not appear in the automated workflow finding count.*

## Confirmed Issues (4)

### 1. [MAJOR] `INF-IAM-001`: IAM Trust Policies Omit Confused-Deputy Conditions by Default
- **Confidence:** High (independently verified by `igc-verifier`)
- **Locations:**
  - `modules/karpenter/variables.tf:113` (`iam_role_source_arn_condition` defaults to `false`)
  - `modules/karpenter/variables.tf:315` (`node_iam_role_source_account_condition` defaults to `false`)
  - `modules/karpenter/main.tf:56` (`PodIdentity` assume-role trust gates `aws:SourceArn` behind `var.iam_role_source_arn_condition`)
  - `modules/karpenter/main.tf:166` (`SqsWrite` grants `sqs:SendMessage` to `events.amazonaws.com` and `sqs.amazonaws.com` without `aws:SourceArn` or `aws:SourceAccount`)
  - `modules/hybrid-node-role/main.tf:16` (`ssm.amazonaws.com` assume-role trust policy omits `aws:SourceAccount`)
  - `modules/capability/main.tf:107` (`capabilities.eks` assume-role trust policy omits `aws:SourceArn`)
- **Impact:** Reusable submodules expose IAM assume-role and SQS resource policies without default `aws:SourceArn` / `aws:SourceAccount` confused-deputy restrictions, widening trust scope unless callers explicitly opt in.
- **Remediation:** Default `iam_role_source_arn_condition` and `node_iam_role_source_account_condition` to `true` (in the next major breaking release if needed for backwards compatibility), and add `aws:SourceArn` / `aws:SourceAccount` conditions to `SqsWrite`, `hybrid-node-role` (`ssm.amazonaws.com`), and `capability` (`capabilities.eks`).

### 2. [MAJOR] `SC-CI-001`: Third-Party GitHub Actions Are Not Pinned to Full Commit SHAs
- **Confidence:** High (independently verified by `igc-verifier`)
- **Locations:** 11 third-party action references across 4 workflows:
  - `.github/workflows/release.yml:46` (`cycjimmy/semantic-release-action@v6.0.0`, runs with `secrets.SEMANTIC_RELEASE_TOKEN`)
  - `.github/workflows/pr-title.yml:17` (`amannn/action-semantic-pull-request@v6.1.1`, triggered by `pull_request_target` with `secrets.GITHUB_TOKEN`)
  - `.github/workflows/lock.yml:11` (`dessant/lock-threads@v6`)
  - `.github/workflows/pre-commit.yml:25,36,70,77,86,98,159,167` (`clowdhaus/terraform-composite-actions/*@v1.14.0`, `jaxxstorm/action-install-gh-release@v3.0.0`, `clowdhaus/terraform-min-max@v3.0.1`)
- **Impact:** Version tags are mutable. If an upstream maintainer account or repository is compromised and a tag is moved, malicious code executes inside CI with access to repository tokens and release secrets (notably `SEMANTIC_RELEASE_TOKEN` in `release.yml`).
- **Remediation:** Pin every third-party `uses:` reference to a full 40-character commit SHA with the version tag kept as an inline comment (managed via Renovate or Dependabot).

### 3. [MAJOR] `SC-CI-003`: Missing Explicit `permissions:` Blocks in 5 of 6 Workflows
- **Confidence:** High (independently verified by `igc-verifier`)
- **Locations:**
  - `.github/workflows/pr-title.yml:1` (triggered by `pull_request_target`)
  - `.github/workflows/release.yml:1` (holds `secrets.SEMANTIC_RELEASE_TOKEN`)
  - `.github/workflows/pre-commit.yml:1`
  - `.github/workflows/lock.yml:1`
  - `.github/workflows/stale-actions.yaml:1`
- **Counterevidence:** `.github/workflows/publish-docs.yml:9` explicitly sets top-level `permissions: contents: read` and job-level `permissions: contents: write`.
- **Impact:** Without explicit workflow or job `permissions:`, `GITHUB_TOKEN` inherits repository defaults, which may grant unnecessary write access.
- **Remediation:** Add `permissions: {}` or `permissions: contents: read` at the top level of every workflow and grant minimal job-level permissions only where required (for example `pull-requests: read` on `pr-title.yml`).

### 4. [MINOR] `INF-TF-001`: `endpoint_public_access_cidrs` Defaults to `["0.0.0.0/0"]`
- **Confidence:** High (downgraded from catalog `major` to `minor` with rationale)
- **Locations:**
  - `variables.tf:183` (`endpoint_public_access` defaults to `false`, so clusters are private-only by default)
  - `variables.tf:189` (`endpoint_public_access_cidrs` defaults to `["0.0.0.0/0"]`)
  - `main.tf:82` (`vpc_config` passes `var.endpoint_public_access_cidrs` directly to `aws_eks_cluster`)
- **Impact:** Safe by default while `endpoint_public_access = false`, but any consumer who flips `endpoint_public_access = true` without also overriding `endpoint_public_access_cidrs` exposes the Kubernetes API server endpoint globally to the internet.
- **Remediation:** Consider adding a Terraform `validation` block requiring callers who enable `endpoint_public_access = true` to explicitly specify `endpoint_public_access_cidrs`, or document the footgun prominently.

## Production-Readiness Improvements (2)

### 1. [MINOR] `SC-PROV-002`: Release Workflow Provenance and `npm install` Hardening
- **Confidence:** Medium
- **Locations:** `.github/workflows/release.yml:39` (`npm install` without lockfile or `--ignore-scripts`), `.github/workflows/release.yml:46` (`cycjimmy/semantic-release-action@v6.0.0` with `secrets.SEMANTIC_RELEASE_TOKEN` and no provenance attestation).
- **Note:** Because this is a Terraform module distributed via git tags rather than an npm/Docker artifact registry, build provenance is a defense-in-depth improvement rather than a blocker. Also note `.github/workflows/publish-docs.yml:30-31` installs Python packages without `--require-hashes`.
- **Remediation:** Run `npm ci --ignore-scripts` against a committed lockfile (or isolate the token) and evaluate GitHub Artifact Attestations / signed git tags.

### 2. [MINOR] `SEC-SECRETS-002`: `.gitignore` Omits `.env` / `.env.*` Rules
- **Confidence:** High
- **Location:** `.gitignore:1`
- **Note:** `.gitignore` already excludes `*.tfstate`, `*.tfstate.*`, and `*.tfvars`. Adding `.env` and `.env.*` rules is low-cost hygiene to prevent accidental commits of local tool credentials.

## Dismissed Detector False Positives (3)

Igotchu's static detectors produced 3 false-positive hits that were investigated in source code and explicitly dismissed with recorded evidence:

1. **`INF-IAM-001` hit #1 (`modules/karpenter/main.tf:183`, `"sqs:*"`)**: Actually an explicit `effect = "Deny"` statement (`sid = "DenyHTTP"`) blocking non-TLS requests (`aws:SecureTransport = false`). This is a security best practice, not an over-permissive Allow grant.
2. **`INF-IMDS-001` hit #1 (`tests/eks-managed-node-group/main.tf:303`, `http_put_response_hop_limit = 2`)**: Located inside a test fixture overriding the module default. Both production submodules (`modules/eks-managed-node-group/variables.tf:318` and `modules/self-managed-node-group/variables.tf:498`) enforce `nullable = false` with `http_tokens = "required"` and `http_put_response_hop_limit = 1`.
3. **`INF-TF-004` hit #1 (`main.tf:1`, "No remote backend configured")**: Reusable Terraform library modules must not declare a `backend` block; remote state storage and locking belong to consuming root stacks. `*.tfstate` files are already gitignored.

## Passed Checks (7)

| Check ID | Result | Key Evidence |
|---|---|---|
| `INF-IMDS-001` | PASS (verified) | Both node group submodules enforce `http_tokens = "required"`, `http_put_response_hop_limit = 1`, `nullable = false` |
| `INF-TF-002` | PASS | No public storage buckets across 58 Terraform files |
| `INF-TF-003` | PASS | `create_kms_key = true`, `enable_kms_key_rotation = true`, `encryption_config.resources = ["secrets"]`, `queue_managed_sse_enabled = true` (note: `cloudwatch_log_group_kms_key_id` defaults to `null` and EBS `encrypted` is caller-optional) |
| `LIB-API-001` | PASS (verified) | `.releaserc.json` (`conventionalcommits`) + `pr-title.yml` PR validation |
| `SC-CI-002` | PASS | `pr-title.yml` uses `pull_request_target` but does not check out fork code |
| `SC-CI-004` | PASS | No untrusted event-field script injection across 6 workflows |
| `SEC-SECRETS-001` | PASS | No hardcoded secrets detected across 185 tracked/unignored files |

## Blocked Checks (1)

| Check ID | Severity at Stake | Reason |
|---|---|---|
| `SEC-SECRETS-003` | Major | `gitleaks` is not installed; git commit history was not scanned for historical secrets. |

## Positive Root Module Security Defaults Observed

- `main.tf:57`: `bootstrap_cluster_creator_admin_permissions = false` is hardcoded; replaced by toggleable access entry variable `enable_cluster_creator_admin_permissions` defaulting to `false` (`variables.tf:280`).
- `variables.tf:43`: `enabled_log_types` defaults to `["audit", "api", "authenticator"]`.
- `variables.tf:177,183`: `endpoint_private_access = true`, `endpoint_public_access = false`.
- `variables.tf:226,291,309`: KMS envelope encryption for Kubernetes `secrets` is enabled by default with automatic annual key rotation.
- `node_groups.tf:357,506`: Passes caller `metadata_options` into node group submodules where `nullable = false` guarantees IMDSv2 + `hop_limit = 1` when omitted.
- `modules/karpenter/variables.tf:201`: `queue_managed_sse_enabled = true` by default on the interruption SQS queue, plus explicit `DenyHTTP` TLS enforcement policy.

## Research Sources Recorded (`RES-0001` through `RES-0005`)

1. `RES-0001` (`eks-cluster`): AWS EKS Best Practices Guide - IAM (`https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html`)
2. `RES-0002` (`eks-nodes`): AWS EC2 IMDSv2 Configuration Guide (`https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html`)
3. `RES-0003` (`eks-iam`): AWS EKS Best Practices - IRSA (`https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html`)
4. `RES-0004` (`github-actions`): GitHub Docs - Security hardening for GitHub Actions (`https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions`)
5. `RES-0005` (`terraform-aws-provider`): HashiCorp Security Bulletins (`https://www.hashicorp.com/en/trust/security`) - noted `HCSEC-2026-64` CI/GitHub incident (published official Registry releases maintained integrity) and `CVE-2026-115414` (AWS SAM CLI terraform hook, not the provider itself).

## Audit Limitations

- Static analysis and source inspection only; no Terraform `plan`/`apply`, `checkov`/`trivy`, or live AWS runtime verification was executed.
- `gitleaks` was unavailable, so git history (`SEC-SECRETS-003`) remains `BLOCKED`.
- Consumer-side overrides (such as enabling `endpoint_public_access = true`, overriding `metadata_options`, or passing IAM policies into `iam_role_additional_policies`) depend on downstream caller configurations.
