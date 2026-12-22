"""Phase 2 tests: SEO research planning, multi-pillar completeness, review_queue integration, and out-of-catalog discoveries."""
import json
import os
import tempfile
import unittest

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc.audit import review_queue, run_audit
from igc.report import render as render_report
from igc.research import (
    FRESHNESS_DAYS,
    SOURCE_REGISTRY,
    generate_research_plan,
    horizon_scan,
    init_audit_research,
    list_sources,
    reconstruct_components,
    record_research,
    summarize_research,
    verify_research_completeness,
)


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-seo-p2-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class SeoResearchIntelligenceTests(unittest.TestCase):
    def test_seo_sources_freshness_horizon_and_components(self):
        self.assertEqual(FRESHNESS_DAYS.get("seo-standards"), 90)
        seo_sources = list_sources(category="seo")
        seo_ids = {s["id"] for s in seo_sources}
        for expected in (
            "GOOGLE-SEARCH-GALLERY",
            "GOOGLE-JS-SEO",
            "GOOGLE-SPAM-POLICIES",
            "SCHEMA-ORG",
            "BING-WEBMASTER",
            "RFC-9309",
            "OPEN-GRAPH",
            "AI-CRAWLERS-OFFICIAL",
        ):
            self.assertIn(expected, seo_ids)
        self.assertIn("GOOGLE-SEARCH-CENTRAL", SOURCE_REGISTRY)
        self.assertIn("WEB-DEV-CWV", SOURCE_REGISTRY)

        pub_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0"}}),
            "next.config.ts": "export default { trailingSlash: true, i18n: { locales: ['en', 'fr'], defaultLocale: 'en' } };\n",
            "src/app/[locale]/layout.tsx": (
                "export const metadata = { metadataBase: new URL('https://shop.test'), openGraph: { title: 'Shop' } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/[locale]/page.tsx": "export default function Home() { return <script type=\"application/ld+json\">{'{}'}</script>; }\n",
            "src/app/[locale]/dashboard/page.tsx": "export default function Dash() { return <main />; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: { userAgent: '*', allow: '/' } }; }\n",
            "src/app/feed.xml.ts": "export async function GET() { return new Response(''); }\n",
        })
        comps = reconstruct_components(pub_repo)
        types = {x["type"] for x in comps["components"]["seo_surface"]}
        files = {x["file"] for x in comps["components"]["seo_surface"]}
        self.assertTrue({"seo-artifact", "seo-feed", "seo-metadata-shell", "seo-public-page", "seo-structured-data", "seo-routing-config"}.issubset(types))
        self.assertNotIn("src/app/[locale]/dashboard/page.tsx", files)
        self.assertEqual(comps["seo_profiles"][0]["archetype"], "hybrid_saas")

        pub_threats = {t["id"] for t in horizon_scan(pub_repo)}
        self.assertIn("THREAT_SEO_002", pub_threats)
        self.assertIn("THREAT_SEO_006", pub_threats)
        self.assertIn("THREAT_SEO_007", pub_threats)

        # Private noindex Next.js dashboard must not be flooded with public SEO indexability threats
        priv_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: 'Internal', robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        priv_threats = {t["id"] for t in horizon_scan(priv_repo)}
        self.assertNotIn("THREAT_SEO_001", priv_threats)
        self.assertNotIn("THREAT_SEO_002", priv_threats)
        self.assertNotIn("THREAT_SEO_006", priv_threats)

    def test_seo_research_plan_and_multi_pillar_completeness(self):
        ecom_i18n_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0", "@shopify/hydrogen": "2024.10.0"}}),
            "src/app/[locale]/layout.tsx": "export const metadata = { metadataBase: new URL('https://store.test'), openGraph: { title: 'Store' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/[locale]/products/slug/page.tsx": "export default function Prod() { return <script type=\"application/ld+json\">{'{\"@type\":\"Product\"}'}</script>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        plan_seo = generate_research_plan(ecom_i18n_repo, focus="seo", depth="hard")
        self.assertEqual(len(plan_seo["tasks"]), 8)
        self.assertEqual(set(plan_seo["seo_pillars"]), {
            "crawl_indexability",
            "rendering_metadata",
            "canonical_urls",
            "structured_data",
            "i18n_hreflang",
            "ecommerce_catalog",
        })
        roles_by_name = {t["role"]: t for t in plan_seo["tasks"]}
        self.assertIn("GOOGLE-SEARCH-CENTRAL", roles_by_name["standards-researcher"]["sources"])
        self.assertTrue(any("llms.txt" in r for r in roles_by_name["independent-verifier"]["rules"]))
        self.assertIn("seo_and_discoverability", plan_seo["dimension_guidance"])

        plan_all = generate_research_plan(ecom_i18n_repo, focus="all")
        joined_guidance = " ".join(plan_all["dimension_guidance"]["seo_and_discoverability"])
        self.assertIn("hreflang", joined_guidance)
        self.assertIn("Product", joined_guidance)

        # Single SEO entry only covers crawl_indexability -> remaining pillars must remain gaps
        from igc.util import now_iso
        ts_now = now_iso()
        audit_dir = tempfile.mkdtemp(prefix="igc-seo-audit-dir-")
        init_audit_research(audit_dir, ecom_i18n_repo, focus="seo", depth="standard")
        record_research(
            ecom_i18n_repo,
            component="seo_surface",
            topic="Robots.txt & Sitemap Rules",
            questions=["Is robots.txt blocking public crawlers?"],
            sources=[{"url": "https://www.rfc-editor.org/rfc/rfc9309.html", "title": "RFC 9309", "authority": "tier-1-authoritative", "verified_at": ts_now}],
            findings="robots.txt allows public routes and references sitemap.",
            applicability="Applies to public storefront.",
            candidate_checks=["SEO-CRAWL-001"],
        )
        record_research(
            ecom_i18n_repo,
            component="frontend_ui",
            topic="Hydration Safety",
            questions=["Do client boundaries hydrate cleanly?"],
            sources=[{"url": "https://nextjs.org/docs", "title": "Next.js Docs", "authority": "official-docs", "verified_at": ts_now}],
            findings="Verified client islands avoid window reads during SSR.",
            applicability="Storefront components.",
            candidate_checks=["FE-HYDR-001"],
        )
        mid = verify_research_completeness(audit_dir, ecom_i18n_repo)
        self.assertEqual(mid["status"], "GAPS_IDENTIFIED")
        self.assertEqual(mid["seo_pillars"]["covered"], ["crawl_indexability"])
        self.assertIn("canonical_urls", mid["seo_pillars"]["missing"])
        self.assertIn("i18n_hreflang", mid["seo_pillars"]["missing"])

        # Complete all remaining applicable SEO pillars
        for comp, topic, findings, checks in (
            ("seo-rendering", "SSR HTML Parity & Metadata", "Unique metadata & Open Graph confirmed; LCP hero image uses priority.", ["SEO-META-001", "SEO-RENDER-001"]),
            ("seo-canonicals", "metadataBase & Trailing Slash Canonicals", "metadataBase configured and canonical URLs normalized.", ["SEO-CANON-001"]),
            ("seo-schema", "Product JSON-LD Escaping", "JSON-LD escapes '<' and validates against Google Search Gallery.", ["SEO-SD-001"]),
            ("seo-i18n", "Bidirectional Hreflang & x-default", "alternates.languages emits reciprocal locale links and x-default.", []),
            ("seo-ecommerce", "Faceted URLs & Storefront Catalog", "Filter/sort query parameters canonicalize to clean category URLs and product schema includes offers.", []),
        ):
            record_research(
                ecom_i18n_repo,
                component=comp,
                topic=topic,
                questions=[f"Investigate {topic}"],
                sources=[{"url": "https://developers.google.com/search/docs", "title": "Google Search Central", "authority": "tier-1-authoritative", "verified_at": ts_now}],
                findings=findings,
                applicability="Applies to public localized storefront.",
                candidate_checks=checks,
            )

        done = verify_research_completeness(audit_dir, ecom_i18n_repo)
        self.assertEqual(done["status"], "COMPLETE", done["gaps"])
        self.assertTrue(done["complete"])
        self.assertEqual(done["seo_pillars"]["missing"], [])

    def test_private_noindex_requires_zero_seo_research(self):
        priv_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: 'Ops', robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        audit_dir = tempfile.mkdtemp(prefix="igc-priv-audit-")
        from igc.util import now_iso
        ts_now = now_iso()
        init_audit_research(audit_dir, priv_repo, focus="seo")
        record_research(
            priv_repo,
            component="entrypoints",
            topic="Dashboard Session Protection",
            questions=["Is internal route gated by auth?"],
            sources=[{"url": "https://owasp.org/API-Security", "title": "OWASP API", "authority": "tier-1-authoritative", "verified_at": ts_now}],
            findings="Protected by session guard across all internal dashboard routes.",
            applicability="Private app entrypoints.",
        )
        record_research(
            priv_repo,
            component="frontend_ui",
            topic="Dashboard Client Rendering",
            questions=["Any hydration issues?"],
            sources=[{"url": "https://react.dev", "title": "React Docs", "authority": "official-docs", "verified_at": ts_now}],
            findings="Client dashboard renders cleanly under noindex without hydration errors.",
            applicability="Private app.",
        )
        res = verify_research_completeness(audit_dir, priv_repo)
        self.assertEqual(res["seo_pillars"]["applicable"], [])
        self.assertTrue(res["complete"], res["gaps"])


