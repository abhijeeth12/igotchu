# ECC Security Review: `terraform-aws-eks`

- **Skill / Methodology:** Everything Claude Code (`ecc-security-review`: `SKILL.md`, `security-reviewer.md`, `cloud-infrastructure-security.md`)
- **Repository:** `<isolated-sec-eval>/ecc\terraform-aws-eks`
- **Commit:** `f057d60`
- **Mode:** Strictly read-only (`git status --short` unchanged)
- **Date:** 2026-12-23

## Executive Summary

Overall, `terraform-aws-modules/terraform-aws-eks` at commit `f057d60` exhibits a strong security baseline for a reusable Terraform module: it hardcodes `bootstrap_cluster_creator_admin_permissions = false` (replacing the irreversible one-time API bootstrap with an explicit Terraform-managed access entry), enforces private API access by default (`endpoint_private_access = true`, `endpoint_public_access = false`), enables KMS envelope encryption for Kubernetes `secrets` with key rotation by default, sets CloudWatch log retention to 90 days, enforces IMDSv2 (`http_tokens = "required"`, `http_put_response_hop_limit = 1`) across both managed and self-managed node group launch templates, defaults to `AL2023_x86_64_STANDARD` rather than EOL AL2, and contains no hardcoded secrets.

However, this review identified **1 genuine IAM role-attachment bug** in the `hybrid-node-role` submodule, **several supply-chain and CI/CD hardening gaps** across `.github/workflows/`, **confused-deputy / trust-policy scoping defaults** in submodules (`karpenter`, `hybrid-node-role`, `capability`), **missing default KMS encryption on CloudWatch Logs and node EBS volumes**, **permissive network/egress and public-CIDR defaults**, and **demo-only risk patterns** in `examples/` that operators should not copy verbatim into production.

### Severity Breakdown (Reusable Module & CI/CD vs. `examples/` Demo Configs)

| Severity | Reusable Module / CI/CD | `examples/` (Demo Only) | Total |
| :--- | :---: | :---: | :---: |
| CRITICAL | 0 | 0 | 0 |
| HIGH | 3 | 1 | 4 |
| MEDIUM | 9 | 3 | 12 |
| LOW / INFO | 6 | 1 | 7 |
| **Total** | **18** | **5** | **23** |

---

## Domain Coverage Table

| Domain (ECC & OWASP 2025) | Status | Notes |
| :--- | :--- | :--- |
| Secrets Management | PASS | Regex scan across `*.tf`, `*.yml`, `*.yaml`, `*.tpl` found 0 hardcoded credentials. Demo-only local key/code writes noted in `examples/eks-hybrid-nodes/remote.tf`. |
| IAM & Access Control (A01) | ISSUE | Bug in `modules/hybrid-node-role/main.tf:395` attaches intermediate role policies to the node role. Confused-deputy `aws:SourceArn`/`aws:SourceAccount` conditions default to `false` in `modules/karpenter` and are omitted in `modules/capability` and `modules/hybrid-node-role`. |
| Network Security (A02) | ISSUE | `endpoint_public_access_cidrs` defaults to `["0.0.0.0/0"]` (active only when `endpoint_public_access = true`). Node SG recommended rules allow `egress_all` (`0.0.0.0/0`, `::/0`) and self-ingress TCP `1025-65535`. |
| Encryption & Crypto (A04) | ISSUE | Secrets KMS encryption and rotation are ON by default. CloudWatch log group KMS key (`cloudwatch_log_group_kms_key_id`) defaults to `null`. Node launch templates do not enforce EBS encryption by default. |
| Logging & Monitoring (A09) | ISSUE | `enabled_log_types` defaults to `["audit", "api", "authenticator"]`, omitting `controllerManager` and `scheduler`. Retention is 90 days (good). |
| Supply Chain & CI/CD (A03/A08) | ISSUE | All GitHub Actions are referenced by mutable version tags rather than full commit SHAs. Multiple workflows lack explicit top-level `permissions:`. `pr-title.yml` uses `pull_request_target` without permissions restriction. `release.yml` runs `npm install` without a lockfile or `--ignore-scripts`. |
| Compute / Node Security (A02/A05) | PASS (with hardening notes) | IMDSv2 enforced with hop limit 1 by default (strong posture). AL2023 is the default AMI type. Legacy AL2/Windows `.tpl` templates interpolate variables unquoted. |
| Static Analysis & Pre-commit | INFO | `.pre-commit-config.yaml` runs `terraform_fmt`, `terraform_docs`, `terraform_tflint`, and `terraform_validate`, but does not include IaC security scanners (e.g., Checkov, Trivy, tfsec) or workflow linting (zizmor, actionlint). |
| Input Validation & Injection (A05) | INFO | Unquoted template variable interpolation in `templates/al2_user_data.tpl` and `templates/windows_user_data.tpl`. |
| App-layer OWASP (SQLi, XSS, CSRF, Rate Limit, Solana) | N/A | Repository is a Terraform IaC module and GitHub Actions automation, not a web or blockchain application. |

