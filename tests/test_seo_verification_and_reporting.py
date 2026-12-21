"""Phase 5 tests: SEO adversarial verification, cross-domain root-cause grouping, conditional snapshot, and paired twins."""
import json
import os
import re
import tempfile
import unittest

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc.dashboard import build_dashboard_payload, render_html
from igc.ledger import record
from igc.report import build_seo_snapshot, dimension_readiness, disposition, render as render_md
from igc.research import record_research
from igc.verify import challenge_list, verify


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-seo-p5-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class SeoVerificationAndGroupingTests(unittest.TestCase):
    def test_cross_domain_root_cause_grouping_and_optional_readiness_isolation(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
            "src/components/Hero.tsx": "export function Hero() { return <img src='/h.jpg' alt='h' />; }\n",
            "next.config.ts": "export default { trailingSlash: true };\n",
        })
        synth = {
            "audit": {
                "id": "seo-p5-1", "target": repo, "git": {"is_git": False}, "focus": "seo",
                "depth": "standard", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit",
            },
            "discovery": {
                "units": [{"path": ".", "kind": "full-stack-app", "languages": {"TypeScript": 3},
                           "technologies": {"fullstack_framework": ["Next.js"]},
                           "seo_profile": {"archetype": "public_content", "rendering_mode": "ssr_ssg", "public_route_templates": 1, "private_route_templates": 0}}],
                "conventions": {},
                "signals": {"content_site": "strong", "ssr_ssg": "strong"},
            },
            "detectors": {},
            "checks": [
                # Group 1: SEO-SD-002 + FE-XSS-001 on same file (cross-dimension)
                {
                    "id": "SEO-SD-002", "title": "JSON-LD escaped", "domain": "content-seo", "category": "seo",
                    "requirement": "conditional", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Escape < as \\u003c", "evidence_required": "JSON-LD script tags",
                    "references": ["https://nextjs.org/docs/app/guides/json-ld"],
                    "findings": [{"id": 1, "file": "src/app/page.tsx", "line": 1, "message": "Unescaped JSON.stringify", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:1", "note": "[high] Unescaped JSON.stringify", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "Unescaped JSON-LD"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-XSS-001", "title": "No unsafe HTML sink", "domain": "frontend", "category": "security",
                    "requirement": "mandatory", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Sanitize dangerouslySetInnerHTML", "evidence_required": "HTML sinks",
                    "references": ["https://cheatsheetseries.owasp.org"],
                    "findings": [{"id": 1, "file": "src/app/page.tsx", "line": 1, "message": "dangerouslySetInnerHTML sink", "confidence": "medium"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:1", "note": "[medium] dangerouslySetInnerHTML", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "medium", "reasoning": "XSS sink"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "medium", "independently_verified": False, "notes": []},
                },
                # Group 2: SEO-MEDIA-001 + FE-PERF-001 on Hero.tsx
                {
                    "id": "SEO-MEDIA-001", "title": "Eager hero image", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Set priority on hero image", "evidence_required": "Hero img attributes",
                    "references": ["https://web.dev/articles/lcp"],
                    "findings": [],
                    "evidence": [{"kind": "file", "ref": "src/components/Hero.tsx:1", "note": "Hero lazy-loaded", "source": "agent"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "Hero image lazy-loaded"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-PERF-001", "title": "Optimize bundles and images", "domain": "frontend", "category": "performance",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Prefer next/image", "evidence_required": "Image tags",
                    "references": ["https://web.dev/articles/vitals"],
                    "findings": [],
                    "evidence": [{"kind": "detector", "ref": "src/components/Hero.tsx:1", "note": "[low] Raw img tag", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "minor", "confidence": "low", "reasoning": "Raw img tag"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "minor", "finding_kind": "improvement", "confidence": "low", "independently_verified": False, "notes": []},
                },
                # Group 3: SEO-CANON-001 + SEO-URL-001 sharing next.config.ts
                {
                    "id": "SEO-CANON-001", "title": "Canonical URLs configured", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Emit normalized canonicals", "evidence_required": "Canonical config",
                    "references": ["https://developers.google.com/search/docs"],
                    "findings": [],
                    "evidence": [{"kind": "file", "ref": "next.config.ts:1", "note": "Canonical slash mismatch", "source": "agent"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "minor", "confidence": "high", "reasoning": "Canonicals omit trailing slash"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "minor", "finding_kind": "improvement", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-URL-001", "title": "Trailing slash aligned", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Align trailingSlash across config & sitemap", "evidence_required": "Config + sitemap",
                    "references": ["https://developers.google.com/search/docs"],
                    "findings": [],
                    "evidence": [{"kind": "detector", "ref": "next.config.ts:1", "note": "[medium] trailingSlash desync", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "minor", "confidence": "high", "reasoning": "trailingSlash true mismatch"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "minor", "finding_kind": "improvement", "confidence": "high", "independently_verified": False, "notes": []},
                },
                # Verified mandatory/recommended SEO pass + several optional checks left unverified/blocked
                {
                    "id": "SEO-CRAWL-001", "title": "Robots policy valid", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Valid robots.txt", "evidence_required": "robots.txt",
                    "references": ["https://developers.google.com/search/docs"],
                    "findings": [],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:1", "note": "Robots verified", "source": "detector:seo"}],
                    "provisional": {"state": "PASS", "confidence": "high", "reasoning": "Valid robots policy"},
                    "verification": None,
                    "final": {"state": "PASS", "severity": None, "finding_kind": None, "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-EEAT-001", "title": "Editorial disclosures", "domain": "content-seo", "category": "seo",
                    "requirement": "optional", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Authorship present", "evidence_required": "Templates",
                    "references": ["https://developers.google.com/search/docs"],
                    "findings": [], "evidence": [],
                    "provisional": {"state": "UNVERIFIED", "reasoning": "Optional skipped"},
                    "verification": None,
                    "final": {"state": "UNVERIFIED", "severity": None, "finding_kind": None, "confidence": None, "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-B-001", "title": "Runtime HTTP probe", "domain": "content-seo", "category": "seo",
                    "requirement": "optional", "evidence_category": "B", "catalog_severity": "minor",
                    "acceptance": "probe seo pass", "evidence_required": "probe seo",
                    "references": ["https://developer.chrome.com/docs/lighthouse/seo/"],
                    "findings": [], "evidence": [],
                    "provisional": {"state": "BLOCKED", "reasoning": "Server not running"},
                    "verification": None,
                    "final": {"state": "BLOCKED", "severity": None, "finding_kind": None, "confidence": None, "independently_verified": False, "notes": []},
                },
            ],
        }
        disp = disposition(synth)
        self.assertEqual(set(disp["absorbed_ids"]), {"FE-XSS-001", "FE-PERF-001", "SEO-URL-001"})
        md = render_md(synth)
        self.assertIn("Root-cause grouping consolidated 6 catalog findings into 3 distinct root causes", md)
        self.assertIn("Related checks (shared root cause): FE-XSS-001", md)
        self.assertIn("Related checks (shared root cause): FE-PERF-001", md)
        self.assertIn("Related checks (shared root cause): SEO-URL-001", md)
        self.assertIn("- Location: `src/app/page.tsx:1`", md)
        self.assertIn("## SEO & Indexability Snapshot", md)
        self.assertNotIn("/100", md)

        payload = build_dashboard_payload(synth)
        self.assertIsNotNone(payload["seo_snapshot"])
        html = render_html(synth)
        self.assertIn("seoSnapshotCard", html)

        # Optional SEO checks left UNVERIFIED/BLOCKED do not downgrade verified Part A SEO readiness
        synth_clean_seo = {
            "checks": [
                {
                    "id": "SEO-CRAWL-001", "domain": "content-seo", "category": "seo", "requirement": "recommended",
                    "evidence_category": "A", "final": {"state": "PASS", "severity": None, "finding_kind": None},
                },
                {
                    "id": "SEO-EEAT-001", "domain": "content-seo", "category": "seo", "requirement": "optional",
                    "evidence_category": "A", "final": {"state": "UNVERIFIED", "severity": None, "finding_kind": None},
                },
                {
                    "id": "SEO-B-001", "domain": "content-seo", "category": "seo", "requirement": "optional",
                    "evidence_category": "B", "final": {"state": "BLOCKED", "severity": None, "finding_kind": None},
                },
                {
                    "id": "SEO-B-002", "domain": "content-seo", "category": "seo", "requirement": "optional",
                    "evidence_category": "B", "final": {"state": "BLOCKED", "severity": None, "finding_kind": None},
                },
            ]
        }
        seo_row = dimension_readiness(synth_clean_seo)[0]
        self.assertEqual(seo_row["status"], "Strong (Part A)")

    def test_snapshot_omitted_on_non_seo_and_private_noindex_apps(self):
        express_led = helpers.audit(helpers.materialize("backend-express-payments"))
        verify(express_led["_path"], out_dir=os.path.dirname(express_led["_path"]))
        verified_exp = helpers.load(express_led["_path"])
        self.assertIsNone(build_seo_snapshot(verified_exp))
        self.assertNotIn("## SEO & Indexability Snapshot", render_md(verified_exp))

        priv_repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": "export const metadata = { title: 'Internal', robots: { index: false, follow: false } }; export default function L({children}: any) { return <html><body>{children}</body></html>; }\n",
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        priv_led = helpers.audit(priv_repo)
        verify(priv_led["_path"], out_dir=os.path.dirname(priv_led["_path"]))
        verified_priv = helpers.load(priv_led["_path"])
        self.assertIsNone(build_seo_snapshot(verified_priv))
        self.assertNotIn("## SEO & Indexability Snapshot", render_md(verified_priv))

    def test_adversarial_questions_part_b_strictness_and_paired_nextjs_twins(self):
        clean_twin = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "next.config.ts": "export default { trailingSlash: false };\n",
            "src/app/layout.tsx": (
                "export const metadata = {\n"
                "  metadataBase: new URL('https://clean.test'),\n"
                "  title: { template: '%s | Clean', default: 'Clean' },\n"
                "  description: 'Clean SSR site',\n"
                "  openGraph: { title: 'Clean', images: ['/og.png'] }\n"
                "};\n"
                "export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": (
                "export const metadata = { title: 'Home', description: 'Home desc', alternates: { canonical: 'https://clean.test' } };\n"
                "export default function Home() { return <main><h1>Clean Home</h1><img src='/hero.jpg' alt='hero' /></main>; }\n"
            ),
            "src/app/robots.ts": "export default function robots() { return { rules: { userAgent: '*', allow: '/' }, sitemap: 'https://clean.test/sitemap.xml' }; }\n",
            "src/app/sitemap.ts": "export const revalidate = 3600;\nexport default function sitemap() { return [{ url: 'https://clean.test', lastModified: '2026-01-01' }]; }\n",
        })
        clean_led = helpers.audit(clean_twin, "--focus", "seo")["_path"]
        # Part B SEO check CANNOT pass with repository file evidence
        record(
            clean_led,
            "SEO-B-001",
            state="PASS",
            reasoning="Assumed working from source files.",
            evidence_specs=["src/app/robots.ts:1::static robots file"],
        )
        v_clean = verify(clean_led, out_dir=os.path.dirname(clean_led))
        b1 = next(c for c in v_clean["checks"] if c["id"] == "SEO-B-001")
        self.assertEqual(b1["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("requires evidence of kind ['command', 'runtime']" in n for n in b1["final"]["notes"]))

        # Buggy Next.js SSR twin triggers exact defects, challenge questions, and preserves research leads
        buggy_twin = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/layout.tsx": (
                "const u = process.env.SITE_URL || 'http://localhost:3000';\n"
                "export const metadata = { metadataBase: new URL(u), title: 'Untitled' };\n"
                "export default function L({children}: any) { return <html><body>{children}</body></html>; }\n"
            ),
            "src/app/page.tsx": "export default function P({d}: any) { return <main><img className='hero' loading='lazy' src='/h.jpg' alt='h' /><script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(d) }} /></main>; }\n",
            "src/app/blog/[slug]/loading.tsx": "export default function L() { return <div />; }\n",
            "src/app/blog/[slug]/page.tsx": "import { notFound } from 'next/navigation';\nexport default function Post() { notFound(); return <main />; }\n",
            "src/app/robots.ts": "export default function robots() { return { rules: [{ userAgent: '*', disallow: '/' }] }; }\n",
            "src/app/sitemap.ts": "export default async function sitemap() { return [{ url: 'https://buggy.test/', lastModified: new Date() }]; }\n",
        })
        record_research(
            buggy_twin,
            component="cms-cache-layer",
            topic="ISR Preview Token Leak Hypothesis",
            questions=["Does draft webhook leave preview cookie active?"],
            sources=[{"url": "https://nextjs.org/docs/app/guides/draft-mode", "title": "Next.js Draft Mode"}],
            findings="Requires manual verification of webhook cookie expiry.",
            applicability="Custom CMS preview endpoint.",
            out_of_catalog=True,
            umbrella_check="CONTENT-001",
            unresolved_questions=["Confirm cookie maxAge in staging"],
            project_evidence=["src/app/layout.tsx:1::Base URL fallback"],
            risk_summary="Unverified lead around preview cookie TTL.",
        )
        buggy_led = helpers.audit(buggy_twin, "--focus", "seo")["_path"]
        v_buggy = verify(buggy_led, out_dir=os.path.dirname(buggy_led))
        ch = helpers.read(os.path.join(os.path.dirname(buggy_led), "challenge.md"))
        self.assertIn("E-E-A-T is not an isolated ranking score", ch)
        self.assertIn("X-Robots-Tag: noindex", ch)
        buggy_states = {c["id"]: c["final"]["state"] for c in v_buggy["checks"]}
        for cid in ("SEO-CRAWL-001", "SEO-CRAWL-002", "SEO-INDEX-001", "SEO-INDEX-002", "SEO-MEDIA-001", "SEO-SD-002"):
            self.assertEqual(buggy_states[cid], "ISSUE FOUND", cid)
        self.assertEqual(buggy_states["SEO-B-001"], "BLOCKED")
        self.assertEqual(buggy_states["SEO-B-002"], "BLOCKED")

        report_text = render_md(v_buggy)
        self.assertIn("## SEO & Indexability Snapshot", report_text)
        self.assertIn("Unverified Research Lead", report_text)
        self.assertIn("ISR Preview Token Leak Hypothesis", report_text)
        self.assertIn("BLOCKED", report_text)
        self.assertNotIn("TEST-003", report_text)

    def test_reporting_remediation_grouping_parity_and_coverage_errors(self):
        from unittest.mock import patch

        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/page.tsx": "export default function P() { return <main />; }\n",
        })
        record_research(
            repo,
            component="custom-cms",
            topic="Custom Preview Lead",
            questions=["Check preview cache"],
            sources=[{"url": "https://nextjs.org/docs", "title": "Next.js Docs"}],
            findings="Out-of-catalog cache observation.",
            applicability="Custom preview handler.",
            finding_status="verified-applicable",
            out_of_catalog=True,
            umbrella_check="CONTENT-001",
            project_evidence=["src/app/page.tsx:1::page"],
        )

        # Unrelated XSS on line 42 MUST NOT be absorbed under JSON-LD finding on line 10
        distinct_lines_ledger = {
            "audit": {"id": "p5-remed-1", "target": repo, "git": {"is_git": False}, "focus": "seo", "depth": "standard", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit"},
            "discovery": {"units": [{"path": ".", "kind": "full-stack-app", "languages": {"TypeScript": 2}, "technologies": {}, "seo_profile": {"archetype": "public_content", "rendering_mode": "ssr_ssg", "public_route_templates": 1, "private_route_templates": 0}}], "conventions": {}, "signals": {"content_site": {"strength": "strong"}}},
            "detectors": {},
            "verification_log": [],
            "checks": [
                {
                    "id": "SEO-SD-002", "title": "JSON-LD escaping", "domain": "content-seo", "category": "seo",
                    "requirement": "conditional", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Escape <", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 10, "message": "Unescaped JSON-LD", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:10", "note": "[high] Unescaped JSON-LD", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "JSON-LD breakout"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-XSS-001", "title": "No unsafe innerHTML XSS", "domain": "frontend", "category": "security",
                    "requirement": "mandatory", "evidence_category": "A", "catalog_severity": "blocker",
                    "acceptance": "Sanitize HTML", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 42, "message": "Unsanitized user comment innerHTML", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:42", "note": "[high] Comment HTML injection", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker", "confidence": "high", "reasoning": "XSS sink on line 42"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "blocker", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-CRAWL-001", "title": "Robots policy", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Valid robots", "evidence_required": "robots.txt", "references": [],
                    "findings": [], "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:1", "note": "Valid", "source": "detector:seo"}],
                    "provisional": {"state": "PASS", "confidence": "high", "reasoning": "Robots ok"},
                    "verification": None,
                    "final": {"state": "PASS", "severity": None, "finding_kind": None, "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-B-001", "title": "Runtime probe", "domain": "content-seo", "category": "seo",
                    "requirement": "optional", "evidence_category": "B", "catalog_severity": "minor",
                    "acceptance": "probe seo", "evidence_required": "probe seo", "references": [],
                    "findings": [], "evidence": [],
                    "provisional": {"state": "BLOCKED", "reasoning": "No server"},
                    "verification": None,
                    "final": {"state": "BLOCKED", "severity": None, "finding_kind": None, "confidence": None, "independently_verified": False, "notes": []},
                },
            ],
        }
        disp_distinct = disposition(distinct_lines_ledger)
        self.assertEqual(disp_distinct["absorbed_ids"], [])
        md_distinct = render_md(distinct_lines_ledger)
        self.assertIn("### [BLOCKER] FE-XSS-001", md_distinct)
        self.assertIn("### [MAJOR] SEO-SD-002", md_distinct)

        # HTML payload parity: dimensions, absorbed_ids, grouped_children, research lead badge, and visible coverage failure
        payload = build_dashboard_payload(distinct_lines_ledger)
        self.assertTrue(any(d["dimension"] == "SEO & Discoverability" and d["status"] == "High-Impact Issues" for d in payload["dimensions"]))
        html = render_html(distinct_lines_ledger)
        self.assertIn("Applicable Lead (Unconfirmed in Ledger)", html)
        self.assertNotIn('<span class="badge badge-pass">Verified</span>', html)
        self.assertIn("High-Impact Issues", html)

        with patch("igc.coverage.analyze_coverage", side_effect=RuntimeError("corrupt schema in test")):
            md_err = render_md(distinct_lines_ledger)
            self.assertIn("Coverage analysis failed", md_err)
            payload_err = build_dashboard_payload(distinct_lines_ledger)
            self.assertIn("corrupt schema in test", payload_err["coverage"]["error"])

    def test_snapshot_scoping_probe_propagation_same_line_sink_and_html_parity(self):
        import shutil
        from igc.audit import run_audit
        from igc.probe import record_probe

        # 1. CLI repo with manual HTML omits SEO & Indexability Snapshot in both Markdown and HTML
        cli_repo = _mkrepo({
            "pyproject.toml": "[project]\nname='cli-app'\n",
            "cli.py": "print('ok')\n",
            ".igotchu/Igotchu-Manual.html": "<html><head><title>Manual</title></head><body><h1>Manual</h1></body></html>\n",
            "docs/manual.html": "<html><head><title>Manual</title></head><body><h1>Manual</h1></body></html>\n",
        })
        self.addCleanup(shutil.rmtree, cli_repo, True)
        cli_led = run_audit(cli_repo, focus="seo", depth="standard")
        cli_out = tempfile.mkdtemp(prefix="igc-cli-snap-")
        self.addCleanup(shutil.rmtree, cli_out, True)
        cli_led_p = os.path.join(cli_out, "ledger.json")
        with open(cli_led_p, "w", encoding="utf-8") as fh:
            json.dump(cli_led, fh)
        cli_verified = verify(cli_led_p, out_dir=cli_out)
        self.assertIsNone(build_seo_snapshot(cli_verified))
        self.assertNotIn("## SEO & Indexability Snapshot", render_md(cli_verified))
        self.assertIsNone(build_dashboard_payload(cli_verified)["seo_snapshot"])

        # Pure static HTML site preserves snapshot in both Markdown and HTML
        html_repo = _mkrepo({
            "index.html": '<!doctype html><html><head><title>Static Home</title><meta name="description" content="Public static site"></head><body><main><h1>Home</h1></main></body></html>\n',
            "about.html": '<!doctype html><html><head><title>About</title><meta name="description" content="About page"></head><body><main><h1>About</h1></main></body></html>\n',
            "robots.txt": "User-agent: *\nAllow: /\n",
        })
        self.addCleanup(shutil.rmtree, html_repo, True)
        html_led = helpers.audit(html_repo, "--focus", "seo")["_path"]
        html_out = os.path.dirname(html_led)
        self.addCleanup(shutil.rmtree, html_out, True)
        html_verified = verify(html_led, out_dir=html_out)
        self.assertIn("## SEO & Indexability Snapshot", render_md(html_verified))
        snap_payload = build_dashboard_payload(html_verified)["seo_snapshot"]
        self.assertIsNotNone(snap_payload)
        self.assertEqual(snap_payload["archetype"], "public_content")
        self.assertIn("SEO &amp; Indexability Snapshot", render_html(html_verified)) if "SEO &amp;" in render_html(html_verified) else self.assertIn("SEO & Indexability Snapshot", render_html(html_verified))

        # 2. Real probe_seo warnings, failed paths, and streaming soft-200 reach Markdown Unverified requirements
        probe_led_p = helpers.audit(html_repo, "--focus", "seo")["_path"]
        probe_out = os.path.dirname(probe_led_p)
        self.addCleanup(shutil.rmtree, probe_out, True)
        record_probe(
            probe_led_p,
            check_id="SEO-B-001",
            result={
                "probe": "seo",
                "state": "UNVERIFIED",
                "base_url": "https://static.test",
                "at": "2026-12-19T00:00:00Z",
                "failed_paths": ["/slow"],
                "issues": [],
                "warnings": ["External sitemap host skipped"],
                "canary_404": {"verdict": "streaming_soft_200_noindex"},
                "results": [{"path": "/__igotchu_404_canary__", "verdict": "streaming_soft_200_noindex"}],
                "note": "Stdlib HTTP/raw-HTML probe only.",
            },
        )
        probe_v = verify(probe_led_p, out_dir=probe_out)
        probe_md = render_md(probe_v)
        self.assertIn("/slow", probe_md)
        self.assertIn("External sitemap host skipped", probe_md)
        self.assertIn("streaming_soft_200_noindex", probe_md)

        # 3. Same-line line-10 XSS (comment innerHTML) must NOT be absorbed into SEO-SD-002
        same_line_ledger = {
            "audit": {"id": "p5-sameline", "target": html_repo, "git": {"is_git": False}, "focus": "all", "depth": "standard", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit"},
            "discovery": {"units": [], "conventions": {}, "signals": {"content_site": {"strength": "strong"}}},
            "detectors": {},
            "verification_log": [],
            "checks": [
                {
                    "id": "SEO-SD-002", "title": "JSON-LD escaping", "domain": "content-seo", "category": "seo",
                    "requirement": "conditional", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Escape <", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 10, "message": "JSON-LD dangerouslySetInnerHTML without escaping", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:10", "note": "application/ld+json JSON.stringify", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "JSON-LD breakout"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-XSS-001", "title": "Comment HTML XSS", "domain": "frontend", "category": "security",
                    "requirement": "mandatory", "evidence_category": "A", "catalog_severity": "blocker",
                    "acceptance": "Sanitize comment HTML", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 10, "message": "Unsanitized comment innerHTML", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:10", "note": "User comment rendered directly via dangerouslySetInnerHTML", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker", "confidence": "high", "reasoning": "Comment XSS on line 10"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "blocker", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-AI-001", "title": "AI snippet directive", "domain": "content-seo", "category": "seo",
                    "requirement": "optional", "evidence_category": "A", "catalog_severity": "info",
                    "acceptance": "Avoid accidental nosnippet", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 2, "message": "nosnippet notice", "confidence": "low"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:2", "note": "nosnippet header", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "info", "confidence": "low", "reasoning": "Optional notice"},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "info", "finding_kind": "improvement", "confidence": "low", "independently_verified": False, "notes": []},
                },
            ],
        }
        disp_same = disposition(same_line_ledger)
        self.assertEqual(disp_same["absorbed_ids"], [])
        payload_same = build_dashboard_payload(same_line_ledger)
        ai_row = next(c for c in payload_same["checks"] if c["id"] == "SEO-AI-001")
        self.assertEqual(ai_row["classification"], "optional")
        html_out_txt = render_html(same_line_ledger)
        self.assertIn("getAbsorbedSet()", html_out_txt)
        self.assertIn('return "optional"', html_out_txt)

    def test_accepted_risk_dismissed_dashboard_unverified_notes_and_dimension_order_parity(self):
        import re as _re
        import shutil
        from igc.catalog import DIMENSION_ORDER

        repo_dir = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "src/app/page.tsx": "export default function P({d}: any) {\n  const inner = '<img/>'; return <main><script type='application/ld+json' dangerouslySetInnerHTML={{ __html: JSON.stringify(d) }} /><div dangerouslySetInnerHTML={{ __html: inner }} /></main>;\n}\n",
            "src/app/real.tsx": "export function Real() { return <div />; }\n",
        })
        self.addCleanup(shutil.rmtree, repo_dir, True)
        led = {
            "audit": {"id": "parity-1", "target": repo_dir, "git": {"is_git": False}, "focus": "all", "depth": "standard", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit"},
            "discovery": {"units": [{"path": ".", "name": "site", "kind": "full-stack-app", "languages": {"TypeScript": 2}, "technologies": {}, "seo_profile": {"unit_role": "public_web", "public_seo_eligible": True, "archetype": "public_content", "rendering_mode": "ssr_ssg", "public_route_templates": 1, "private_route_templates": 0}}], "conventions": {}, "signals": {"content_site": {"strength": "strong"}}},
            "detectors": {},
            "verification_log": [],
            "checks": [
                {
                    "id": "SEO-SD-002", "title": "JSON-LD escaping", "domain": "content-seo", "category": "seo",
                    "requirement": "conditional", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Escape <", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 2, "message": "Unescaped ld+json", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:2", "note": "application/ld+json", "source": "detector:seo"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high", "reasoning": "JSON-LD"},
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-XSS-001", "title": "HTML injection XSS", "domain": "frontend", "category": "security",
                    "requirement": "mandatory", "evidence_category": "A", "catalog_severity": "blocker",
                    "acceptance": "Sanitize HTML", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/page.tsx", "line": 2, "message": "Same line DOM sink", "confidence": "high"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/page.tsx:2", "note": "Raw HTML sink", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker", "confidence": "high", "reasoning": "DOM XSS"},
                    "final": {"state": "ISSUE FOUND", "severity": "blocker", "finding_kind": "issue", "confidence": "high", "independently_verified": False, "notes": []},
                },
                {
                    "id": "FE-PERF-001", "title": "Accepted perf trade-off", "domain": "frontend", "category": "performance",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "major",
                    "acceptance": "Shrink img", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/real.tsx", "line": 1, "message": "Hero size accepted", "confidence": "medium"}],
                    "evidence": [{"kind": "detector", "ref": "src/app/real.tsx:1", "note": "[medium] Hero size accepted", "source": "detector:frontend"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "medium", "reasoning": "Hero image large"},
                    "accepted_risk": {"check_id": "FE-PERF-001", "reason": "Scheduled Q2", "accepted_by": "lead", "expires": "2099-01-01", "effective": True},
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "medium", "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-CRAWL-001", "title": "Robots present", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                    "acceptance": "Robots ok", "evidence_required": "Code", "references": [],
                    "findings": [{"file": "src/app/dismissed.tsx", "line": 9, "message": "False positive", "confidence": "medium", "dismissed": {"reason": "Not robots", "by": "verifier", "at": "2026-01-01"}}],
                    "evidence": [
                        {"kind": "detector", "ref": "src/app/dismissed.tsx:9", "note": "[medium] False positive", "source": "detector:seo", "dismissed": {"reason": "Not robots", "by": "verifier", "at": "2026-01-01"}},
                        {"kind": "file", "ref": "src/app/real.tsx:1", "note": "Verified valid robots", "source": "verifier"},
                    ],
                    "provisional": {"state": "PASS", "reasoning": "Verified robots"},
                    "final": {"state": "PASS", "severity": None, "finding_kind": None, "confidence": "high", "independently_verified": True, "notes": []},
                },
                {
                    "id": "SEO-B-001", "title": "Live HTTP probe", "domain": "content-seo", "category": "seo",
                    "requirement": "recommended", "evidence_category": "B", "catalog_severity": "major",
                    "acceptance": "Probe passes", "evidence_required": "Runtime", "references": [],
                    "findings": [],
                    "evidence": [{"kind": "runtime", "ref": "http://127.0.0.1:9999", "note": "Failed paths: /slow | canary: streaming_soft_200_noindex", "source": "runtime"}],
                    "provisional": {"state": "UNVERIFIED", "reasoning": "Failed paths: /slow. Canary: streaming_soft_200_noindex."},
                    "final": {"state": "UNVERIFIED", "severity": None, "finding_kind": None, "confidence": None, "independently_verified": False, "notes": ["stale-commit: HEAD moved"]},
                },
            ],
        }
        disp = disposition(led)
        self.assertEqual(disp["absorbed_ids"], [])
        self.assertEqual(len(disp["blockers"]), 1)
        self.assertEqual(len(disp["majors"]), 1)
        self.assertEqual(len(disp["accepted_risks"]), 1)

        md = render_md(led)
        m_conf = _re.search(r"## Confirmed issues \((\d+)\)", md)
        self.assertIsNotNone(m_conf)
        self.assertEqual(int(m_conf.group(1)), 2)
        self.assertIn("## Accepted Risks (1)", md)
        self.assertIn("stale-commit: HEAD moved", md)
        self.assertIn("/slow", md)

        payload = build_dashboard_payload(led)
        self.assertEqual(payload["dimension_order"], list(DIMENSION_ORDER))
        self.assertEqual(payload["disposition"]["accepted_count"], 1)
        perf_dim = next(d for d in payload["dimensions"] if d["dimension"] == "Architecture, Scalability & Performance")
        self.assertEqual(perf_dim["status"], "Accepted Risk")
        self.assertEqual(perf_dim["high_impact"], 0)
        crawl_row = next(c for c in payload["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertEqual(crawl_row["file"], "src/app/real.tsx")
        self.assertEqual(len(crawl_row["evidence"]), 1)
        b1_row = next(c for c in payload["checks"] if c["id"] == "SEO-B-001")
        self.assertIn("stale-commit: HEAD moved", b1_row["practical_impact"])
        self.assertIn("/slow", b1_row["practical_impact"])
        self.assertIn("streaming_soft_200_noindex", b1_row["practical_impact"])

    def test_root_dismissal_and_verification_reasoning_precedence(self):
        import json
        import shutil
        from igc.dashboard import build_dashboard_payload
        from igc.export import to_sarif
        from igc.ledger import record
        from igc.report import render as render_md
        from igc.verify import verify

        repo = tempfile.mkdtemp(prefix="igc-root-dism-")
        out = tempfile.mkdtemp(prefix="igc-root-out-")
        self.addCleanup(shutil.rmtree, repo, True)
        self.addCleanup(shutil.rmtree, out, True)
        os.makedirs(os.path.join(repo, "src", "app"), exist_ok=True)
        with open(os.path.join(repo, "package.json"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}))
        with open(os.path.join(repo, "src", "app", "layout.tsx"), "w", encoding="utf-8") as fh:
            fh.write("export const metadata = { metadataBase: new URL('https://d.test') }; export default function L({children}: any) { return <html lang='en'><body>{children}</body></html>; }\n")
        with open(os.path.join(repo, "src", "app", "page.tsx"), "w", encoding="utf-8") as fh:
            fh.write("export const metadata = { title: 'Home', description: 'Desc' }; export default function P() { return <main><h1>Home</h1></main>; }\n")

        from igc.audit import run_audit
        run_audit(repo, focus="seo", depth="standard", out_dir=out)
        lp = os.path.join(out, "ledger.json")
        # Dismiss (repository root) finding for SEO-CRAWL-001
        record(
            lp,
            "SEO-CRAWL-001",
            state="ISSUE",
            reasoning="Robots managed at edge CDN",
            evidence_kind="file",
            evidence_specs=["src/app/layout.tsx:1::edge manages robots"],
            severity="minor",
            confidence="low",
            dismiss=["1::Served by CDN edge worker"],
        )
        # Override SEO-B-001 to UNVERIFIED with fresh verification reasoning
        record(
            lp,
            "SEO-B-001",
            state="PASS",
            reasoning="Initial optimistic assumption before live probe",
            evidence_kind="runtime",
            evidence_specs=["http://127.0.0.1:3000::probe seo (UNVERIFIED) - /pricing timed out"],
            by="agent",
        )
        record(
            lp,
            "SEO-B-001",
            state="UNVERIFIED",
            reasoning="Verifier re-tested live server and /pricing timed out",
            evidence_kind="runtime",
            evidence_specs=["http://127.0.0.1:3000::timeout on /pricing"],
            by="verifier",
            verify=True,
        )
        vled = verify(lp, out_dir=out)
        md = render_md(vled)
        payload = build_dashboard_payload(vled)
        sarif = to_sarif(vled)

        crawl_html = next(c for c in payload["checks"] if c["id"] == "SEO-CRAWL-001")
        self.assertFalse(any("No robots.txt" in (e.get("note") or "") for e in crawl_html["evidence"]))
        self.assertNotIn("No robots.txt or robots generator found", md.split("SEO-CRAWL-001", 1)[-1][:900])
        self.assertFalse(any(r["ruleId"] == "SEO-CRAWL-001" and "No robots.txt" in r["message"]["text"] for r in sarif["runs"][0]["results"]))

        b1_html = next(c for c in payload["checks"] if c["id"] == "SEO-B-001")
        self.assertIn("Verifier re-tested live server", b1_html["practical_impact"])
        self.assertNotIn("Initial optimistic assumption", b1_html["practical_impact"])
        self.assertIn("Verifier re-tested live server", md)
        self.assertNotIn("Initial optimistic assumption", md)


if __name__ == "__main__":
    unittest.main()
