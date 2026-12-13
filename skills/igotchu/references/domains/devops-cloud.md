# DevOps, cloud and infrastructure engineering

Covers environments, infrastructure-as-code, containers, Kubernetes, CI/CD, secrets, deployment and rollback, scaling, recovery, supply-chain integrity and cost. Repository config shows intent; deployed reality needs Part B/C evidence.

## When this applies

- Signals `docker`, `kubernetes`, `terraform`, `github_actions`/`ci` or `deploy_config` are strong.
- Platform-managed apps (Vercel, Netlify, Fly, Render, Heroku-like) have little IaC in the repo, but environments, secrets, rollback, monitoring and backups still apply. Ask how deploys happen instead of marking checks N/A because no file exists.
- Changes to workflows, Dockerfiles, manifests, `.tf` or deploy config always get at least a standard-depth review (`igc.py triage` classes them as `infra`/`ci`).

## Commonly overlooked — by task

### Editing a CI/CD workflow
- Pin third-party actions *and security tools* by full commit SHA or image digest. Mutable tags were rewritten in the March 2026 Trivy compromise (CVE-2026-33634); a scanner can itself be the attack. [SC-CI-001]
- Explicit least-privilege `permissions:`, either top-level or per job. [SC-CI-003]
- `pull_request_target`/`workflow_run` must never check out and run PR code with secrets. [SC-CI-002]
- No `${{ github.event.* }}` titles, bodies or branch names inside `run:`. Pass them via `env:` and quote them. [SC-CI-004]
- Deploy credentials via OIDC federation with short-lived tokens, not long-lived cloud keys in repo secrets; scope environments with required reviewers. [INF-IAM-001]
- CI runs tests and lint on every PR; deploy jobs depend on them. [OPS-CI-001, OPS-DEPLOY-001]

### Writing or changing a Dockerfile
- Use a non-root final stage, versioned (ideally digest-pinned) base images, and multi-stage builds so compilers and tests are absent from runtime. [INF-CTR-001, INF-CTR-002]
- Pass secrets with `--mount=type=secret`, never ENV/ARG/COPY of `.env`. Add a `.dockerignore` excluding `.env*` and `.git`. [INF-CTR-003, INF-CTR-004]
- Run the app as PID 1 so it handles SIGTERM (or use `tini`), and use exec-form `CMD`. [BE-SHUT-001]
- Add a HEALTHCHECK or orchestrator probes. [BE-HEALTH-001, INF-K8S-003]

