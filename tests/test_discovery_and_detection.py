"""Representative projects: discovery identifies the real stack, relevant checks fire,
irrelevant domains are not applied, and misleading indicators do not produce passes."""
import unittest

from helpers import audit, check, materialize, prov

from igc.discover import discover


class Discovery(unittest.TestCase):
    def test_backend_express(self):
        d = discover(materialize("backend-express-payments"))
        u = d["units"][0]
        self.assertEqual(u["kind"], "backend-service")
        self.assertIn("Express", [t["label"] for t in u["technologies"]["backend_framework"]])
        for s in ("http_server", "payments", "database", "migrations", "webhooks", "jwt"):
            self.assertEqual(d["signals"][s]["strength"], "strong", s)

    def test_python_extras_parsed(self):
        d = discover(materialize("backend-fastapi-clean"))
        labels = {t["label"] for ts in d["units"][0]["technologies"].values() for t in ts}
        self.assertTrue({"FastAPI", "SQLAlchemy", "structlog", "Sentry", "SlowAPI", "pytest", "requests"} <= labels, labels)
        self.assertEqual(d["units"][0]["name"], "notes-api")
        self.assertEqual(d["signals"]["auth"]["strength"], "strong")

    def test_monorepo_units_and_conflicts(self):
        d = discover(materialize("monorepo"))
        self.assertTrue(d["monorepo"]["is_monorepo"])
        paths = {u["path"]: u["kind"] for u in d["units"]}
        self.assertIn("apps/web", paths)
        self.assertIn("services/api", paths)
        self.assertEqual(paths["services/api"], "backend-service")
        self.assertIn("packages/shared", paths)
        cats = {(c["unit"], c["category"]) for c in d["conventions"]["library_conflicts"]}
        self.assertIn(("services/api", "http_client"), cats)
        web = next(u for u in d["units"] if u["path"] == "apps/web")
        self.assertEqual(next(t for t in web["technologies"]["fullstack_framework"])["strength"], "strong")

    def test_misleading_declared_only(self):
        d = discover(materialize("misleading-indicators"))
        self.assertEqual(d["signals"]["payments"]["strength"], "weak")
        self.assertEqual(d["signals"]["llm"]["strength"], "weak")

    def test_react_native_is_not_web(self):
        d = discover(materialize("mobile-rn"))
        self.assertIn("mobile", d["signals"])
        self.assertNotIn("frontend_web", d["signals"])

    def test_static_site(self):
        d = discover(materialize("static-site"))
        self.assertEqual(d["signals"]["content_site"]["strength"], "strong")
        for s in ("http_server", "database", "payments", "auth"):
            self.assertNotIn(s, d["signals"])


class Detection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pay = audit(materialize("backend-express-payments"))
        cls.clean = audit(materialize("backend-fastapi-clean"))

    def test_payment_risks_found(self):
        for cid in ("PAY-AMOUNT-001", "PAY-IDEMP-001", "BE-WEBHOOK-001", "SEC-INJ-001", "SEC-SECRETS-001", "DATA-MIG-001",
                    "DATA-SCHEMA-002", "BE-AUTHZ-002", "OPS-LOG-002", "UNI-ERR-001", "SC-DEP-001"):
            self.assertEqual(prov(self.pay, cid), "ISSUE FOUND", cid)
        self.assertEqual(check(self.pay, "BE-WEBHOOK-001")["provisional"]["severity"], "blocker")

    def test_idor_candidates_queued(self):
        c = check(self.pay, "BE-AUTHZ-001")
        self.assertTrue(c["needs_review"])
        self.assertEqual(c["provisional"]["state"], "UNVERIFIED")

    def test_webhook_route_not_reported_as_missing_auth(self):
        msgs = [f["message"] for f in check(self.pay, "BE-AUTH-001")["findings"]]
        self.assertFalse(any("/stripe" in m for m in msgs), msgs)
        self.assertTrue(any("/admin/users/:id" in m for m in msgs))

    def test_secret_values_never_in_ledger(self):
        import json
        blob = json.dumps(self.pay)
        self.assertNotIn("51HxQ2eZvKYlo2C8a9b7c6d5e", blob)
        self.assertNotIn("Z7QW3RTYU8IOPLKJ", blob)

    def test_clean_project_has_no_confident_issues(self):
        confident = [c["id"] for c in self.clean["checks"] if c["provisional"]["state"] == "ISSUE FOUND" and c["provisional"]["confidence"] != "low"]
        self.assertEqual(confident, [])
        for cid in ("SEC-SECRETS-001", "SC-DEP-001", "INF-CTR-001", "SC-CI-001", "TEST-001", "OPS-ENV-001", "BE-HEALTH-001"):
            self.assertEqual(prov(self.clean, cid), "PASS", cid)

    def test_alembic_downgrade_not_flagged(self):
        self.assertNotEqual(prov(self.clean, "DATA-MIG-001"), "ISSUE FOUND")

    def test_irrelevant_domains_not_applied(self):
        for cid in ("PAY-IDEMP-001", "MOB-SEC-001", "AI-PI-001", "INF-TF-001", "INF-K8S-001"):
            self.assertEqual(prov(self.clean, cid), "NOT APPLICABLE", cid)
            self.assertTrue(check(self.clean, cid)["evidence"], f"{cid} N/A without evidence")