---

## Findings: Reusable Module & CI/CD Pipeline

### HIGH

#### [ECC-H-01] Intermediate Role Policies Attached to Wrong IAM Role (`modules/hybrid-node-role`)
- **Severity:** HIGH
- **Category:** IAM & Access Control (A01 Broken Access Control)
- **Location:** `modules/hybrid-node-role/main.tf:383-396`
- **Evidence:**
  ```hcl
  resource "aws_iam_role_policy_attachment" "intermediate" {
    for_each = { for k, v in merge(
      {
        intermediate                       = try(aws_iam_policy.intermediate[0].arn, null)
        AmazonEC2ContainerRegistryPullOnly = "arn:${local.partition}:iam::aws:policy/AmazonEC2ContainerRegistryPullOnly"
      },
      var.intermediate_role_policies
    ) : k => v if local.enable_ira }

    policy_arn = each.value
    role       = aws_iam_role.this[0].name
  }
  ```
- **Risk:** When `enable_ira = true` (IAM Roles Anywhere), policies intended exclusively for `aws_iam_role.intermediate[0]` (including any caller-supplied `var.intermediate_role_policies`) are mistakenly attached to `aws_iam_role.this[0]` (the node role). This violates least privilege by over-privileging the node role while leaving the intermediate role missing its intended policies.
- **Remediation:** Change line 395 to `role = aws_iam_role.intermediate[0].name`.

#### [ECC-H-02] All GitHub Actions Pinned to Mutable Tags Instead of Full Commit SHAs
- **Severity:** HIGH
- **Category:** Software Supply Chain Failures (A03) / CI/CD Pipeline Security
- **Locations:**
  - `.github/workflows/lock.yml:11` (`dessant/lock-threads@v6`)
  - `.github/workflows/pr-title.yml:17` (`amannn/action-semantic-pull-request@v6.1.1`)
  - `.github/workflows/pre-commit.yml:21,36,68,72,78,87,99,153,158,167` (`actions/checkout@v7`, `clowdhaus/terraform-composite-actions/*@v1.14.0`, `jaxxstorm/action-install-gh-release@v3.0.0`, `clowdhaus/terraform-min-max@v3.0.1`)
  - `.github/workflows/publish-docs.yml:20,25` (`actions/checkout@v7`, `actions/setup-python@v7`)
  - `.github/workflows/release.yml:22,28,44` (`actions/checkout@v7`, `actions/setup-node@v7`, `cycjimmy/semantic-release-action@v6.0.0`)
  - `.github/workflows/stale-actions.yaml:10` (`actions/stale@v11`)
- **Risk:** Floating version tags can be retargeted if an upstream action repository or maintainer account is compromised. Workflows such as `release.yml` (which holds `secrets.SEMANTIC_RELEASE_TOKEN`) and `publish-docs.yml` (which holds `contents: write`) would immediately execute the tampered action code.
- **Remediation:** Pin every third-party and first-party action to its full 40-character commit SHA with a version comment (e.g., `# v7.0.0`), and manage updates via Dependabot or Renovate.

