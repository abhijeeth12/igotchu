# Igotchu Security Audit Report: `terraform-aws-eks`

- **Target repository:** `<isolated-sec-eval>/igotchu\terraform-aws-eks` (commit `f057d60777dc`)
- **Audit mode:** Read-only `/security-audit` (`--focus security`, `--depth standard`, `--online`)
- **Igotchu audit ID:** `20261223T050647Z` (tool `v1.1.0`)
- **Research status:** `COMPLETE` (5 live research entries + 6 local RAG pattern cards)
- **Disposition:** **CONDITIONALLY READY** (0 blockers, 3 unaccepted high-impact major issues, 3 production-readiness improvements, 7 passed, 1 blocked, 77 not applicable)

## Executive Summary & Metrics

| Metric | Value |
|---|---|
| Files scanned | 185 |
| Terraform files analyzed | 58 |
| GitHub Actions workflows analyzed | 6 |
| Local RAG patterns retrieved | 6 (`PAT-INF-EKS-IRSA-ADMISSION-AND-GITOPS`, `PAT-INF-TF-IAM-WIRING-AND-MODULE-DEFAULTS`, `PAT-INF-GHA-AGENTIC-PWN-REQUEST`, `PAT-INF-GHA-SHA-AND-PROVENANCE`, `PAT-INF-ADMIN-UI-AND-CI-BACKDOORS`, `PAT-INF-TF-IMDSV2-STATE-IAM`) |
| Live research entries recorded | 5 (`RES-0001` through `RES-0005`) |
| Final `ISSUE FOUND` | 6 (0 blocker, 3 major confirmed issues, 3 minor improvements) |
| Final `PASS` | 7 |
| Final `BLOCKED` | 1 (`SEC-SECRETS-003`: `gitleaks` not installed) |
| Final `NOT APPLICABLE` | 77 |
| Challenged claims independently verified (`igc-verifier`) | 15 / 15 |
| CI workflow bidirectional coverage | 5 / 6 (83.3%; `publish-docs.yml` manually verified with explicit `permissions: contents: read`) |
| SARIF export | `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v4\report.sarif` |
| HTML dashboard | `<isolated-sec-eval>/igotchu\terraform-aws-eks\.igotchu\audits\sec-v4\report.html` |

---

## Confirmed Issues (Major, Independently Verified)

### 1. `INF-IAM-001` (MAJOR, confidence: high): IAM Wiring Bug, Disabled Confused-Deputy Defaults, and SSM Wildcards

Three concrete defects exist in the reusable submodules:

1. **Mismatched IAM policy attachment target (`modules/hybrid-node-role/main.tf:385-396`)**:
   - `aws_iam_role_policy_attachment.intermediate` attaches `aws_iam_policy.intermediate[0].arn`, `AmazonEC2ContainerRegistryPullOnly`, and `var.intermediate_role_policies` to `role = aws_iam_role.this[0].name` (line 395) instead of `aws_iam_role.intermediate[0].name`.
   - **Impact:** When `enable_ira = true` (IAM Roles Anywhere), the intermediate role never receives its intended policies (including `eks:DescribeCluster`), while the node role (`this[0]`) is over-privileged with the intermediate role's policies.
   - **Fix:** Change line 395 to `role = aws_iam_role.intermediate[0].name`.

2. **Confused-deputy trust conditions default to `false` (`modules/karpenter/variables.tf:113-117`, `:315-319`)**:
   - `iam_role_source_arn_condition` defaults to `false`, omitting `ArnEquals aws:SourceArn` from the Karpenter controller `pods.eks.amazonaws.com` trust policy (`modules/karpenter/main.tf:51-67`). No `aws:SourceAccount` condition is provided on that statement either.
   - `node_iam_role_source_account_condition` defaults to `false`, omitting `StringEquals aws:SourceAccount` from the Karpenter node `ec2.amazonaws.com` trust policy (`modules/karpenter/main.tf:350-369`).
   - **Additional trust-policy gaps (defense-in-depth):**
     - `main.tf:562-579` (`eks.amazonaws.com` / outpost `ec2.amazonaws.com`) and `main.tf:969-980` (EKS Auto mode `ec2.amazonaws.com`) omit `aws:SourceAccount` / `aws:SourceArn`.
     - `modules/capability/main.tf:114-126` (`capabilities.eks`) omits `aws:SourceAccount` / `aws:SourceArn`.
     - `modules/hybrid-node-role/main.tf:18-31` (`ssm.amazonaws.com`) omits `aws:SourceAccount` / `aws:SourceArn`.
     - `modules/karpenter/main.tf:166-177` (`SqsWrite` allowing `events.amazonaws.com` and `sqs.amazonaws.com` to call `sqs:SendMessage`) omits `aws:SourceAccount` / `aws:SourceArn`.
   - **Note on positive baseline:** `modules/fargate-profile/main.tf:49-57` already includes `ArnLike aws:SourceArn` scoped to the cluster's Fargate profiles.
   - **Fix:** Default `iam_role_source_arn_condition` and `node_iam_role_source_account_condition` to `true` in a major release (and add `aws:SourceAccount` / `aws:SourceArn` guards to the other service trust policies).

