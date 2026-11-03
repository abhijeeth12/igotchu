"""Tests for SARIF 2.1.0 exporter (scripts/eg/export.py)."""
import json
import os
import unittest

from helpers import ROOT, audit
from eg.export import to_sarif, SARIF_SCHEMA


class TestExportSarif(unittest.TestCase):
    def test_sarif_export_structure_and_schema(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        ledger = audit(fixture, "--focus", "security")
        sarif = to_sarif(ledger, tool_version="0.2.0")

        self.assertEqual(sarif["$schema"], SARIF_SCHEMA)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"]), 1)

        run = sarif["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "Engineering Guardian")
        self.assertEqual(run["tool"]["driver"]["semanticVersion"], "0.2.0")

        # Validate rules array
        rules = run["tool"]["driver"]["rules"]
        self.assertGreater(len(rules), 10)
        rule_ids = {r["id"] for r in rules}
        self.assertIn("SEC-INJ-001", rule_ids)

        # Validate results array
        results = run["results"]
        self.assertGreater(len(results), 0)
        for res in results:
            self.assertIn("ruleId", res)
            self.assertIn(res["level"], ["error", "warning", "note"])
            self.assertIn("locations", res)
            loc = res["locations"][0]["physicalLocation"]
            self.assertIn("artifactLocation", loc)
            self.assertIn("uri", loc["artifactLocation"])
            self.assertFalse(loc["artifactLocation"]["uri"].startswith("("))
            self.assertIn("region", loc)
            self.assertGreaterEqual(loc["region"]["startLine"], 1)

    def test_sarif_serializable(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        ledger = audit(fixture, "--focus", "security")
        sarif = to_sarif(ledger)
        serialized = json.dumps(sarif)
        deserialized = json.loads(serialized)
        self.assertEqual(deserialized["version"], "2.1.0")


if __name__ == "__main__":
    unittest.main()