#### [ECC-H-03] Missing Top-Level `permissions:` Least-Privilege Blocks and `pull_request_target` Exposure
- **Severity:** HIGH
- **Category:** CI/CD Pipeline Security / A01 Broken Access Control
- **Locations:**
  - `.github/workflows/pr-title.yml:3-13` (uses `pull_request_target` with no `permissions:` block)
  - `.github/workflows/pre-commit.yml:1-172` (no `permissions:` block; `preCommitMaxVersion` at line 153-156 checks out `github.event.pull_request.head.ref` from `github.event.pull_request.head.repo.full_name`)
  - `.github/workflows/release.yml:1-50` (no `permissions:` block; uses `secrets.SEMANTIC_RELEASE_TOKEN`)
  - `.github/workflows/lock.yml:1-21` (no `permissions:` block)
  - `.github/workflows/stale-actions.yaml:1-32` (no `permissions:` block)
- **Risk:** Without explicit `permissions:` declarations, workflows inherit the repository's default `GITHUB_TOKEN` permissions, which may include write scopes unnecessarily. Using `pull_request_target` in `pr-title.yml` executes in the base repository context with elevated privileges and cache access (though it does not currently run `actions/checkout`, which limits immediate "pwn request" exploitability). In `pre-commit.yml`, the standard `pull_request` trigger is safer, but `preCommitMaxVersion` should still use `permissions: contents: read` and `persist-credentials: false` on `actions/checkout`.
- **Remediation:** Add `permissions: {}` at the top level of every workflow and grant only the exact permissions needed per job (e.g., `pull-requests: read` in `pr-title.yml`, `contents: read` in `pre-commit.yml`, `issues: write` and `pull-requests: write` in `lock.yml` and `stale-actions.yaml`).

---

### MEDIUM

#### [ECC-M-01] Unscoped IAM Trust Policies Risk Confused Deputy Attacks (Default `false` / Omitted Conditions)
- **Severity:** MEDIUM
- **Category:** IAM & Access Control (A01)
- **Locations:**
  - `modules/karpenter/variables.tf:113-117` (`iam_role_source_arn_condition` defaults to `false`; used in `modules/karpenter/main.tf:51-62` for `pods.eks.amazonaws.com`)
  - `modules/karpenter/variables.tf:319-323` (`node_iam_role_source_account_condition` defaults to `false`; used in `modules/karpenter/main.tf:360-368` for `ec2.amazonaws.com`)
  - `modules/hybrid-node-role/main.tf:17-33` (`ssm.amazonaws.com` trust policy has no `aws:SourceAccount` or `aws:SourceArn` condition)
  - `modules/capability/main.tf:114-127` (`capabilities.eks.amazonaws.com` trust policy has no `aws:SourceAccount` or `aws:SourceArn` condition)
- **Risk:** AWS recommends scoping service principal trust policies with `aws:SourceAccount` and/or `aws:SourceArn` to prevent cross-account or cross-cluster confused-deputy role assumption. In `modules/karpenter`, the variables exist but default to `false` for backward compatibility.
- **Remediation:** Enable `iam_role_source_arn_condition = true` and `node_iam_role_source_account_condition = true` in production (and consider flipping their defaults in the next major release). Add `aws:SourceAccount` / `aws:SourceArn` conditions in `modules/hybrid-node-role` and `modules/capability`.

#### [ECC-M-02] Overly Broad `ssm:SourceInstanceARN` Condition in `modules/hybrid-node-role`
- **Severity:** MEDIUM
- **Category:** IAM & Access Control (A01)
- **Locations:** `modules/hybrid-node-role/main.tf:107-132`
- **Evidence:** Both `AllowDeregisterOwnInstance` (`ssm:DeregisterManagedInstance`) and `AllowDescribeInstances` (`ssm:DescribeInstanceInformation`) use `values = ["arn:${local.partition}:ssm:*:*:managed-instance/*"]` for `ssm:SourceInstanceARN`, and `resources = ["arn:${local.partition}:ssm:*:*:managed-instance/*"]` (wildcard account and region).
- **Risk:** Does not constrain deregistration or instance discovery to the caller's AWS account or region.
- **Remediation:** Scope the account and region segments using `data.aws_caller_identity.current.account_id` and `data.aws_region.current.region` (or pass them as variables/locals) instead of `*:*`.