class OtherDomains(unittest.TestCase):
    def test_frontend(self):
        l = audit(materialize("frontend-react-vite"))
        for cid in ("FE-XSS-001", "FE-SEC-001", "FE-A11Y-001", "FE-A11Y-002", "FE-A11Y-003", "SEC-SECRETS-004", "UNI-TYPE-001"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)
        self.assertEqual(prov(l, "BE-AUTH-001"), "NOT APPLICABLE")

    def test_fullstack(self):
        l = audit(materialize("fullstack-nextjs-prisma"))
        for cid in ("BE-AUTH-001", "FS-AUTH-001", "DATA-MIG-001", "DATA-SCHEMA-002"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)
        msgs = " ".join(f["message"] for f in check(l, "BE-AUTH-001")["findings"])
        self.assertIn("DELETE", msgs)
        self.assertNotIn("/api/health", msgs)
        # index on a table created in the same migration is not flagged
        files = [f["file"] for f in check(l, "DATA-MIG-002")["findings"]]
        self.assertFalse(any("20240101_init" in f for f in files), files)

    def test_ai(self):
        l = audit(materialize("ai-rag-python"))
        for cid in ("AI-PI-001", "AI-OUT-001", "AI-COST-001", "AI-EVAL-001", "BE-TIMEOUT-001"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)
        self.assertTrue(check(l, "AI-RAG-001")["needs_review"])

    def test_data_pipeline(self):
        l = audit(materialize("data-pipeline"))
        self.assertTrue(check(l, "DATA-PIPE-001")["needs_review"])
        self.assertTrue(any(e["note"].startswith("Data quality tests") for e in check(l, "DATA-PIPE-002")["evidence"]))

    def test_infra(self):
        l = audit(materialize("infra-terraform-k8s"))
        for cid in ("INF-CTR-001", "INF-CTR-002", "INF-CTR-003", "INF-CTR-004", "INF-K8S-001", "INF-K8S-002", "INF-K8S-003",
                    "INF-TF-001", "INF-TF-002", "INF-IAM-001", "SC-CI-001", "SC-CI-002", "SC-CI-003", "SC-CI-004"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)
        ingress = check(l, "INF-TF-001")["findings"]
        self.assertEqual(len(ingress), 1, "port 443 open to the world is not a finding")

    def test_mobile(self):
        l = audit(materialize("mobile-rn"))
        for cid in ("MOB-SEC-001", "MOB-NET-001"):
            self.assertEqual(prov(l, cid), "ISSUE FOUND", cid)
        self.assertEqual(prov(l, "FE-SEC-001"), "NOT APPLICABLE")

    def test_static_site_genuinely_inapplicable(self):
        l = audit(materialize("static-site"))
        for cid in ("BE-AUTH-001", "PAY-IDEMP-001", "DATA-MIG-001", "FE-ERR-001", "TEST-005"):
            self.assertEqual(prov(l, cid), "NOT APPLICABLE", cid)
        for cid in ("SEO-CRAWL-001", "SEO-CRAWL-002", "FE-A11Y-001", "FE-A11Y-002"):
            self.assertEqual(prov(l, cid), "PASS", cid)

    def test_misleading_indicators_never_pass(self):
        l = audit(materialize("misleading-indicators"))
        for cid in ("PAY-SEC-001", "PAY-IDEMP-001", "AI-EVAL-001", "AI-COST-001"):
            c = check(l, cid)
            self.assertEqual(c["applicability"]["status"], "uncertain", cid)
            self.assertEqual(c["provisional"]["state"], "UNVERIFIED", cid)
        hdr = check(l, "SEC-HDR-001")
        self.assertEqual(hdr["provisional"]["state"], "ISSUE FOUND")
        self.assertIn("never applied", hdr["findings"][0]["message"])

    def test_monorepo_global_auth_middleware(self):
        l = audit(materialize("monorepo"))
        self.assertNotEqual(prov(l, "BE-AUTH-001"), "ISSUE FOUND")
        self.assertEqual(prov(l, "TEST-001"), "ISSUE FOUND")

    def test_malformed_subunit_package_json(self):
        import tempfile
        from pathlib import Path
        from igc.discover import discover

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "root", "private": true}', encoding="utf-8")
            sub = root / "templates" / "web"
            sub.mkdir(parents=True)
            (sub / "package.json").write_text('{"name": "{{ cookiecutter.slug }}", "version": "0.1.0",}', encoding="utf-8")
            d = discover(str(root))
            self.assertGreaterEqual(len(d["units"]), 2)

    def test_async_blocking_and_sync_framework_applicability(self):
        import tempfile
        from pathlib import Path

        # FastAPI async def calling requests.get (including import aliases) triggers BE-ASYNC-001
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("fastapi==0.115.0\nrequests==2.32.0\n", encoding="utf-8")
            (root / "app.py").write_text(
                "import asyncio\nimport requests as req\nimport time as t\nfrom time import sleep\n"
                "from fastapi import FastAPI\napp = FastAPI()\n"
                "@app.get('/items')\nasync def get_items():\n"
                "    t.sleep(1)\n    sleep(1)\n"
                "    return req.get('https://api.example.com', timeout=5).json()\n"
                "@app.get('/ok')\nasync def offloaded():\n"
                "    def _sync(): return req.get('https://api.example.com', timeout=5).json()\n"
                "    return await asyncio.to_thread(_sync)\n",
                encoding="utf-8",
            )
            l = audit(str(root))
            self.assertEqual(prov(l, "BE-ASYNC-001"), "ISSUE FOUND")
            self.assertEqual(len(check(l, "BE-ASYNC-001")["findings"]), 3)
            self.assertEqual(check(l, "BE-CACHE-002")["provisional"]["state"], "NOT APPLICABLE")

        # Pure synchronous Flask app without async handlers marks BE-ASYNC-001 N/A
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("flask==3.0.0\nrequests==2.32.0\n", encoding="utf-8")
            (root / "app.py").write_text(
                "import requests\nfrom flask import Flask\napp = Flask(__name__)\n"
                "@app.get('/items')\ndef get_items():\n    return requests.get('https://api.example.com', timeout=5).json()\n",
                encoding="utf-8",
            )
            l = audit(str(root))
            self.assertEqual(prov(l, "BE-ASYNC-001"), "NOT APPLICABLE")

    def test_frontend_viewport_and_oversized_asset_detection(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "ui", "dependencies": {"react": "^18.0.0"}}', encoding="utf-8")
            (root / "index.html").write_text(
                '<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no"></head><body></body></html>',
                encoding="utf-8",
            )
            pub = root / "public"
            pub.mkdir()
            (pub / "hero.png").write_bytes(b"0" * (600 * 1024))
            l = audit(str(root))
            self.assertEqual(prov(l, "FE-UX-002"), "ISSUE FOUND")
            self.assertEqual(prov(l, "FE-PERF-001"), "ISSUE FOUND")

        # Next.js default layout viewport, @vercel/og ImageResponse, visual-regression screenshots, and Disallow:/ private app
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "priv-next", "dependencies": {"next": "16.0.0", "react": "^19.0.0"}}', encoding="utf-8")
            app = root / "src" / "app"
            (app / "og").mkdir(parents=True)
            (app / "layout.tsx").write_text('export default function L({children}:any){return <html lang="en"><body>{children}</body></html>;}', encoding="utf-8")
            (app / "og" / "route.tsx").write_text('import { ImageResponse } from "next/og"; export function GET(){ return new ImageResponse(<img src="x" alt="og" />); }', encoding="utf-8")
            (app / "preview.tsx").write_text('export function Prev(){ return <img src="data:image/png;base64,AAA" alt="preview" />; }', encoding="utf-8")
            vr = root / "packages" / "app-tests" / "visual-regression"
            vr.mkdir(parents=True)
            (vr / "snap.png").write_bytes(b"0" * (700 * 1024))
            (root / "public").mkdir()
            (root / "public" / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
            l = audit(str(root))
            self.assertEqual(l["discovery"]["signals"]["noindex_app"], "strong")
            self.assertNotIn("content_site", l["discovery"]["signals"])
            self.assertEqual(prov(l, "SEO-META-001"), "NOT APPLICABLE")
            self.assertEqual(prov(l, "FE-UX-002"), "UNVERIFIED")
            self.assertEqual(check(l, "FE-PERF-001")["findings"], [])

    def test_noindex_next_config_and_hybrid_saas_separation(self):
        import tempfile
        from pathlib import Path
        from igc.catalog import catalog_index, dimension, load_catalog

        cat = catalog_index(load_catalog())
        self.assertEqual(dimension(cat["SEO-INDEX-001"]), "Security & Safety")
        self.assertIn("noindex_app", cat["SEO-INDEX-001"]["applies"]["signals"])
        for cid in ("FE-STATE-001", "FE-ERR-001", "FE-ROUTE-001"):
            self.assertEqual(dimension(cat[cid]), "Frontend & UX")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "priv-dash", "dependencies": {"next": "16.0.0", "react": "^19.0.0"}}', encoding="utf-8")
            (root / "next.config.mjs").write_text(
                'export default { async headers() { return [{ source: "/:path((?!auth|^$).*)*", headers: [{ key: "X-Robots-Tag", value: "noindex" }] }]; } };\n',
                encoding="utf-8",
            )
            (root / "src" / "app").mkdir(parents=True)
            (root / "src" / "app" / "layout.tsx").write_text(
                'export const metadata = { title: "App" }; export default function L({children}:any){return <html lang="en"><body>{children}</body></html>;}',
                encoding="utf-8",
            )
            l = audit(str(root))
            self.assertEqual(l["discovery"]["signals"]["noindex_app"], "strong")
            self.assertNotIn("content_site", l["discovery"]["signals"])
            self.assertEqual(prov(l, "SEO-META-001"), "NOT APPLICABLE")
            self.assertEqual(prov(l, "SEO-CRAWL-001"), "NOT APPLICABLE")
            self.assertEqual(prov(l, "SEO-INDEX-001"), "UNVERIFIED")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "hybrid-app", "dependencies": {"next": "16.0.0", "react": "^19.0.0"}}', encoding="utf-8")
            (root / "next.config.mjs").write_text(
                'export default { async headers() { return [{ source: "/dashboard/:path*", headers: [{ key: "X-Robots-Tag", value: "noindex" }] }]; } };\n',
                encoding="utf-8",
            )
            (root / "public").mkdir()
            (root / "public" / "sitemap.xml").write_text("<urlset></urlset>", encoding="utf-8")
            (root / "src" / "app").mkdir(parents=True)
            (root / "src" / "app" / "layout.tsx").write_text(
                'export const metadata = { metadataBase: new URL("https://example.com") }; export default function L({children}:any){return <html lang="en"><body>{children}</body></html>;}',
                encoding="utf-8",
            )
            l_hyb = audit(str(root))
            self.assertEqual(l_hyb["discovery"]["signals"]["content_site"], "strong")
            self.assertNotIn("noindex_app", l_hyb["discovery"]["signals"])

    def test_deps_vulns_supports_pnpm_and_preserves_critical_advisories(self):
        import json
        import subprocess
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from igc.audit import run_audit

        pnpm_payload = {
            "advisories": {
                "1001": {
                    "module_name": "low-pkg",
                    "severity": "low",
                    "vulnerable_versions": "<1.0.1",
                    "title": "Minor issue",
                },
                "1002": {
                    "module_name": "next",
                    "severity": "critical",
                    "vulnerable_versions": "<=15.5.27",
                    "title": "Image Optimization RCE",
                },
                "1003": {
                    "module_name": "next",
                    "severity": "high",
                    "vulnerable_versions": "<=15.5.27",
                    "title": "Server Actions DoS",
                },
            },
            "metadata": {"vulnerabilities": {"critical": 1, "high": 1, "moderate": 0, "low": 1}},
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "app", "dependencies": {"next": "15.5.25"}}', encoding="utf-8")
            (root / "index.js").write_text("import next from 'next';\nexport default next;\n", encoding="utf-8")
            (root / "pnpm-lock.yaml").write_text(
                "lockfileVersion: '9.0'\npackages:\n  next@15.5.25:\n    resolution: {}\n  low-pkg@1.0.0:\n    resolution: {}\n",
                encoding="utf-8",
            )
            with patch("igc.detectors.shutil.which", side_effect=lambda name: "/usr/bin/pnpm" if name == "pnpm" else None), \
                 patch("igc.detectors.run", return_value=subprocess.CompletedProcess(["pnpm"], 1, json.dumps(pnpm_payload), "")):
                l = run_audit(str(root), focus="all", depth="standard", options={"online": True})
            c = check(l, "SC-DEP-002")
            self.assertEqual(c["provisional"]["state"], "ISSUE FOUND")
            joined = " | ".join(f["message"] for f in c["findings"])
            self.assertIn("Image Optimization RCE", joined)
            self.assertIn("Server Actions DoS", joined)
            self.assertEqual(l["artifacts"]["deps_vulns"][0]["tool"], "pnpm")

            # Registry error JSON must surface as BLOCKED rather than 0 advisories
            err_payload = {"error": {"code": "ERR_PNPM_AUDIT_BAD_RESPONSE", "summary": "503 Service Unavailable"}}
            with patch("igc.detectors.shutil.which", side_effect=lambda name: "/usr/bin/pnpm" if name == "pnpm" else None), \
                 patch("igc.detectors.run", return_value=subprocess.CompletedProcess(["pnpm"], 1, json.dumps(err_payload), "")):
                l_err = run_audit(str(root), focus="all", depth="standard", options={"online": True})
            self.assertEqual(check(l_err, "SC-DEP-002")["provisional"]["state"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
