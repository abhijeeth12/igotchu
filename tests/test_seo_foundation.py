"""Phase 1 tests: applicability logic, focus routing, SEO discovery, detector fixes, triage, and coverage."""
import json
import os
import tempfile
import unittest

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc.catalog import (
    SEO_FOCUS_FRONTEND_CHECKS,
    evaluate_applicability,
    in_focus,
    load_catalog,
    validate_catalog,
)
from igc.coverage import analyze_coverage
from igc.detectors import Ctx, d_seo
from igc.discover import discover
from igc.triage import triage
from igc.util import Repo


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-seo-p1-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


def _sig(strength: str = "strong", file_ref: str = "src/app.tsx:1") -> dict:
    return {"strength": strength, "evidence": [{"kind": "file", "ref": file_ref, "note": "test"}]}


class CatalogApplicabilityAndFocusTests(unittest.TestCase):
    def test_or_all_and_exclude_signals(self):
        i18n_check = {
            "id": "SEO-I18N-001",
            "applies": {
                "signals": ["any"],
                "all_signals": ["content_site", "i18n_site"],
                "exclude_signals": ["noindex_app"],
                "when": "Internationalized public content site",
            },
        }
        # Applies only when both content_site and i18n_site are strong and noindex_app is absent
        res_ok = evaluate_applicability(i18n_check, {
            "signals": {"content_site": _sig("strong"), "i18n_site": _sig("strong")}
        })
        self.assertEqual(res_ok["status"], "applies")

        # Missing one required all_signals entry => not_applicable
        res_missing = evaluate_applicability(i18n_check, {
            "signals": {"content_site": _sig("strong")}
        })
        self.assertEqual(res_missing["status"], "not_applicable")
        self.assertIn("i18n_site", res_missing["reasoning"])

        # One strong + one weak => uncertain
        res_weak = evaluate_applicability(i18n_check, {
            "signals": {"content_site": _sig("strong"), "i18n_site": _sig("weak", "package.json:1")}
        })
        self.assertEqual(res_weak["status"], "uncertain")

        # Excluded by strong noindex_app even when content_site and i18n_site are present
        res_excl = evaluate_applicability(i18n_check, {
            "signals": {
                "content_site": _sig("strong"),
                "i18n_site": _sig("weak"),
                "noindex_app": _sig("strong"),
            }
        })
        self.assertEqual(res_excl["status"], "not_applicable")
        self.assertIn("noindex_app", res_excl["reasoning"])

        # Traditional OR signals remain backward-compatible and still respect exclude_signals
        or_check = {
            "id": "SEO-OR-001",
            "applies": {
                "signals": ["content_site", "ssr_ssg"],
                "exclude_signals": ["noindex_app"],
                "when": "Public site or SSR pages",
            },
        }
        self.assertEqual(evaluate_applicability(or_check, {"signals": {"ssr_ssg": _sig("strong")}})["status"], "applies")
        self.assertEqual(
            evaluate_applicability(or_check, {"signals": {"ssr_ssg": _sig("strong"), "noindex_app": _sig("strong")}})["status"],
            "not_applicable",
        )

    def test_catalog_validates_with_all_and_exclude_signals(self):
        checks = load_catalog()
        self.assertEqual(validate_catalog(checks), [])
        synthetic = dict(checks[0])
        synthetic["id"] = "SEO-SYNTH-001"
        synthetic["applies"] = {
            "signals": ["any"],
            "all_signals": ["content_site", "i18n_site"],
            "exclude_signals": ["noindex_app"],
            "when": "Synthetic validation test",
        }
        self.assertEqual(validate_catalog(checks + [synthetic]), [])

        bad = dict(synthetic)
        bad["id"] = "SEO-SYNTH-BAD"
        bad["applies"] = {
            "signals": ["any"],
            "all_signals": ["nonexistent_sig"],
            "exclude_signals": ["bad_excl"],
            "when": "Invalid signals test",
        }
        errs = validate_catalog([bad])
        self.assertTrue(any("nonexistent_sig" in e for e in errs))
        self.assertTrue(any("bad_excl" in e for e in errs))

    def test_focus_seo_routing(self):
        checks = load_catalog()
        seo_focused = [c for c in checks if in_focus(c, "seo")]
        ids = {c["id"] for c in seo_focused}
        self.assertTrue({"SEO-META-001", "SEO-CRAWL-001", "SEO-CANON-001", "CONTENT-001"}.issubset(ids))
        self.assertTrue(SEO_FOCUS_FRONTEND_CHECKS.issubset(ids))
        self.assertNotIn("FE-STATE-001", ids)
        self.assertFalse(any(c["domain"] in ("payments", "data", "infra", "ai-ml") for c in seo_focused))