3. **Wildcard account and region in SSM IAM policy (`modules/hybrid-node-role/main.tf:102, 107, 123`)**:
   - `AllowDeregisterOwnInstance` sets `resources = ["arn:${local.partition}:ssm:*:*:managed-instance/*"]` and both SSM statements set `ssm:SourceInstanceARN` condition values to `["arn:${local.partition}:ssm:*:*:managed-instance/*"]`.
   - **Fix:** Pass `account_id` and `region` into `modules/hybrid-node-role` and scope both resource ARNs and `ssm:SourceInstanceARN` conditions to the specific account and region.

### 2. `SC-CI-001` (MAJOR, confidence: high): All Third-Party GitHub Actions Use Mutable Tags

All 11 third-party `uses:` references across 4 workflows use mutable version tags instead of full 40-character commit SHAs:

- `.github/workflows/lock.yml:11`: `dessant/lock-threads@v6`
- `.github/workflows/pr-title.yml:17`: `amannn/action-semantic-pull-request@v6.1.1` (runs on `pull_request_target`)
- `.github/workflows/pre-commit.yml:25, 77, 86, 167`: `clowdhaus/terraform-composite-actions/*@v1.14.0`
- `.github/workflows/pre-commit.yml:36, 98`: `jaxxstorm/action-install-gh-release@v3.0.0`
- `.github/workflows/pre-commit.yml:70, 159`: `clowdhaus/terraform-min-max@v3.0.1`
- `.github/workflows/release.yml:46`: `cycjimmy/semantic-release-action@v6.0.0` (runs with `secrets.SEMANTIC_RELEASE_TOKEN`)

**Impact:** Upstream tag hijacking or repository compromise executes attacker-controlled code in CI, including in workflows handling `GITHUB_TOKEN` on `pull_request_target` and `SEMANTIC_RELEASE_TOKEN` on release.
**Fix:** Pin every third-party action to a full 40-character commit SHA with a trailing version comment, managed via Dependabot or Renovate.

### 3. `SC-CI-003` (MAJOR, confidence: high): Missing `permissions:` Blocks in 5 of 6 Workflows

Five of six workflows omit both top-level and job-level `permissions:` declarations:

- `.github/workflows/lock.yml:1`
- `.github/workflows/pr-title.yml:1` (`pull_request_target` trigger)
- `.github/workflows/pre-commit.yml:1`
- `.github/workflows/release.yml:1`
- `.github/workflows/stale-actions.yaml:1`

Only `.github/workflows/publish-docs.yml:9-10` declares `permissions: contents: read` with a scoped `contents: write` override on the `build` job.
**Fix:** Add `permissions: {}` or `permissions: contents: read` at the top level of every workflow, granting only the exact write scopes required per job.

---

## Production-Readiness Improvements (Minor)

### 4. `INF-TF-001` (MINOR, confidence: medium): Permissive Default `endpoint_public_access_cidrs`
- `endpoint_public_access` safely defaults to `false` (`variables.tf:180`), so the Kubernetes API endpoint is private by default.
- However, `endpoint_public_access_cidrs` defaults to `["0.0.0.0/0"]` (`variables.tf:186-190`). Consumers enabling `endpoint_public_access = true` without overriding `endpoint_public_access_cidrs` expose the cluster control plane API to the entire internet.
- **Recommendation:** Consider validating or defaulting `endpoint_public_access_cidrs` to `[]` when `endpoint_public_access = true`, requiring explicit CIDR allowlists.

