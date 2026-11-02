"""Proportional triage, init/drift (living baseline), and safe Part B probes."""
import json
import os
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import load, read, audit, check, eg, materialize, tree_hash

from eg.probe import ProbeRefused, probe_auth, probe_headers
from eg.triage import triage


def commit_change(repo, rel, content):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(content)


class Triage(unittest.TestCase):
    def setUp(self):
        self.repo = materialize("backend-express-payments", git=True)

    def test_docs_only_change_needs_no_review(self):
        commit_change(self.repo, "README.md", "# shop-api\n\nMore words.\n")
        t = triage(self.repo)
        self.assertEqual(t["risk"], "none")
        self.assertEqual(t["review_depth"], "skip")

    def test_small_ui_change_is_light(self):
        commit_change(self.repo, "src/components/Badge.tsx", "export const Badge = () => <span>new</span>;\n")
        t = triage(self.repo)
        self.assertEqual(t["risk"], "low")
        self.assertEqual(t["review_depth"], "light")

    def test_destructive_migration_is_critical(self):
        commit_change(self.repo, "migrations/003_drop.sql", "ALTER TABLE orders DROP COLUMN currency;\n")
        t = triage(self.repo)
        self.assertEqual(t["risk"], "critical")
        self.assertIn("domains/data.md", t["load_references"])
        self.assertTrue(any(f["check"] == "DATA-MIG-001" for f in t["quick_findings"]))

    def test_payment_change_is_high_with_quick_findings(self):
        commit_change(self.repo, "src/services/billing.js",
                      "const stripe = require('stripe')(process.env.STRIPE_SECRET_KEY);\n"
                      "exports.charge = (req) => stripe.paymentIntents.create({ amount: req.body.amount, currency: 'usd' });\n")
        t = triage(self.repo)
        self.assertEqual(t["risk"], "high")
        self.assertIn("PAY-IDEMP-001", t["related_checks"])
        found = {f["check"] for f in t["quick_findings"]}
        self.assertTrue({"PAY-AMOUNT-001", "PAY-IDEMP-001"} <= found, found)

    def test_explicit_file_list(self):
        t = triage(self.repo, files=["src/routes/admin.js"])
        self.assertIn("api-surface", t["categories"])


class InitAndDrift(unittest.TestCase):
    def test_init_writes_only_its_directory_and_respects_instruction_files(self):
        repo = materialize("backend-fastapi-clean")
        with open(os.path.join(repo, "CLAUDE.md"), "w") as fh:
            fh.write("# team rules\n")
        before = tree_hash(repo)
        p = eg("init", repo)
        self.assertEqual(before, tree_hash(repo))
        self.assertIn("CLAUDE.md", p.stdout)
        base = os.path.join(repo, ".engineering-guardian")
        for f in ("profile.json", "PROFILE.md", "BASELINE.md", "decisions/0000-template.md", "accepted-risks.json", "config.json"):
            self.assertTrue(os.path.exists(os.path.join(base, f)), f)
        baseline = read(os.path.join(base, "BASELINE.md"))
        self.assertIn("BE-AUTH-001", baseline)
        self.assertNotIn("PAY-IDEMP-001", baseline)
        with open(os.path.join(base, "PROFILE.md"), "a") as fh:
            fh.write("\nDeveloper edit\n")
        eg("init", repo)
        self.assertIn("Developer edit", read(os.path.join(base, "PROFILE.md")), "init must not overwrite edited files")

    def test_drift_detects_new_payment_integration(self):
        repo = materialize("backend-fastapi-clean")
        eg("init", repo)
        commit_change(repo, "app/billing.py", "import stripe\n\ndef charge(order):\n    return stripe.PaymentIntent.create(amount=order.total, currency='usd')\n")
        with open(os.path.join(repo, "pyproject.toml")) as fh:
            text = fh.read().replace('"slowapi>=0.1.9",', '"slowapi>=0.1.9",\n  "stripe>=10",')
        with open(os.path.join(repo, "pyproject.toml"), "w") as fh:
            fh.write(text)
        r = json.loads(eg("context", repo, "--json").stdout)
        self.assertIn("payments", r["signals_added"])
        self.assertTrue(any(c.startswith("PAY-IDEMP-001") for c in r["newly_applicable_checks"]))
        self.assertTrue(r["baseline_review_needed"])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/admin/users":
            self.send_response(200)
        elif self.path == "/orders":
            self.send_response(401)
        elif self.path == "/settings":
            self.send_response(302)
            self.send_header("Location", "/login")
        else:
            self.send_response(200)
            self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def log_message(self, *a):
        pass


class Probes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_auth_probe(self):
        routes = [{"method": "GET", "path": "/admin/users"}, {"method": "GET", "path": "/orders"}, {"method": "GET", "path": "/settings"},
                  {"method": "POST", "path": "/orders"}, {"method": "GET", "path": "/orders/:id"}, {"method": "GET", "path": "/health", "public_hint": True}]
        r = probe_auth(self.base, routes)
        verdicts = {x["route"]: x["verdict"] for x in r["results"]}
        self.assertEqual(verdicts, {"/admin/users": "EXPOSED", "/orders": "protected", "/settings": "protected"})
        self.assertEqual(r["state"], "ISSUE FOUND")

    def test_headers_probe(self):
        r = probe_headers(self.base, ["/"])
        self.assertEqual(r["state"], "ISSUE FOUND")
        self.assertIn("Content-Security-Policy", r["results"][0]["missing"])

    def test_refuses_non_loopback(self):
        with self.assertRaises(ProbeRefused):
            probe_headers("https://example.com", ["/"])

    def test_probe_records_runtime_evidence(self):
        led = audit(materialize("backend-express-payments"))["_path"]
        eg("probe", "headers", "--base-url", self.base, "--ledger", led)
        eg("verify", led)
        c = check(load(led), "SEC-HDR-002")
        self.assertEqual(c["final"]["state"], "ISSUE FOUND")
        self.assertEqual(c["evidence"][-1]["kind"], "runtime")


if __name__ == "__main__":
    unittest.main()