#### [ECC-M-03] `endpoint_public_access_cidrs` Defaults to `["0.0.0.0/0"]`
- **Severity:** MEDIUM
- **Category:** Network Security (A02 Security Misconfiguration)
- **Locations:** `variables.tf:164-174`, `main.tf:74-81`
- **Note:** `endpoint_public_access` safely defaults to `false`, so the control plane is NOT publicly exposed by default. However, any consumer that sets `endpoint_public_access = true` without overriding `endpoint_public_access_cidrs` exposes the Kubernetes API server endpoint to the entire internet (`0.0.0.0/0`).
- **Remediation:** Document prominently and consider adding a variable `validation` block or example guard encouraging corporate/VPN CIDR allowlists whenever `endpoint_public_access = true`.

#### [ECC-M-04] Node Security Group Recommended Rules Allow Unrestricted Egress and Wide Ephemeral Self-Ingress
- **Severity:** MEDIUM
- **Category:** Network Security (A02 Security Misconfiguration)
- **Locations:** `node_groups.tf:115-179`, `variables.tf:495-499`
- **Evidence:**
  - `egress_all` (lines 171-178) allows all protocols and ports (`protocol = "-1"`, `0-0`) to `0.0.0.0/0` (and `::/0` for IPv6).
  - `ingress_nodes_ephemeral` (lines 116-123) allows node-to-node TCP ingress on ports `1025-65535` from `self`.
  - Webhook ingress rules open ports `4443` (legacy metrics-server, flagged for removal in v22), `10251`, `6443`, `8443`, and `9443` from the cluster security group even when those add-ons are not deployed.
- **Risk:** Broad default egress increases data exfiltration and C2 blast radius from compromised pods; wide self-ingress facilitates lateral movement across worker nodes if Kubernetes NetworkPolicies are absent.
- **Remediation:** Production environments with strict compliance requirements should set `node_security_group_enable_recommended_rules = false` and supply minimal explicit rules via `node_security_group_additional_rules`.

#### [ECC-M-05] CloudWatch Control Plane Log Group KMS Encryption Defaults to `null`
- **Severity:** MEDIUM
- **Category:** Cryptographic Failures (A04) / Logging (A09)
- **Locations:** `variables.tf:356-360`, `main.tf:299-307`
- **Risk:** When `cloudwatch_log_group_kms_key_id` is omitted (`null`), CloudWatch encrypts EKS control plane logs (including `audit` logs, which can contain sensitive API request metadata) with AWS-managed CloudWatch keys rather than a Customer Managed Key (CMK). Automated CIS/Security Hub checks commonly flag log groups lacking a CMK.
- **Remediation:** Support optional creation or documented attachment of a KMS CMK with an appropriate `logs.<region>.amazonaws.com` key policy via `cloudwatch_log_group_kms_key_id`.

#### [ECC-M-06] Default `enabled_log_types` Omits `controllerManager` and `scheduler`
- **Severity:** MEDIUM
- **Category:** Security Logging and Alerting Failures (A09)
- **Locations:** `variables.tf:39-43`, `main.tf:44`
- **Evidence:** `default = ["audit", "api", "authenticator"]`.
- **Risk:** While the highest-priority log type (`audit`) is enabled by default alongside `api` and `authenticator`, `controllerManager` and `scheduler` logs are omitted. Full CIS Benchmark alignment and forensic visibility recommend enabling all 5 control plane log types.
- **Remediation:** Document or opt in to `["api", "audit", "authenticator", "controllerManager", "scheduler"]` in production deployments.

