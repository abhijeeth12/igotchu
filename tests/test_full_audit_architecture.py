"""Regression tests for full /igc-audit architecture: RAG allocation, research accuracy, sharded queues, locking, closure reporting, and SEO scope filtering."""
import concurrent.futures
import json
import os
import re
import shutil
import tempfile
import unittest

import helpers  # noqa: F401 - puts skills/igotchu/scripts on sys.path

from igc import kb as kb_mod
from igc import research as research_mod
from igc.audit import review_queue, run_audit, write_sharded_queues
from igc.coverage import analyze_coverage, render_coverage_summary
from igc.detectors import Ctx
from igc.discover import discover
from igc.ledger import RecordError, record
from igc.report import render as render_report
from igc.util import Repo, now_iso
from igc.verify import audit_completeness, verify


def _mkrepo(files: dict) -> str:
    root = tempfile.mkdtemp(prefix="igc-full-")
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return root


class FullAuditArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dirs = []

    def tearDown(self):
        for d in self.tmp_dirs:
            shutil.rmtree(d, ignore_errors=True)

    def test_focus_all_rag_retains_security_and_seo_patterns(self):
        repo = _mkrepo({
            "package.json": json.dumps({
                "dependencies": {
                    "@radix-ui/react-toast": "^1.1.3",
                    "next": "13.3.2-canary.13",
                    "next-auth": "4.22.1",
                    "prisma": "^4.13.0",
                    "@prisma/client": "^4.13.0",
                    "stripe": "^11.18.0",
                    "contentlayer": "^0.3.1",
                    "react": "^18.2.0",
                }
            }),
            "middleware.ts": 'import { withAuth } from "next-auth/middleware"; export default withAuth({}); export const config = { matcher: ["/dashboard/:path*", "/editor/:path*"] };\n',
            "lib/auth.ts": 'import { PrismaAdapter } from "@next-auth/prisma-adapter"; export const authOptions = { session: { strategy: "jwt" }, callbacks: { async jwt({ token }: any) { return token; } } };\n',
            "app/layout.tsx": "export const metadata = { title: 'Demo' }; export default function L({ children }: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "app/(marketing)/page.tsx": "export const metadata = { title: 'Home', description: 'Welcome' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
            "app/(editor)/editor/[postId]/page.tsx": 'import { redirect } from "next/navigation"; export default async function Editor() { const user = await getCurrentUser(); if (!user) redirect("/login"); return <main />; }\n',
            "app/api/webhooks/stripe/route.ts": "import Stripe from 'stripe'; export async function POST(req: Request) { const body = await req.text(); return Response.json({ ok: true }); }\n",
            "prisma/schema.prisma": "model User { id String @id @default(cuid()) }\nmodel Post { id String @id @default(cuid()) authorId String }\n",
            "content/blog/post-a.mdx": "---\ntitle: A\n---\nLorem ipsum dolor sit amet, consectetur adipiscing elit.\n",
        })
        self.tmp_dirs.append(repo)

        kb_all = kb_mod.retrieve_kb(repo, focus="all")
        pat_ids = {p["id"] for p in kb_all["patterns"]}
        self.assertGreater(len(kb_all["patterns"]), 12)
        self.assertIn("PAT-SEC-AUTH-LIFECYCLE-AND-TOKEN-HYGIENE", pat_ids)
        self.assertIn("PAT-MDX-CONTENT-CORPUS", pat_ids)

    def test_word_boundary_research_mapping_and_cve_bucket_isolation(self):
        # "rls" inside "canonical_urls" must NEVER map to SEC-MT-001
        inferred = research_mod.infer_candidate_checks(
            "seo",
            "canonical_urls",
            "Next.js 13 metadataBase must be set to production origin so canonical URLs resolve cleanly.",
            "Applies to project stack",
            focus="all",
        )
        self.assertNotIn("SEC-MT-001", inferred)
        self.assertIn("SEO-CANON-001", inferred)

        # Dependency CVE for `next` must NOT clear frontend_ui UI/a11y/hydration research gaps
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "app/page.tsx": "export default function P() { return <main><h1>Hi</h1></main>; }\n",
            "components/Button.tsx": "export function Btn() { return <button>Click</button>; }\n",
        })
        self.tmp_dirs.append(repo)
        audit_dir = tempfile.mkdtemp(prefix="igc-cve-iso-")
        self.tmp_dirs.append(audit_dir)
        research_mod.init_audit_research(audit_dir, repo, focus="all", depth="standard")
        research_mod.record_research(
            repo,
            component="next",
            topic="CVE-2025-29927 middleware bypass",
            questions=["Is pinned next version vulnerable?"],
            sources=[
                {"url": "https://nvd.nist.gov/", "title": "NVD", "verified_at": now_iso()},
                {"url": "https://nextjs.org/blog/cve-2025-29927", "title": "Next.js Security", "verified_at": now_iso()},
            ],
            findings="Next.js prior to 15.2.3 is affected by x-middleware-subrequest bypass.",
            applicability="Middleware auth bypass risk",
            candidate_checks=["SC-DEP-002"],
        )
        vc = research_mod.verify_research_completeness(audit_dir, repo)
        self.assertEqual(vc["status"], "GAPS_IDENTIFIED")
        self.assertTrue(any("frontend UI" in g for g in vc["gaps"]), vc["gaps"])

    def test_sharded_queues_partition_cleanly_under_byte_limit(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0", "stripe": "17.0.0", "prisma": "5.0.0"}}),
            "app/page.tsx": "export default function P() { return <main><h1>Home</h1></main>; }\n",
            "app/api/pay/route.ts": "export async function POST() { return Response.json({}); }\n",
            "prisma/schema.prisma": "model User { id String @id }\n",
        })
        self.tmp_dirs.append(repo)
        out_dir = tempfile.mkdtemp(prefix="igc-shards-")
        self.tmp_dirs.append(out_dir)

        ledger = run_audit(repo, focus="all", depth="standard", out_dir=out_dir)
        # Re-shard with a tighter max_bytes to exercise automatic part splitting too
        shards = write_sharded_queues(ledger, out_dir, depth="standard", max_bytes=8000)
        self.assertGreater(len(shards), 0)

        qdir = os.path.join(out_dir, "queues")
        self.assertTrue(os.path.isfile(os.path.join(qdir, "index.md")))

        rq_text = review_queue(ledger, depth="standard")
        rq_ids = re.findall(r"^### ([A-Z]+-[A-Z0-9-]+)", rq_text, re.M)
        shard_ids = []
        for fn in sorted(os.listdir(qdir)):
            if fn == "index.md" or not fn.endswith(".md"):
                continue
            fpath = os.path.join(qdir, fn)
            with open(fpath, encoding="utf-8") as fh:
                data = fh.read()
            self.assertLessEqual(len(data.encode("utf-8")), 16000, f"{fn} exceeded chunk ceiling")
            shard_ids.extend(re.findall(r"^### ([A-Z]+-[A-Z0-9-]+)", data, re.M))

        self.assertEqual(len(shard_ids), len(set(shard_ids)), "Duplicate check ID across queue shards")
        self.assertEqual(set(shard_ids), set(rq_ids), "Shards must cover 100% of review-queue items")

    def test_concurrent_record_locking_and_manifest_line_guard(self):
        repo = _mkrepo({
            "package.json": json.dumps({
                "name": "demo",
                "dependencies": {
                    "@radix-ui/react-toast": "^1.1.3",
                    "next": "13.3.2-canary.13",
                    "nodemailer": "^6.9.1",
                }
            }, indent=2) + "\n",
            "app/page.tsx": "export default function P() { return <main><h1>Hi</h1></main>; }\n",
        })
        self.tmp_dirs.append(repo)
        out_dir = tempfile.mkdtemp(prefix="igc-lock-")
        self.tmp_dirs.append(out_dir)
        run_audit(repo, focus="all", depth="standard", out_dir=out_dir)
        ledger_path = os.path.join(out_dir, "ledger.json")

        # Line 4 is "@radix-ui/react-toast"; claiming "next" on line 4 must fail with RecordError
        with self.assertRaises(RecordError) as ctx:
            record(
                ledger_path,
                "SC-DEP-002",
                state="ISSUE",
                reasoning="Outdated next pinned in package.json.",
                evidence_specs=["package.json:4::next pinned to 13.3.2-canary.13"],
                severity="major",
                confidence="high",
            )
        self.assertIn("next", str(ctx.exception))

        # Concurrent parallel record() calls from 6 threads must never lose updates
        targets = [
            ("SEC-CFG-001", "PASS", "Debug mode is disabled in app configuration."),
            ("SEC-CORS-001", "PASS", "No permissive CORS configuration is present in app."),
            ("SEC-CRYPTO-001", "PASS", "No weak crypto primitives present in app."),
            ("SEC-TIME-001", "PASS", "No manual token comparisons exist in app."),
            ("SEC-PROTO-001", "PASS", "No recursive merge utilities exist in app."),
            ("OPS-ENV-002", "PASS", "Minimal configuration verified across manifest."),
        ]

        def _rec(item):
            cid, st, why = item
            return record(ledger_path, cid, state=st, reasoning=why, evidence_specs=["package.json:2::Manifest verified"])

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(_rec, targets))

        with open(ledger_path, encoding="utf-8") as fh:
            final_ledger = json.load(fh)
        for cid, st, _ in targets:
            chk = next(c for c in final_ledger["checks"] if c["id"] == cid)
            self.assertEqual(chk["provisional"]["state"], st, f"Lost concurrent write for {cid}")

    def test_completeness_metrics_and_private_editor_route_excluded_from_public_seo(self):
        repo = _mkrepo({
            "package.json": json.dumps({"dependencies": {"next": "15.0.0", "react": "19.0.0"}}),
            "middleware.ts": 'import { withAuth } from "next-auth/middleware"; export default withAuth({}); export const config = { matcher: ["/editor/:path*"] };\n',
            "app/layout.tsx": "export const metadata = { metadataBase: new URL('https://app.test') }; export default function L({ children }: any) { return <html lang='en'><body>{children}</body></html>; }\n",
            "app/(marketing)/page.tsx": "export const metadata = { title: 'Home', description: 'Public landing page' }; export default function P() { return <main><h1>Home</h1></main>; }\n",
            "app/(editor)/editor/[postId]/page.tsx": 'import { redirect } from "next/navigation"; export default async function Editor() { const user = await getCurrentUser(); if (!user) redirect("/login"); return <div />; }\n',
        })
        self.tmp_dirs.append(repo)

        # Auth-gated (editor) page must not trigger public SEO-META-001 warning
        seo_res = Ctx(Repo(repo), discover(repo), {}).result("seo")
        meta_findings = [f for f in seo_res.findings if f["check"] == "SEO-META-001"]
        self.assertEqual(meta_findings, [], meta_findings)

        # Verify completeness metrics surface untouched review-queue checks and open challenges cleanly
        out_dir = tempfile.mkdtemp(prefix="igc-comp-")
        self.tmp_dirs.append(out_dir)
        run_audit(repo, focus="all", depth="standard", out_dir=out_dir)
        ledger_path = os.path.join(out_dir, "ledger.json")
        verified = verify(ledger_path, out_dir=out_dir)
        comp = audit_completeness(verified)
        self.assertGreater(comp["queue_remaining"], 0)
        cov = analyze_coverage(repo, verified)
        self.assertEqual(cov["audit_completeness"]["queue_remaining"], comp["queue_remaining"])
        cov_md = render_coverage_summary(cov)
        self.assertIn("Review-Queue Closure", cov_md)
        self.assertIn("Blind Adversarial Verification", cov_md)
        rep_md = render_report(verified)
        self.assertIn("Audit Completeness Notice:", rep_md)


if __name__ == "__main__":
    unittest.main()
