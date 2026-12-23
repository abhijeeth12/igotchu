"""Regression tests for security RAG precision, Go/ConnectRPC, SaaS/SCIM/Prisma, EKS/K8s, and research-audit sync."""
import json
import os
import tempfile
import unittest

import helpers  # noqa: F401
from igc import audit as audit_mod
from igc import coverage as coverage_mod
from igc import kb as kb_mod
from igc import research as research_mod
from igc.detectors import Ctx
from igc.discover import discover
from igc.util import Repo


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-sec-")
    for rel, content in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class SecurityRagAndDetectorTests(unittest.TestCase):
    def test_rag_blocks_expo_substring_and_nextjs_server_action_leakage(self):
        repo = _mkrepo({
            "go.mod": (
                "module github.com/example/memos\n\ngo 1.24\n\nrequire (\n"
                "\tconnectrpc.com/connect v1.18.1\n"
                "\tgithub.com/golang-jwt/jwt/v5 v5.2.2\n"
                "\tgolang.org/x/crypto v0.33.0\n"
                "\tgolang.org/x/oauth2 v0.27.0\n"
                "\tgithub.com/disintegration/imaging v1.6.2\n"
                "\tgithub.com/modelcontextprotocol/go-sdk v1.3.0\n"
                ")\n"
            ),
            "web/package.json": json.dumps({"dependencies": {"react": "19.0.0", "vite": "6.0.0"}}),
            "web/src/components/MemoExport.tsx": "export function MemoExport() { return <div>export</div>; }\n",
            "server/auth/password.go": (
                "package auth\nimport \"golang.org/x/crypto/bcrypt\"\n"
                "func Hash(p string) ([]byte, error) { return bcrypt.GenerateFromPassword([]byte(p), 12) }\n"
            ),
            "server/auth/jwt.go": (
                "package auth\nimport \"github.com/golang-jwt/jwt/v5\"\n"
                "func Parse(s string, k []byte) (*jwt.Token, error) { return jwt.Parse(s, func(t *jwt.Token) (any, error) { return k, nil }) }\n"
            ),
        })
        disc = discover(repo)
        self.assertIn("jwt", disc["signals"])
        self.assertEqual(disc["signals"]["jwt"]["strength"], "strong")
        self.assertIn("password_auth", disc["signals"])
        self.assertEqual(disc["signals"]["password_auth"]["strength"], "strong")

        kb_sec = kb_mod.retrieve_kb(repo, focus="security", discovery=disc, top_k=10)
        guide_slugs = [g["slug"] for g in kb_sec["guides"]]
        pat_ids = [p["id"] for p in kb_sec["patterns"]]
        self.assertNotIn("mobile-expo-react-native", guide_slugs)
        self.assertNotIn("nextjs-server-actions-rsc", guide_slugs)
        self.assertNotIn("postgres-rls-and-locking", guide_slugs)
        self.assertIn("go-connectrpc-and-http-servers", guide_slugs)
        self.assertNotIn("PAT-MOB-STORAGE-ATS-AND-DEEPLINKS", pat_ids)
        self.assertNotIn("PAT-FE-RSC-STATE-CACHE", pat_ids)
        self.assertIn("PAT-BE-GO-GRPC-RPC-AND-RATE-LIMIT", pat_ids)

        threats = research_mod.horizon_scan(repo, discovery=disc)
        threat_ids = [t["id"] for t in threats]
        self.assertNotIn("THREAT_FE_001", threat_ids)
        self.assertNotIn("THREAT_FE_002", threat_ids)
        self.assertIn("THREAT_SEC_004", threat_ids)
        self.assertIn("THREAT_SEC_005", threat_ids)

        locked = research_mod._extract_locked_security_packages(repo)
        locked_names = {name for name, _ver in locked}
        self.assertIn("github.com/golang-jwt/jwt/v5", locked_names)
        self.assertIn("connectrpc.com/connect", locked_names)
        self.assertIn("github.com/disintegration/imaging", locked_names)

    def test_go_connectrpc_discovery_coverage_and_security_detectors(self):
        repo = _mkrepo({
            "go.mod": "module example.com/app\ngo 1.24\nrequire (\n\tconnectrpc.com/connect v1.18.1\n\tgithub.com/modelcontextprotocol/go-sdk v1.3.0\n)\n",
            "server/router/api/v1/acl_config.go": (
                "package v1\nvar PublicMethods = map[string]bool{\n"
                "\t\"/memos.api.v1.AuthService/SignIn\": true,\n}\n"
            ),
            "server/router/api/v1/server.go": (
                "package v1\nimport \"connectrpc.com/connect\"\n"
                "func Register() { _ = connect.WithInterceptors(NewAuthInterceptor()) }\n"
            ),
            "server/router/api/v1/memo_service.go": (
                "package v1\nimport (\n\t\"context\"\n\t\"connectrpc.com/connect\"\n)\n"
                "type MemoService struct{}\n"
                "func (s *MemoService) UpdateMemo(ctx context.Context, req *connect.Request[Req]) (*connect.Response[Resp], error) { return nil, nil }\n"
                "func (s *MemoService) SignIn(ctx context.Context, req *connect.Request[Req]) (*connect.Response[Resp], error) { return nil, nil }\n"
            ),
            "server/router/fileserver/files.go": (
                "package fileserver\nimport (\n\t\"io\"\n\t\"net/http\"\n\t\"strings\"\n)\n"
                "var xssUnsafeTypes = map[string]bool{\"text/html\": true}\n"
                "func Fetch(w http.ResponseWriter, r *http.Request, t string, origin string) {\n"
                "\tw.Header().Set(\"Access-Control-Allow-Origin\", origin)\n"
                "\tif strings.HasPrefix(t, \"image/\") && !xssUnsafeTypes[t] {}\n"
                "\tresp, _ := http.Get(\"https://example.com\")\n"
                "\t_, _ = io.ReadAll(resp.Body)\n"
                "}\n"
            ),
            "server/router/mcp/mcp.go": (
                "package mcp\ntype Cfg struct { DisableLocalhostProtection bool }\n"
                "var c = Cfg{DisableLocalhostProtection: true}\n"
            ),
        })
        ledger = audit_mod.run_audit(repo, focus="all", depth="standard")
        routes = ledger["artifacts"]["routes"]
        rpc_paths = {r["path"]: r["auth"] for r in routes}
        self.assertEqual(rpc_paths.get("/MemoService/UpdateMemo"), "interceptor")
        self.assertEqual(rpc_paths.get("/MemoService/SignIn"), "interceptor-public")

        cov_raw = coverage_mod.analyze_coverage(repo, None)
        self.assertIn("server/router/api/v1/memo_service.go", cov_raw["uncovered_components"]["routes"])
        cov = coverage_mod.analyze_coverage(repo, ledger)
        self.assertGreaterEqual(cov["component_coverage"]["routes"]["total"], 1)

        by_id = {c["id"]: c for c in ledger["checks"]}
        self.assertIn("DisableLocalhostProtection", " ".join(f["message"] for f in by_id["SEC-SSRF-001"]["findings"]))
        self.assertEqual(by_id["SEC-CORS-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertIn("io.ReadAll", " ".join(f["message"] for f in by_id["BE-TIMEOUT-001"]["findings"]))
        upload_msgs = " ".join(f["message"] for f in by_id["SEC-UPLOAD-001"]["findings"])
        self.assertIn("image/svg+xml", upload_msgs)
        self.assertIn("ParseMediaType", upload_msgs)

    def test_saas_prisma_scim_control_flow_and_headers_detectors(self):
        repo = _mkrepo({
            "package.json": json.dumps({
                "dependencies": {
                    "next": "14.2.5",
                    "next-auth": "4.24.7",
                    "@boxyhq/saml-jackson": "1.30.0",
                    "@prisma/client": "5.14.0",
                    "cookies-next": "4.2.1",
                }
            }),
            "package-lock.json": json.dumps({
                "lockfileVersion": 3,
                "packages": {
                    "node_modules/next-auth": {"version": "4.24.7"},
                    "node_modules/@xmldom/xmldom": {"version": "0.8.8"},
                },
            }),
            "prisma/schema.prisma": "model Team {\n  id String @id\n  slug String @unique\n}\nmodel User {\n  id String @id\n}\n",
            "next.config.mjs": (
                "const securityHeadersEnabled = env.securityHeadersEnabled ?? false;\n"
                "export default { async headers() { if (!securityHeadersEnabled) return []; return [{ source: '/(.*)', headers: [{ key: 'X-Frame-Options', value: 'DENY' }] }]; } };\n"
            ),
            "lib/nextauth.ts": "export const opts = { providers: [{ allowDangerousEmailAccountLinking: true }] };\n",
            "pages/api/logout.ts": "import { setCookie } from 'cookies-next';\nexport default function h(req, res) {\n  setCookie('next-auth.session-token', '', { req, res, httpOnly: true, sameSite: 'lax', maxAge: 0 });\n}\n",
            "pages/api/teams/[slug]/members.ts": (
                "export default async function handler(req, res) {\n"
                "  const params = { ...req.query, ...req.body };\n"
                "  const session = await getSession(req, res);\n"
                "  if (!session) {\n"
                "    res.status(401).json({ error: 'unauthorized' });\n"
                "  }\n"
                "  try {\n"
                "    const rows = await prisma.teamMember.findMany({ where: { teamId: session?.user?.teamId } });\n"
                "    return res.json(rows);\n"
                "  } catch (err) {\n"
                "    return res.status(err.code || 500).json({ message: err.message });\n"
                "  }\n"
                "}\n"
            ),
        })
        disc = discover(repo)
        self.assertIn("multitenant", disc["signals"])
        self.assertEqual(disc["signals"]["multitenant"]["strength"], "strong")
        locked_names = {name for name, _ver in research_mod._extract_locked_security_packages(repo)}
        self.assertIn("next-auth", locked_names)
        self.assertIn("@xmldom/xmldom", locked_names)

        ledger = audit_mod.run_audit(repo, focus="security", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}
        self.assertIn("allowDangerousEmailAccountLinking", " ".join(f["message"] for f in by_id["SEC-AUTH-001"]["findings"]))
        self.assertIn("__Secure-next-auth.session-token", " ".join(f["message"] for f in by_id["SEC-SESS-001"]["findings"]))
        self.assertIn("req.body overrides", " ".join(f["message"] for f in by_id["BE-VAL-001"]["findings"]))
        self.assertIn("without early return", " ".join(f["message"] for f in by_id["BE-AUTHZ-001"]["findings"]))
        self.assertIn("optional-chained", " ".join(f["message"] for f in by_id["SEC-MT-001"]["findings"]))
        self.assertIn("Non-numeric", " ".join(f["message"] for f in by_id["SEC-ERR-001"]["findings"]))
        self.assertIn("securityHeadersEnabled", " ".join(f["message"] for f in by_id["SEC-HDR-001"]["findings"]))

    def test_eks_irsa_terraform_and_k8s_webhook_detectors(self):
        repo = _mkrepo({
            "main.tf": (
                'resource "aws_eks_cluster" "this" {\n'
                '  name = "prod"\n'
                '  vpc_config {\n'
                '    endpoint_public_access_cidrs = ["0.0.0.0/0"]\n'
                '  }\n'
                '}\n'
                'variable "bootstrap_cluster_creator_admin_permissions" {\n  default = true\n}\n'
                'locals {\n  bootstrap = { bootstrap_cluster_creator_admin_permissions = true }\n}\n'
                'resource "aws_launch_template" "node" {\n'
                '  metadata_options {\n    http_tokens = "required"\n    http_put_response_hop_limit = 2\n  }\n'
                '}\n'
                'data "aws_iam_policy_document" "irsa" {\n'
                '  statement {\n'
                '    condition {\n      test = "StringLike"\n      variable = "oidc:sub"\n      values = ["system:serviceaccount:*:*"]\n    }\n'
                '  }\n'
                '}\n'
            ),
            "manifests/webhook.yaml": (
                "apiVersion: admissionregistration.k8s.io/v1\n"
                "kind: ValidatingWebhookConfiguration\n"
                "metadata:\n  name: policy-check\n"
                "webhooks:\n  - name: check.example.com\n    failurePolicy: Fail\n"
                "---\n"
                "apiVersion: rbac.authorization.k8s.io/v1\n"
                "kind: ClusterRoleBinding\n"
                "metadata:\n  name: admins\n"
                "roleRef:\n  kind: ClusterRole\n  name: cluster-admin\n"
            ),
        })
        kb_sec = kb_mod.retrieve_kb(repo, focus="security", top_k=10)
        self.assertIn("PAT-INF-EKS-IRSA-ADMISSION-AND-GITOPS", [p["id"] for p in kb_sec["patterns"]])

        ledger = audit_mod.run_audit(repo, focus="security", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}
        iam_msgs = " ".join(f["message"] for f in by_id["INF-IAM-001"]["findings"])
        self.assertIn("StringLike", iam_msgs)
        self.assertIn("bootstrap_cluster_creator_admin_permissions", iam_msgs)
        self.assertIn("http_put_response_hop_limit = 2", " ".join(f["message"] for f in by_id["INF-IMDS-001"]["findings"]))
        self.assertIn("0.0.0.0/0", " ".join(f["message"] for f in by_id["INF-TF-001"]["findings"]))
        k8s_sec_msgs = " ".join(f["message"] for f in by_id["INF-K8S-002"]["findings"])
        self.assertIn("failurePolicy: Fail", k8s_sec_msgs)
        self.assertIn("cluster-admin", k8s_sec_msgs)

    def test_terraform_iam_attachment_mismatch_and_examples_separation(self):
        repo = _mkrepo({
            "variables.tf": 'variable "cloudwatch_log_group_kms_key_id" {\n  default = null\n}\n',
            "modules/hybrid/main.tf": (
                'resource "aws_iam_role" "this" {\n  name = "node"\n}\n'
                'resource "aws_iam_role" "intermediate" {\n  name = "inter"\n}\n'
                'resource "aws_iam_policy" "intermediate" {\n  name = "inter-pol"\n  policy = "{}"\n}\n'
                'resource "aws_iam_role_policy_attachment" "intermediate" {\n'
                '  policy_arn = aws_iam_policy.intermediate.arn\n'
                '  role       = aws_iam_role.this[0].name\n'
                '}\n'
                'data "aws_iam_policy_document" "ssm" {\n'
                '  statement {\n    values = ["arn:${local.partition}:ssm:*:*:managed-instance/*"]\n  }\n'
                '}\n'
            ),
            "modules/karpenter/variables.tf": 'variable "iam_role_source_arn_condition" {\n  default = false\n}\n',
            "infra/remote.tf": (
                'data "http" "ip" {\n  url = "http://icanhazip.com"\n}\n'
                'resource "local_file" "join" {\n  content = aws_ssm_activation.this.activation_code\n  filename = "join.sh"\n}\n'
            ),
            "examples/demo/main.tf": 'module "eks" {\n  endpoint_public_access = true\n}\n',
        })
        kb_sec = kb_mod.retrieve_kb(repo, focus="security", top_k=10)
        self.assertIn("PAT-INF-TF-IAM-WIRING-AND-MODULE-DEFAULTS", [p["id"] for p in kb_sec["patterns"]])

        ledger = audit_mod.run_audit(repo, focus="security", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}
        iam_msgs = " ".join(f["message"] for f in by_id["INF-IAM-001"]["findings"])
        self.assertIn("aws_iam_role.this", iam_msgs)
        self.assertIn("aws_iam_role.intermediate", iam_msgs)
        self.assertIn(":ssm:*:*:", iam_msgs)
        self.assertIn("iam_role_source_arn_condition", iam_msgs)
        self.assertIn("CloudWatch control-plane log group KMS CMK", " ".join(f["message"] for f in by_id["INF-TF-003"]["findings"]))
        self.assertIn("HTTP data source fetches over plaintext http://", " ".join(f["message"] for f in by_id["INF-TF-001"]["findings"]))
        self.assertIn("file_permission", " ".join(f["message"] for f in by_id["INF-TF-004"]["findings"]))
        self.assertTrue(any("examples/demo/main.tf" in (e.get("note") or "") for e in by_id["INF-TF-001"]["evidence"]))

        safe_repo = _mkrepo({
            "modules/hybrid/main.tf": (
                'resource "aws_iam_role" "this" {\n  name = "node"\n}\n'
                'resource "aws_iam_role" "intermediate" {\n  name = "inter"\n}\n'
                'resource "aws_iam_role_policy_attachment" "intermediate" {\n'
                '  policy_arn = "arn:aws:iam::aws:policy/test"\n'
                '  role       = aws_iam_role.intermediate[0].name\n'
                '}\n'
                'resource "local_file" "join" {\n  content = "activation_code"\n  filename = "join.sh"\n  file_permission = "0600"\n}\n'
            ),
            "modules/karpenter/variables.tf": 'variable "iam_role_source_arn_condition" {\n  default = true\n}\n',
        })
        safe_ledger = audit_mod.run_audit(safe_repo, focus="security", depth="standard")
        safe_by_id = {c["id"]: c for c in safe_ledger["checks"]}
        self.assertEqual(safe_by_id["INF-IAM-001"]["findings"], [])
        self.assertEqual([f for f in safe_by_id["INF-TF-004"]["findings"] if "file_permission" in f["message"]], [])

    def test_research_verify_syncs_audit_and_non_seo_metadata_inference(self):
        cands = research_mod.infer_candidate_checks(
            "mcp",
            "MCP metadata and localhost binding",
            "Endpoint leaks AWS EC2 metadata and disables localhost host protection",
            "Applies to MCP router",
            focus="security",
        )
        self.assertFalse(any(c.startswith("SEO-") for c in cands))
        self.assertTrue(any(c in cands for c in ("SEC-SSRF-001", "INF-IMDS-001", "AI-TOOL-001")))

        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"express": "4.19.2"}}),
            "src/app.ts": "import express from 'express'; const app = express(); app.get('/health', (req, res) => res.send('ok'));\n",
        })
        out_dir = os.path.join(repo, ".igotchu", "audits", "test-sync")
        audit_mod.run_audit(repo, focus="security", depth="standard", out_dir=out_dir)
        pre_q = open(os.path.join(out_dir, "review-queue.md"), encoding="utf-8").read()
        self.assertIn("No project research entries found", pre_q)

        research_mod.record_research(
            repo,
            component="express",
            topic="Session Cookie & Auth Check",
            questions=["Does express auth enforce session rotation?"],
            sources=[{"url": "https://expressjs.com/en/advanced/best-practice-security.html", "title": "Express Security", "authority": "official-docs"}],
            findings="Custom session middleware requires manual verification of cookie attributes and header trust.",
            applicability="Applies to src/app.ts",
            candidate_checks=["SEC-AUTH-001"],
            out_of_catalog=True,
            umbrella_check="SEC-AUTH-001",
            risk_summary="Verify proxy header trust and session cookie settings",
        )
        audit_mod.refresh_audit_research(out_dir, repo)
        with open(os.path.join(out_dir, "ledger.json"), encoding="utf-8") as fh:
            ledger_after = json.load(fh)
        self.assertEqual(ledger_after["audit"]["research_summary"]["status"], "recorded")
        self.assertEqual(ledger_after["audit"]["research_summary"]["entries_count"], 1)
        post_q = open(os.path.join(out_dir, "review-queue.md"), encoding="utf-8").read()
        self.assertNotIn("No project research entries found", post_q)
        self.assertIn("Session Cookie & Auth Check", post_q)

    def test_false_positive_guards_on_hardened_patterns(self):
        repo = _mkrepo({
            "go.mod": "module example.com/safe\ngo 1.24\n",
            "server/files.go": (
                "package server\nimport (\n\t\"mime\"\n\t\"strings\"\n)\n"
                "var xssUnsafeTypes = map[string]bool{\"text/html\": true, \"image/svg+xml\": true}\n"
                "func Safe(raw string) bool {\n"
                "\tmediaType, _, _ := mime.ParseMediaType(raw)\n"
                "\treturn strings.HasPrefix(mediaType, \"image/\") && !xssUnsafeTypes[mediaType]\n"
                "}\n"
            ),
            "pages/api/safe.ts": (
                "export default async function handler(req, res) {\n"
                "  const session = await getSession(req, res);\n"
                "  if (!session?.user?.teamId) {\n"
                "    return res.status(401).json({ error: 'unauthorized' });\n"
                "  }\n"
                "  return prisma.teamMember.findMany({ where: { teamId: session.user.teamId } });\n"
                "}\n"
            ),
            "k8s/webhook-safe.yaml": (
                "apiVersion: admissionregistration.k8s.io/v1\n"
                "kind: ValidatingWebhookConfiguration\n"
                "metadata:\n  name: safe-hook\n"
                "webhooks:\n  - name: check.example.com\n    failurePolicy: Fail\n"
                "    namespaceSelector:\n      matchExpressions:\n        - key: kubernetes.io/metadata.name\n          operator: NotIn\n          values: [kube-system]\n"
            ),
        })
        ledger = audit_mod.run_audit(repo, focus="security", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}
        self.assertEqual(by_id["SEC-UPLOAD-001"]["findings"], [])
        self.assertEqual(by_id["BE-AUTHZ-001"]["findings"], [])
        self.assertEqual(by_id["SEC-MT-001"]["findings"], [])
        self.assertEqual(by_id["INF-K8S-002"]["findings"], [])


if __name__ == "__main__":
    unittest.main()
