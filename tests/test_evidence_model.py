"""The evidence lifecycle: missing evidence cannot PASS, unsupported N/A is rejected,
verification challenges conclusions, accepted trade-offs never become passes, and
audit-only workflows do not modify the target."""
import json
import os
import tempfile
import unittest

from helpers import FAKE, load, read, audit, check, eg, materialize, tree_hash

from eg.report import disposition




class RecordRules(unittest.TestCase):
    def setUp(self):
        self.repo = materialize("backend-express-payments")
        self.ledger = audit(self.repo)["_path"]

    def test_pass_without_evidence_rejected(self):
        p = eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "looks fine", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("requires at least one --evidence", p.stderr)

    def test_reasoning_required(self):
        p = eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "UNVERIFIED", check=False)
        self.assertEqual(p.returncode, 2)

    def test_evidence_must_point_at_real_lines(self):
        p = eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "x",
               "--evidence", "src/routes/orders.js:999::nope", check=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("out of range", p.stderr)
        p = eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "x",
               "--evidence", "src/nope.js:1::nope", check=False)
        self.assertIn("does not exist", p.stderr)

    def test_issue_requires_severity_and_confidence(self):
        p = eg("record", self.ledger, "--check", "BE-AUTHZ-001", "--state", "ISSUE", "--reasoning", "x",
               "--evidence", "src/routes/orders.js:9::no owner filter", check=False)
        self.assertEqual(p.returncode, 2)

    def test_env_file_evidence_is_redacted_everywhere(self):
        secret = FAKE["{{FAKE_GENERIC}}"]
        eg("record", self.ledger, "--check", "SEC-SECRETS-002", "--state", "ISSUE", "--severity", "major", "--confidence", "high",
           "--reasoning", "env file holds a real secret", "--evidence", ".env:1::JWT_SECRET defined")
        eg("verify", self.ledger)
        eg("report", self.ledger)
        for f in ("ledger.json", "report.md", "challenge.md"):
            self.assertNotIn(secret, read(os.path.join(os.path.dirname(self.ledger), f)), f)

    def test_verify_scrubs_secrets_written_by_any_writer(self):
        secret = FAKE["{{FAKE_GENERIC}}"]
        l = load(self.ledger)
        l["checks"][0]["evidence"].append({"kind": "file", "note": "x", "source": "old-writer", "collected_at": "t",
                                           "excerpt": f"JWT_SECRET={secret}"})
        with open(self.ledger, "w") as fh:
            json.dump(l, fh)
        eg("verify", self.ledger)
        self.assertNotIn(secret, read(self.ledger))
        self.assertTrue(any(x["rule"] == "redaction" for x in load(self.ledger)["verification_log"]))

    def test_excerpt_is_captured_from_file_not_agent(self):
        eg("record", self.ledger, "--check", "BE-AUTHZ-001", "--state", "ISSUE", "--severity", "blocker", "--confidence", "high",
           "--reasoning", "GET /:id returns any order; no owner check", "--evidence", "src/routes/orders.js:11::query not scoped to user")
        ev = check(load(self.ledger), "BE-AUTHZ-001")["evidence"][-1]
        self.assertIn("SELECT * FROM orders", ev["excerpt"])
        self.assertTrue(ev["file_hash"])


