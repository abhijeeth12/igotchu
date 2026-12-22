"""Comprehensive tests for multi-domain RAG retrieval, research intelligence, triage integration, and expanded detectors."""
import json
import os
import tempfile
import unittest

import helpers
from igc import kb as kb_mod
from igc import research as research_mod
from igc import triage as triage_mod
from igc.audit import review_queue, run_audit
from igc.detectors import Ctx
from igc.discover import discover
from igc.util import Repo, now_iso


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-md-")
    for rel, content in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class MultiDomainRagTests(unittest.TestCase):
    def test_security_and_backend_rag_isolation_no_seo_leakage(self):
        repo = _mkrepo({
            "pyproject.toml": '[project]\nname = "api"\ndependencies = ["fastapi>=0.115", "pydantic>=2.7", "pyjwt>=2.8", "psycopg>=3.2"]\n',
            "app/main.py": "from fastapi import FastAPI\nimport jwt\napp = FastAPI()\n",
            "app/models.py": "from pydantic import BaseModel\nclass Cfg(BaseModel):\n    api_key: str\n",
            "supabase/migrations/001_rls.sql": "CREATE POLICY p ON items USING (auth.uid() = user_id);\n",
            ".github/workflows/ci.yml": "on:\n  pull_request_target:\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n",
        })
        ret_sec = kb_mod.retrieve_kb(repo, focus="security", top_k=10)
        pat_ids = [p["id"] for p in ret_sec["patterns"]]
        guide_slugs = [g["slug"] for g in ret_sec["guides"]]
        self.assertIn("PAT-SEC-JWT-ALG-CONFUSION", pat_ids)
        self.assertIn("PAT-SEC-SECRET-SERIALIZATION", pat_ids)
        self.assertIn("PAT-INF-GHA-AGENTIC-PWN-REQUEST", pat_ids)
        self.assertIn("PAT-DATA-POSTGRES-RLS-PERF", pat_ids)
        self.assertFalse(any(pid.startswith(("PAT-ASTRO", "PAT-WAF", "PAT-ECOMM", "PAT-MDX", "PAT-NEXT-SITEMAP")) for pid in pat_ids))
        self.assertIn("python-async-and-django", guide_slugs)
        self.assertIn("postgres-rls-and-locking", guide_slugs)
        self.assertIn("github-actions-and-supply-chain", guide_slugs)
        self.assertNotIn("astro", guide_slugs)
        self.assertNotIn("nextjs-app-router", guide_slugs)
        self.assertIn("Retrieved Local Knowledge Brief (RAG: security)", kb_mod.format_kb_markdown(ret_sec))

        # Research plan on backend-security repo focuses queries on security/Postgres/FastAPI/GHA without SEO noise
        plan = research_mod.generate_research_plan(repo, focus="security")
        q_blob = " ".join(q["query"].lower() for q in plan["search_queries"])
        p_blob = " ".join(plan["cross_layer_probes"])
        self.assertIn("postgresql.org", q_blob)
        self.assertIn("fastapi", q_blob)
        self.assertIn("pull_request_target", q_blob)
        self.assertNotIn("metadatabase", q_blob)
        self.assertIn("RLS policies", p_blob)
        self.assertIn("Secret Holders", p_blob)

    def test_payments_ai_infra_and_mobile_rag_guides(self):
        pay_ai_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"stripe": "17.0.0", "express": "4.19.2", "@modelcontextprotocol/sdk": "1.0.0", "pinecone": "3.0.0"}}),
            "src/webhook.ts": "import Stripe from 'stripe'; export async function hook(req: any) { return Stripe.webhooks.constructEvent(req.body, 's', 'w'); }\n",
            "src/mcp.ts": "import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'; const s = new McpServer({name:'x',version:'1'});\n",
        })
        ret_pay = kb_mod.retrieve_kb(pay_ai_repo, focus="payments")
        self.assertIn("PAT-PAY-WEBHOOK-ASYNC-AND-RAWBODY", [p["id"] for p in ret_pay["patterns"]])
        self.assertIn("stripe-webhooks-and-checkout", [g["slug"] for g in ret_pay["guides"]])
        self.assertTrue(any(r["id"] == "STRIPE-GLOBAL-APIKEY-AND-PMT-DEPRECATED" for r in ret_pay["timeline_rules"]))

        ret_ai = kb_mod.retrieve_kb(pay_ai_repo, focus="ai-ml")
        self.assertIn("PAT-AI-MCP-TOOL-BOUNDARY", [p["id"] for p in ret_ai["patterns"]])
        self.assertIn("llm-rag-and-mcp", [g["slug"] for g in ret_ai["guides"]])

        # Triage surfaces local RAG patterns directly for changed files
        tri = triage_mod.triage(pay_ai_repo, files=["src/webhook.ts", "src/mcp.ts"], run_detectors=False)
        self.assertGreater(len(tri["kb_patterns"]), 0)
        summary = triage_mod.summarize(tri)
        self.assertIn("Local RAG patterns", summary)

        # Mobile RN repo retrieves MASVS + FlashList v2 guardrail cleanly
        mob_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"react-native": "0.76.0", "expo": "52.0.0"}}),
            "app.json": '{"expo": {"name": "demo"}}\n',
            "src/Auth.tsx": "import AsyncStorage from '@react-native-async-storage/async-storage';\n",
        })
        ret_mob = kb_mod.retrieve_kb(mob_repo, focus="mobile")
        self.assertIn("PAT-MOB-STORAGE-ATS-AND-DEEPLINKS", [p["id"] for p in ret_mob["patterns"]])
        self.assertIn("mobile-expo-react-native", [g["slug"] for g in ret_mob["guides"]])

    def test_research_completeness_catches_infra_gap_and_infer_candidate_checks(self):
        repo = _mkrepo({
            "Dockerfile": "FROM node:22-alpine\nUSER node\nCMD [\"node\",\"index.js\"]\n",
            ".github/workflows/ci.yml": "on: [push]\npermissions:\n  contents: read\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n",
            "terraform/main.tf": 'resource "aws_instance" "web" {\n  ami = "ami-123"\n  instance_type = "t3.micro"\n}\n',
        })
        audit_dir = tempfile.mkdtemp(prefix="igc-inf-res-")
        research_mod.init_audit_research(audit_dir, repo, focus="security", depth="standard")
        mid = research_mod.verify_research_completeness(audit_dir, repo)
        self.assertEqual(mid["status"], "GAPS_IDENTIFIED")
        self.assertTrue(any("infrastructure/CI" in g for g in mid["gaps"]))

        self.assertIn("INF-IMDS-001", research_mod.infer_candidate_checks("terraform", "EC2 IMDSv2 enforcement", "Missing http_tokens=required"))
        self.assertIn("SEC-JWT-002", research_mod.infer_candidate_checks("auth", "JWT algorithm confusion", "Missing RS256 pin"))
        self.assertIn("AI-TOOL-002", research_mod.infer_candidate_checks("agent", "MCP tool boundary", "Unconfined shell"))

        research_mod.record_research(
            repo,
            component="infrastructure_cicd",
            topic="Terraform IMDSv2 & Workflow Hardening",
            questions=["Are EC2 instances enforcing IMDSv2?"],
            sources=[{"url": "https://docs.aws.amazon.com/AWSEC2/", "title": "AWS EC2 IMDSv2", "verified_at": now_iso()}],
            findings="aws_instance web lacks metadata_options http_tokens = required.",
            applicability="Applies to terraform/main.tf EC2 resource.",
        )
        done = research_mod.verify_research_completeness(audit_dir, repo)
        self.assertEqual(done["status"], "COMPLETE", done["gaps"])


