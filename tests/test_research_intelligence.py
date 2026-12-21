"""Comprehensive unit tests for Upgraded Research Intelligence (scripts/igc/research.py)."""
import os
import shutil
import tempfile
import unittest

from helpers import ROOT, read, load
from igc.research import (
    reconstruct_components,
    list_sources,
    get_source,
    horizon_scan,
    record_contradiction,
    list_contradictions,
    generate_research_plan,
    init_audit_research,
    verify_research_completeness,
    SOURCE_REGISTRY,
    EMERGING_THREATS_CATALOG,
    record_research,
)


class TestResearchIntelligence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="igc-test-res-intel-")
        self.fixture_dir = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        fixture_igc = os.path.join(self.fixture_dir, ".igotchu")
        shutil.rmtree(fixture_igc, ignore_errors=True)

    def test_source_registry_integrity(self):
        self.assertGreaterEqual(len(SOURCE_REGISTRY), 10)
        # Check specific authoritative sources
        asvs = get_source("OWASP-ASVS")
        self.assertIsNotNone(asvs)
        self.assertEqual(asvs["category"], "standards")
        self.assertEqual(asvs["authority"], "tier-1-authoritative")

        kev = get_source("CISA-KEV")
        self.assertIsNotNone(kev)
        self.assertEqual(kev["category"], "vulnerability-intelligence")

        # Query by category
        ai_sources = list_sources(category="ai-security")
        self.assertGreaterEqual(len(ai_sources), 2)
        ai_ids = [s["id"] for s in ai_sources]
        self.assertIn("OWASP-LLM", ai_ids)
        self.assertIn("OWASP-AGENTIC", ai_ids)

        # Keyword search
        wcag_search = list_sources(search="accessibility")
        self.assertTrue(any(s["id"] == "W3C-WCAG" for s in wcag_search))

    def test_reconstruct_components(self):
        comps = reconstruct_components(self.fixture_dir)
        self.assertIn("tech_stack", comps)
        self.assertIn("components", comps)
        self.assertIn("summary", comps)

        # Check routes extracted
        routes = comps["components"]["entrypoints"]
        self.assertGreaterEqual(len(routes), 3)
        route_names = [r["name"] for r in routes]
        self.assertTrue(any("DELETE /admin/users/:id" in n for n in route_names))

        # Check persistence schemas
        persistence = comps["components"]["persistence"]
        self.assertGreaterEqual(len(persistence), 1)

    def test_horizon_scan(self):
        threats = horizon_scan(self.fixture_dir)
        self.assertGreaterEqual(len(threats), 2)
        threat_classes = [t["threat_class"] for t in threats]
        # Concurrency race on pg, payment tampering on stripe, jwt confusion on jsonwebtoken
        self.assertTrue(
            "concurrency-lost-update" in threat_classes or
            "payment-tampering-replay" in threat_classes or
            "jwt-algorithm-confusion" in threat_classes
        )

    def test_contradiction_register(self):
        sources = [
            {"source": "Framework Doc", "claim": "Use default cookie settings for ease"},
            {"source": "OWASP ASVS", "claim": "Mandate SameSite=Strict and Secure flags"},
        ]
        item = record_contradiction(
            self.temp_dir,
            topic="Cookie Security Flags",
            component="session-auth",
            sources=sources,
            divergence_summary="Framework defaults leave SameSite=Lax while standard mandates Strict for mutating endpoints.",
            resolution_state="resolved",
            resolution_rationale="Applied SameSite=Strict to all mutating state routes.",
        )
        self.assertEqual(item["id"], "CON-001")
        self.assertEqual(item["resolution_state"], "resolved")

        all_c = list_contradictions(self.temp_dir)
        self.assertEqual(len(all_c), 1)
        self.assertEqual(all_c[0]["topic"], "Cookie Security Flags")

    def test_generate_research_plan(self):
        plan = generate_research_plan(self.fixture_dir, focus="security", depth="hard")
        self.assertEqual(plan["focus"], "security")
        self.assertEqual(plan["depth"], "hard")
        self.assertIn("tasks", plan)
        self.assertEqual(len(plan["tasks"]), 8)

        roles = [t["role"] for t in plan["tasks"]]
        self.assertIn("repo-analyst", roles)
        self.assertIn("standards-researcher", roles)
        self.assertIn("security-researcher", roles)
        self.assertIn("technology-researcher", roles)
        self.assertIn("reliability-researcher", roles)
        self.assertIn("emerging-researcher", roles)
        self.assertIn("incident-researcher", roles)
        self.assertIn("independent-verifier", roles)

    def test_init_audit_research_workspace(self):
        audit_dir = os.path.join(self.temp_dir, "audits", "test-audit-001")
        rdir = init_audit_research(audit_dir, self.fixture_dir, focus="security", depth="hard")
        self.assertTrue(os.path.exists(rdir))

        # Check required research files generated
        for fname in [
            "research-plan.md",
            "research-questions.json",
            "architecture-map.md",
            "component-inventory.json",
            "source-registry.json",
            "emerging-developments.json",
            "contradiction-register.md",
            "tool-integration-matrix.md",
        ]:
            path = os.path.join(rdir, fname)
            self.assertTrue(os.path.exists(path), f"Missing {fname}")
            self.assertGreater(os.path.getsize(path), 0, f"Empty {fname}")

    def test_verify_research_completeness_and_gap_closure(self):
        audit_dir = os.path.join(self.temp_dir, "audits", "test-audit-002")
        init_audit_research(audit_dir, self.fixture_dir)

        # Before research is recorded: gaps should be identified
        res_before = verify_research_completeness(audit_dir, self.fixture_dir)
        self.assertEqual(res_before["status"], "GAPS_IDENTIFIED")
        self.assertFalse(res_before["complete"])
        self.assertGreater(len(res_before["gaps"]), 0)

        # Record research for components
        from igc.util import now_iso
        ts_now = now_iso()
        record_research(
            self.fixture_dir,
            component="entrypoints",
            topic="Route Authentication",
            questions=["Do all non-public routes enforce token auth?"],
            sources=[{"url": "https://owasp.org/API-Security", "title": "OWASP API", "verified_at": ts_now}],
            findings="Verified admin routes require role checks and reject unauthenticated callers.",
            applicability="Applies to Express routes.",
        )
        record_research(
            self.fixture_dir,
            component="external_integrations",
            topic="Stripe Webhook Verification",
            questions=["Are webhook signatures validated with timestamp?"],
            sources=[{"url": "https://docs.stripe.com/webhooks", "title": "Stripe Webhooks", "verified_at": ts_now}],
            findings="Signature check implemented on raw request body with timestamp tolerance.",
            applicability="Applies to stripe webhooks handler.",
        )
        # Without persistence researched yet, non-security datastore gap must still be flagged
        res_mid = verify_research_completeness(audit_dir, self.fixture_dir)
        self.assertEqual(res_mid["status"], "GAPS_IDENTIFIED")
        record_research(
            self.fixture_dir,
            component="persistence",
            topic="Postgres Concurrency & Migrations",
            questions=["Are balance updates atomic and migrations non-locking?"],
            sources=[{"url": "https://www.postgresql.org/docs/", "title": "PostgreSQL Docs", "verified_at": ts_now}],
            findings="Atomic update pattern verified on balance mutations using single UPDATE statement.",
            applicability="Applies to high-traffic balance tables.",
            finding_status="verified-applicable",
        )
        record_research(
            self.fixture_dir,
            component="persistence",
            topic="Optional Connection Pool Tuning",
            questions=["Should pool_size be tuned?"],
            sources=[{"url": "https://www.postgresql.org/docs/", "title": "PostgreSQL Docs", "verified_at": ts_now}],
            findings="External guide recommends tuning max_connections and PgBouncer pool size.",
            applicability="Optional operational tuning.",
            finding_status="external-recommendation",
        )

        res_after = verify_research_completeness(audit_dir, self.fixture_dir)
        self.assertEqual(res_after["status"], "COMPLETE")
        self.assertTrue(res_after["complete"])
        self.assertEqual(len(res_after["gaps"]), 0)

        from igc.research import summarize_research
        summary = summarize_research(self.fixture_dir)
        self.assertIn("External Best-Practice Recommendation", summary)
        self.assertIn("Verified Codebase Applicability", summary)

    def test_reconstruct_components_skips_node_modules_and_keeps_ci(self):
        nm_route = os.path.join(self.temp_dir, "node_modules", "pkg", "index.js")
        os.makedirs(os.path.dirname(nm_route))
        with open(nm_route, "w", encoding="utf-8") as fh:
            fh.write("app.get('/vendor-secret', handler);\n")
        ci_file = os.path.join(self.temp_dir, ".github", "workflows", "ci.yml")
        os.makedirs(os.path.dirname(ci_file))
        with open(ci_file, "w", encoding="utf-8") as fh:
            fh.write("name: ci\n")
        comps = reconstruct_components(self.temp_dir)
        self.assertEqual(comps["summary"]["entrypoints"], 0)
        self.assertEqual(comps["summary"]["infrastructure_cicd"], 1)

    def test_research_token_noise_filter_dedup_and_stack_components(self):
        # Storage, ICMP, vector SVG icons, and .claude/AGENTS files must not trigger AI components
        for rel, body in (
            ("src/storage/s3.ts", "export function putObject() {}\n"),
            ("pkg/ping/icmp_job.go", "package ping\nfunc Run() {}\n"),
            ("components/icons/vector.tsx", "export function VectorIcon() { return <svg />; }\n"),
            ("AGENTS.md", "# Claude & OpenAI instructions\n"),
            (".claude/settings.json", '{"rag": true, "mcp": true}\n'),
        ):
            p = os.path.join(self.temp_dir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
        comps = reconstruct_components(self.temp_dir)
        self.assertEqual(comps["summary"]["ai_agent_infrastructure"], 0)

        # Deduplicate matching (component, topic) rows and merge sources
        e1 = record_research(
            self.temp_dir,
            component="payments-stripe-webhooks",
            topic="Stripe Webhook Verification",
            questions=["Is signature verified?"],
            sources=[{"url": "https://docs.stripe.com/webhooks", "title": "Stripe Webhooks"}],
            findings="Signature checked on raw body.",
            applicability="Stripe route",
            research_type="security-advisory",
        )
        e2 = record_research(
            self.temp_dir,
            component="Payments Stripe Webhooks",
            topic="stripe-webhook-verification",
            questions=["Is event.id deduplicated?"],
            sources=[{"url": "https://owasp.org/webhook", "title": "OWASP Webhook Security"}],
            findings="Idempotency table prevents replay.",
            applicability="Stripe route",
            research_type="security-advisory",
        )
        self.assertEqual(e1["id"], e2["id"])
        from igc.research import load_research
        loaded = load_research(self.temp_dir)
        self.assertEqual(len(loaded["entries"]), 1)
        self.assertEqual(len(loaded["entries"][0]["sources"]), 2)

        # Stack-prefixed component names satisfy verify_research_completeness without duplicate generic rows
        from igc.util import now_iso
        ts_now = now_iso()
        audit_dir = os.path.join(self.temp_dir, ".igotchu", "audits", "res-stack-001")
        record_research(
            self.fixture_dir,
            component="api-express-routes",
            topic="Express Auth Guards",
            questions=["Are routes protected?"],
            sources=[{"url": "https://expressjs.com/sec", "title": "Express Security", "verified_at": ts_now}],
            findings="Express auth middleware inspected across all non-public API endpoints.",
            applicability="Applies to all routes.",
            candidate_checks=["BE-AUTH-001"],
        )
        record_research(
            self.fixture_dir,
            component="payments-stripe-webhooks",
            topic="Stripe Signature Validation",
            questions=["Is raw body checked?"],
            sources=[{"url": "https://docs.stripe.com/webhooks", "title": "Stripe Docs", "verified_at": ts_now}],
            findings="Single source note for warning test covering Stripe raw-body webhook validation.",
            applicability="Stripe route",
        )
        record_research(
            self.fixture_dir,
            component="database-prisma-postgres",
            topic="Prisma Transaction Concurrency",
            questions=["Are locks used?"],
            sources=[{"url": "https://prisma.io/tx", "title": "Prisma Tx", "verified_at": ts_now}],
            findings="Prisma interactive transaction isolation checked for order mutations.",
            applicability="Order mutations.",
        )
        res = verify_research_completeness(audit_dir, self.fixture_dir)
        self.assertTrue(res["complete"], res["gaps"])
        self.assertGreater(len(res["quality_warnings"]), 0)


if __name__ == "__main__":
    unittest.main()