class SeoDiscoveryArchetypeTests(unittest.TestCase):
    def test_public_nextjs_content_site_vs_internal_dashboard(self):
        pub_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = { metadataBase: new URL('https://acme.test'), "
                "title: { template: '%s | Acme', default: 'Acme' }, "
                "openGraph: { title: 'Acme' } };\n"
                "export default function RootLayout({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Welcome to Acme platform.' }; export default function P() { return <main />; }\n",
            "src/app/pricing/page.tsx": "export const metadata = { title: 'Pricing', description: 'Plans and pricing.' }; export default function P() { return <main />; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: { userAgent: '*', allow: '/' }, sitemap: 'https://acme.test/sitemap.xml' }; }\n",
            "src/app/sitemap.ts": "export default function sitemap() { return [{ url: 'https://acme.test/' }]; }\n",
        })
        pub_d = discover(pub_repo)
        self.assertEqual(pub_d["signals"]["content_site"]["strength"], "strong")
        self.assertEqual(pub_d["signals"]["ssr_ssg"]["strength"], "strong")
        self.assertNotIn("noindex_app", pub_d["signals"])
        self.assertEqual(pub_d["units"][0]["seo_profile"]["archetype"], "public_content")
        self.assertEqual(pub_d["units"][0]["seo_profile"]["rendering_mode"], "ssr_ssg")

        # Bare internal Next.js dashboard without explicit SEO/content evidence keeps weak content_site
        bare_dash = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: 'Internal Ops' }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function Page() { return <div>Dashboard</div>; }\n",
        })
        bare_d = discover(bare_dash)
        self.assertEqual(bare_d["signals"]["content_site"]["strength"], "weak")
        self.assertNotIn("noindex_app", bare_d["signals"])

        # Internal dashboard with root metadata robots index: false is classified private_app
        priv_dash = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: 'Internal Ops', robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function Page() { return <div>Dashboard</div>; }\n",
        })
        priv_d = discover(priv_dash)
        self.assertEqual(priv_d["signals"]["noindex_app"]["strength"], "strong")
        self.assertNotIn("content_site", priv_d["signals"])
        self.assertEqual(priv_d["units"][0]["seo_profile"]["archetype"], "private_app")

    def test_hybrid_saas_i18n_and_private_i18next(self):
        hybrid_i18n_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0"}}),
            "next.config.ts": "export default { i18n: { locales: ['en', 'de'], defaultLocale: 'en' } };\n",
            "src/app/[locale]/layout.tsx": "export const metadata = { metadataBase: new URL('https://saas.test'), openGraph: { title: 'SaaS' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/[locale]/page.tsx": "import { useTranslations } from 'next-intl'; export default function Home() { return <main />; }\n",
            "src/app/[locale]/dashboard/page.tsx": "export default function Dash() { return <div>App</div>; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        hd = discover(hybrid_i18n_repo)
        self.assertEqual(hd["signals"]["content_site"]["strength"], "strong")
        self.assertEqual(hd["signals"]["i18n_site"]["strength"], "strong")
        self.assertEqual(hd["signals"]["hybrid_saas"]["strength"], "strong")
        self.assertEqual(hd["units"][0]["seo_profile"]["archetype"], "hybrid_saas")

        priv_i18n_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"react": "19.0.0", "i18next": "23.0.0", "react-i18next": "14.0.0"}}),
            "index.html": '<!doctype html><html><head><meta name="robots" content="noindex,nofollow"></head><body><div id="root"></div></body></html>\n',
            "src/App.tsx": "import i18n from 'i18next'; import { useTranslation } from 'react-i18next'; export function App() { const { t } = useTranslation(); return <div>{t('k')}</div>; }\n",
        })
        pd = discover(priv_i18n_repo)
        self.assertEqual(pd["signals"]["noindex_app"]["strength"], "strong")
        self.assertEqual(pd["signals"]["i18n_site"]["strength"], "strong")
        self.assertNotIn("content_site", pd["signals"])
        ledger = helpers.audit(priv_i18n_repo, "--focus", "seo")
        self.assertEqual(helpers.prov(ledger, "SEO-META-001"), "NOT APPLICABLE")
        self.assertEqual(helpers.prov(ledger, "SEO-CRAWL-001"), "NOT APPLICABLE")

    def test_ecommerce_storefront_and_csr_spa_modes(self):
        ecom_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "@shopify/hydrogen": "2024.10.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://shop.test'), openGraph: { title: 'Shop' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function Home() { return <main />; }\n",
            "src/app/products/slug/page.tsx": (
                "export default function ProductPage() {\n"
                "  const jsonLd = { '@type': 'Product', name: 'Shoes' };\n"
                "  return <script type=\"application/ld+json\">{JSON.stringify(jsonLd)}</script>;\n"
                "}\n"
            ),
            "src/app/account/page.tsx": "export default function Account() { return <main />; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        ed = discover(ecom_repo)
        self.assertEqual(ed["signals"]["ecommerce"]["strength"], "strong")
        self.assertEqual(ed["signals"]["structured_data"]["strength"], "strong")
        self.assertEqual(ed["units"][0]["seo_profile"]["archetype"], "hybrid_saas")
        self.assertEqual(ed["units"][0]["seo_profile"]["public_route_templates"], 2)
        self.assertEqual(ed["units"][0]["seo_profile"]["private_route_templates"], 1)

        csr_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"react": "19.0.0", "vite": "6.0.0"}}),
            "index.html": '<!doctype html><html><head><title>App</title><meta name="description" content="Public marketing SPA"></head><body><div id="root"></div></body></html>\n',
            "src/App.tsx": "export function App() { return <main>Hi</main>; }\n",
        })
        cd = discover(csr_repo)
        self.assertEqual(cd["signals"]["csr_spa"]["strength"], "strong")
        self.assertEqual(cd["units"][0]["seo_profile"]["rendering_mode"], "csr_spa")