class AuditQueueAndOutOfCatalogTests(unittest.TestCase):
    def test_review_queue_surfaces_matched_research_threats_and_out_of_catalog_discoveries(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = { metadataBase: new URL('https://pub.test'), "
                "title: { template: '%s | Pub', default: 'Pub' }, openGraph: { title: 'Pub' } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Home', alternates: { canonical: '/' } }; export default function Home() { return <main />; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
            "src/middleware.ts": "export function middleware() { /* draft CMS preview header bug */ }\n",
        })
        # Read-only guarantee before research exists
        out_clean = tempfile.mkdtemp(prefix="igc-clean-audit-")
        run_audit(repo, focus="seo", depth="standard", out_dir=out_clean)
        self.assertFalse(os.path.exists(os.path.join(repo, ".igotchu", "research.json")))

        # Record 1) targeted research on SEO-RENDER-001, 2) out-of-catalog risk mapped to auto-PASS umbrella SEO-CRAWL-001,
        # 3) standalone out-of-catalog CMS workflow risk, and 4) unrelated DB research that must NOT pollute SEO checks.
        helpers.igc(
            "research", repo,
            "--component", "nextjs-streaming",
            "--topic", "AI Search Crawler JS Parity",
            "--findings", "Product comparison specs load only inside client useEffect; OAI-SearchBot sees skeleton shell.",
            "--applicability", "Public landing and guide templates.",
            "--source-url", "https://platform.openai.com/docs/bots",
            "--source-title", "OpenAI Crawlers",
            "--type", "seo-standards",
            "--checks", "SEO-RENDER-001",
            "--unresolved", "Verify SSR HTML output on /guides/*",
        )
        helpers.igc(
            "research", repo,
            "--component", "edge-middleware",
            "--topic", "CMS Draft Preview Header Strip",
            "--findings", "Middleware proxies preview branches without setting X-Robots-Tag: noindex, risking preview URL indexing even though robots.txt allows /.",
            "--applicability", "Public site middleware.",
            "--source-url", "https://developers.google.com/search/docs",
            "--source-title", "Google Search Central",
            "--type", "emerging-threat",
            "--out-of-catalog",
            "--umbrella-check", "SEO-CRAWL-001",
            "--project-evidence", "src/middleware.ts:1::Proxies draft preview without X-Robots-Tag noindex",
            "--risk-summary", "Staging/preview responses served cleanly on public host without noindex header.",
        )
        record_research(
            repo,
            component="custom-cms-publisher",
            topic="Stale Webhook Sitemap Invalidation Race",
            questions=["Can unpublished slugs remain in cached sitemap after unpublish?"],
            sources=[{"url": "https://developers.google.com/search/docs", "title": "Google Search Central", "authority": "tier-1-authoritative"}],
            findings="Custom CMS unpublish webhook does not purge CDN sitemap cache, leaving 404/410 URLs listed.",
            applicability="Custom publishing workflow outside predefined checks.",
            out_of_catalog=True,
            project_evidence=["src/middleware.ts:1::Custom CMS cache control header"],
            risk_summary="Unpublished articles linger in cached sitemap.xml for 24h.",
        )
        record_research(
            repo,
            component="database-postgres",
            topic="Connection Pool Saturation",
            questions=["Is pool bounded?"],
            sources=[{"url": "https://www.postgresql.org/docs/", "title": "PostgreSQL Docs", "authority": "official-docs"}],
            findings="PgBouncer transaction pooling recommended.",
            applicability="Database tier.",
            candidate_checks=["DATA-POOL-001"],
        )

        out_dir = tempfile.mkdtemp(prefix="igc-enriched-audit-")
        ledger = run_audit(repo, focus="seo", depth="standard", out_dir=out_dir)
        qtext = review_queue(ledger, depth="standard")

        # Umbrella SEO-CRAWL-001 had passing robots.txt, yet remains queued because out-of-catalog risk mapped to it!
        crawl_entry = helpers.check(ledger, "SEO-CRAWL-001")
        self.assertTrue(crawl_entry["needs_review"])
        self.assertIn("SEO-CRAWL-001", qtext)
        self.assertIn("CMS Draft Preview Header Strip", qtext)
        self.assertIn("AI Search Crawler JS Parity", qtext)
        self.assertIn("Verify SSR HTML output on /guides/*", qtext)
        self.assertIn("THREAT_SEO_", qtext)
        self.assertIn("## Project-Specific Research & Out-of-Catalog Discoveries", qtext)
        self.assertIn("Stale Webhook Sitemap Invalidation Race", qtext)
        # Unrelated DB research must not be dumped under SEO-RENDER-001
        render_block = qtext.split("### SEO-RENDER-001")[1].split("\n### ")[0]
        self.assertNotIn("Connection Pool Saturation", render_block)

        # Verify ledger first so report rendering includes Project-Specific Research section
        ledger_path = os.path.join(out_dir, "ledger.json")
        helpers.igc("verify", ledger_path, check=False)
        verified_ledger = helpers.load(ledger_path)
        report_md = render_report(verified_ledger)
        self.assertIn("Project-Specific & Out-of-Catalog Discoveries", report_md)
        self.assertIn("Stale Webhook Sitemap Invalidation Race", report_md)
        self.assertIn("CMS Draft Preview Header Strip", report_md)
        self.assertIn("src/middleware.ts:1", report_md)

    def test_non_seo_research_workflow_unaffected(self):
        express_fixture = os.path.join(helpers.ROOT, "tests", "fixtures", "backend-express-payments")
        plan = generate_research_plan(express_fixture, focus="security", depth="standard")
        self.assertEqual(plan["seo_pillars"], [])
        self.assertNotIn("seo_and_discoverability", plan["dimension_guidance"])

    def test_research_mapping_drift_and_queue_count_parity(self):
        import re
        from igc.audit import _THREAT_CHECK_MAP, _match_research_for_check
        from igc.research import _SEO_PILLAR_RULES

        # Retired SEO-ECOM- prefix must be gone; ecommerce_catalog maps to real catalog IDs
        self.assertNotIn("SEO-ECOM-", str(_SEO_PILLAR_RULES))
        self.assertIn("SEO-CRAWL-004", _SEO_PILLAR_RULES["ecommerce_catalog"]["checks"])
        self.assertTrue(any(p.startswith("SEO-MEDIA") for p in _THREAT_CHECK_MAP["THREAT_SEO_005"]))

        # Newer prefixes (e.g. SEO-I18N-001, SEO-MEDIA-001) must match research via seo_hint_map
        matched_i18n = _match_research_for_check(
            {"id": "SEO-I18N-001", "domain": "content-seo", "category": "seo", "title": "hreflang"},
            [{"id": "RES-1", "component": "i18n", "topic": "hreflang x-default", "findings": "Missing x-default"}],
        )
        self.assertEqual(len(matched_i18n), 1)

        # CLI audit review queue count must match actual review-queue.md item count under standard depth
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://q.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Q' }; export default function P() { return <main><h1>Q</h1></main>; }\n",
        })
        out_dir = tempfile.mkdtemp(prefix="igc-qcount-")
        p = helpers.igc("audit", repo, "--focus", "seo", "--depth", "standard", "--out", out_dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        m = re.search(r"\((\d+) checks need judgement\)", p.stdout)
        self.assertIsNotNone(m, p.stdout)
        printed_count = int(m.group(1))
        q_md = helpers.read(os.path.join(out_dir, "review-queue.md"))
        listed_count = len(re.findall(r"^### [A-Z]+-[A-Z0-9-]+", q_md, re.M))
        self.assertEqual(printed_count, listed_count)

    def test_monorepo_seo_surface_isolation_anti_gaming_pillars_and_thin_content_routing(self):
        import shutil
        from igc.audit import _match_research_for_check

        # 1. reconstruct_components excludes private noindex CRM unit and doc HTML from seo_surface
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*"]}),
            "apps/storefront/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/storefront/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://shop.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/storefront/app/page.tsx": "export const metadata = { title: 'Shop', description: 'Store' }; export default function P() { return <main><h1>Shop</h1></main>; }\n",
            "apps/crm/package.json": json.dumps({"dependencies": {"react": "19.0.0", "vite": "6.0.0", "react-i18next": "14.0.0"}}),
            "apps/crm/index.html": '<!doctype html><html><head><title>CRM</title><meta name="robots" content="noindex, nofollow"></head><body><div id="root"></div></body></html>\n',
            "apps/crm/src/pages/Leads.tsx": "export default function Leads() { return <main><h1>Leads</h1></main>; }\n",
            ".igotchu/Igotchu-Manual.html": "<html><head><title>Manual</title></head><body><h1>Manual</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        comps = reconstruct_components(mono)
        surf_files = {x["file"] for x in comps["components"]["seo_surface"]}
        self.assertTrue(any(f.startswith("apps/storefront/") for f in surf_files))
        self.assertFalse(any(f.startswith("apps/crm/") for f in surf_files))
        self.assertNotIn(".igotchu/Igotchu-Manual.html", surf_files)

        # 2. verify_research_completeness blocks pinned-prose bleed, short findings, and multi-pillar keyword stuffing
        pub = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://p.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Pub' }; export default function P() { return <main><h1>Hi</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, pub, True)
        audit_dir = tempfile.mkdtemp(prefix="igc-p2-antigame-")
        self.addCleanup(shutil.rmtree, audit_dir, True)
        init_audit_research(audit_dir, pub, focus="seo", depth="standard")

        # Pinned to SEO-CRAWL-001 must NOT credit canonical_urls even if prose mentions canonical and metadata
        from igc.util import now_iso
        ts_now = now_iso()
        record_research(
            pub,
            component="seo_surface",
            topic="Robots.txt",
            questions=["Is robots valid?"],
            sources=[{"url": "https://www.rfc-editor.org/rfc/rfc9309.html", "title": "RFC 9309", "verified_at": ts_now}],
            findings="Robots checked alongside canonical metadata and SSR title hints.",
            applicability="Public site.",
            candidate_checks=["SEO-CRAWL-001"],
        )
        # Unpinned entry with <20 char findings credits zero pillars
        record_research(
            pub,
            component="seo_surface",
            topic="Canonical URL",
            questions=["Canonical ok?"],
            sources=[{"url": "https://developers.google.com/search/docs", "title": "Google", "verified_at": ts_now}],
            findings="Short note",
            applicability="Public site.",
        )
        # Single long unpinned entry mentioning keywords from multiple pillars credits at most 1 best pillar
        record_research(
            pub,
            component="seo_surface",
            topic="Canonical normalization check",
            questions=["Canonical ok?"],
            sources=[{"url": "https://developers.google.com/search/docs", "title": "Google", "verified_at": ts_now}],
            findings="Verified canonical URL normalization, metadataBase, and trailing slash; also noted metadata and title.",
            applicability="Public site.",
        )
        vc = verify_research_completeness(audit_dir, pub)
        self.assertIn("crawl_indexability", vc["seo_pillars"]["covered"])
        self.assertIn("canonical_urls", vc["seo_pillars"]["covered"])
        self.assertIn("rendering_metadata", vc["seo_pillars"]["missing"])

        # 3. SEO-CONTENT-001 matches thin / empty / doorway / programmatic research leads
        for kw in ("thin", "empty", "doorway", "programmatic"):
            matched = _match_research_for_check(
                {"id": "SEO-CONTENT-001", "domain": "content-seo", "category": "seo", "title": "Thin content"},
                [{"id": f"RES-{kw}", "component": "seo", "topic": f"{kw} pages risk", "findings": f"Detected {kw} template behavior"}],
            )
            self.assertEqual(len(matched), 1, kw)

    def test_private_child_opengraph_doc_html_exclusion_and_generic_six_row_anti_gaming(self):
        import shutil

        # 1. Private CRM with child openGraph + doc HTML excluded from research surface; /docs/ page.tsx retained
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*"]}),
            "apps/marketing/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/marketing/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://mkt.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/marketing/app/docs/page.tsx": "export const metadata = { title: 'Docs' }; export default function D() { return <main><h1>Docs</h1></main>; }\n",
            "apps/crm/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0"}}),
            "apps/crm/app/layout.tsx": "export const metadata = { robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/crm/app/[locale]/leads/page.tsx": "export const metadata = { openGraph: { title: 'Leads' } }; export default function Leads() { return <main />; }\n",
            "documentation/manual.html": "<html><body>Manual</body></html>\n",
            "api-guide.html": "<html><body>Guide</body></html>\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        comps = reconstruct_components(mono)
        surf_files = {x["file"] for x in comps["components"]["seo_surface"]}
        self.assertIn("apps/marketing/app/docs/page.tsx", surf_files)
        self.assertFalse(any(f.startswith("apps/crm/") for f in surf_files))
        self.assertNotIn("documentation/manual.html", surf_files)
        self.assertNotIn("api-guide.html", surf_files)
        self.assertNotIn("i18n_hreflang", generate_research_plan(mono, focus="seo")["seo_pillars"])

        # 2. Six generic unpinned entries without project evidence or technical anchors must NOT satisfy completeness
        pub = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://g.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Desc' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, pub, True)
        audit_dir = tempfile.mkdtemp(prefix="igc-generic-ag-")
        self.addCleanup(shutil.rmtree, audit_dir, True)
        init_audit_research(audit_dir, pub, focus="seo", depth="standard")
        for idx, (topic, finding) in enumerate((
            ("Robots & Sitemap", "Checked all robots and sitemap settings are ok."),
            ("Metadata & Rendering", "Checked all metadata, title, and description are ok."),
            ("Canonical URLs", "Checked canonical and trailing slash rules look good."),
        ), 1):
            record_research(
                pub,
                component=f"generic-{idx}",
                topic=topic,
                questions=[f"Review {topic}"],
                sources=[{"url": "https://developers.google.com/search/docs", "title": "Google"}],
                findings=finding,
                applicability="Site",
            )
        vc = verify_research_completeness(audit_dir, pub)
        self.assertEqual(vc["status"], "GAPS_IDENTIFIED")
        self.assertFalse(vc["complete"])
        self.assertGreater(len(vc["seo_pillars"]["missing"]), 0)

    def test_invalid_source_url_missing_timestamp_pinned_boilerplate_and_research_only_issue(self):
        import shutil
        from igc.audit import run_audit
        from igc.ledger import record
        from igc.research import evaluate_freshness
        from igc.util import write_json
        from igc.verify import verify

        pub = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://val.test') }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Desc' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, pub, True)
        audit_dir = tempfile.mkdtemp(prefix="igc-res-val-")
        self.addCleanup(shutil.rmtree, audit_dir, True)
        out_led = tempfile.mkdtemp(prefix="igc-res-led-")
        self.addCleanup(shutil.rmtree, out_led, True)
        init_audit_research(audit_dir, pub, focus="seo", depth="standard")

        with self.assertRaises(ValueError):
            record_research(
                pub,
                component="frontend_ui",
                topic="Bad URL",
                questions=["Check URL"],
                sources=[{"url": "not-a-valid-url", "title": "Bad"}],
                findings="Substantive finding text exceeding forty characters for validation test.",
                applicability="Site",
            )

        for cid in ("SEO-CRAWL-001", "SEO-META-001", "SEO-CANON-001"):
            record_research(
                pub,
                component="seo_surface",
                topic=f"Pinned {cid}",
                questions=["Is it ok?"],
                sources=[],
                findings="ok",
                applicability="Site",
                candidate_checks=[cid],
                finding_status="external-recommendation",
            )
        rp = os.path.join(pub, ".igotchu", "research.json")
        with open(rp, encoding="utf-8") as fh:
            rdata = json.load(fh)
        rdata["entries"][0].pop("recorded_at", None)
        write_json(rp, rdata)
        fresh = evaluate_freshness(pub)
        self.assertTrue(any(item.get("error") == "missing recorded_at timestamp" and item["stale"] for item in fresh))
        vc = verify_research_completeness(audit_dir, pub)
        self.assertEqual(vc["status"], "GAPS_IDENTIFIED")
        self.assertEqual(vc["seo_pillars"]["covered"], [])
        self.assertTrue(any("missing recorded_at" in w for w in vc["quality_warnings"]))

        run_audit(pub, focus="seo", depth="standard", out_dir=out_led)
        lp = os.path.join(out_led, "ledger.json")
        record(
            lp,
            "SEO-META-001",
            state="ISSUE",
            reasoning="External blog recommended rewriting metadata",
            evidence_kind="research",
            evidence_specs=["blog::generic advice"],
            severity="major",
            confidence="high",
        )
        vr = verify(lp, out_dir=out_led)
        chk = next(c for c in vr["checks"] if c["id"] == "SEO-META-001")
        self.assertEqual(chk["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("research-only evidence" in n for n in chk["final"]["notes"]))


if __name__ == "__main__":
    unittest.main()
