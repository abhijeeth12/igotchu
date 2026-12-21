"""Tests for project research ledger engine (scripts/igc/research.py)."""
import os
import shutil
import tempfile
import unittest

from helpers import ROOT, read, load
from igc.research import (
    init_research, load_research, record_research,
    evaluate_freshness, summarize_research, RESEARCH_FILE, IGC_DIR
)


class TestResearchEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="igc-test-research-")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_init_research_creates_structure(self):
        res = init_research(self.temp_dir)
        self.assertEqual(res["schema_version"], "1.0")
        self.assertEqual(res["entries"], [])
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, IGC_DIR, RESEARCH_FILE)))

    def test_record_research_and_registry(self):
        sources = [
            {
                "url": "https://docs.stripe.com/webhooks/signatures",
                "title": "Stripe Webhook Signatures",
                "authority": "official-docs",
                "date": "2026-11-01"
            }
        ]
        entry = record_research(
            self.temp_dir,
            component="payments",
            topic="Webhook replay prevention",
            questions=["How does Stripe prevent replay attacks?"],
            sources=sources,
            findings="Stripe includes a timestamp in the Stripe-Signature header and constructEvent enforces a 300s tolerance window.",
            applicability="The project exposes /webhooks/stripe and parses events.",
            candidate_checks=["PAY-TIME-001"],
            unresolved_questions=[],
            research_type="security-advisory"
        )
        self.assertEqual(entry["id"], "RES-0001")
        self.assertEqual(entry["component"], "payments")
        self.assertEqual(len(entry["sources"]), 1)

        # Check persistence
        data = load_research(self.temp_dir)
        self.assertEqual(len(data["entries"]), 1)
        self.assertIn("https://docs.stripe.com/webhooks/signatures", data["sources_registry"])
        reg_entry = data["sources_registry"]["https://docs.stripe.com/webhooks/signatures"]
        self.assertIn("RES-0001", reg_entry["referenced_by"])

    def test_freshness_evaluation(self):
        from datetime import datetime, timezone
        record_research(
            self.temp_dir,
            component="backend",
            topic="CSRF protection",
            questions=["Is CSRF needed for JSON APIs?"],
            sources=[{
                "url": "https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html",
                "title": "OWASP CSRF Prevention",
                "verified_at": datetime.now(timezone.utc).isoformat(),
            }],
            findings="Not for pure bearer tokens; required for cookie-based session auth.",
            applicability="App uses cookies.",
            research_type="standard"
        )
        freshness = evaluate_freshness(self.temp_dir)
        self.assertEqual(len(freshness), 1)
        self.assertFalse(freshness[0]["stale"])
        self.assertGreaterEqual(freshness[0]["max_days"], 180)

    def test_summarize_research(self):
        empty_sum = summarize_research(self.temp_dir)
        self.assertIn("No project-specific research", empty_sum)

        record_research(
            self.temp_dir,
            component="ai",
            topic="Prompt injection defense",
            questions=["Can delimiters stop injection?"],
            sources=[{"url": "https://genai.owasp.org", "title": "OWASP GenAI", "authority": "owasp"}],
            findings="Delimiters reduce injection but tool permissions provide true blast radius limit.",
            applicability="App calls Claude.",
        )
        summary = summarize_research(self.temp_dir)
        self.assertIn("Project Research Ledger", summary)
        self.assertIn("Prompt injection defense", summary)
        self.assertIn("FRESH", summary)


if __name__ == "__main__":
    unittest.main()