class VerifyRules(unittest.TestCase):
    def setUp(self):
        self.repo = materialize("backend-express-payments")
        self.ledger = audit(self.repo)["_path"]

    def verify(self):
        eg("verify", self.ledger)
        return load(self.ledger)

    def test_agent_pass_contradicted_by_detector(self):
        eg("record", self.ledger, "--check", "PAY-IDEMP-001", "--state", "PASS", "--reasoning", "Stripe dedupes",
           "--evidence", "src/services/payments.js:6::create call")
        l = self.verify()
        self.assertEqual(check(l, "PAY-IDEMP-001")["final"]["state"], "ISSUE FOUND")
        self.assertTrue(any("contradicted" in n for n in check(l, "PAY-IDEMP-001")["final"]["notes"]))

    def test_dismissed_findings_allow_pass(self):
        c = check(load(self.ledger), "UNI-ERR-001")
        fid = str(c["findings"][0]["id"])
        eg("record", self.ledger, "--check", "UNI-ERR-001", "--state", "PASS", "--reasoning", "refund errors are handled upstream (fixture)",
           "--evidence", "src/routes/orders.js:23::try block", "--dismiss", f"{fid}::intentional for fixture")
        l = self.verify()
        self.assertEqual(check(l, "UNI-ERR-001")["final"]["state"], "PASS")

    def test_part_c_cannot_pass_on_repository_evidence(self):
        eg("record", self.ledger, "--check", "DATA-BACKUP-001", "--state", "PASS", "--reasoning", "there is a migration dir",
           "--evidence", "migrations/001_init.sql:1::schema exists")
        l = self.verify()
        self.assertEqual(check(l, "DATA-BACKUP-001")["final"]["state"], "UNVERIFIED")
        eg("record", self.ledger, "--check", "DATA-BACKUP-001", "--state", "PASS", "--evidence-kind", "user",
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
        eg("verify", clean)
        dc = disposition(load(clean))
        self.assertNotEqual(dc["label"], "READY WITHIN AUDITED SCOPE", "Part C backup check is BLOCKED; readiness must not be claimed")

    def test_signal_na_needs_confirmation_for_mandatory_high_impact(self):
        l = self.verify()
        c = check(l, "SEC-MT-001")
        self.assertEqual(c["provisional"]["state"], "NOT APPLICABLE")
        self.assertEqual(c["final"]["state"], "UNVERIFIED")
        eg("record", self.ledger, "--check", "SEC-MT-001", "--state", "NA", "--reasoning", "single-tenant: users own rows directly, no org model",
           "--evidence", "migrations/001_init.sql:1::orders keyed by user_id only")
        self.assertEqual(check(self.verify(), "SEC-MT-001")["final"]["state"], "NOT APPLICABLE")

    def test_stale_evidence_rejected(self):
        eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "fixture",
           "--evidence", "src/routes/webhooks.js:7::marks order paid")
        with open(os.path.join(self.repo, "src/routes/webhooks.js"), "w") as fh:
            fh.write("// rewritten\n" * 20)
        c = check(self.verify(), "PAY-STATE-001")
        self.assertEqual(c["final"]["state"], "UNVERIFIED")
        self.assertTrue(any("stale" in n for n in c["final"]["notes"]))

    def test_independent_verification_recorded_and_hard_mode(self):
        hard = audit(materialize("backend-express-payments"), "--depth", "hard")["_path"]
        eg("record", hard, "--check", "SEC-AUTH-001", "--state", "PASS", "--reasoning", "jwt.verify used",
           "--evidence", "src/auth.js:6::jwt.verify with secret")
        eg("verify", hard)
        self.assertEqual(check(load(hard), "SEC-AUTH-001")["final"]["state"], "UNVERIFIED")
        eg("record", hard, "--verify", "--by", "verifier", "--check", "SEC-AUTH-001", "--state", "PASS",
           "--reasoning", "re-derived: only verify() path accepts tokens", "--evidence", "src/auth.js:6::verify")
        eg("verify", hard)
        f = check(load(hard), "SEC-AUTH-001")["final"]
        self.assertEqual(f["state"], "PASS")
        self.assertTrue(f["independently_verified"])

    def test_challenge_list_omits_reasoning(self):
        eg("record", self.ledger, "--check", "PAY-STATE-001", "--state", "PASS", "--reasoning", "SECRET-REASONING-MARKER",
           "--evidence", "src/routes/webhooks.js:7::marks order paid")
        self.verify()
        with open(os.path.join(os.path.dirname(self.ledger), "challenge.md")) as fh:
            text = fh.read()
        self.assertIn("PAY-STATE-001", text)
        self.assertNotIn("SECRET-REASONING-MARKER", text)


class AcceptedRisk(unittest.TestCase):
    def test_trade_off_recorded_not_passed(self):
        repo = materialize("frontend-react-vite")
        os.makedirs(os.path.join(repo, ".engineering-guardian"))
        with open(os.path.join(repo, ".engineering-guardian", "accepted-risks.json"), "w") as fh:
            json.dump([{"check_id": "FE-A11Y-003", "reason": "internal admin tool, keyboard support scheduled Q1", "accepted_by": "dev lead",
                        "expires": "2099-01-01"},
                       {"check_id": "SEC-SECRETS-004", "reason": "we like it", "accepted_by": "dev"}], fh)
        led = audit(repo)["_path"]
        eg("verify", led)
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
        eg("audit", repo, "--out", out)
        eg("verify", os.path.join(out, "ledger.json"))
        eg("report", os.path.join(out, "ledger.json"))
        self.assertEqual(before, tree_hash(repo))
        eg("audit", repo)  # default output lives in .engineering-guardian/audits only
        self.assertEqual(before, tree_hash(repo))

    def test_git_tracked_env_file(self):
        repo = materialize("backend-express-payments", git=True)
        l = audit(repo)
        msgs = [f["message"] for f in check(l, "SEC-SECRETS-002")["findings"]]
        self.assertTrue(any("tracked by git" in m for m in msgs), msgs)

    def test_report_sections(self):
        repo = materialize("backend-express-payments")
        led = audit(repo)["_path"]
        eg("verify", led)
        eg("report", led)
        with open(os.path.join(os.path.dirname(led), "report.md")) as fh:
            md = fh.read()
        for section in ("## Disposition", "## Confirmed issues", "## Unverified requirements", "## Blocked checks",
                        "## Not-applicable decisions", "## Passed checks", "## Technology profile", "## Recommended next actions", "## Limitations"):
            self.assertIn(section, md)
        self.assertIn("src/routes/webhooks.js", md)

    def test_ledger_schema(self):
        led = audit(materialize("monorepo"))["_path"]
        eg("verify", led)
        eg("validate", "--ledger", led)


if __name__ == "__main__":
    unittest.main()