### Kubernetes manifests / Helm charts
- Requests and limits on every container. Set a memory limit; be cautious with CPU limits (throttling) and decide deliberately. [INF-K8S-001]
- Restricted security context: `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop capabilities, read-only root filesystem where feasible. [INF-K8S-002]
- Readiness probe (gates traffic) distinct from liveness (restarts); a liveness probe must not check downstream dependencies. [INF-K8S-003]
- PodDisruptionBudget plus enough replicas for voluntary disruptions; `terminationGracePeriodSeconds` longer than request drain time. [BE-SHUT-001]
- Secrets from a secret manager or sealed/external secrets, never plain manifests in git. [SEC-SECRETS-001]

### Terraform / cloud resources
- No `0.0.0.0/0` on admin or database ports; databases live in private subnets. [INF-TF-001]
- Storage is private by default, with public-access blocks on; public buckets are explicit and documented. [INF-TF-002]
- Encryption at rest, plus backups and PITR for data stores. [INF-TF-003, DATA-BACKUP-001]
- Least-privilege IAM, no `Action:"*"` on `Resource:"*"`, with separate roles per workload. [INF-IAM-001]
- Remote state with locking; state contains secrets, so never commit `*.tfstate`. [INF-TF-004]
- Run `plan` in CI on PRs, have humans review destructive plans (`-/+ destroy`), and use `prevent_destroy` on data stores. [DATA-MIG-001]

### Secrets and configuration
- Store secrets in a manager (cloud secret manager, Vault, platform env), injected at runtime and rotatable without a deploy. [SEC-SECRETS-001, SEC-SECRETS-002]
- Rotation plan for each secret; after a leak, rotate first, then clean history. [SEC-SECRETS-003]
- Validate config at startup and fail fast; document every env var. [OPS-ENV-002, OPS-ENV-001]
- Isolate environments: separate accounts/projects and credentials for prod vs non-prod, and no prod data in dev. [INF-IAM-001]

### Deploying a change
- Pick a strategy (rolling, blue/green, canary) with automated health gates. [OPS-DEPLOY-001, OPS-SMOKE-001]
- Rollback must be fast, rehearsed, and compatible with the migration that just ran (expand/contract). [OPS-ROLLBACK-001, DATA-MIG-001]
- Run post-deploy smoke checks on critical journeys and alert on error-rate regression during rollout. [OPS-SMOKE-001, OPS-ALERT-001]
- Feature flags decouple deploy from release for risky changes, but flags need owners and removal dates.

### Scaling, capacity and cost
- Autoscaling bounds (min/max), scaling on a meaningful signal, and protection for downstreams (DB connections scale with replicas). [DATA-POOL-001]
- Budgets and alerts per account/service, plus tagging for cost attribution. Watch LLM spend, egress, NAT and log-ingestion costs. [INF-COST-001]
- Set timeouts and limits at the edge (body size, request time) to avoid resource exhaustion. [SEC-RATE-001]

### Recovery and operations
- Backups automated *and* restore-tested, with RPO/RTO agreed with the business. [DATA-BACKUP-001, OPS-DR-001]
- Route alerts on user-impacting symptoms to an owner, with runbooks for the top failure modes. [OPS-ALERT-001, OPS-RUNBOOK-001]
- Check drift between IaC and the console (posture scan) periodically. [INF-CLOUD-001]

## Standards

**Mandatory**
- No secrets in images, manifests, IaC or CI logs. [INF-CTR-003, SEC-SECRETS-001]
- No internet-open admin/DB ports and no unintended public storage. [INF-TF-001, INF-TF-002]
- No `pull_request_target` + untrusted checkout, and no script injection in workflows. [SC-CI-002, SC-CI-004]
- Terraform remote state with locking and no committed state. [INF-TF-004]
- Least-privilege IAM for workloads and CI. [INF-IAM-001]

**Conditionally mandatory**
- Production data: automated backups plus a tested restore. [DATA-BACKUP-001]
- Kubernetes workloads: requests/limits, restricted security context, readiness probes. [INF-K8S-001, INF-K8S-002, INF-K8S-003]
- Deployed services: documented, rehearsed rollback; alerts routed to an owner. [OPS-ROLLBACK-001, OPS-ALERT-001]

**Strongly recommended**
- Actions and CI tools pinned by SHA/digest, with Dependabot/Renovate updating them. [SC-CI-001, SC-DEP-004]
- Non-root, pinned, multi-stage images with `.dockerignore`. [INF-CTR-001, INF-CTR-002, INF-CTR-004]
- Encryption at rest, budgets with alerts, post-deploy smoke checks. [INF-TF-003, INF-COST-001, OPS-SMOKE-001]

**Optional / later**
- SLSA build provenance and signed artifacts once artifacts are distributed to others (SLSA v1.2 Build track). [SC-BUILD-001]
- Policy-as-code admission control (Kyverno/Gatekeeper) and service mesh, once there are multiple teams and clusters.

## Decisions and trade-offs

- **PaaS vs Kubernetes.** Default: managed PaaS/serverless/containers-as-a-service for small teams. Kubernetes only with platform skills, many services or specific scheduling needs. Cost: cluster operations, upgrades, security patching.
- **IaC coverage.** Default: everything stateful and security-relevant in IaC; trivial console settings may stay manual if documented. Unmanaged resources drift.
- **Rolling vs canary/blue-green.** Default: rolling with health gates. Canary when blast radius or traffic justifies it and you have metrics to judge it.
- **CPU limits.** Default: memory limits always; CPU requests always, CPU limits deliberately (throttling vs noisy neighbours).
- **Secrets manager vs platform env vars.** Platform env vars are fine for single-platform apps. Use a manager when you need rotation, audit or multiple consumers.

## Don't overengineer

- No Kubernetes, service mesh or multi-region active-active for an MVP without stated availability requirements.
- No custom deployment tooling when the platform provides rollbacks.
- No microservice split to "scale infra". Scale the monolith horizontally first.
- No self-hosted observability stack before a managed one is outgrown.

## How to verify

- `igc.py audit` detectors: `docker`, `k8s`, `terraform`, `ci_actions`, `ci_tests`; then confirm with dedicated tools (pinned): `actionlint`, `zizmor` (exit codes 11–14 mean findings), `hadolint`, `checkov`/`trivy config`, `terraform plan`.
- `docker history --no-trunc <image>` to confirm no secrets in layers; `docker run --rm <image> id -u` should be non-zero.
- `kubectl auth can-i --list --as=system:serviceaccount:<ns>:<sa>` for RBAC scope.
- Part B: deploy to staging, run smoke checks, roll back, and confirm the previous version serves traffic with the new schema.
- Part C (ask the team): restore-test record, alert export with routing, budget configuration, posture report (Prowler or the cloud-native equivalent).
- Failure modes: CI token with write-all, an unpinned scanner action, liveness probe hitting the DB (restart storms), autoscaling exhausting DB connections, a backup bucket in the same account and region as prod.

## References

- SLSA v1.2 — https://slsa.dev/spec/v1.2/
- Trivy supply-chain incident (CVE-2026-33634) — https://www.aquasec.com/blog/trivy-supply-chain-attack-what-you-need-to-know
- GitHub Actions security hardening — https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
- GitHub Security Lab, preventing pwn requests — https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/ ; untrusted input — https://securitylab.github.com/resources/github-actions-untrusted-input/
- Docker build best practices — https://docs.docker.com/build/building/best-practices/ ; build secrets — https://docs.docker.com/build/building/secrets/
- OWASP Docker Security Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html
- Kubernetes Pod Security Standards — https://kubernetes.io/docs/concepts/security/pod-security-standards/ ; resources — https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/ ; probes — https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
- Terraform backends — https://developer.hashicorp.com/terraform/language/backend
- AWS IAM best practices — https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html
- AWS DR objectives — https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/disaster-recovery-dr-objectives.html
- Google SRE books — https://sre.google/books/ (canarying: https://sre.google/workbook/canarying-releases/)
- 12-Factor App — https://12factor.net/
