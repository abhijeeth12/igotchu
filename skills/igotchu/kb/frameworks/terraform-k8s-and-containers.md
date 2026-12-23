# Terraform, Kubernetes & Container Hardening Knowledge Pack

Applies when Terraform (`*.tf`), Kubernetes manifests (`Deployment`, `NetworkPolicy`, Helm), Dockerfiles, or Compose files are present (`INF-*`).

## High-Signal Pitfalls
1. **Cloud IMDSv2 & SSRF Containment (`INF-IMDS-001`)**: Verify EC2 instances, launch templates, EKS worker node groups, and VM metadata configs set `metadata_options { http_tokens = "required" }` AND `http_put_response_hop_limit = 1` outside host-network pods (`hop_limit = 2` lets containers steal node IAM credentials via IMDSv2). Also verify K8s `NetworkPolicy` egress rules block `169.254.169.254/32`.
2. **AWS EKS IRSA, Access Entries & Control Plane Exposure (`INF-TF-001` / `INF-IAM-001` / `INF-K8S-001`)**:
   - Inspect IRSA / OIDC trust policies (`aws_iam_role` / `assume_role_policy`): `StringLike` with `system:serviceaccount:*:*` (or missing `:aud` = `sts.amazonaws.com`) allows cross-namespace pod role hijacking; enforce exact `StringEquals`.
   - Audit `bootstrap_cluster_creator_admin_permissions = true` (retains broad `system:masters` privileges outside EKS Access Entry revocation), `endpoint_public_access_cidrs = ["0.0.0.0/0"]`, disabled control-plane audit logs, and unencrypted Kubernetes Secrets (missing KMS `encryption_config`).
3. **Kubernetes Admission Webhooks & RBAC (`INF-K8S-001` / `INF-K8S-002`)**:
   - Validating and Mutating Admission Webhooks using `failurePolicy: Fail` without `namespaceSelector` excluding `kube-system` can deadlock cluster bootstrapping, CoreDNS, and node recovery.
   - Check `ClusterRole` / `RoleBinding` for `system:masters`, `verbs: ["*"]`, `resources: ["secrets"]`, or `pods/exec`.
4. **Terraform State, Helm Secrets & Least Privilege**: Never commit `.tfstate`/`.tfstate.backup`, and flag unencrypted or plaintext secrets passed into `helm_release` `set` blocks (stored cleartext inside state). Require remote backend state locking, `storage_encrypted = true`, S3 public access blocks, no `0.0.0.0/0` ingress on SSH/DB/cache ports, and explicit IAM action/resource scoping.
5. **Container Layer Leaks & Root Execution**: Final Dockerfile stage must drop root (`USER node` / `nonroot`), pin base images by digest/version (never `:latest`), keep secrets out of `ENV`/`ARG` (use `--mount=type=secret`), include `.dockerignore` excluding `.env`/`.git` when using `COPY .`, and forbid Compose `docker.sock` mounts or `privileged: true`.
6. **Terraform IAM Wiring, Confused Deputy & Example Hygiene (`INF-IAM-001` / `INF-TF-003`)**:
   - Inspect every submodule `aws_iam_role_policy_attachment` block for mismatched target roles (e.g. an `intermediate` attachment accidentally bound to `aws_iam_role.this[0].name` instead of `aws_iam_role.intermediate[0].name`).
   - Check service principal trust policies (`pods.eks.amazonaws.com`, `ec2.amazonaws.com`, `ssm.amazonaws.com`, `capabilities.eks`) for `aws:SourceArn` / `aws:SourceAccount` toggles defaulting to `false` and `:ssm:*:*:` wildcard account/region conditions.
   - Check CloudWatch log group KMS CMK defaults (`cloudwatch_log_group_kms_key_id = null`), `enabled_log_types` completeness, and node EBS encryption defaults.
   - **False-positive guard**: Distinguish reusable Terraform library module defaults and `examples/` from production environment configs; document `examples/` demo hazards (`AdministratorAccess`, `http://` IP lookups, `local_file` secrets, open `endpoint_public_access = true`) in a dedicated Consumer/Examples advisory section rather than conflating them with module defaults, and check Helm `values.yaml`, Kustomize base patches, and VPC/security-group caller references before flagging missing fields.
