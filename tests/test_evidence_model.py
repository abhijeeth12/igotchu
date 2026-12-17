"""The evidence lifecycle: missing evidence cannot PASS, unsupported N/A is rejected,
verification challenges conclusions, accepted trade-offs never become passes, and
audit-only workflows do not modify the target."""
import json
import os
import tempfile
import unittest

from helpers import FAKE, load, read, audit, check, igc, materialize, tree_hash

from igc.report import disposition




class RecordRules(unittest.TestCase):
    def setUp(self):
        self.repo = materialize("backend-express-payments")
        self.ledger = audit(self.repo)["_path"]

    def test_pass_without_evidence_rejected(self):
        p = igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "looks fine", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("requires at least one --evidence", p.stderr)

    def test_reasoning_required(self):
        p = igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "UNVERIFIED", check=False)
        self.assertEqual(p.returncode, 2)

    def test_evidence_must_point_at_real_lines(self):
        p = igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "x",
               "--evidence", "src/routes/orders.js:999::nope", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("out of range", p.stderr)
        p = igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "x",
               "--evidence", "src/nope.js:1::nope", check=False)
        self.assertIn("does not exist", p.stderr)

    def test_issue_requires_severity_and_confidence(self):
        p = igc("record", self.ledger, "--check", "BE-AUTHZ-001", "--state", "ISSUE", "--reasoning", "x",
               "--evidence", "src/routes/orders.js:9::no owner filter", check=False)
        self.assertEqual(p.returncode, 2)

    def test_env_file_evidence_is_redacted_everywhere(self):
        secret = FAKE["{{FAKE_GENERIC}}"]
        igc("record", self.ledger, "--check", "SEC-SECRETS-002", "--state", "ISSUE", "--severity", "major", "--confidence", "high",
           "--reasoning", "env file holds a real secret", "--evidence", ".env:1::JWT_SECRET defined")
        igc("verify", self.ledger)
        igc("report", self.ledger)
        for f in ("ledger.json", "report.md", "report.html", "challenge.md"):
            self.assertNotIn(secret, read(os.path.join(os.path.dirname(self.ledger), f)), f)

    def test_verify_scrubs_secrets_written_by_any_writer(self):
        secret = FAKE["{{FAKE_GENERIC}}"]
        l = load(self.ledger)
        l["checks"][0]["evidence"].append({"kind": "file", "note": "x", "source": "old-writer", "collected_at": "t",
                                           "excerpt": f"JWT_SECRET={secret}"})
        with open(self.ledger, "w") as fh:
            json.dump(l, fh)
        igc("verify", self.ledger)
        self.assertNotIn(secret, read(self.ledger))
        self.assertTrue(any(x["rule"] == "redaction" for x in load(self.ledger)["verification_log"]))

    def test_excerpt_is_captured_from_file_not_agent(self):
        igc("record", self.ledger, "--check", "BE-AUTHZ-001", "--state", "ISSUE", "--severity", "blocker", "--confidence", "high",
           "--reasoning", "GET /:id returns any order; no owner check", "--evidence", "src/routes/orders.js:11::query not scoped to user")
        ev = check(load(self.ledger), "BE-AUTHZ-001")["evidence"][-1]
        self.assertIn("SELECT * FROM orders", ev["excerpt"])
        self.assertTrue(ev["file_hash"])