class MultiDomainDetectorTests(unittest.TestCase):
    def test_security_data_payments_ai_and_infra_detectors(self):
        repo = _mkrepo({
            "package.json": json.dumps({
                "dependencies": {
                    "next": "15.1.0",
                    "react": "19.0.0",
                    "express": "4.19.2",
                    "stripe": "17.0.0",
                    "jsonwebtoken": "9.0.0",
                    "@modelcontextprotocol/sdk": "1.0.0",
                    "pg": "8.13.0",
                }
            }),
            "src/app/actions.ts": (
                '"use server";\n'
                "export async function deleteAccount(id: string) {\n"
                "  await db.user.delete({ where: { id } });\n"
                "}\n"
            ),
            "src/app/safe-actions.ts": (
                '"use server";\n'
                "import { verifySession } from './auth';\n"
                "export async function updateName(name: string) {\n"
                "  const s = await verifySession();\n"
                "  await db.user.update({ where: { id: s.id }, data: { name } });\n"
                "}\n"
            ),
            "src/auth.ts": (
                "import jwt from 'jsonwebtoken';\n"
                "export function checkToken(tok: string, pubKey: string) {\n"
                "  return jwt.verify(tok, pubKey);\n"
                "}\n"
                "export function checkSig(sig: string, expected: string) {\n"
                "  if (sig === expected) return true;\n"
                "  return false;\n"
                "}\n"
                "export function mergeCfg(target: any, req: any) {\n"
                "  return Object.assign(target, req.body);\n"
                "}\n"
            ),
            "src/models.py": (
                "from pydantic import BaseModel\n"
                "import tarfile\n"
                "class AuthCfg(BaseModel):\n"
                "    webhook_secret: str\n"
                "def dump_cfg(c: AuthCfg):\n"
                "    return c.model_dump()\n"
                "def extract_upload(p):\n"
                "    tarfile.open(p).extractall('/tmp/out')\n"
            ),
            "src/db.ts": (
                "import { Pool } from 'pg';\n"
                "export const pool = new Pool({ connectionString: process.env.DATABASE_URL });\n"
                "export async function debit(userId: string, amt: number) {\n"
                "  const acct = await db.account.findUnique({ where: { id: userId } });\n"
                "  const new_balance = acct.balance - amt;\n"
                "  await db.account.update({ where: { id: userId }, data: { balance: new_balance } });\n"
                "}\n"
            ),
            "supabase/rls.sql": (
                "CREATE POLICY p_orders ON orders USING (auth.uid() = user_id AND tenant_id IS NOT NULL);\n"
                "CREATE FUNCTION private_check() RETURNS boolean LANGUAGE sql SECURITY DEFINER AS $$ SELECT true; $$;\n"
            ),
            "src/stripe-webhook.ts": (
                "import express from 'express';\n"
                "const app = express();\n"
                "app.use(express.json());\n"
                "app.post('/webhooks/stripe', (req, res) => {\n"
                "  const event = stripe.webhooks.constructEvent(req.body, req.headers['stripe-signature'], process.env.S!);\n"
                "  if (event.type === 'checkout.session.completed') { grantAccess(); }\n"
                "});\n"
            ),
            "src/billing.ts": (
                "import Stripe from 'stripe';\n"
                "export function calcFee(amount: string) {\n"
                "  const fee = parseFloat(amount) * 0.029;\n"
                "  return stripe.charges.create({ amount: fee });\n"
                "}\n"
            ),
            "src/agent.ts": (
                "import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';\n"
                "import { exec } from 'child_process';\n"
                "const s = new McpServer({ name: 't', version: '1' });\n"
                "s.tool('run', async (args: any) => exec(args.cmd));\n"
                "export async function searchDocs(vs: any, q: string) { return vs.similarity_search(q); }\n"
                "export async function runLoop(llm: any) { while (true) { await llm.generateText({ prompt: 'hi' }); } }\n"
            ),
            "terraform/main.tf": 'resource "aws_instance" "app" {\n  ami = "ami-1"\n  instance_type = "t3.micro"\n}\n',
            "k8s/deploy.yaml": (
                "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: app\n"
                "spec:\n  template:\n    spec:\n      containers:\n        - name: app\n          image: app:1.0\n"
            ),
            ".github/workflows/release.yml": (
                "name: release\non:\n  pull_request_target:\npermissions:\n  contents: write\njobs:\n  pub:\n    runs-on: ubuntu-latest\n    steps:\n"
                "      - env:\n          PR_TITLE: ${{ github.event.pull_request.title }}\n        run: echo $PR_TITLE\n"
                "      - run: npm publish\n"
            ),
        })
        ledger = run_audit(repo, focus="all", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}

        # Security / Auth / Secrets
        self.assertEqual(by_id["BE-ACT-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertTrue(any("deleteAccount" in f["message"] for f in by_id["BE-ACT-001"]["findings"]))
        self.assertFalse(any("updateName" in f["message"] for f in by_id["BE-ACT-001"]["findings"]))
        self.assertEqual(by_id["SEC-JWT-002"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SEC-TIME-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SEC-PROTO-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SEC-PATH-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["OPS-LOG-002"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SEC-MT-001"]["provisional"]["state"], "ISSUE FOUND")

        # Data / Postgres
        self.assertEqual(by_id["DATA-VAC-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["DATA-RACE-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["DATA-QUERY-001"]["provisional"]["state"], "ISSUE FOUND")

        # Payments & Webhooks
        self.assertEqual(by_id["PAY-STATE-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["PAY-PREC-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertIn("express.json()", " ".join(f["message"] for f in by_id["BE-WEBHOOK-001"]["findings"]))

        # AI / MCP / RAG
        self.assertEqual(by_id["AI-TOOL-002"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["AI-RAG-002"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["AI-LOOP-001"]["provisional"]["state"], "ISSUE FOUND")

        # Infra & Supply Chain
        self.assertEqual(by_id["INF-IMDS-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["INF-EGR-001"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SC-CI-004"]["provisional"]["state"], "ISSUE FOUND")
        self.assertEqual(by_id["SC-PROV-002"]["provisional"]["state"], "ISSUE FOUND")

        # Review queue includes Active Local RAG Guides and Standards Guardrails
        q_md = review_queue(ledger, depth="standard")
        self.assertIn("Active Local RAG Guides:", q_md)
        self.assertIn("Active Standards Guardrails:", q_md)


class MultiDomainFalsePositiveTests(unittest.TestCase):
    def test_hardened_patterns_do_not_trigger_false_positives(self):
        repo = _mkrepo({
            "package.json": json.dumps({
                "dependencies": {
                    "jsonwebtoken": "9.0.0",
                    "stripe": "17.0.0",
                    "express": "4.19.2",
                    "pg": "8.13.0",
                }
            }),
            "src/auth.ts": (
                "import jwt from 'jsonwebtoken';\n"
                "import crypto from 'crypto';\n"
                "export function verifyTok(t: string, pub: string) {\n"
                "  return jwt.verify(t, pub, {\n"
                "    algorithms: ['RS256'],\n"
                "  });\n"
                "}\n"
                "export function checkSig(a: Buffer, b: Buffer) {\n"
                "  return a.length === b.length && crypto.timingSafeEqual(a, b);\n"
                "}\n"
            ),
            "src/settings.py": (
                "from pydantic_settings import BaseSettings\n"
                "class Settings(BaseSettings):\n"
                "    api_key: str = ''\n"
                "    webhook_secret: str = ''\n"
            ),
            "src/archive.py": (
                "import tarfile\n"
                "def unpack(p):\n"
                "    with tarfile.open(p) as tf:\n"
                "        tf.extractall('/tmp/out', filter='data')\n"
            ),
            "src/db.ts": (
                "import { Pool } from 'pg';\n"
                "export const pool = new Pool({ max: 10, statement_timeout: 5000 });\n"
            ),
            "supabase/rls.sql": (
                "CREATE POLICY p ON orders USING ((select auth.uid()) = user_id AND tenant_id IS NOT NULL);\n"
                "CREATE FUNCTION private.chk() RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$ SELECT true; $$;\n"
            ),
            "src/stripe-webhook.ts": (
                "import express from 'express';\n"
                "const app = express();\n"
                "app.post('/webhooks/stripe', express.raw({ type: 'application/json' }), (req, res) => {\n"
                "  const ev = stripe.webhooks.constructEvent(req.body, req.headers['stripe-signature'], process.env.S!);\n"
                "  if (ev.type === 'checkout.session.completed' && ev.data.object.payment_status === 'paid') { fulfill(ev.id); }\n"
                "});\n"
            ),
            "k8s/netpol.yaml": (
                "apiVersion: networking.k8s.io/v1\nkind: NetworkPolicy\nmetadata:\n  name: egress-lock\n"
                "spec:\n  policyTypes: [Egress]\n  egress:\n    - to: []\n"
                "---\napiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: api\n"
                "spec:\n  template:\n    spec:\n      containers:\n        - name: api\n          image: api:1.2.3\n"
                "          securityContext:\n            runAsNonRoot: true\n"
                "          resources:\n            requests: {cpu: 100m}\n            limits: {cpu: 500m}\n"
                "          readinessProbe:\n            httpGet: {path: /ready, port: 8080}\n"
            ),
            "terraform/main.tf": (
                'resource "aws_instance" "web" {\n'
                '  ami = "ami-123"\n'
                '  metadata_options {\n    http_tokens = "required"\n  }\n'
                '}\n'
            ),
            ".github/workflows/ci.yml": (
                "name: ci\non: [workflow_dispatch]\npermissions:\n  contents: read\njobs:\n  t:\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - env:\n          TITLE: ${{ github.event.pull_request.title }}\n        run: echo $TITLE\n"
            ),
        })
        ledger = run_audit(repo, focus="all", depth="standard")
        by_id = {c["id"]: c for c in ledger["checks"]}
        for cid in ("SEC-JWT-002", "SEC-TIME-001", "SEC-PATH-001", "OPS-LOG-002", "SEC-MT-001", "PAY-STATE-001", "SC-CI-004"):
            self.assertNotEqual(by_id[cid]["provisional"]["state"], "ISSUE FOUND", cid)
        for cid in ("DATA-VAC-001", "INF-IMDS-001", "INF-EGR-001", "PAY-TIME-001"):
            self.assertNotEqual(by_id[cid]["provisional"]["state"], "ISSUE FOUND", cid)
            self.assertEqual(by_id[cid]["findings"], [], cid)
            self.assertTrue(any(e.get("satisfies") for e in by_id[cid]["evidence"]), f"{cid} missing positive detector observation")
        self.assertEqual(by_id["SC-PROV-002"]["provisional"]["state"], "NOT APPLICABLE")
        self.assertEqual(by_id["DATA-QUERY-001"]["findings"], [])


if __name__ == "__main__":
    unittest.main()