### 5. `INF-TF-003` (MINOR, confidence: medium): CloudWatch Log Group KMS CMK and Log Type Completeness
- Cluster `etcd` secrets encryption is strong by default (`create_kms_key = true` at `variables.tf:300`, `encryption_config.resources` defaults to `["secrets"]`).
- However, `cloudwatch_log_group_kms_key_id` defaults to `null` (`variables.tf:388-392`), leaving `/aws/eks/<cluster>/cluster` encrypted only with AWS-managed keys rather than a customer-managed KMS key.
- Additionally, `enabled_log_types` defaults to `["audit", "api", "authenticator"]` (`variables.tf:41-45`), omitting `controllerManager` and `scheduler`.
- **Recommendation:** Document or default optional CMK creation for CloudWatch control plane logs and enable `controllerManager` and `scheduler` when full control plane observability is required.

### 6. `SC-PROV-002` (MINOR, confidence: medium): Release Workflow Dependency Pinning & Provenance
- `.github/workflows/release.yml:40-49` installs `@semantic-release/changelog`, `@semantic-release/git`, and `conventional-changelog-conventionalcommits` via `npm install` without a lockfile or `--ignore-scripts`.
- No build provenance attestation (SLSA / `actions/attest-build-provenance`) is generated for released artifacts/tags.
- **Recommendation:** Commit a lockfile for release tooling (use `npm ci --ignore-scripts`) and consider generating GitHub Artifact Attestations on releases.
- **Additional CI note:** `.github/workflows/pre-commit.yml:153-155` checks out `${{ github.event.pull_request.head.ref }}` and `${{ github.event.pull_request.head.repo.full_name }}` on a `pull_request` trigger (unprivileged, no repo secrets). Avoid passing mutable fork refs directly when a commit SHA (`github.event.pull_request.head.sha`) suffices. `.github/workflows/publish-docs.yml:29-33` runs `pip install --upgrade pip` and unhashed `mkdocs` packages under `contents: write`.

---

## Consumers & `examples/` Caveats (Separate from Reusable Module Defaults)

In accordance with `PAT-INF-TF-IAM-WIRING-AND-MODULE-DEFAULTS`, demo configurations under `examples/` are **not** counted as reusable module vulnerabilities. Consumers copying from `examples/` into production must harden the following:

| Example File | Line(s) | Demo Caveat |
|---|---|---|
| `examples/eks-capabilities/main.tf` | 52 | Attaches `arn:aws:iam::aws:policy/AdministratorAccess` to the capability role. |
| `examples/eks-auto-mode/main.tf` | 37, 39, 57, 59 | Enables `endpoint_public_access = true` (inheriting `0.0.0.0/0`) and `enable_cluster_creator_admin_permissions = true`. |
| `examples/eks-capabilities/main.tf` | 120, 122 | Enables `endpoint_public_access = true` and `enable_cluster_creator_admin_permissions = true`. |
| `examples/eks-hybrid-nodes/main.tf` | 42, 43 | Enables `endpoint_public_access = true` and `enable_cluster_creator_admin_permissions = true`. |
| `examples/karpenter/main.tf` | 57, 58 | Enables `endpoint_public_access = true` and `enable_cluster_creator_admin_permissions = true`. |
| `examples/eks-hybrid-nodes/remote.tf` | 39, 44-56 | Generates an SSH private key and writes `key.pem`, `key_pub.pem`, and `join.sh` (containing SSM activation code/id) via `local_file` (persisted in Terraform state). |
| `examples/eks-hybrid-nodes/remote.tf` | 127 | Fetches caller public IP over plaintext HTTP (`http://icanhazip.com`). |
| `examples/eks-hybrid-nodes/remote.tf` | 185 | Allows unrestricted egress (`0.0.0.0/0`, `ip_protocol = "all"`). |

---

## Cleanly Dismissed Detector False Positives & Passed Checks

