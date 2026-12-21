"""Tests for SARIF 2.1.0 exporter (scripts/igc/export.py)."""
import json
import os
import unittest

from helpers import ROOT, audit
from igc.export import to_sarif, SARIF_SCHEMA


class TestExportSarif(unittest.TestCase):
    def test_sarif_export_structure_and_schema(self):
        fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        ledger = audit(fixture, "--focus", "security")
        sarif = to_sarif(ledger, tool_version="0.2.0")

        self.assertEqual(sarif["$schema"], SARIF_SCHEMA)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"]), 1)

        run = sarif["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "Igotchu")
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

    def test_sarif_preserves_repository_root_findings(self):
        repo_root_ledger = {
            "audit": {"tool_version": "0.2.0"},
            "checks": [
                {
                    "id": "SEO-CRAWL-001",
                    "title": "Robots policy exists",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "minor",
                    "acceptance": "Add robots.txt",
                    "references": ["https://www.rfc-editor.org/rfc/rfc9309.html"],
                    "findings": [
                        {
                            "file": "(repository root)",
                            "line": 1,
                            "message": "No robots.txt or robots generator found",
                            "confidence": "medium",
                        }
                    ],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                }
            ],
        }
        sarif = to_sarif(repo_root_ledger)
        results = sarif["runs"][0]["results"]
        self.assertEqual(len(results), 1)
        uri = results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        self.assertEqual(uri, ".")
        self.assertFalse(uri.startswith("("))
        self.assertEqual(results[0]["properties"].get("scope"), "repository-root")

    def test_sarif_exports_evidence_only_issue_found_without_dropping(self):
        evidence_only_ledger = {
            "audit": {"tool_version": "0.2.0"},
            "checks": [
                {
                    "id": "SEO-CRAWL-002",
                    "title": "Sitemap valid",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "major",
                    "acceptance": "Serve valid XML sitemap",
                    "references": ["https://www.sitemaps.org/protocol.html"],
                    "findings": [],
                    "evidence": [
                        {"kind": "file", "ref": "src/app/sitemap.ts:12", "note": "Broken route list", "invalid": False},
                        {"kind": "runtime", "ref": "https://example.test/sitemap.xml", "note": "HTTP 500 on runtime probe", "invalid": False},
                        {"kind": "file", "ref": "src/app/ignored.ts:1", "note": "Refuted claim", "invalid": True},
                    ],
                    "final": {"state": "ISSUE FOUND", "severity": "major"},
                }
            ],
        }
        sarif = to_sarif(evidence_only_ledger)
        results = sarif["runs"][0]["results"]
        self.assertEqual(len(results), 2)
        uris = [r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] for r in results]
        lines = [r["locations"][0]["physicalLocation"]["region"]["startLine"] for r in results]
        self.assertIn("src/app/sitemap.ts", uris)
        self.assertIn(".", uris)
        self.assertIn(12, lines)
        self.assertNotIn("src/app/ignored.ts", uris)

    def test_sarif_excludes_unverified_not_applicable_and_normalizes_null_excerpts(self):
        mixed_ledger = {
            "audit": {"tool_version": "0.2.0"},
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "title": "Auth enforced",
                    "domain": "backend",
                    "category": "security",
                    "catalog_severity": "blocker",
                    "acceptance": "Require auth",
                    "references": [],
                    "findings": [{"file": "routes.ts", "line": 4, "message": "Stale provisional lead"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker"},
                    "final": {"state": "UNVERIFIED", "severity": None},
                },
                {
                    "id": "SEO-CRAWL-003",
                    "title": "Static assets crawlable",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "major",
                    "acceptance": "Allow assets",
                    "references": [],
                    "findings": [{"file": "robots.txt", "line": 1, "message": "Private app N/A"}],
                    "final": {"state": "NOT APPLICABLE", "severity": None},
                },
                {
                    "id": "SEO-CWV-001",
                    "title": "CWV unverified",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "minor",
                    "acceptance": "Pass CWV",
                    "references": [],
                    "findings": [{"file": "app/page.tsx", "line": 3, "message": "Needs runtime trace"}],
                    "provisional": {"state": "UNVERIFIED", "severity": "minor"},
                    "final": {"state": "UNVERIFIED", "severity": None},
                },
                {
                    "id": "SEO-META-001",
                    "title": "Unique titles",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "minor",
                    "acceptance": "Set title",
                    "references": [],
                    "findings": [{"file": "app/page.tsx", "line": 1, "message": "Missing title", "excerpt": None}],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                },
                {
                    "id": "SEO-CRAWL-001",
                    "title": "Robots present",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "minor",
                    "acceptance": "Add robots",
                    "references": [],
                    "findings": [],
                    "evidence": [{"kind": "file", "ref": "(repository root)", "note": "Missing", "excerpt": None}],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                },
            ],
        }
        sarif = to_sarif(mixed_ledger)
        results = sarif["runs"][0]["results"]
        self.assertEqual([r["ruleId"] for r in results], ["SEO-META-001", "SEO-CRAWL-001"])
        for res in results:
            snip = res["locations"][0]["physicalLocation"]["region"]["snippet"]["text"]
            self.assertIsInstance(snip, str)
            self.assertEqual(snip, "")

    def test_sarif_semantics_accepted_absorbed_downgraded_dismissed_and_fingerprints(self):
        from igc.util import TOOL_VERSION

        ledger = {
            "audit": {
                "id": "sem-test",
                "target": "/repo",
                "git": {},
                "focus": "all",
                "depth": "standard",
                "tool_version": TOOL_VERSION,
            },
            "checks": [
                {
                    "id": "BE-AUTH-001",
                    "title": "Accepted risk",
                    "domain": "backend",
                    "category": "security",
                    "catalog_severity": "major",
                    "acceptance": "Auth",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/a.ts", "line": 1, "message": "Public beta", "confidence": "medium"}],
                    "accepted_risk": {"reason": "Beta", "accepted_by": "cto", "expires": "2099-01-01", "effective": True},
                    "final": {"state": "ISSUE FOUND", "severity": "major"},
                },
                {
                    "id": "SEC-SECRETS-001",
                    "title": "Ineffective blocker acceptance",
                    "domain": "security",
                    "category": "security",
                    "catalog_severity": "blocker",
                    "acceptance": "No secrets",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/s.ts", "line": 2, "message": "Hardcoded key", "confidence": "high"}],
                    "accepted_risk": {"reason": "Attempted waiver", "accepted_by": "dev", "effective": False},
                    "final": {"state": "ISSUE FOUND", "severity": "blocker"},
                },
                {
                    "id": "DATA-RACE-001",
                    "title": "Primary root cause",
                    "domain": "data",
                    "category": "reliability",
                    "catalog_severity": "major",
                    "acceptance": "Locking",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/db.ts", "line": 10, "message": "Lost update race", "confidence": "high"}],
                    "final": {"state": "ISSUE FOUND", "severity": "major"},
                },
                {
                    "id": "BE-CONC-001",
                    "title": "Absorbed duplicate root cause",
                    "domain": "backend",
                    "category": "reliability",
                    "catalog_severity": "minor",
                    "acceptance": "Concurrency",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/db.ts", "line": 10, "message": "Lost update race", "confidence": "medium"}],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                },
                {
                    "id": "SEC-TLS-001",
                    "title": "Downgraded severity",
                    "domain": "security",
                    "category": "security",
                    "catalog_severity": "blocker",
                    "acceptance": "TLS",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/dev.ts", "line": 3, "message": "Dev only", "confidence": "high"}],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                },
                {
                    "id": "SEO-CRAWL-001",
                    "title": "Dismissed root finding",
                    "domain": "content-seo",
                    "category": "seo",
                    "catalog_severity": "minor",
                    "acceptance": "Robots",
                    "references": [],
                    "findings": [{"id": 1, "file": "(repository root)", "line": 1, "message": "No robots.txt", "dismissed": {"reason": "CDN"}}],
                    "evidence": [{"kind": "detector", "ref": None, "note": "[medium] No robots.txt", "dismissed": {"reason": "CDN"}}],
                    "final": {"state": "ISSUE FOUND", "severity": "minor"},
                },
                {
                    "id": "FE-XSS-001",
                    "title": "Suppressed unimported example",
                    "domain": "frontend",
                    "category": "security",
                    "catalog_severity": "major",
                    "acceptance": "Escape HTML",
                    "references": [],
                    "findings": [{"id": 1, "file": "src/examples/demo.tsx", "line": 1, "message": "Demo", "suppressed": "unimported_example"}],
                    "final": {"state": "ISSUE FOUND", "severity": "major"},
                },
            ],
        }
        sarif_1 = to_sarif(ledger)
        sarif_2 = to_sarif(ledger)
        run = sarif_1["runs"][0]
        self.assertEqual(run["tool"]["driver"]["semanticVersion"], TOOL_VERSION)
        self.assertEqual(run["tool"]["driver"]["informationUri"], "https://github.com/abhijeeth12/igotchu")
        by_id = {r["ruleId"]: r for r in run["results"]}
        self.assertEqual(set(by_id.keys()), {"BE-AUTH-001", "SEC-SECRETS-001", "DATA-RACE-001", "SEC-TLS-001"})
        self.assertNotIn("level", by_id["BE-AUTH-001"])
        self.assertEqual(by_id["BE-AUTH-001"]["kind"], "informational")
        self.assertEqual(by_id["BE-AUTH-001"]["suppressions"][0]["status"], "accepted")
        self.assertEqual(by_id["SEC-SECRETS-001"]["level"], "error")
        self.assertNotIn("suppressions", by_id["SEC-SECRETS-001"])
        self.assertEqual(by_id["SEC-TLS-001"]["level"], "warning")
        self.assertNotIn("BE-CONC-001", by_id)
        self.assertNotIn("SEO-CRAWL-001", by_id)
        self.assertNotIn("FE-XSS-001", by_id)
        for r1, r2 in zip(sarif_1["runs"][0]["results"], sarif_2["runs"][0]["results"]):
            self.assertEqual(r1["fingerprints"]["igotchu/v1"], r2["fingerprints"]["igotchu/v1"])
            self.assertTrue(r1["partialFingerprints"]["primaryLocationLineHash"])

    def test_unverified_ledger_excludes_unimported_example_evidence_and_line_shift_fingerprint_stability(self):
        import tempfile, shutil
        from pathlib import Path
        tmp = tempfile.mkdtemp(prefix="igc-sarif-ex-")
        self.addCleanup(shutil.rmtree, tmp, True)
        (Path(tmp) / "examples").mkdir(parents=True)
        (Path(tmp) / "examples" / "demo.ts").write_text("const secret = 'hardcoded';\n", encoding="utf-8")
        (Path(tmp) / "src").mkdir(parents=True)
        (Path(tmp) / "src" / "app.ts").write_text("export const a = 1;\n", encoding="utf-8")

        # Unverified ledger: no 'final' block, no 'suppressed' marker, evidence-only fallback on unimported example
        ledger = {
            "audit": {"target": tmp, "depth": "standard", "tool_version": "0.1.0"},
            "checks": [
                {
                    "id": "SEC-SECRETS-001",
                    "title": "Secrets",
                    "domain": "security",
                    "category": "secrets",
                    "catalog_severity": "blocker",
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker", "confidence": "high", "reasoning": "Secret in demo"},
                    "evidence": [{"kind": "file", "ref": "examples/demo.ts:1", "excerpt": "const secret = 'hardcoded';"}],
                    "findings": [],
                },
                {
                    "id": "BE-AUTH-001",
                    "title": "Auth",
                    "domain": "backend",
                    "category": "auth",
                    "catalog_severity": "major",
                    "final": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "Missing auth"},
                    "evidence": [],
                    "findings": [
                        {"id": "F1", "file": "src/app.ts", "line": 10, "message": "Missing auth check", "excerpt": "export async function mut() {}", "confidence": "high"},
                        {"id": "F2", "file": "src/app.ts", "line": 20, "message": "Missing auth check", "excerpt": "export async function del() {}", "confidence": "high"},
                    ],
                },
            ],
        }
        sarif_before = to_sarif(ledger)
        res_before = sarif_before["runs"][0]["results"]
        self.assertEqual([r["ruleId"] for r in res_before], ["BE-AUTH-001", "BE-AUTH-001"])
        # Distinct findings in same file must not collapse to identical fingerprints
        self.assertNotEqual(res_before[0]["fingerprints"]["igotchu/v1"], res_before[1]["fingerprints"]["igotchu/v1"])

        # Shift lines by +25 lines (unrelated lines inserted above)
        ledger["checks"][1]["findings"][0]["line"] = 35
        ledger["checks"][1]["findings"][1]["line"] = 45
        sarif_after = to_sarif(ledger)
        res_after = sarif_after["runs"][0]["results"]
        self.assertEqual(res_before[0]["fingerprints"]["igotchu/v1"], res_after[0]["fingerprints"]["igotchu/v1"])
        self.assertEqual(res_before[1]["fingerprints"]["igotchu/v1"], res_after[1]["fingerprints"]["igotchu/v1"])


if __name__ == "__main__":
    unittest.main()