#### [ECC-M-07] Node Launch Templates Do Not Enforce EBS Encryption by Default
- **Severity:** MEDIUM
- **Category:** Cryptographic Failures (A04)
- **Locations:** `modules/eks-managed-node-group/main.tf:103-127`, `modules/self-managed-node-group/main.tf:149-173`
- **Risk:** `block_device_mappings` defaults to `null`, so worker node root/data EBS volumes are not explicitly encrypted with `encrypted = true` or a KMS CMK by the module (relying on the AWS account's default EBS encryption setting).
- **Remediation:** Enable account-level EBS encryption by default in AWS, or explicitly pass `block_device_mappings` with `encrypted = true` (and `kms_key_id`) in production configurations.

#### [ECC-M-08] Supply Chain Hygiene in `release.yml` and `publish-docs.yml`
- **Severity:** MEDIUM
- **Category:** Software Supply Chain Failures (A03)
- **Locations:**
  - `.github/workflows/release.yml:37-41` (`npm install @semantic-release/changelog@7.0.0 @semantic-release/git@11.0.1 conventional-changelog-conventionalcommits@9.3.1` with no lockfile and no `--ignore-scripts`)
  - `.github/workflows/publish-docs.yml:29-33` (`pip install --upgrade pip` and pinned PyPI packages without `--require-hashes`)
- **Risk:** Running `npm install` without a lockfile resolves transitive dependencies dynamically at release time and executes lifecycle scripts in a job with `secrets.SEMANTIC_RELEASE_TOKEN`. Similarly, `pip install` without hash verification allows unverified transitive package resolution in a job with `contents: write`.
- **Remediation:** Use a committed lockfile (`npm ci --ignore-scripts`) in `release.yml` and `--require-hashes` (or a locked requirements file) in `publish-docs.yml`.

#### [ECC-M-09] Broad Auto Mode Custom Tag IAM Statements with `resources = ["*"]` and Wildcard Conditions
- **Severity:** MEDIUM
- **Category:** IAM & Access Control (A01)
- **Locations:** `main.tf:645-792`
- **Evidence:** When `enable_auto_mode_custom_tags = true` (default) on Auto Mode clusters, `data.aws_iam_policy_document.custom` grants `ec2:CreateFleet`, `ec2:RunInstances`, `ec2:CreateLaunchTemplate`, `ec2:CreateNetworkInterface`, `elasticloadbalancing:Create*`, `ec2:CreateSecurityGroup`, and `shield:CreateProtection` on `resources = ["*"]`, scoped by `aws:RequestTag/eks:eks-cluster-name` matching `aws:PrincipalTag/eks:eks-cluster-name` (and `StringLike` `"*"` on node class/pool/cni tag names).
- **Risk:** Scoped properly to the cluster tag, which is standard for AWS EKS Auto Mode, but `enable_auto_mode_custom_tags` relies on `eks:eks-cluster-name` principal tags being strictly controlled. Any identity able to modify cluster principal tags could broaden this policy.
- **Remediation:** Restrict IAM tag-mutation permissions (`iam:TagRole`) on the cluster role and document the reliance on principal tags.

---

### LOW / INFO

#### [ECC-L-01] `deletion_protection` Defaults to `null` (Disabled)
- **Location:** `variables.tf:45-49`, `main.tf:45`
- **Note:** Production clusters should explicitly set `deletion_protection = true` to guard against accidental deletion.

#### [ECC-L-02] `force_detach_policies = true` on IAM Roles
- **Locations:** `main.tf:580,985`, `modules/eks-managed-node-group/main.tf:660`, `modules/self-managed-node-group/main.tf:867`, `modules/fargate-profile/main.tf:66`, `modules/karpenter/main.tf:80,382`, `modules/hybrid-node-role/main.tf:86,317`, `modules/capability/main.tf:141`
- **Note:** Useful for clean `terraform destroy`, but in production can silently detach externally managed policies on destroy/replacement.

#### [ECC-L-03] `data.tls_certificate` Uses SHA-1 OIDC Thumbprint (`include_oidc_root_ca_thumbprint = true`)
- **Locations:** `main.tf:488-509`, `variables.tf:521-525`
- **Note:** AWS IAM OIDC providers for EKS use root CAs trusted by AWS internally (`sts.amazonaws.com` does not require custom thumbprints for EKS OIDC endpoints in standard commercial regions), though AWS API schema still accepts the field. Also note `enable_irsa = true` defaults to creating an OIDC provider even when teams standardize on EKS Pod Identity; teams using only Pod Identity may set `enable_irsa = false`.

#### [ECC-L-04] Unquoted Variable Interpolation in Legacy User Data Templates
- **Locations:** `templates/al2_user_data.tpl:7-10`, `templates/windows_user_data.tpl:9`
- **Note:** `${cluster_name}`, `${bootstrap_extra_args}`, `${cluster_endpoint}`, `${cluster_auth_base64}`, and `${cluster_service_cidr}` are interpolated directly into bash/PowerShell commands. Safe with trusted module callers, but risky if caller variables ever accept untrusted input. AL2 is also EOL (EKS-optimized AL2 AMIs ended support November 26, 2025; general AL2 ended support June 30, 2026).

#### [ECC-L-05] Unquoted GitHub Context Expression in `pre-commit.yml` Shell Script
- **Location:** `.github/workflows/pre-commit.yml:115,161`
- **Evidence:** `if [[ ${{ github.repository }} == terraform-aws-modules/terraform-aws-security-group ]]; then`
- **Note:** `github.repository` is GitHub-controlled (low risk of injection in practice), but best practice is to pass expressions via `env:` instead of inline `${{ ... }}` inside `run:` blocks. Also, `pre-commit.yml` contains leftover conditions referencing `terraform-aws-security-group` from a shared workflow template.

#### [ECC-L-06] Missing Security Scanners in `.pre-commit-config.yaml` and CI
- **Location:** `.pre-commit-config.yaml:1-32`
- **Note:** Pre-commit enforces formatting, docs, tflint, and validate, but does not run IaC security scanners (e.g., Checkov, Trivy, tfsec) or GitHub Actions security linters (zizmor, actionlint).

---

## Findings: `examples/` (Demo Configurations Only)

These findings exist strictly inside `examples/` and do **not** reflect the reusable module's secure defaults. They are separated here to avoid false positives while alerting operators who copy example snippets directly.

#### [EX-H-01] `AdministratorAccess` Attached to ACK Capability Role in Demo
- **Severity:** HIGH (Demo Only)
- **Location:** `examples/eks-capabilities/main.tf:51-53`
- **Evidence:** `AdministratorAccess = "arn:aws:iam::aws:policy/AdministratorAccess"`
- **Guidance:** Replace with least-privilege IAM policies scoped to the specific AWS resources ACK manages before deploying outside a sandbox.

#### [EX-M-01] Plaintext HTTP Lookup and Local Plaintext Secrets in Hybrid Nodes Demo
- **Severity:** MEDIUM (Demo Only)
- **Location:** `examples/eks-hybrid-nodes/remote.tf:44-48,57-88,122-124`
- **Evidence:**
  - `data "http" "icanhazip"` uses plaintext `http://icanhazip.com` to fetch the caller IP used for SSH ingress (`remote.tf:122-124`).
  - `local_file.key_pem` writes the generated SSH private key to `key.pem` on disk (`remote.tf:44-48`).
  - `local_file.join` writes `aws_ssm_activation.this.activation_code` and `activation_id` into `join.sh` without setting `file_permission = "0600"` (`remote.tf:57-88`).
- **Guidance:** Use HTTPS (or remove dynamic IP lookup), avoid storing private keys or SSM activation codes in local plaintext files, and set restrictive file permissions if strictly needed for ephemeral labs.

#### [EX-M-02] Public API Endpoint with Default `0.0.0.0/0` CIDR and Creator Admin Permissions
- **Severity:** MEDIUM (Demo Only)
- **Locations:** `examples/eks-auto-mode/main.tf:37-39,57-59`, `examples/eks-capabilities/main.tf:120-122`, `examples/eks-hybrid-nodes/main.tf:40-41`, `examples/karpenter/main.tf:57-58`
- **Evidence:** All four examples set `endpoint_public_access = true` (inheriting `["0.0.0.0/0"]`) and `enable_cluster_creator_admin_permissions = true`.
- **Guidance:** For production, disable public API access (or restrict `endpoint_public_access_cidrs` to VPN/bastion CIDRs) and disable `enable_cluster_creator_admin_permissions` in favor of explicit `access_entries` mapped to human SSO/break-glass roles.

#### [EX-M-03] Overly Permissive Hybrid Node Security Group Rules
- **Severity:** MEDIUM (Demo Only)
- **Location:** `examples/eks-hybrid-nodes/main.tf:52-60`
- **Evidence:** `hybrid-all` permits `protocol = "all"`, `from_port = 0`, `to_port = 0` from `local.remote_network_cidr` to the EKS cluster security group.
- **Guidance:** Restrict ingress to only the required Kubernetes ports (e.g., TCP `443` for API server access, `10250` for kubelet where needed).

#### [EX-L-01] Karpenter Demo Disables Webhook Validation
- **Severity:** LOW (Demo Only)
- **Location:** `examples/karpenter/main.tf:157-158`
- **Evidence:** `webhook: enabled: false` in `helm_release.karpenter` values.
- **Guidance:** Enable the Karpenter webhook in production to validate `NodePool` and `EC2NodeClass` resources at admission time.

---

## Live Research (`search_web`) Queries & Sources

1. **Query:** `AWS EKS Terraform security pitfalls bootstrap_cluster_creator_admin_permissions IRSA Pod Identity SourceArn confused deputy`
   - Findings: Confirmed `enable_cluster_creator_admin_permissions = true` grants permanent cluster admin access to the Terraform/CI principal; AWS recommends `aws:SourceArn` and `aws:SourceAccount` conditions on `pods.eks.amazonaws.com` trust policies to prevent cross-cluster confused deputy attacks.
   - Sources: AWS IAM/EKS confused-deputy documentation (`amazon.com`), `terraform-aws-modules/eks/aws` registry docs (`terraform.io`), Datadog security guidance (`datadoghq.com`), community EKS IRSA/Pod Identity articles.
2. **Query:** `AWS EKS IMDSv2 http_put_response_hop_limit 1 vs 2 security best practices`
   - Findings: Confirmed `http_tokens = "required"` with `http_put_response_hop_limit = 1` is the strongest security posture (blocking pod SSRF access to node IAM credentials and requiring IRSA/Pod Identity). The module's default (`hop_limit = 1`, `http_tokens = "required"`) is secure by default.
   - Sources: `github.com`, `supraj.dev`, `hcl-software.com`, `stackoverflow.com`.
3. **Query:** `AWS EKS CloudWatch control plane logging enabled_log_types KMS encryption defaults CIS benchmark`
   - Findings: Confirmed EKS 1.28+ provides default envelope encryption with an AWS-owned key, while CIS/compliance expects a Customer Managed Key (CMK) for both `encryption_config` (which this module enables by default) and CloudWatch Log Groups (where this module defaults `cloudwatch_log_group_kms_key_id = null`). CIS recommends `audit` at minimum and ideally all 5 log types.
   - Sources: AWS EKS documentation (`amazon.com`), CNCF (`cncf.io`), `binadox.com`, `medium.com`.
4. **Query:** `GitHub Actions security advisories pull_request_target unpinned tags commit SHA pinning actions checkout`
   - Findings: Confirmed floating version tags (`@v4`, `@v6`, `@v7`) are vulnerable to tag mutation/supply-chain compromise and should be pinned to full 40-character commit SHAs with Dependabot automation and tools like `zizmor`/`actionlint`. Also confirmed `actions/checkout` v7+ adds safer defaults against fork checkout under `pull_request_target`.
   - Sources: GitHub Security Docs & Blog (`github.com`), `safeguard.sh`.
5. **Query:** `AWS EKS Amazon Linux 2 AL2 end of life support date AL2023`
   - Findings: Confirmed EKS-optimized AL2 AMIs ended support on November 26, 2025, and general AL2 reached EOL on June 30, 2026. AL2023 (this module's default) is supported through June 30, 2029.
   - Sources: AWS documentation (`amazon.com`), `endoflife.date`, `sysward.com`, `tuxcare.com`, `lansweeper.com`.

---

## Verification Notes

- No files inside `<isolated-sec-eval>/ecc\terraform-aws-eks` were created, modified, or deleted.
- Automated `npm audit` / `eslint-plugin-security` scans from `security-reviewer.md` are **not applicable** (no `package.json` / JS application code in the repository root).