class SeoDetectorFixesTests(unittest.TestCase):
    def _run_seo(self, files: dict):
        root = _mkrepo(files)
        disc = discover(root)
        ctx = Ctx(Repo(root), disc, {})
        res = ctx.result("seo")
        return res, disc

    def test_robots_ts_disallow_vs_env_gated(self):
        res_bad, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Home desc', alternates: { canonical: '/' } }; export default function P() { return <main />; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', disallow: '/' }] }; }\n",
        })
        crawl1 = [f for f in res_bad.findings if f["check"] == "SEO-CRAWL-001"]
        self.assertEqual(len(crawl1), 1)
        self.assertEqual(crawl1[0]["file"], "src/app/robots.ts")
        self.assertEqual(crawl1[0]["confidence"], "high")

        res_env, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Home desc', alternates: { canonical: '/' } }; export default function P() { return <main />; }\n",
            "src/app/robots.ts": (
                "export default function robots() {\n"
                "  if (process.env.VERCEL_ENV !== 'production') return { rules: { userAgent: '*', disallow: '/' } };\n"
                "  return { rules: { userAgent: '*', allow: '/' } };\n"
                "}\n"
            ),
        })
        self.assertFalse(any(f["check"] == "SEO-CRAWL-001" for f in res_env.findings))

    def test_sitemap_dependency_without_config_fails(self):
        res, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "next-sitemap": "4.2.3"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Home desc', alternates: { canonical: '/' } }; export default function P() { return <main />; }\n",
        })
        crawl2 = [f for f in res.findings if f["check"] == "SEO-CRAWL-002"]
        self.assertEqual(len(crawl2), 1)
        self.assertIn("declared", crawl2[0]["message"].lower())

        res_empty, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "public/sitemap.xml": '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>',
        })
        self.assertTrue(any(f["check"] == "SEO-CRAWL-002" and "no <url>" in f["message"].lower() for f in res_empty.findings))

    def test_metadata_layout_inheritance_and_canonicals_across_routes(self):
        # Multiple routes where layout lacks template and child page lacks metadata
        res_dup, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = {\n"
                "  title: 'Static Title',\n"
                "  description: 'Static description',\n"
                "  alternates: { canonical: 'https://x.test/' }\n"
                "};\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export const metadata = { title: 'Home' }; export default function Home() { return <main />; }\n",
            "src/app/blog/page.tsx": "export default function Blog() { return <article>Posts</article>; }\n",
        })
        self.assertTrue(any(f["check"] == "SEO-META-001" for f in res_dup.findings))
        self.assertTrue(any(f["check"] == "SEO-CANON-001" and "static canonical" in f["message"].lower() for f in res_dup.findings))

        # Relative canonical without metadataBase is high-confidence SEO-CANON-001 finding
        res_rel, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: { template: '%s | X', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Desc', alternates: { canonical: '/home' } }; export default function P() { return <main />; }\n",
        })
        canon_hits = [f for f in res_rel.findings if f["check"] == "SEO-CANON-001"]
        self.assertEqual(len(canon_hits), 1)
        self.assertIn("metadataBase", canon_hits[0]["message"])

        # Proper templated layout + metadataBase + per-page metadata & canonicals pass
        res_good, _ = self._run_seo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s | X', default: 'X' }, description: 'Default' }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', alternates: { canonical: '/' } }; export default function Home() { return <main />; }\n",
            "src/app/about/page.tsx": "export const metadata = { title: 'About', alternates: { canonical: '/about' } }; export default function About() { return <main />; }\n",
        })
        self.assertFalse(any(f["check"] in ("SEO-META-001", "SEO-CANON-001") for f in res_good.findings))


