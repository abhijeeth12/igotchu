# Cloudflare `cf-security-audit` Report: `terraform-aws-eks`

- **Target Repository:** `<isolated-sec-eval>/cf\terraform-aws-eks`
- **Commit:** `f057d60` (`f057d60777dce405957db9afe9a22cac1783a365`, shallow clone)
- **Workflow:** Cloudflare `cf-security-audit` (read-only unit review + second-check validation pass + live advisory lookup)
- **Methodology References:** `SKILL.md`, `CLOUD-AND-DEPLOYMENT.md`, `SUPPLY-CHAIN-AND-RELEASE.md`, `VALIDATION-AND-REPORTING.md`
- **Execution Policy:** Strict read-only source inspection. No target code executed, no files modified inside the target repository (`git status --short` verified empty).

---

## 1. Planner Output Summary

Commands executed:
1. `node ~/.gemini/config/skills/cf-security-audit\advise.cjs --repo <isolated-sec-eval>/cf\terraform-aws-eks`
2. `node ~/.gemini/config/skills/cf-security-audit\unit-review\plan-units.cjs --repo <isolated-sec-eval>/cf\terraform-aws-eks --out <benchmark-results>/terraform-aws-eks\cf-out\plan`

Planner results (saved under `<benchmark-results>/terraform-aws-eks\cf-out\plan\`):
- **Units:** 8 units, 76 in-scope files, 8 packets generated
- **Threat Model File:** None present in repository
- **Signals:** 3 files with session/token/grant code; 11 stated invariants; 0 routes; 0 parser dependencies
- **Shallow Checkout Warning:** History lens sees 1 commit only
- **Skipped Files:** 2 large SVG data files (`.github/images/security_groups.svg`, `.github/images/user_data.svg`), 31 docs, 59 test/fixture files, 4 config/ignore files, 3 PNGs, 10 empty files

Unit breakdown:
| Unit | Key Files | Companion Focus |
|------|-----------|-----------------|
| `u001` | `main.tf`, `node_groups.tf`, `outputs.tf`, `.pre-commit-config.yaml`, `.releaserc.json`, `mkdocs.yml` | Cloud & Deployment, Attack Classes |
| `u002` | `variables.tf`, `versions.tf`, `.github/workflows/*.yml`, `examples/eks-auto-mode/*` | Cloud & Deployment, Supply Chain |
| `u003` | `examples/eks-capabilities/*`, `examples/eks-hybrid-nodes/*`, Packer HCL | Cloud & Deployment |
| `u004` | `examples/eks-managed-node-group/*`, `examples/karpenter/*`, `examples/self-managed-node-group/*` | Cloud & Deployment |
| `u005` | `modules/_user_data/*`, `modules/capability/*` | Cloud & Deployment |
| `u006` | `modules/eks-managed-node-group/*`, `modules/fargate-profile/*` | Cloud & Deployment |
| `u007` | `modules/hybrid-node-role/*`, `modules/karpenter/*` | Cloud & Deployment |
| `u008` | `modules/self-managed-node-group/*`, `templates/*.tpl` | Cloud & Deployment |

---

## 2. Live Advisory & Best-Practice Research (`search_web`)

Exact queries executed and key sources consulted:

1. **`"terraform-aws-eks" OR "aws eks" IAM role confused deputy "aws:SourceArn" "pods.eks.amazonaws.com" security advisory`**
   - Key guidance: AWS recommends scoping `pods.eks.amazonaws.com` trust policies with `ArnEquals` on `aws:SourceArn` (and optionally `aws:SourceAccount` / `aws:SourceOrgId`) to prevent cross-service confused deputy assumption. In `terraform-aws-eks`, `modules/karpenter` supports `iam_role_source_arn_condition`, but it defaults to `false`.
   - Sources: AWS IAM confused deputy documentation (`amazon.com`, `aws.com`), Datadog security guidance (`datadoghq.com`), `terraform-aws-eks` GitHub reference (`github.com`).

2. **`AWS EKS IMDSv2 hop limit 1 Karpenter EC2NodeClass security best practices advisory`**
   - Key guidance: `httpTokens: required` (IMDSv2) and `httpPutResponseHopLimit: 1` are the secure defaults to block pod-to-IMDS credential theft via SSRF. Overriding to hop limit 2 requires compensating NetworkPolicies and restricting `hostNetwork: true`.
   - Sources: AWS EKS best practices guide (`amazon.com`), Karpenter GitHub issues/docs (`github.com`), `kubespec.dev`.

3. **`GitHub Actions security best practices unpinned tag SHA pinning pull_request_target tj-actions reviewdog 2025 2026`**
   - Key guidance: Incidents such as `tj-actions/changed-files` (`CVE-2025-30066`) and `reviewdog/action-setup` (`CVE-2025-30154`) showed how mutable version tags can be repointed to malicious commits to exfiltrate CI secrets. Pin all third-party actions to full 40-character commit SHAs, declare explicit read-only default `permissions:`, and avoid checking out untrusted fork refs inside `pull_request_target`.
   - Sources: GitHub Docs (`github.com`), `stephane-robert.info`, `safeguard.sh`, `stingrai.io`.

---

## 3. Severity Breakdown

| Severity | Count | Scope Breakdown |
|----------|-------|-----------------|
| Critical | 0 | None |
| High | 1 | 1 CI/CD supply chain (`CF-CICD-01`) |
| Medium | 4 | 2 reusable modules (`CF-IAM-01`, `CF-IAM-02`), 2 CI/CD (`CF-CICD-02`, `CF-CICD-03`) |
| Low | 4 | 1 reusable modules (`CF-IAM-03`), 2 examples/demo only (`CF-EXAMPLE-01`, `CF-EXAMPLE-02`), 1 CI/CD (`CF-CICD-04`) |

---

## 4. Validated Findings

### [HIGH] `CF-CICD-01`: Unpinned Third-Party GitHub Actions Across All Workflows
- **Surface / Boundary:** CI/CD supply chain (`.github/workflows/*.yml`). Third-party action repositories can repoint mutable version tags.
- **Evidence:**
  - `.github/workflows/release.yml:22,28,45`: `actions/checkout@v7`, `actions/setup-node@v7`, `cycjimmy/semantic-release-action@v6.0.0` (job holds `secrets.SEMANTIC_RELEASE_TOKEN`).
  - `.github/workflows/pr-title.yml:17`: `amannn/action-semantic-pull-request@v6.1.1` (runs under `pull_request_target` with `secrets.GITHUB_TOKEN`).
  - `.github/workflows/pre-commit.yml:20,36,65,70,76,85,97,152,158,166`: `actions/checkout@v7`, `jaxxstorm/action-install-gh-release@v3.0.0`, `clowdhaus/terraform-composite-actions/directories@v1.14.0`, `clowdhaus/terraform-min-max@v3.0.1`, `clowdhaus/terraform-composite-actions/pre-commit@v1.14.0`.
  - `.github/workflows/publish-docs.yml:20,25`: `actions/checkout@v7`, `actions/setup-python@v7` (job has `contents: write`).
  - `.github/workflows/lock.yml:11`: `dessant/lock-threads@v6`.
  - `.github/workflows/stale-actions.yaml:10`: `actions/stale@v11`.
- **Impact:** A compromised upstream action tag or maintainer account executes arbitrary code in CI with access to `GITHUB_TOKEN`, `contents: write`, or `SEMANTIC_RELEASE_TOKEN` (consistent with `CVE-2025-30066` / `CVE-2025-30154` supply-chain class).
- **Smallest Effective Fix:** Pin every third-party `uses:` reference to a full 40-character commit SHA with a trailing version comment, and manage updates with Dependabot or Renovate.

### [MEDIUM] `CF-IAM-01`: Confused-Deputy Conditions Disabled by Default in `modules/karpenter`
- **Surface / Boundary:** Reusable module default (`modules/karpenter`). Service-to-IAM role trust boundary (`pods.eks.amazonaws.com` and `ec2.amazonaws.com`).
- **Evidence:**
  - `modules/karpenter/variables.tf:113-117`: `iam_role_source_arn_condition` defaults to `false`.
  - `modules/karpenter/main.tf:42-67`: `aws:SourceArn` condition on the `pods.eks.amazonaws.com` trust policy is omitted when `iam_role_source_arn_condition` is `false`.
  - `modules/karpenter/variables.tf:314-318`: `node_iam_role_source_account_condition` defaults to `false`.
  - `modules/karpenter/main.tf:347-368`: `aws:SourceAccount` condition on the `ec2.amazonaws.com` node trust policy is omitted when `node_iam_role_source_account_condition` is `false`.
- **Contrast:** `modules/fargate-profile/main.tf:49-56` unconditionally enforces `ArnLike` on `aws:SourceArn`.
- **Impact:** Downstream consumers adopting default module inputs create Karpenter controller and node IAM roles lacking explicit cluster/account confused-deputy restrictions.
- **Smallest Effective Fix:** Default `iam_role_source_arn_condition = true` and `node_iam_role_source_account_condition = true` in `modules/karpenter/variables.tf` (with a major-version upgrade note if required for backwards compatibility).

### [MEDIUM] `CF-IAM-02`: Policy Attachment Bug in `modules/hybrid-node-role` Attaches Intermediate Policies to Node Role
- **Surface / Boundary:** Reusable module (`modules/hybrid-node-role`) when `enable_ira = true`. Trust separation between IAM Roles Anywhere intermediate role and steady-state hybrid node role.
- **Evidence:**
  - `modules/hybrid-node-role/main.tf:384-396`:
    ```hcl
    resource "aws_iam_role_policy_attachment" "intermediate" {
      ...
      policy_arn = each.value
      role       = aws_iam_role.this[0].name
    }
    ```
- **Impact:** Policies defined for the intermediate bootstrap role (`aws_iam_policy.intermediate[0].arn`, `var.intermediate_role_policies`, and `AmazonEC2ContainerRegistryPullOnly`) are attached to `aws_iam_role.this[0]` (the node runtime role) instead of `aws_iam_role.intermediate[0]`. This grants the node role unintended permissions while leaving the intermediate role missing its intended policies.
- **Smallest Effective Fix:** Change `role = aws_iam_role.this[0].name` on `modules/hybrid-node-role/main.tf:395` to `role = aws_iam_role.intermediate[0].name`.

### [MEDIUM] `CF-CICD-02`: Missing Explicit Least-Privilege `permissions:` Blocks in 5 of 6 Workflows
- **Surface / Boundary:** CI/CD automation authorization (`.github/workflows/`).
- **Status:** `needs_validation` regarding repository/organization default `GITHUB_TOKEN` permissions setting (not visible in source).
- **Evidence:**
  - Missing `permissions:` in `.github/workflows/pre-commit.yml`, `.github/workflows/pr-title.yml`, `.github/workflows/release.yml`, `.github/workflows/lock.yml`, and `.github/workflows/stale-actions.yaml`.
  - Only `.github/workflows/publish-docs.yml:9-10` declares top-level `permissions: contents: read` (and elevates to `contents: write` at job level on line 16).
- **Impact:** If the repository default workflow token is read-write, PR and scheduled workflows receive broader GitHub API write authority than required.
- **Smallest Effective Fix:** Add top-level `permissions: {}` or `permissions: contents: read` to every workflow and grant minimal per-job permissions explicitly (for example, `pull-requests: read` in `pr-title.yml`, `issues: write` and `pull-requests: write` in `lock.yml` and `stale-actions.yaml`).

### [MEDIUM] `CF-CICD-03`: Unpinned / Unlocked Package Installation in Privileged Workflows
- **Surface / Boundary:** CI/CD dependency resolution (`.github/workflows/release.yml`, `.github/workflows/publish-docs.yml`).
- **Evidence:**
  - `.github/workflows/release.yml:39-43`: runs `npm install` without a lockfile (`npm ci`) or `--ignore-scripts` in a job that receives `secrets.SEMANTIC_RELEASE_TOKEN`.
  - `.github/workflows/publish-docs.yml:29-33`: runs `python -m pip install --upgrade pip` and installs `mkdocs-*` packages without `--require-hashes` in a job with `contents: write`.
- **Impact:** Transitive dependency compromise or lifecycle install scripts execute directly inside release/publish jobs holding write credentials.
- **Smallest Effective Fix:** Commit lockfiles and switch to `npm ci --ignore-scripts` in `release.yml`, and pin `pip` with a hash-verified requirements file (`pip install --require-hashes -r ...`) in `publish-docs.yml`.

### [LOW] `CF-IAM-03`: Missing `aws:SourceAccount` / `aws:SourceArn` Defense-in-Depth Conditions on Service Trust Policies
- **Surface / Boundary:** Reusable modules (`main.tf`, `modules/capability`, `modules/hybrid-node-role`, `modules/eks-managed-node-group`, `modules/self-managed-node-group`).
- **Evidence:**
  - `main.tf:496-515` (`eks.amazonaws.com` cluster role)
  - `main.tf:960-976` (`ec2.amazonaws.com` Auto Mode node role)
  - `modules/capability/main.tf:118-130` (`capabilities.eks.amazonaws.com`)
  - `modules/hybrid-node-role/main.tf:18-33` (`ssm.amazonaws.com`)
  - `modules/eks-managed-node-group/main.tf:513-524` (`ec2.amazonaws.com`)
  - `modules/self-managed-node-group/main.tf:845-856` (`ec2.amazonaws.com`)
- **Impact:** Low / defense-in-depth hardening gap; adding `aws:SourceAccount` (and `aws:SourceArn` where supported by AWS) hardens role trust policies against cross-service confused deputy risks.
- **Smallest Effective Fix:** Add `StringEquals` on `aws:SourceAccount = [local.account_id]` (and `aws:SourceArn` where AWS supports it) to service assume-role policy documents.

### [LOW] `CF-EXAMPLE-01`: Plaintext HTTP IP Lookup for SSH Allowlist & Local Credential Files (`examples/` Only)
- **Scope Note:** Affects `examples/eks-hybrid-nodes/` demonstration code only; NOT a reusable module default.
- **Evidence:**
  - `examples/eks-hybrid-nodes/remote.tf:124-126`: `data "http" "icanhazip" { url = "http://icanhazip.com" }` fetches the operator's public IP over plaintext HTTP and inserts it into the SSH port 22 ingress rule (`remote.tf:157-162`).
  - `examples/eks-hybrid-nodes/remote.tf:40-44`: writes `key.pem` via `local_file` (sets `0600`, but stores private key in Terraform state).
  - `examples/eks-hybrid-nodes/remote.tf:55-84`: writes `join.sh` containing `aws_ssm_activation.this.activation_code` without explicit `file_permission = "0600"` (and stores activation code in Terraform state).
- **Impact:** If operators copy this example verbatim, a network MITM during `terraform apply` can spoof the returned IP to gain port 22 ingress, and the SSM activation code is written with default file permissions and persisted in state.
- **Smallest Effective Fix:** Use `https://icanhazip.com` (or an explicit operator variable), add `file_permission = "0600"` on `join.sh`, and note in the example README not to commit or share state containing private keys or activation codes.

### [LOW] `CF-EXAMPLE-02`: Unrestricted Public API Endpoint & Broad Example Policies (`examples/` Only)
- **Scope Note:** Affects `examples/` demonstration configurations only; NOT reusable module defaults.
- **Evidence:**
  - `examples/eks-auto-mode/main.tf:37,57`, `examples/eks-capabilities/main.tf:121`, `examples/eks-hybrid-nodes/main.tf:42`, and `examples/karpenter/main.tf:57` explicitly set `endpoint_public_access = true` without restricting `endpoint_public_access_cidrs` (inheriting `["0.0.0.0/0"]`).
  - `examples/eks-hybrid-nodes/main.tf:52-59` allows `protocol = "all"`, ports `0-0` from `172.16.0.0/16`.
  - `examples/eks-capabilities/main.tf:51-53` attaches `arn:aws:iam::aws:policy/AdministratorAccess` to `ack_eks_capability`.
- **Impact:** Safe for temporary sandbox demos, risky if copied directly into production clusters.
- **Smallest Effective Fix:** Restrict `endpoint_public_access_cidrs` in examples or add a prominent warning comment, and replace `AdministratorAccess` with scoped policies in the ACK capability example.

### [LOW] `CF-CICD-04`: Direct Expression Interpolation in Shell Script (`pre-commit.yml`)
- **Surface / Boundary:** CI/CD shell script step (`.github/workflows/pre-commit.yml:123`).
- **Evidence:** `if [[ ${{ github.repository }} == terraform-aws-modules/terraform-aws-security-group ]]; then`.
- **Impact:** Minimal direct exploitability because `github.repository` is tightly constrained compared to PR titles or branch names, but direct `${{ }}` expansion inside `run:` violates GitHub Actions script-injection hygiene.
- **Smallest Effective Fix:** Pass `${{ github.repository }}` via an `env:` variable (`REPO: ${{ github.repository }}`) and reference `"$REPO"` in bash.

---

## 5. Rejected Candidates (Second-Check Validation Pass)

1. **Rejected: "EKS API Server Publicly Exposed to `0.0.0.0/0` by Default"**
   - *Reason:* `variables.tf:187` defaults `endpoint_public_access_cidrs` to `["0.0.0.0/0"]`, which looks broad in isolation. However, `variables.tf:181` defaults `endpoint_public_access = false`, so the public endpoint is disabled unless a caller explicitly enables it.
2. **Rejected: "IMDSv1 / Pod-to-IMDS Credential Theft Enabled by Default on Node Groups"**
   - *Reason:* Both `modules/eks-managed-node-group/variables.tf:318-331` and `modules/self-managed-node-group/variables.tf:498-513` default `metadata_options` to `http_tokens = "required"` (IMDSv2) and `http_put_response_hop_limit = 1`, which prevents standard container workloads from reaching node instance-profile credentials.
3. **Rejected: "`pull_request_target` Pwn-Request RCE in `pr-title.yml`"**
   - *Reason:* `.github/workflows/pr-title.yml:4` triggers on `pull_request_target`, but the workflow never runs `actions/checkout` and never executes untrusted fork code. It only invokes `amannn/action-semantic-pull-request@v6.1.1`. The real risks (unpinned action tag and missing `permissions:`) are reported under `CF-CICD-01` and `CF-CICD-02`.
4. **Rejected: "Cluster Creator Automatically Granted Cluster Admin by EKS API"**
   - *Reason:* `main.tf:55` hardcodes `bootstrap_cluster_creator_admin_permissions = false`, and `variables.tf:294` defaults `enable_cluster_creator_admin_permissions = false`.
5. **Rejected: "EKS Kubernetes Secrets Unencrypted at Rest by Default"**
   - *Reason:* `variables.tf:229-236` defaults `encryption_config` to `resources = ["secrets"]`, `variables.tf:303-307` defaults `create_kms_key = true`, and `variables.tf:320-324` defaults `enable_kms_key_rotation = true`.

---

## 6. Positive Security Controls Observed

- Private API server endpoint enabled and public endpoint disabled by default (`variables.tf:174-182`).
- Control plane logging enabled by default for `["audit", "api", "authenticator"]` (`variables.tf:40-44`) with 90-day CloudWatch log retention (`variables.tf:385-389`).
- Secrets envelope encryption enabled by default with a dedicated KMS key and automatic key rotation (`variables.tf:229-236,303-324`).
- IMDSv2 required with `http_put_response_hop_limit = 1` by default for both managed and self-managed node groups (`modules/eks-managed-node-group/variables.tf:318-331`, `modules/self-managed-node-group/variables.tf:498-513`).
- `bootstrap_cluster_creator_admin_permissions` explicitly disabled in `aws_eks_cluster.this` (`main.tf:55`).
- `modules/fargate-profile/main.tf:49-56` unconditionally includes `aws:SourceArn` confused-deputy protection.
- `modules/karpenter/main.tf:165-184` enforces `aws:SecureTransport = false` Deny policy on the interruption SQS queue and enables SSE by default (`modules/karpenter/variables.tf:207-211`).
- `.github/workflows/release.yml:20` guards execution with `if: github.repository_owner == 'terraform-aws-modules'` and sets `persist-credentials: false` on checkout (`release.yml:24`).
