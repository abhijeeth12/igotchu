"""Regression tests for false positives found while dogfooding the toolkit on its own repository,
plus false-negative guards that must keep firing after the fixes."""
import os
import tempfile
import unittest

from helpers import audit, check, prov


def repo_with(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-fp-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(content)
    return root


class StringLiterals(unittest.TestCase):
    def test_sink_names_inside_strings_are_not_sinks(self):
        l = audit(repo_with({
            "lint.py": 'RULES = [r"(?<![\\w.])eval\\s*\\(", "eval() call", r"verify\\s*=\\s*False", "_create_unverified_context"]\n'
                       'HELP = "never call eval() or pickle.loads() on input"\n'
                       'ECB = r"MODE_ECB|AES/ECB"\n',
        }))
        for cid in ("SEC-INJ-003", "SEC-TLS-001", "SEC-DESER-001", "SEC-CRYPTO-001"):
            self.assertNotEqual(prov(l, cid), "ISSUE FOUND", cid)

    def test_real_sinks_still_found(self):
        l = audit(repo_with({
            "app.py": "import pickle, requests\n"
                      "def run(expr, blob):\n"
                      "    eval(expr)\n"
                      "    pickle.loads(blob)\n"
                      "    requests.get('https://x', verify=False, timeout=3)\n",
            "crypto.js": "const c = crypto.createCipheriv('aes-128-ecb', key, null);\n",
        }))
        for cid in ("SEC-INJ-003", "SEC-DESER-001", "SEC-TLS-001", "SEC-CRYPTO-001"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)

    def test_framework_names_in_docs_do_not_make_a_server(self):
        from igc.discover import discover
        d = discover(repo_with({"tool.py": 'HELP = "detects express(), FastAPI(), Flask(__name__) and createServer"\n'}))
        self.assertNotIn("http_server", d["signals"])


class Webhooks(unittest.TestCase):
    def test_mentioning_webhooks_is_not_a_handler(self):
        l = audit(repo_with({"triage.py": 'CATS = {"webhooks": (r"(?i)webhook", "router.post")}\n'}))
        self.assertNotEqual(prov(l, "BE-WEBHOOK-001"), "ISSUE FOUND")

    def test_real_unverified_webhook_route_found(self):
        l = audit(repo_with({
            "package.json": '{"dependencies": {"express": "4.19.2"}}',
            "server.js": "const app = require('express')();\n"
                         "app.post('/hooks/stripe-webhook', (req, res) => { if (req.body.type === 'checkout.session.completed') {} res.send('ok'); });\n",
        }))
        self.assertEqual(prov(l, "BE-WEBHOOK-001"), "ISSUE FOUND")


class ErrorHandling(unittest.TestCase):
    def test_commented_intentional_ignore_is_accepted(self):
        l = audit(repo_with({"a.py": "def f():\n    try:\n        g()\n    except ValueError:  # malformed input: use default\n        pass\n"}))
        self.assertNotEqual(prov(l, "UNI-ERR-001"), "ISSUE FOUND")

    def test_silent_swallow_found(self):
        l = audit(repo_with({"a.py": "def f():\n    try:\n        g()\n    except Exception:\n        pass\n"}))
        self.assertEqual(prov(l, "UNI-ERR-001"), "ISSUE FOUND")


class Secrets(unittest.TestCase):
    def test_doc_examples_do_not_trigger_heuristics(self):
        example = "SECRET = os.getenv('SECRET', '" + "dev-only-" + "value-123')\npassword = '" + "example" + "1234567'\n"
        l = audit(repo_with({"docs/guide.md": "```python\n" + example + "```\n"}))
        self.assertEqual(check(l, "SEC-SECRETS-001")["findings"], [])


class Redaction(unittest.TestCase):
    def test_redaction_forms(self):
        from igc.util import redact
        v = "q8Zt3" + "Lw9vX"
        for raw in (f"JWT_SECRET={v}", f"export API_KEY={v}", f"password: {v}", f'api_key = "{v}"', f"DB_PASSWORD: {v}"):
            self.assertNotIn(v, redact(raw), raw)
        for code in ("token = get_token()", 'SECRET = os.getenv("SECRET")', "DATABASE_PASSWORD: ${DB_PASS}"):
            self.assertEqual(redact(code), code, "code and references to secrets are not secrets")


class CI(unittest.TestCase):
    def test_unittest_in_ci_counts_as_tests(self):
        l = audit(repo_with({
            "a.py": "def f():\n    return 1\n",
            ".github/workflows/ci.yml": "on: [push]\npermissions:\n  contents: read\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 -m unittest discover -s tests\n",
        }))
        self.assertEqual(prov(l, "OPS-CI-001"), "PASS")


class DockerIgnore(unittest.TestCase):
    def test_dockerignore_sidecars_not_treated_as_dockerfiles(self):
        from igc.discover import discover

        only_ignore = repo_with({
            "a.py": "def f():\n    return 1\n",
            "Dockerfile.demo.dockerignore": "node_modules\n.env\n",
        })
        d = discover(only_ignore)
        self.assertNotIn("docker", d["signals"])
        l = audit(only_ignore)
        self.assertEqual(prov(l, "INF-CTR-001"), "NOT APPLICABLE")

        with_dockerfile = repo_with({
            "a.py": "def f():\n    return 1\n",
            "Dockerfile": "FROM node:22-alpine\nUSER node\n",
            "Dockerfile.demo.dockerignore": "node_modules\n.env\n",
        })
        l2 = audit(with_dockerfile)
        self.assertEqual(prov(l2, "INF-CTR-001"), "PASS")
        self.assertEqual(check(l2, "INF-CTR-001")["findings"], [])


class ExampleAndAgentFiltering(unittest.TestCase):
    def test_unimported_examples_and_webhook_ui_excluded(self):
        from igc.ledger import record
        from igc.verify import verify

        root = repo_with({
            "package.json": '{"name": "app", "dependencies": {"next": "16.0.0", "stripe": "17.0.0"}}',
            "src/api/routes/webhooks/example.ts": "export async function POST(req) { return Response.json({ok: true}); }\n",
            "src/api/routes/webhooks/stripe.ts": (
                "import Stripe from 'stripe';\n"
                "export async function POST(req) {\n"
                "  if (process.env.NODE_ENV !== 'development') {\n"
                "    Stripe.webhooks.constructEvent(req.body, req.headers['stripe-signature'], process.env.S);\n"
                "  }\n"
                "  return Response.json({ok: true});\n"
                "}\n"
            ),
            "src/api/routes/webhooks/qstash.ts": (
                "export async function POST(req) {\n"
                "  if (process.env.VERCEL !== '1') return Response.json({ok: true});\n"
                "  verifySignature(req);\n"
                "  return Response.json({ok: true});\n"
                "}\n"
            ),
            "src/ui/webhooks/webhook-modal.tsx": "export function WebhookModal() { return <div />; }\n",
            "packages/ui/icons/webhook.tsx": "export function WebhookIcon() { return <svg />; }\n",
        })
        l = audit(root)
        wh_files = {f["file"] for f in check(l, "BE-WEBHOOK-001")["findings"]}
        self.assertNotIn("src/api/routes/webhooks/example.ts", wh_files)
        self.assertNotIn("src/ui/webhooks/webhook-modal.tsx", wh_files)
        self.assertNotIn("packages/ui/icons/webhook.tsx", wh_files)
        self.assertNotIn("src/api/routes/webhooks/stripe.ts", wh_files)
        self.assertIn("src/api/routes/webhooks/qstash.ts", wh_files)

        # Agent-recorded ISSUE citing ONLY an unimported example file must be rejected by verify()
        led = l["_path"]
        record(
            led,
            "BE-WEBHOOK-001",
            state="ISSUE",
            severity="blocker",
            confidence="high",
            reasoning="Example webhook handler lacks signature check.",
            evidence_specs=["src/api/routes/webhooks/example.ts:1::example handler"],
        )
        v = verify(led, out_dir=os.path.dirname(led))
        c = next(x for x in v["checks"] if x["id"] == "BE-WEBHOOK-001")
        self.assertIn("example file excluded", " ".join(c["final"]["notes"]))

    def test_agent_meta_files_do_not_trigger_ai_or_migrations(self):
        from igc.discover import discover

        root = repo_with({
            "package.json": '{"name": "web-app", "dependencies": {"express": "4.19.0"}}',
            "src/index.js": "const express = require('express'); const app = express(); app.get('/health', (req,res)=>res.send('ok'));\n",
            "AGENTS.md": "# Agent rules mentioning OpenAI Claude RAG and LangChain\n",
            ".claude/launch.json": '{"mcp": true, "claude": "sonnet"}\n',
            ".agents/skills/migrations/controller-migration.md": "# migration notes\n",
        })
        d = discover(root)
        self.assertNotIn("llm", d["signals"])
        self.assertNotIn("rag", d["signals"])
        self.assertNotIn("migrations", d["signals"])


if __name__ == "__main__":
    unittest.main()