| Check | Verdict | Reason / Verification |
|---|---|---|
| `INF-IMDS-001` | **PASS** | Both `modules/eks-managed-node-group/variables.tf:318-333` and `modules/self-managed-node-group/variables.tf:498-513` enforce `http_tokens = "required"`, `http_put_response_hop_limit = 1`, `nullable = false`. The sole detector hit at `tests/eks-managed-node-group/main.tf:303` (`hop_limit = 2`) was dismissed as a test fixture override. |
| `INF-IAM-001` finding #5 | **DISMISSED** | `modules/karpenter/main.tf:179-198` (`DenyHTTP`) uses `effect = "Deny"` on `sqs:*` when `aws:SecureTransport = false`. This is a security control, not an overly permissive Allow grant. |
| `INF-TF-004` | **N/A** | Reusable Terraform library module intentionally omits a `backend` block; state locking belongs in consumer root modules. |
| `SEC-SECRETS-002` | **PASS** | `.gitignore:8, 18` ignores `*.tfstate`, `*.tfstate.*`, `*.tfvars`, `override.tf`, `.terraformrc`, and `crash.log`. No `.env` files are used. |
| `LIB-API-001` | **PASS** | `.releaserc.json:7` configures `@semantic-release/commit-analyzer` with `conventionalcommits`, and `.github/workflows/pr-title.yml` validates semantic PR titles. |
| `INF-TF-002` | **PASS** | No S3 bucket resources with public access found in 58 Terraform files. |
| `SEC-SECRETS-001` | **PASS** | No hardcoded secrets detected across 185 tracked files. |
| `SC-CI-002` | **PASS** | `pr-title.yml` (`pull_request_target`) does not check out or execute untrusted PR head code. |
| `SC-CI-004` | **PASS** | No untrusted event field script injection detected in 6 workflows. |
| `SEC-SECRETS-003` | **BLOCKED** | `gitleaks` is not installed in the audit environment; git history was not scanned. |

---

## Independent Adversarial Verification (`igc-verifier`) Summary

| Check | Original Claim | Verifier Verdict | Status | Key Evidence |
|---|---|---|---|---|
| `INF-IAM-001` | ISSUE (major) | ISSUE (major) | confirmed | `modules/hybrid-node-role/main.tf:395`, `modules/karpenter/variables.tf:116,318`, `modules/hybrid-node-role/main.tf:102` |
| `SC-CI-001` | ISSUE (major) | ISSUE (major) | confirmed | `.github/workflows/lock.yml:11`, `pr-title.yml:17`, `release.yml:46` |
| `SC-CI-003` | ISSUE (major) | ISSUE (major) | confirmed | `.github/workflows/pr-title.yml:1`, `release.yml:1` |
| `INF-IMDS-001` | PASS | PASS | confirmed | `modules/eks-managed-node-group/variables.tf:329`, `modules/self-managed-node-group/variables.tf:509` |
| `INF-TF-004` | N/A | N/A | confirmed | `versions.tf:1` |
| `SEC-SECRETS-002` | PASS | PASS | confirmed | `.gitignore:8, 18` |
| `LIB-API-001` | PASS | PASS | confirmed | `.releaserc.json:7` |
| `BE-ACT-001` | N/A | N/A | confirmed | `versions.tf:1` |
| `BE-AUTHZ-002` | N/A | N/A | confirmed | `versions.tf:1` |
| `PAY-TIME-001` | N/A | N/A | confirmed | `versions.tf:1` |
| `SEC-JWT-002` | N/A | N/A | confirmed | `versions.tf:1` |
| `SEC-MT-001` | N/A | N/A | confirmed | `versions.tf:1` |
| `SEC-MT-002` | N/A | N/A | confirmed | `versions.tf:1` |
| `SEC-PWD-001` | N/A | N/A | confirmed | `versions.tf:1` |
| `CONTENT-001` | N/A | N/A | confirmed | `versions.tf:1` |

---

## Live Research & Ecosystem Advisories Applied

- **`RES-0001` (aws-eks-iam)**: AWS confused-deputy guidance recommends both `aws:SourceAccount` and `ArnEquals aws:SourceArn` on `pods.eks.amazonaws.com` trust policies, and exact `StringEquals` on IRSA `:sub` and `:aud` claims.
- **`RES-0002` (aws-eks-nodes)**: EKS worker nodes should enforce IMDSv2 (`http_tokens = "required"`) and `http_put_response_hop_limit = 1` to contain container SSRF.
- **`RES-0003` (aws-eks-logging)**: EKS supports 5 control plane log types (`api`, `audit`, `authenticator`, `controllerManager`, `scheduler`); KMS CMK on CloudWatch log groups adds key rotation and revocation controls.
- **`RES-0004` (github-actions)**: GitHub Actions hardening requires 40-char SHA pinning, explicit least-privilege `permissions:`, OIDC instead of static secrets, and safe `pull_request_target` boundaries.
- **`RES-0005` (terraform-aws-provider)**: `HCSEC-2026-64` disclosed unauthorized GitHub CI workflow injection affecting Terraform provider repositories including `terraform-provider-aws` (highlighting lockfile checksum verification). `CVE-2026-122266` (`2026-170-AWS`) affects `aws-network-policy-agent < 1.3.7` / VPC CNI add-on `< 1.22.3` (NetworkPolicy ingress bypass). Consumers pinning `vpc-cni` add-on versions should target `>= 1.22.3`.
