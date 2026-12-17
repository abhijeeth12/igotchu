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

    def test_coverage_precision_app_router_and_no_blog_image_noise(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "app", "dependencies": {"next": "16.0.0", "react": "^19.0.0"}}', encoding="utf-8")
            (root / "app" / "(marketing)" / "blog").mkdir(parents=True)
            (root / "app" / "(marketing)" / "blog" / "page.tsx").write_text("export default function Blog() { return null; }\n", encoding="utf-8")
            (root / "app" / "api" / "health").mkdir(parents=True)
            (root / "app" / "api" / "health" / "route.ts").write_text("export async function GET() { return Response.json({ok:true}); }\n", encoding="utf-8")
            (root / "app" / "actions.ts").write_text("'use server';\nexport async function save() {}\n", encoding="utf-8")
            (root / "public" / "blog").mkdir(parents=True)
            (root / "public" / "blog" / "migration-guide.png").write_bytes(b"PNG")
            (root / ".agents" / "skills").mkdir(parents=True)
            (root / ".agents" / "skills" / "controller-migration.md").write_text("# migration\n", encoding="utf-8")
            (root / "prisma" / "migrations" / "001_init").mkdir(parents=True)
            (root / "prisma" / "schema.prisma").write_text("model User { id Int @id }\n", encoding="utf-8")
            (root / "prisma" / "migrations" / "001_init" / "migration.sql").write_text("CREATE TABLE u(id int);\n", encoding="utf-8")
            (root / "evals").mkdir()
            (root / "evals" / "best-model-per-domain.ts").write_text("export const x = 1;\n", encoding="utf-8")
            (root / "evals" / "retail-tasks-multi-model.ts").write_text("export const y = 2;\n", encoding="utf-8")
            (root / "src" / "lib").mkdir(parents=True)
            (root / "src" / "lib" / "no-impure-browser-apis.ts").write_text("export const ok = true;\n", encoding="utf-8")

            cov = analyze_coverage(str(root))
            self.assertEqual(cov["repository_components"]["routes"], 3)
            self.assertEqual(cov["repository_components"]["migrations"], 1)
            self.assertEqual(cov["repository_components"]["schemas"], 1)
            self.assertEqual(cov["repository_components"]["background_jobs"], 0)


if __name__ == "__main__":
    unittest.main()