class SeoTriageAndCoverageTests(unittest.TestCase):
    def test_triage_seo_category_and_coverage_surface(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), openGraph: { title: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', alternates: { canonical: '/' } }; export default function P() { return <main />; }\n",
            "src/app/about/page.tsx": "export default function About() { return <main />; }\n",
            "src/app/dashboard/page.tsx": "export default function Dash() { return <main />; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', disallow: '/' }] }; }\n",
            "src/app/api/health/route.ts": "export async function GET() { return Response.json({ ok: true }); }\n",
        })
        tr = triage(repo, files=["src/app/robots.ts"])
        self.assertIn("seo", tr["categories"])
        self.assertTrue(any(f["check"] == "SEO-CRAWL-001" for f in tr["quick_findings"]))

        cov = analyze_coverage(repo)
        self.assertIn("seo_surface", cov["repository_components"])
        # Public pages + layout + robots.ts counted, private /dashboard excluded, existing routes count unchanged (3 pages + 1 API route = 4)
        self.assertGreaterEqual(cov["repository_components"]["seo_surface"], 3)
        self.assertEqual(cov["repository_components"]["routes"], 4)
        self.assertTrue(all("dashboard" not in f for f in cov["uncovered_components"].get("seo_surface", [])))


class SeoRemediationP0RegressionTests(unittest.TestCase):
    def test_coverage_handles_real_audit_ledger_and_legacy_string_signals(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://x.test'), title: { template: '%s | X', default: 'X' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Desc' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', allow: '/' }] }; }\n",
        })
        ledger = helpers.audit(repo, "--focus", "seo")
        cov_real = analyze_coverage(repo, ledger)
        self.assertIn("seo_surface", cov_real["component_coverage"])

        # CLI execution with a real audit-generated ledger must succeed cleanly
        cli_cov = helpers.igc("coverage", repo, ledger["_path"])
        self.assertEqual(cli_cov.returncode, 0, cli_cov.stderr)
        self.assertIn("seo surface", cli_cov.stdout.lower())

        # Markdown & HTML reports include expected coverage information from the real ledger
        from igc.dashboard import build_dashboard_payload, render_html
        from igc.report import render as render_md
        from igc.verify import verify

        v_led = verify(ledger["_path"], out_dir=os.path.dirname(ledger["_path"]))
        md_cov = render_md(v_led)
        self.assertIn("## Completeness & Coverage Analysis", md_cov)
        self.assertIn("Seo surface", md_cov)
        payload_cov = build_dashboard_payload(v_led)
        self.assertTrue(any("SEO" in c["category"] for c in payload_cov["coverage"]["components"]))
        html_cov = render_html(v_led)
        self.assertIn("Public SEO Surface", html_cov)

        # Legacy string-valued signals must normalize cleanly without AttributeError
        legacy_ledger = json.loads(json.dumps(ledger))
        legacy_ledger["discovery"]["signals"] = {"content_site": "strong", "ssr_ssg": "weak"}
        cov_legacy = analyze_coverage(repo, legacy_ledger)
        self.assertGreaterEqual(cov_legacy["repository_components"]["seo_surface"], 2)

        # Structured dict-valued signals also remain supported
        dict_ledger = json.loads(json.dumps(ledger))
        dict_ledger["discovery"]["signals"] = {"content_site": {"strength": "strong"}}
        cov_dict = analyze_coverage(repo, dict_ledger)
        self.assertGreaterEqual(cov_dict["repository_components"]["seo_surface"], 2)

    def test_nested_robots_x_robots_tag_monorepo_isolation_and_pages_router(self):
        # Nested googleBot inside robots metadata must still trigger noindex_app
        nested_priv = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = {\n"
                "  robots: {\n"
                "    googleBot: { index: true, follow: true },\n"
                "    index: false,\n"
                "    follow: false,\n"
                "  },\n"
                "};\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        d_nested = discover(nested_priv)
        self.assertEqual(d_nested["signals"]["noindex_app"]["strength"], "strong")

        # Unrelated wildcard rule + path-scoped /admin noindex rule must NOT produce global noindex_app
        scoped_pub = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "vercel.json": json.dumps({
                "headers": [
                    {"source": "/(.*)", "headers": [{"key": "X-Content-Type-Options", "value": "nosniff"}]},
                    {"source": "/admin/(.*)", "headers": [{"key": "X-Robots-Tag", "value": "noindex, nofollow"}]},
                ]
            }),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://pub.test'), title: { template: '%s', default: 'Pub' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Public' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
        })
        d_scoped = discover(scoped_pub)
        self.assertNotIn("noindex_app", d_scoped["signals"])
        self.assertEqual(d_scoped["signals"]["content_site"]["strength"], "strong")

        # Genuine wildcard X-Robots-Tag: noindex MUST trigger noindex_app
        global_priv = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "vercel.json": json.dumps({
                "headers": [{"source": "/(.*)", "headers": [{"key": "X-Robots-Tag", "value": "noindex"}]}]
            }),
            "src/app/layout.tsx": "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.assertEqual(discover(global_priv)["signals"]["noindex_app"]["strength"], "strong")

        # Monorepo with private dashboard unit alongside public marketing site keeps public SEO auditable & isolates private files
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*"]}),
            "apps/dashboard/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/dashboard/app/layout.tsx": (
                "export const metadata = { title: 'Untitled', robots: { index: false, follow: false } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "apps/dashboard/app/page.tsx": "export default function Dash() { return <main />; }\n",
            "apps/marketing/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/marketing/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://mkt.test'), title: { template: '%s', default: 'Mkt' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/marketing/app/page.tsx": "export const metadata = { title: 'Home', description: 'Mkt' }; export default function P() { return <main><h1>Mkt</h1></main>; }\n",
            "apps/marketing/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', allow: '/' }] }; }\n",
        })
        d_mono = discover(mono)
        self.assertEqual(d_mono["signals"]["content_site"]["strength"], "strong")
        self.assertNotIn("noindex_app", d_mono["signals"])
        seo_res = Ctx(Repo(mono), d_mono, {}).result("seo")
        self.assertFalse(any(f["file"].startswith("apps/dashboard/") for f in seo_res.findings))

        # Pages Router public/private boundary recognition
        pages_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "pages/_app.tsx": "export default function App({Component, pageProps}: any) { return <Component {...pageProps} />; }\n",
            "pages/products/[id].tsx": "import Head from 'next/head'; export default function Prod() { return <><Head><title>Product</title></Head><main><h1>Item</h1></main></>; }\n",
            "pages/admin/orders.tsx": "export default function Orders() { return <main />; }\n",
            "public/robots.txt": "User-agent: *\nAllow: /\n",
        })
        d_pages = discover(pages_repo)
        prof = d_pages["units"][0]["seo_profile"]
        self.assertEqual(prof["public_route_templates"], 1)
        self.assertEqual(prof["private_route_templates"], 1)

    def test_private_app_monorepo_isolation_env_guards_and_doc_html_exclusion(self):
        import shutil
        from igc.audit import run_audit

        # 1. Explicit root-level noindex overrides metadataBase
        priv_with_base = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export const metadata = {\n"
                "  metadataBase: new URL('https://crm.test'),\n"
                "  robots: { index: false, follow: false },\n"
                "};\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.addCleanup(shutil.rmtree, priv_with_base, True)
        d_pb = discover(priv_with_base)
        self.assertEqual(d_pb["signals"]["noindex_app"]["strength"], "strong")
        self.assertNotIn("content_site", d_pb["signals"])

        # Nested googleBot: { index: false } without root index: false does NOT trigger noindex_app,
        # and commented // robots: { index: false } does NOT trigger noindex_app
        pub_commented = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "// robots: { index: false }\n"
                "export const metadata = {\n"
                "  metadataBase: new URL('https://pub.test'),\n"
                "  robots: { googleBot: { index: false } },\n"
                "};\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Pub' }; export default function P() { return <main><h1>Pub</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, pub_commented, True)
        d_pc = discover(pub_commented)
        self.assertNotIn("noindex_app", d_pc["signals"])
        self.assertEqual(d_pc["signals"]["content_site"]["strength"], "strong")

        # 2. Negative-lookahead matchers and deployment env guards
        mw_neg_lookahead = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": (
                "export const config = { matcher: ['/((?!_next).*)'] };\n"
                "export function middleware(res: any) { res.headers.set('X-Robots-Tag', 'noindex'); return res; }\n"
            ),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.addCleanup(shutil.rmtree, mw_neg_lookahead, True)
        self.assertEqual(discover(mw_neg_lookahead)["signals"]["noindex_app"]["strength"], "strong")

        mw_partial_lookahead = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": (
                "export const config = { matcher: ['/((?!blog|marketing).*)'] };\n"
                "export function middleware(res: any) { res.headers.set('X-Robots-Tag', 'noindex'); return res; }\n"
            ),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://p.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Blog' }; export default function P() { return <main><h1>Hi</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, mw_partial_lookahead, True)
        self.assertNotIn("noindex_app", discover(mw_partial_lookahead)["signals"])

        preview_only = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.mjs": (
                "export default {\n"
                "  async headers() {\n"
                "    if (process.env.VERCEL_ENV !== 'production') {\n"
                "      return [{ source: '/(.*)', headers: [{ key: 'X-Robots-Tag', value: 'noindex' }] }];\n"
                "    }\n"
                "    return [];\n"
                "  }\n"
                "};\n"
            ),
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://p.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Prod' }; export default function P() { return <main><h1>Hi</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, preview_only, True)
        self.assertNotIn("noindex_app", discover(preview_only)["signals"])

        prod_guard = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.mjs": (
                "export default {\n"
                "  async headers() {\n"
                "    if (process.env.VERCEL_ENV === 'production') {\n"
                "      return [{ source: '/(.*)', headers: [{ key: 'X-Robots-Tag', value: 'noindex' }] }];\n"
                "    }\n"
                "    return [];\n"
                "  }\n"
                "};\n"
            ),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.addCleanup(shutil.rmtree, prod_guard, True)
        self.assertEqual(discover(prod_guard)["signals"]["noindex_app"]["strength"], "strong")

        # 3. CLI repository with .igotchu/Igotchu-Manual.html and docs/manual.html is not content_site
        cli_with_manual = _mkrepo({
            "pyproject.toml": "[project]\nname='cli-tool'\nversion='1.0.0'\n",
            "cli.py": "print('ok')\n",
            ".igotchu/Igotchu-Manual.html": "<html><head><title>Manual</title></head><body><h1>Manual</h1></body></html>\n",
            "docs/manual.html": "<html><head><title>Docs</title></head><body><h1>Docs</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, cli_with_manual, True)
        self.assertNotIn("content_site", discover(cli_with_manual)["signals"])

        # 4. Monorepo: public English Next.js storefront + private React i18n CRM + Python worker
        mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*"]}),
            "apps/storefront/package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/storefront/app/layout.tsx": (
                "export const metadata = { metadataBase: new URL('https://shop.test'), title: { template: '%s | Shop', default: 'Shop' } };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "apps/storefront/app/page.tsx": "export const metadata = { title: 'Home', description: 'Store' }; export default function P() { return <main><h1>Shop</h1></main>; }\n",
            "apps/crm/package.json": json.dumps({"dependencies": {"react": "19.0.0", "vite": "6.0.0", "react-i18next": "14.0.0"}}),
            "apps/crm/index.html": '<!doctype html><html><head><title>CRM</title><meta name="robots" content="noindex, nofollow"></head><body><div id="root"></div><div onclick="x()">Tap</div></body></html>\n',
            "apps/crm/src/App.tsx": "export function App() { return <main><button>Go</button><img src='/crm.png' /></main>; }\n",
            "services/worker/worker.py": "def run(): pass\n",
        })
        self.addCleanup(shutil.rmtree, mono, True)
        d_m = discover(mono)
        self.assertEqual(d_m["signals"]["content_site"]["strength"], "strong")
        self.assertNotIn("i18n_site", d_m["signals"])
        self.assertNotIn("csr_spa", d_m["signals"])
        self.assertNotIn("noindex_app", d_m["signals"])
        crm_unit = next(u for u in d_m["units"] if u["path"] == "apps/crm")
        self.assertEqual(crm_unit["signals"]["noindex_app"]["strength"], "strong")

        led = run_audit(mono, focus="seo", depth="standard")
        i18n_chk = next(c for c in led["checks"] if c["id"] == "SEO-I18N-001")
        self.assertEqual(i18n_chk["provisional"]["state"], "NOT APPLICABLE")
        for fe_id in ("FE-A11Y-002", "FE-UX-002"):
            fe_chk = next(c for c in led["checks"] if c["id"] == fe_id)
            self.assertFalse(any((f.get("file") or "").startswith("apps/crm") for f in fe_chk.get("findings", [])))

    def test_authoritative_monorepo_isolation_env_polarity_and_static_html(self):
        import shutil
        from igc.audit import run_audit
        from igc.report import build_seo_snapshot

        # 1. Hostile monorepo: public marketing vs X-Robots-Tag CRM + child-OG private ecom + private CSR dash + unimported shared UI + htmlcov
        hostile_mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "packages/*"]}),
            "apps/marketing/package.json": json.dumps({"name": "mkt", "dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/marketing/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://mkt.test'), title: { template: '%s | Mkt', default: 'Mkt' } }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "apps/marketing/src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Marketing' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
            "apps/marketing/src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', allow: '/' }] }; }\n",
            # Private CRM: X-Robots-Tag noindex + metadataBase + i18n
            "apps/crm/package.json": json.dumps({"name": "crm", "dependencies": {"next": "15.0.0", "react": "19.0.0", "next-intl": "3.0.0"}}),
            "apps/crm/next.config.mjs": "export default { async headers() { return [{ source: '/(.*)', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }] }]; } };\n",
            "apps/crm/src/app/[locale]/layout.tsx": "export const metadata = { metadataBase: new URL('https://crm.internal'), openGraph: { title: 'CRM' } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/crm/src/app/[locale]/page.tsx": "export const metadata = { openGraph: { title: 'Leads' } }; export default function CRM() { return <main><h1>CRM</h1></main>; }\n",
            # Private ecommerce: root robots: { index: false } + child page OpenGraph & Product JSON-LD
            "apps/private-ecom/package.json": json.dumps({"name": "priv-ecom", "dependencies": {"next": "15.0.0", "react": "19.0.0", "@shopify/hydrogen": "2024.10.0"}}),
            "apps/private-ecom/src/app/layout.tsx": "export const metadata = { robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "apps/private-ecom/src/app/products/item/page.tsx": "export const metadata = { openGraph: { title: 'Secret' } }; export default function Item() { return <script type='application/ld+json'>{JSON.stringify({'@type': 'Product'})}</script>; }\n",
            # Private CSR dashboard without explicit noindex
            "apps/dashboard/package.json": json.dumps({"name": "dash", "dependencies": {"react": "19.0.0", "vite": "6.0.0"}}),
            "apps/dashboard/index.html": "<!doctype html><html><head><title>Ops Dashboard</title></head><body><div id='root'></div></body></html>\n",
            "apps/dashboard/src/App.tsx": "export function App() { return <AuthGuard><div>Internal Console</div></AuthGuard>; }\n",
            # Unimported shared UI package with unsafe JSON-LD (must NOT leak)
            "packages/shared-ui/package.json": json.dumps({"name": "@acme/shared-ui", "main": "src/index.ts"}),
            "packages/shared-ui/src/index.ts": "export { LeakCard } from './LeakCard';\n",
            "packages/shared-ui/src/LeakCard.tsx": "export function LeakCard({d}: any) { return <script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(d) }} />; }\n",
        })
        self.addCleanup(shutil.rmtree, hostile_mono, True)
        dm = discover(hostile_mono)
        by_path = {u["path"]: u for u in dm["units"]}
        self.assertFalse(by_path["apps/crm"]["seo_profile"]["public_seo_eligible"])
        self.assertEqual(by_path["apps/crm"]["seo_profile"]["archetype"], "private_app")
        self.assertFalse(by_path["apps/private-ecom"]["seo_profile"]["public_seo_eligible"])
        self.assertEqual(by_path["apps/private-ecom"]["seo_profile"]["archetype"], "private_app")
        self.assertFalse(by_path["apps/dashboard"]["seo_profile"]["public_seo_eligible"])
        self.assertEqual(by_path["apps/dashboard"]["seo_profile"]["unit_role"], "private_csr_app")
        self.assertFalse(by_path["packages/shared-ui"]["seo_profile"]["public_seo_eligible"])
        self.assertEqual(by_path["packages/shared-ui"]["seo_profile"]["unit_role"], "shared_package")
        self.assertTrue(by_path["apps/marketing"]["seo_profile"]["public_seo_eligible"])
        for leaked_sig in ("i18n_site", "ecommerce", "structured_data", "csr_spa", "noindex_app"):
            self.assertNotIn(leaked_sig, dm["signals"], leaked_sig)

        led_m = run_audit(hostile_mono, focus="seo", depth="standard")
        led_m["checks"] = [dict(c, final=c["provisional"]) for c in led_m["checks"]]
        for c in led_m["checks"]:
            for f in c.get("findings", []):
                self.assertTrue(f["file"].startswith(("apps/marketing/", "(", "services/")), f)
        snap = build_seo_snapshot(led_m)
        self.assertIsNotNone(snap)
        self.assertEqual(snap["archetype"], "public_content")
        self.assertEqual(snap["public_templates"], 1)

        # 2. Imported shared UI package MUST contribute signals & be analyzed under public app context
        shared_used_mono = _mkrepo({
            "package.json": json.dumps({"private": True, "workspaces": ["apps/*", "packages/*"]}),
            "apps/web/package.json": json.dumps({"name": "web", "dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "apps/web/src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://web.test'), openGraph: { title: 'Web' } }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "apps/web/src/app/page.tsx": "import { SharedHero, JsonLdBox } from '@acme/ui'; export const metadata = { title: 'Home', description: 'Web' }; export default function P({d}: any) { return <main><SharedHero /><JsonLdBox d={d} /></main>; }\n",
            "packages/ui/package.json": json.dumps({"name": "@acme/ui", "main": "src/index.ts"}),
            "packages/ui/src/index.ts": "export { SharedHero } from './SharedHero';\nexport { JsonLdBox } from './JsonLdBox';\n",
            "packages/ui/src/SharedHero.tsx": "export function SharedHero() { return <section><h1>Brand Headline</h1></section>; }\n",
            "packages/ui/src/JsonLdBox.tsx": "export function JsonLdBox({d}: any) { return <script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(d) }} />; }\n",
        })
        self.addCleanup(shutil.rmtree, shared_used_mono, True)
        du = discover(shared_used_mono)
        self.assertIn("packages/ui/src/JsonLdBox.tsx", du.get("public_shared_files", []))
        self.assertEqual(du["signals"]["structured_data"]["strength"], "strong")
        seo_u = Ctx(Repo(shared_used_mono), du, {}).result("seo")
        self.assertFalse(any(f["check"] == "SEO-ONPAGE-001" and f["file"] == "apps/web/src/app/page.tsx" for f in seo_u.findings))
        self.assertTrue(any(f["check"] == "SEO-SD-002" and f["file"] == "packages/ui/src/JsonLdBox.tsx" for f in seo_u.findings))

        # 3. Environment guards: NODE_ENV, braceless early return, generateMetadata preview, HTML comments, chained lookahead
        node_prod = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": "export function middleware(res: any) { if (process.env.NODE_ENV === 'production') { res.headers.set('X-Robots-Tag', 'noindex'); } return res; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.addCleanup(shutil.rmtree, node_prod, True)
        self.assertEqual(discover(node_prod)["signals"]["noindex_app"]["strength"], "strong")

        braceless_prev = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": "export const config = { matcher: ['/((?!_next/static)(?!_next/image).*)'] }; export function middleware(res: any) { if (process.env.VERCEL_ENV === 'production') return res; res.headers.set('X-Robots-Tag', 'noindex'); return res; }\n",
            "src/app/layout.tsx": "export const metadata = { metadataBase: new URL('https://b.test') }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export const metadata = { title: 'B', description: 'Desc' }; export default function P() { return <main><h1>B</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, braceless_prev, True)
        self.assertNotIn("noindex_app", discover(braceless_prev)["signals"])

        double_lookahead = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": "export const config = { matcher: ['/((?!_next/static)(?!_next/image).*)'] }; export function middleware(res: any) { res.headers.set('X-Robots-Tag', 'noindex'); return res; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        self.addCleanup(shutil.rmtree, double_lookahead, True)
        self.assertEqual(discover(double_lookahead)["signals"]["noindex_app"]["strength"], "strong")

        gen_meta_prev = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "export async function generateMetadata() {\n"
                "  if (process.env.VERCEL_ENV !== 'production') return { title: 'Prev', robots: { index: false, follow: false } };\n"
                "  return { metadataBase: new URL('https://gm.test'), title: 'Prod' };\n"
                "}\nexport default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export const metadata = { title: 'Home', description: 'Prod' }; export default function P() { return <main><h1>Hi</h1></main>; }\n",
        })
        self.addCleanup(shutil.rmtree, gen_meta_prev, True)
        dgm = discover(gen_meta_prev)
        self.assertNotIn("noindex_app", dgm["signals"])
        self.assertEqual(dgm["signals"]["content_site"]["strength"], "strong")

        html_comment_only = _mkrepo({
            "index.html": '<!doctype html><html><head><title>Pub</title><meta name="description" content="Public"><!-- <meta name="robots" content="noindex"> --></head><body><main><h1>Pub</h1></main></body></html>\n',
        })
        self.addCleanup(shutil.rmtree, html_comment_only, True)
        dhc = discover(html_comment_only)
        self.assertNotIn("noindex_app", dhc["signals"])
        self.assertEqual(dhc["signals"]["content_site"]["strength"], "strong")
        self.assertEqual(len(dhc["units"]), 1)
        self.assertEqual(dhc["units"][0]["seo_profile"]["public_route_templates"], 1)

        # 4. Pure static HTML retains root unit '.' while CLI repo with htmlcov/index.html is excluded
        pure_html = _mkrepo({
            "index.html": "<!doctype html><html><head><title>Hi</title></head><body><h1>Hi</h1></body></html>\n",
            "about.html": "<!doctype html><html><head><title>About</title></head><body><h1>About</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, pure_html, True)
        dp = discover(pure_html)
        self.assertEqual(len(dp["units"]), 1)
        self.assertEqual(dp["units"][0]["path"], ".")
        self.assertEqual(dp["units"][0]["seo_profile"]["public_route_templates"], 2)

        cli_cov_html = _mkrepo({
            "pyproject.toml": "[project]\nname='cli'\nversion='1.0.0'\n",
            "cli.py": "print('ok')\n",
            "htmlcov/index.html": "<html><head><title>Coverage report</title></head><body><h1>Coverage</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, cli_cov_html, True)
        dcov = discover(cli_cov_html)
        self.assertNotIn("content_site", dcov["signals"])
        cov_led = run_audit(cli_cov_html, focus="seo", depth="standard")
        cov_led["checks"] = [dict(c, final=c["provisional"]) for c in cov_led["checks"]]
        self.assertIsNone(build_seo_snapshot(cov_led))


if __name__ == "__main__":
    unittest.main()