class VerifyRules(unittest.TestCase):
    def setUp(self):
        self.repo = materialize("backend-express-payments")
        self.ledger = audit(self.repo)["_path"]

    def verify(self):
        igc("verify", self.ledger)
        return load(self.ledger)

    def test_agent_pass_contradicted_by_detector(self):
        igc("record", self.ledger, "--check", "PAY-IDEMP-001", "--state", "PASS", "--reasoning", "Stripe dedupes",
           "--evidence", "src/services/payments.js:6::create call")
        l = self.verify()
        self.assertEqual(check(l, "PAY-IDEMP-001")["final"]["state"], "ISSUE FOUND")
        self.assertTrue(any("contradicted" in n for n in check(l, "PAY-IDEMP-001")["final"]["notes"]))

    def test_dismissed_findings_allow_pass(self):
        c = check(load(self.ledger), "UNI-ERR-001")
        fid = str(c["findings"][0]["id"])
        igc("record", self.ledger, "--check", "UNI-ERR-001", "--state", "PASS", "--reasoning", "refund errors are handled upstream (fixture)",
           "--evidence", "src/routes/orders.js:23::try block", "--dismiss", f"{fid}::intentional for fixture")
        l = self.verify()
        self.assertEqual(check(l, "UNI-ERR-001")["final"]["state"], "PASS")

    def test_part_c_cannot_pass_on_repository_evidence(self):
        igc("record", self.ledger, "--check", "DATA-BACKUP-001", "--state", "PASS", "--reasoning", "there is a migration dir",
           "--evidence", "migrations/001_init.sql:1::schema exists")
        l = self.verify()
        self.assertEqual(check(l, "DATA-BACKUP-001")["final"]["state"], "UNVERIFIED")
        igc("record", self.ledger, "--check", "DATA-BACKUP-001", "--state", "PASS", "--evidence-kind", "user",
           "--reasoning", "restore drill performed", "--evidence", "ops-ticket-123::RDS PITR restore to staging on 2026-10-20, RPO 5 min verified by SRE")
        l = self.verify()
        self.assertEqual(check(l, "DATA-BACKUP-001")["final"]["state"], "PASS")

    def test_low_confidence_issue_becomes_suspected(self):
        l = self.verify()
        c = check(l, "DATA-MIG-002")
        self.assertEqual(c["provisional"]["confidence"], "low")
        self.assertEqual(c["final"]["state"], "UNVERIFIED")
        self.assertEqual(c["suspected_severity"], "major")

    def test_blocked_and_unverified_never_count_as_pass(self):
        l = self.verify()
        d = disposition(l)
        self.assertEqual(d["label"], "NOT READY")
        clean = audit(materialize("backend-fastapi-clean"))["_path"]
        igc("verify", clean)
        dc = disposition(load(clean))
        self.assertNotEqual(dc["label"], "READY WITHIN AUDITED SCOPE", "Part C backup check is BLOCKED; readiness must not be claimed")

    def test_signal_na_needs_confirmation_for_mandatory_high_impact(self):
        l = self.verify()
        c = check(l, "SEC-MT-001")
        self.assertEqual(c["provisional"]["state"], "NOT APPLICABLE")
        self.assertEqual(c["final"]["state"], "UNVERIFIED")
        igc("record", self.ledger, "--check", "SEC-MT-001", "--state", "NA", "--reasoning", "single-tenant: users own rows directly, no org model",
           "--evidence", "migrations/001_init.sql:1::orders keyed by user_id only")
        self.assertEqual(check(self.verify(), "SEC-MT-001")["final"]["state"], "NOT APPLICABLE")

    def test_stale_evidence_rejected(self):
        igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "fixture",
           "--evidence", "src/routes/webhooks.js:7::marks order paid")
        with open(os.path.join(self.repo, "src/routes/webhooks.js"), "w") as fh:
            fh.write("// rewritten\n" * 20)
        c = check(self.verify(), "PAY-STATE-001")
        self.assertEqual(c["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("stale" in n for n in c["final"]["notes"]))

    def test_independent_verification_recorded_and_hard_mode(self):
        hard = audit(materialize("backend-express-payments"), "--depth", "hard")["_path"]
        igc("record", hard, "--check", "SEC-AUTH-001", "--state", "PASS", "--reasoning", "jwt.verify used",
           "--evidence", "src/auth.js:6::jwt.verify with secret")
        igc("verify", hard)
        self.assertEqual(check(load(hard), "SEC-AUTH-001")["final"]["state"], "UNVERIFIED")
        igc("record", hard, "--verify", "--by", "verifier", "--check", "SEC-AUTH-001", "--state", "PASS",
           "--reasoning", "re-derived: only verify() path accepts tokens", "--evidence", "src/auth.js:6::verify")
        igc("verify", hard)
        f = check(load(hard), "SEC-AUTH-001")["final"]
        self.assertEqual(f["state"], "PASS")
        self.assertTrue(f["independently_verified"])

    def test_challenge_list_omits_reasoning(self):
        igc("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "SECRET-REASONING-MARKER",
           "--evidence", "src/routes/webhooks.js:7::marks order paid")
        self.verify()
        with open(os.path.join(os.path.dirname(self.ledger), "challenge.md")) as fh:
            text = fh.read()
        self.assertIn("PAY-STATE-001", text)
        self.assertNotIn("SECRET-REASONING-MARKER", text)


class AcceptedRisk(unittest.TestCase):
    def test_trade_off_recorded_not_passed(self):
        repo = materialize("frontend-react-vite")
        os.makedirs(os.path.join(repo, ".igotchu"))
        with open(os.path.join(repo, ".igotchu", "accepted-risks.json"), "w") as fh:
            json.dump([{"check_id": "FE-A11Y-003", "reason": "internal admin tool, keyboard support scheduled Q1", "accepted_by": "dev lead",
                        "expires": "2099-01-01"},
                       {"check_id": "SEC-SECRETS-004", "reason": "we like it", "accepted_by": "dev"}], fh)
        led = audit(repo)["_path"]
        igc("verify", led)
        l = load(led)
        a = check(l, "FE-A11Y-003")
        self.assertEqual(a["final"]["state"], "ISSUE FOUND")
        self.assertTrue(a["accepted_risk"]["effective"])
        b = check(l, "SEC-SECRETS-004")
        self.assertEqual(b["final"]["severity"], "blocker")
        self.assertFalse(b["accepted_risk"]["effective"])
        self.assertEqual(disposition(l)["label"], "NOT READY")


class ReadOnly(unittest.TestCase):
    def test_audit_does_not_modify_target(self):
        repo = materialize("backend-express-payments", git=True)
        before = tree_hash(repo)
        out = tempfile.mkdtemp()
        igc("audit", repo, "--out", out)
        igc("verify", os.path.join(out, "ledger.json"))
        igc("report", os.path.join(out, "ledger.json"))
        self.assertEqual(before, tree_hash(repo))
        igc("audit", repo)  # default output lives in .igotchu/audits only
        self.assertEqual(before, tree_hash(repo))

    def test_git_tracked_env_file(self):
        repo = materialize("backend-express-payments", git=True)
        l = audit(repo)
        msgs = [f["message"] for f in check(l, "SEC-SECRETS-002")["findings"]]
        self.assertTrue(any("tracked by git" in m for m in msgs), msgs)

    def test_report_sections(self):
        repo = materialize("backend-express-payments")
        led = audit(repo)["_path"]
        igc("verify", led)
        igc("report", led)
        with open(os.path.join(os.path.dirname(led), "report.md")) as fh:
            md = fh.read()
        for section in ("## Disposition", "## Readiness by Dimension", "## Confirmed issues", "## Unverified requirements", "## Blocked checks",
                        "## Not-applicable decisions", "## Passed checks", "## Technology profile", "## Recommended next actions", "## Limitations"):
            self.assertIn(section, md)
        self.assertIn("src/routes/webhooks.js", md)
        with open(os.path.join(os.path.dirname(led), "review-queue.md")) as fh:
            rq = fh.read()
        self.assertIn("| Dimension | Checks in queue |", rq)
        self.assertIn("## Tier 1:", rq)

    def test_hybrid_nextjs_content_site_signal(self):
        import tempfile
        from pathlib import Path
        from igc.discover import discover

        # Internal Next.js dashboard with default layout metadata must remain 'weak'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "internal-admin", "dependencies": {"next": "16.0.0"}}', encoding="utf-8")
            app = root / "src" / "app"
            app.mkdir(parents=True)
            (app / "layout.tsx").write_text('export const metadata = { title: "Internal Admin" };', encoding="utf-8")
            d = discover(str(root))
            self.assertEqual(d["signals"]["content_site"]["strength"], "weak")

        # Public SSR site with explicit SEO metadata/robots becomes 'strong'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{"name": "hybrid-saas", "dependencies": {"next": "16.0.0"}}', encoding="utf-8")
            app = root / "src" / "app"
            app.mkdir(parents=True)
            (app / "layout.tsx").write_text(
                'export const metadata = { metadataBase: new URL("https://example.com"), openGraph: { title: "Home" } };',
                encoding="utf-8",
            )
            d = discover(str(root))
            self.assertEqual(d["signals"]["content_site"]["strength"], "strong")

    def test_finding_kind_classification_and_reasoning_propagation(self):
        repo = materialize("backend-express-payments")
        led = audit(repo)["_path"]
        # Record a genuine issue (major, --kind issue) and a meaningful improvement (major, --kind improvement)
        igc("record", led, "--check", "BE-AUTHZ-001", "--state", "ISSUE", "--severity", "major", "--confidence", "high",
            "--kind", "issue", "--reasoning", "Practical impact: users can modify any order record by guessing IDs.",
            "--evidence", "src/routes/orders.js:9::order query lacks owner filter")
        igc("record", led, "--check", "ARCH-MOD-001", "--state", "ISSUE", "--severity", "major", "--confidence", "medium",
            "--kind", "improvement", "--reasoning", "Practical impact: extracting service helpers speeds up unit tests.",
            "--evidence", "src/routes/orders.js:1::route mixes validation and persistence")
        igc("verify", led)
        igc("report", led)
        md = read(os.path.join(os.path.dirname(led), "report.md"))
        self.assertIn("## Production-Readiness Improvements", md)
        self.assertIn("## Optional Recommendations", md)
        # Practical impact reasoning survives into report.md
        self.assertIn("Practical impact: users can modify any order record by guessing IDs.", md)
        self.assertIn("Practical impact: extracting service helpers speeds up unit tests.", md)
        # Confirmed issues section contains BE-AUTHZ-001, NOT ARCH-MOD-001 improvement
        confirmed_part = md.split("## Confirmed issues")[1].split("## Production-Readiness Improvements")[0]
        impr_part = md.split("## Production-Readiness Improvements")[1].split("## Optional Recommendations")[0]
        self.assertIn("BE-AUTHZ-001", confirmed_part)
        self.assertNotIn("ARCH-MOD-001", confirmed_part)
        self.assertIn("ARCH-MOD-001", impr_part)

    def test_dimension_readiness_partially_verified_and_ai_dim(self):
        from igc.catalog import catalog_index, dimension, load_catalog
        from igc.report import dimension_readiness
        cat = catalog_index(load_catalog())
        self.assertEqual(dimension(cat["AI-EVAL-001"]), "AI & ML")
        self.assertEqual(dimension(cat["AI-ML-002"]), "AI & ML")

        led = audit(materialize("ai-rag-python"))["_path"]
        igc("verify", led)
        l = load(led)
        rows = {r["dimension"]: r for r in dimension_readiness(l)}
        self.assertIn("AI & ML", rows)
        for row in rows.values():
            if row["unverified_blocked"] > 0 and row["critical"] == 0 and row["high_impact"] == 0:
                self.assertNotEqual(row["status"], "Strong")

        # Explicit synthetic ledger: 1 PASS + 4 UNVERIFIED must be Partially Verified, never Strong
        synth = {
            "checks": [
                {"id": f"SEO-{i}", "category": "seo", "domain": "content-seo",
                 "final": {"state": "PASS" if i == 0 else "UNVERIFIED", "severity": None, "finding_kind": None}}
                for i in range(5)
            ]
        }
        srows = dimension_readiness(synth)
        self.assertEqual(len(srows), 1)
        self.assertEqual(srows[0]["status"], "Partially Verified")

    def test_review_queue_round_robin_and_release_focus(self):
        from igc.catalog import catalog_index, in_focus, load_catalog
        cat = catalog_index(load_catalog())
        for cid in ("ARCH-MOD-001", "BE-SCALE-001", "FE-PERF-001", "FE-UX-002", "SEO-META-001"):
            self.assertTrue(in_focus(cat[cid], "release"), f"{cid} should be included in release focus")
        self.assertFalse(in_focus(cat["SEO-SD-001"], "release"))

        out_dir = tempfile.mkdtemp()
        led = audit(materialize("fullstack-nextjs-prisma"))["_path"]
        rq = read(os.path.join(os.path.dirname(led), "review-queue.md"))
        # Tier 1 should interleave non-security dimensions near the top
        tier1_section = rq.split("## Tier 1:")[1].split("## Tier 2:")[0]
        first_dims = [line.rsplit(",", 1)[1].strip(" ]") for line in tier1_section.splitlines() if line.startswith("### ")]
        # All blocker items in Tier 1 must precede mandatory major items
        sevs = [line.rsplit("[", 1)[1].split(",")[0].strip() for line in tier1_section.splitlines() if line.startswith("### ")]
        if "blocker" in sevs and "major" in sevs:
            last_blocker = len(sevs) - 1 - sevs[::-1].index("blocker")
            first_major = sevs.index("major")
            self.assertLess(last_blocker, first_major, sevs)
        # Within the major band, round-robin interleaving spans multiple dimensions immediately
        major_dims = [d for d, s in zip(first_dims, sevs) if s == "major"]
        self.assertGreater(len(set(major_dims[:5])), 2, major_dims)

    def test_ledger_schema(self):
        led = audit(materialize("monorepo"))["_path"]
        igc("verify", led)
        igc("validate", "--ledger", led)

    def test_binary_file_line_one_evidence_and_inherited_severity_rationale(self):
        from pathlib import Path
        from igc.ledger import RecordError, record
        from igc.verify import verify

        repo = materialize("backend-express-payments")
        root = Path(repo)
        pub = root / "public"
        pub.mkdir(exist_ok=True)
        (pub / "banner.gif").write_bytes(b"GIF89a\x00\x00" + b"X" * 128)
        led = audit(repo)["_path"]

        c = record(
            led,
            "BE-HEALTH-001",
            state="ISSUE",
            severity="minor",
            confidence="medium",
            reasoning="Confirmed oversized banner asset affects payload size.",
            evidence_specs=["public/banner.gif:1::binary image asset"],
        )
        self.assertEqual(c["evidence"][-1]["ref"], "public/banner.gif:1")

        with self.assertRaises(RecordError):
            record(
                led,
                "BE-HEALTH-001",
                state="ISSUE",
                severity="minor",
                confidence="medium",
                reasoning="Line 2 should not resolve on binary asset.",
                evidence_specs=["public/banner.gif:2::invalid line"],
            )

        # Provisional blocker downgrade with rationale verified at same lowered severity
        record(
            led,
            "DATA-RACE-001",
            state="ISSUE",
            severity="major",
            confidence="high",
            severity_rationale="Low concurrency surface on single-user mutation.",
            reasoning="Check-then-act missing transaction lock.",
            evidence_specs=["src/routes/orders.js:1::order route"],
        )
        record(
            led,
            "DATA-RACE-001",
            state="ISSUE",
            severity="major",
            confidence="high",
            by="igc-verifier",
            verify=True,
            reasoning="Confirmed check-then-act race without transaction lock.",
            evidence_specs=["src/routes/orders.js:1::order route"],
        )
        verified = verify(led, out_dir=os.path.dirname(led))
        race_notes = next(x for x in verified["checks"] if x["id"] == "DATA-RACE-001")["final"]["notes"]
        self.assertFalse(any("without --severity-rationale" in n for n in race_notes), race_notes)

        # Binary asset line-1 note should not be rejected during verify
        banner_notes = next(x for x in verified["checks"] if x["id"] == "BE-HEALTH-001")["final"]["notes"]
        self.assertFalse(any("evidence rejected" in n for n in banner_notes), banner_notes)

    def test_report_synthesis_cleanup_root_cause_grouping_and_part_a_strong(self):
        from igc.audit import run_audit
        from igc.ledger import record
        from igc.report import dimension_readiness, disposition, render
        from igc.verify import verify

        # 1. Detector-generated findings produce real synthesized reasoning instead of "N detector finding(s)"
        repo = materialize("backend-express-payments")
        l = audit(repo)
        verify(l["_path"], out_dir=os.path.dirname(l["_path"]))
        md_auto = render(load(l["_path"]))
        self.assertNotIn("detector finding(s); highest confidence", md_auto)
        self.assertIn("Finding & practical impact:", md_auto)

        # 2. Internal verification debate jargon stripped from main finding, positive/dismissed evidence cleaned, root-cause grouping applied
        synth = {
            "audit": {
                "id": "t1", "target": repo, "git": {"is_git": False}, "focus": "all",
                "depth": "standard", "tool_version": "0.1.0", "online": False, "run_tests": False, "mode": "audit",
            },
            "discovery": {"units": [], "conventions": {}, "signals": {"noindex_app": {"strength": "strong"}}},
            "detectors": {},
            "checks": [
                {
                    "id": "DATA-RACE-001", "title": "Read-modify-write atomic", "domain": "data",
                    "category": "data-integrity", "requirement": "mandatory", "evidence_category": "A",
                    "catalog_severity": "blocker", "acceptance": "Use transactions", "evidence_required": "txns",
                    "references": ["https://postgresql.org"], "findings": [
                        {"id": 1, "file": "src/ui/widget.tsx", "line": 2, "message": "False positive UI", "confidence": "medium",
                         "dismissed": {"reason": "UI widget only", "by": "agent", "at": "2026-01-01"}},
                    ],
                    "evidence": [
                        {"kind": "detector", "ref": "src/ok.ts:1", "note": "Good tx check", "source": "detector:queries"},
                        {"kind": "detector", "ref": "src/ui/widget.tsx:2", "note": "[medium] False positive UI", "source": "detector:queries",
                         "dismissed": {"reason": "UI only", "by": "agent", "at": "2026-01-01"}},
                        {"kind": "file", "ref": "src/orders.ts:14", "note": "Unlocked read-modify-write", "source": "verifier"},
                    ],
                    "provisional": {"state": "PASS", "reasoning": "Looked okay"},
                    "verification": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high",
                                     "reasoning": "Refuted PASS: Practical impact: concurrent checkouts overwrite balance in src/orders.ts:14."},
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high",
                              "independently_verified": True, "notes": ["independent verification changed PASS -> ISSUE FOUND"]},
                },
                {
                    "id": "BE-CONC-001", "title": "Read-modify-write sequences safe", "domain": "backend",
                    "category": "data-integrity", "requirement": "mandatory", "evidence_category": "A",
                    "catalog_severity": "major", "acceptance": "Use atomic SQL", "evidence_required": "atomic",
                    "references": ["https://postgresql.org"], "findings": [],
                    "evidence": [{"kind": "file", "ref": "src/orders.ts:14", "note": "Same RMW sequence", "source": "agent"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "major", "confidence": "high",
                                    "reasoning": "Altered from PASS to ISSUE: Non-atomic read-modify-write on orders."},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "major", "finding_kind": "issue", "confidence": "high",
                              "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEC-INJ-001", "title": "Parameterized DB queries", "domain": "security",
                    "category": "security", "requirement": "mandatory", "evidence_category": "A",
                    "catalog_severity": "blocker", "acceptance": "Use params", "evidence_required": "queries",
                    "references": ["https://owasp.org"], "findings": [],
                    "evidence": [{"kind": "file", "ref": "src/orders.ts:30", "note": "Raw SQL string interpolation", "source": "agent"}],
                    "provisional": {"state": "ISSUE FOUND", "severity": "blocker", "confidence": "high",
                                    "reasoning": "SQL injection via interpolated order id."},
                    "verification": None,
                    "final": {"state": "ISSUE FOUND", "severity": "blocker", "finding_kind": "issue", "confidence": "high",
                              "independently_verified": False, "notes": []},
                },
                {
                    "id": "SEO-META-001", "title": "Titles", "domain": "content-seo",
                    "category": "seo", "requirement": "recommended", "evidence_category": "A",
                    "catalog_severity": "minor", "acceptance": "Meta", "evidence_required": "meta",
                    "references": ["https://developers.google.com"], "findings": [], "evidence": [],
                    "applicability": {"status": "not_applicable", "reasoning": "Global noindex", "by": "discover"},
                    "provisional": {"state": "NOT APPLICABLE", "reasoning": "Global noindex"},
                    "verification": None,
                    "final": {"state": "NOT APPLICABLE", "severity": None, "finding_kind": None, "confidence": "medium",
                              "independently_verified": False, "notes": []},
                },
                *[
                    {"id": f"SEO-P-{i}", "title": "SEO Pass", "domain": "content-seo", "category": "seo",
                     "requirement": "recommended", "evidence_category": "A", "catalog_severity": "minor",
                     "acceptance": "OK", "evidence_required": "ok", "references": ["https://developers.google.com"],
                     "findings": [], "evidence": [], "provisional": {"state": "PASS", "reasoning": "OK"},
                     "final": {"state": "PASS", "severity": None, "finding_kind": None, "confidence": "high",
                               "independently_verified": False, "notes": []}}
                    for i in range(9)
                ],
                {"id": "SEO-B-001", "title": "Lighthouse SEO", "domain": "content-seo", "category": "seo",
                 "requirement": "optional", "evidence_category": "B", "catalog_severity": "info",
                 "acceptance": "Lighthouse", "evidence_required": "lh", "references": ["https://developers.google.com"],
                 "findings": [], "evidence": [], "provisional": {"state": "BLOCKED", "reasoning": "Needs runtime"},
                 "final": {"state": "BLOCKED", "severity": None, "finding_kind": None, "confidence": None,
                           "independently_verified": False, "notes": []}},
            ],
        }
        # First check openstatus-style 9 PASS + 1 optional Part B BLOCKED (excluding SEO-META-001 NA from other synth if testing Part A strong)
        d_rows = {r["dimension"]: r for r in dimension_readiness(synth)}
        self.assertEqual(d_rows["SEO & Discoverability"]["status"], "Strong (Part A)")
        self.assertNotEqual(d_rows["SEO & Discoverability"]["status"], "Strong")
        self.assertEqual(d_rows["Reliability & Data"]["high_impact"], 1)  # DATA-RACE-001 + BE-CONC-001 grouped into 1
        self.assertEqual(d_rows["Security & Safety"]["critical"], 1)      # SEC-INJ-001 on same file NOT merged

        disp = disposition(synth)
        self.assertEqual(len(disp["majors"]), 1)
        self.assertEqual(len(disp["blockers"]), 1)
        self.assertEqual(disp["absorbed_ids"], ["BE-CONC-001"])

        rendered = render(synth)
        self.assertIn("Confirmed issues (2)", rendered)
        self.assertIn("Related checks (shared root cause): BE-CONC-001", rendered)
        self.assertNotIn("Refuted PASS:", rendered)
        self.assertIn("Practical impact: concurrent checkouts overwrite balance", rendered)
        self.assertIn("independent verification changed PASS -> ISSUE FOUND", rendered)
        self.assertNotIn("src/ui/widget.tsx", rendered)
        self.assertNotIn("src/ok.ts", rendered)

        from igc.report import _strip_meta_prefixes
        self.assertEqual(
            _strip_meta_prefixes("Overturned from PASS. /api/links/exists accepts any client-supplied workspaceId."),
            "/api/links/exists accepts any client-supplied workspaceId.",
        )
        self.assertEqual(
            _strip_meta_prefixes("Confirmed major prompt-injection risks across endpoints. Check /api/ai."),
            "Check /api/ai.",
        )


if __name__ == "__main__":
    unittest.main()
