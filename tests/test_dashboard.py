"""Tests for interactive HTML dashboard generation, /dashboard command, and audit integration."""
import json
import os
import re
import tempfile
import time
import unittest

from helpers import FAKE, audit, check, igc, load, materialize, read, tree_hash


def _extract_embedded_json(html_text: str) -> dict:
    m = re.search(
        r'<script id="igotchu-audit-data" type="application/json">(.*?)</script>',
        html_text,
        re.S,
    )
    assert m, "Embedded audit JSON script tag not found"
    return json.loads(m.group(1))


class DashboardGeneration(unittest.TestCase):
    def test_report_generates_both_md_and_html_by_default(self):
        repo = materialize("backend-express-payments")
        led = audit(repo)["_path"]
        out_dir = os.path.dirname(led)
        igc("verify", led)
        p = igc("report", led)
        self.assertIn("Report:", p.stdout)
        self.assertIn("Dashboard:", p.stdout)

        md_path = os.path.join(out_dir, "report.md")
        html_path = os.path.join(out_dir, "report.html")
        self.assertTrue(os.path.isfile(md_path))
        self.assertTrue(os.path.isfile(html_path))

        html = read(html_path)
        self.assertNotIn("__IGOTCHU_DATA__", html)
        payload = _extract_embedded_json(html)
        self.assertEqual(payload["disposition"]["label"], "NOT READY")
        self.assertGreater(len(payload["checks"]), 20)
        self.assertGreater(len(payload["detectors"]), 0)
        self.assertGreater(len(payload["standards"]), 0)

    def test_report_format_flags_and_custom_out(self):
        repo = materialize("backend-fastapi-clean")
        led = audit(repo)["_path"]
        igc("verify", led)

        with tempfile.TemporaryDirectory() as tmp:
            md_only = os.path.join(tmp, "only.md")
            igc("report", led, "--format", "md", "--out", md_only)
            self.assertTrue(os.path.isfile(md_only))
            self.assertFalse(os.path.isfile(os.path.join(tmp, "only.html")))

            html_only = os.path.join(tmp, "only.html")
            igc("report", led, "--format", "html", "--out", html_only)
            self.assertTrue(os.path.isfile(html_only))
            payload = _extract_embedded_json(read(html_only))
            self.assertEqual(payload["audit"]["target_name"], os.path.basename(repo))

    def test_default_audit_syncs_latest_dashboard_and_computes_delta(self):
        repo = materialize("backend-express-payments", git=True)
        before = tree_hash(repo)
        igc("init", repo)
        self.assertIn("report.html", read(os.path.join(repo, ".igotchu", ".gitignore")))

        # First audit in default .igotchu/audits/<id>
        p1 = igc("audit", repo, "--depth", "standard")
        led1 = next(line.split("Ledger:", 1)[1].strip() for line in p1.stdout.splitlines() if line.startswith("Ledger:"))
        igc("verify", led1)
        igc("report", led1)

        latest_html = os.path.join(repo, ".igotchu", "report.html")
        self.assertTrue(os.path.isfile(latest_html))
        payload1 = _extract_embedded_json(read(latest_html))
        self.assertIsNone(payload1["previous_delta"])

        # Wait 1s so second audit timestamp ID is strictly greater
        time.sleep(1.1)
        p2 = igc("audit", repo, "--depth", "hard")
        led2 = next(line.split("Ledger:", 1)[1].strip() for line in p2.stdout.splitlines() if line.startswith("Ledger:"))
        igc("verify", led2)
        igc("report", led2)

        payload2 = _extract_embedded_json(read(latest_html))
        self.assertIsNotNone(payload2["previous_delta"])
        self.assertEqual(payload2["previous_delta"]["previous_id"], payload1["audit"]["id"])
        self.assertEqual(before, tree_hash(repo), "target files must remain untouched")

    def test_dashboard_command_refreshes_and_handles_missing_or_unverified(self):
        repo = materialize("backend-fastapi-clean")
        # No audit yet -> exit 2
        p_missing = igc("dashboard", repo, "--no-open", check=False)
        self.assertEqual(p_missing.returncode, 2)

        # Unverified audit -> exit 2
        p_audit = igc("audit", repo)
        led = next(line.split("Ledger:", 1)[1].strip() for line in p_audit.stdout.splitlines() if line.startswith("Ledger:"))
        p_unv = igc("dashboard", repo, "--no-open", check=False)
        self.assertEqual(p_unv.returncode, 2)
        self.assertIn("not verified", p_unv.stderr.lower())

        # Verify, then dashboard command generates and reports URI
        igc("verify", led)
        p_ok = igc("dashboard", repo, "--no-open")
        self.assertEqual(p_ok.returncode, 0)
        self.assertIn("Latest dashboard:", p_ok.stdout)
        self.assertIn("file://", p_ok.stdout)
        self.assertTrue(os.path.isfile(os.path.join(repo, ".igotchu", "report.html")))

    def test_xss_script_breakout_and_secret_redaction_in_html(self):
        repo = materialize("backend-express-payments")
        # Inject script-tag-like text into a source file
        target_js = os.path.join(repo, "src", "routes", "orders.js")
        with open(target_js, "a", encoding="utf-8") as fh:
            fh.write("\n// </script><img src=x onerror=alert(1)>\n")
        led = audit(repo)["_path"]
        secret = FAKE["{{FAKE_STRIPE_LIVE}}"]
        l = load(led)
        l["checks"][0]["evidence"].append({
            "kind": "file",
            "ref": "src/routes/orders.js:1",
            "note": f"xss </script><script>alert(1)</script> token={secret}",
            "excerpt": "// </script><img src=x>",
            "source": "agent",
            "collected_at": "2026-12-17T00:00:00Z",
        })
        with open(led, "w", encoding="utf-8") as fh:
            json.dump(l, fh)
        igc("verify", led)
        igc("report", led)

        html = read(os.path.join(os.path.dirname(led), "report.html"))
        self.assertNotIn(secret, html)
        self.assertNotIn("</script><script>alert(1)</script>", html)
        # Ensure JSON inside the script tag still parses cleanly without breaking out
        payload = _extract_embedded_json(html)
        self.assertTrue(any(c["id"] == l["checks"][0]["id"] for c in payload["checks"]))

    def test_unverified_report_does_not_crash(self):
        repo = materialize("backend-fastapi-clean")
        led = audit(repo)["_path"]
        p = igc("report", led)
        self.assertEqual(p.returncode, 0)
        self.assertIn("skipped", p.stdout.lower())


if __name__ == "__main__":
    unittest.main()

