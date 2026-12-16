"""Tests for bidirectional coverage analyzer (scripts/igc/coverage.py)."""
import os
import unittest

from helpers import ROOT, audit
from igc.coverage import analyze_coverage, render_coverage_summary


class TestCoverageAnalyzer(unittest.TestCase):
    def test_coverage_discovers_routes_and_migrations(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        cov = analyze_coverage(fixture)
        self.assertIn("repository_components", cov)
        self.assertGreaterEqual(cov["repository_components"]["routes"], 3)
        self.assertGreaterEqual(cov["repository_components"]["migrations"], 2)
        self.assertIn("component_coverage", cov)
        self.assertEqual(cov["component_coverage"]["routes"]["total"], 3)
        # Without ledger, inspected count is 0
        self.assertEqual(cov["component_coverage"]["routes"]["inspected"], 0)
        self.assertEqual(cov["component_coverage"]["routes"]["coverage_pct"], 0.0)
        # Blind spots identified
        self.assertTrue(len(cov["blind_spots"]) > 0)

    def test_coverage_with_audited_ledger(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        ledger = audit(fixture, "--focus", "security")
        cov = analyze_coverage(fixture, ledger)
        self.assertIsNotNone(cov["requirement_coverage_summary"])
        self.assertGreater(cov["requirement_coverage_summary"]["total_checks"], 50)
        # Some routes were cited in detector findings, so inspected routes > 0
        self.assertGreater(cov["component_coverage"]["routes"]["inspected"], 0)
        self.assertGreater(cov["component_coverage"]["routes"]["coverage_pct"], 0.0)

    def test_render_coverage_summary(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        cov = analyze_coverage(fixture)
        rendered = render_coverage_summary(cov)
        self.assertIn("Bidirectional Coverage Analysis", rendered)
        self.assertIn("Routes", rendered)
        self.assertIn("Migrations", rendered)
        self.assertIn("Potential Coverage Blind Spots", rendered)

    def test_monorepo_routes_not_multiplied_by_units(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "monorepo")
        cov = analyze_coverage(fixture)
        uncov_routes = cov["uncovered_components"].get("routes", [])
        self.assertEqual(len(uncov_routes), len(set(uncov_routes)))
        self.assertEqual(cov["repository_components"]["routes"], len(set(uncov_routes)))


if __name__ == "__main__":
    unittest.main()

