# Terraform, Kubernetes & Container Hardening Knowledge Pack

Applies when Terraform (`*.tf`), Kubernetes manifests (`Deployment`, `NetworkPolicy`, Helm), Dockerfiles, or Compose files are present (`INF-*`).

## High-Signal Pitfalls
1. **Cloud IMDSv2 & SSRF Containment (`INF-IMDS-001`)**: Verify EC2 instances, launch templates, and VM metadata configs set `metadata_options { http_tokens = "required" }` (plus `http_put_response_hop_limit = 1` outside host-network pods) and verify K8s `NetworkPolicy` egress rules block `169.254.169.254/32`.
2. **Terraform State, Storage & Least Privilege**: Never commit `.tfstate`/`.tfstate.backup`. Require remote backend state locking, encrypted databases/volumes (`storage_encrypted = true`), S3 public access blocks, no `0.0.0.0/0` ingress on SSH/DB/cache ports (allow VPC CIDRs or ALB SG references), and explicit IAM action/resource scoping (avoid `Action = "*"`).
3. **Container Layer Leaks & Root Execution**: Final Dockerfile stage must drop root (`USER node` / `nonroot`), pin base images by digest/version (never `:latest`), keep secrets out of `ENV`/`ARG` (use `--mount=type=secret`), include `.dockerignore` excluding `.env`/`.git` when using `COPY .`, and forbid Compose `docker.sock` mounts or `privileged: true`.
4. **Kubernetes Pod Security Standards (Restricted)**: Enforce `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `readOnlyRootFilesystem: true` (where writable tmp is mounted), `resources.requests/limits`, `readinessProbe` (distinct from dependency-free `livenessProbe`), and `automountServiceAccountToken: false` when unneeded.
5. **False-positive guard**: Check Helm `values.yaml`, Kustomize base patches, and VPC/security-group caller references before reporting missing fields on individual overlay templates.
