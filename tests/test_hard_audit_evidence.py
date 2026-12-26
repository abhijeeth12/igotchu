"""Tests for strengthened hard-audit evidence model and adversarial verification."""
import os
import shutil
import tempfile
import unittest

from helpers import ROOT, audit, igc
from igc.ledger import record, RecordError
from igc.verify import verify, challenge_list
from igc.util import read_json


class TestHardAuditEvidence(unittest.TestCase):
    def setUp(self):
        self.fixture = os.path.join(ROOT, "tests", "fixtures", "backend-express-payments")
        self.ledger = audit(self.fixture, "--focus", "security")
        self.ledger_path = self.ledger["_path"]
        self.temp_dir = os.path.dirname(self.ledger_path)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_rejection_of_vague_reasoning(self):
        for phrase in ("looks good", "is secure", "ok", "fine", "looks fine", "seems fine"):
            with self.assertRaises(RecordError):
                record(
                    self.ledger_path,
                    "SEC-INJ-001",
                    state="PASS",
                    reasoning=phrase,
                    evidence_specs=["src/routes/orders.js:1::query checked"],
                )

    def test_record_with_14_point_attributes(self):
        c = record(
            self.ledger_path,
            "SEC-INJ-001",
            state="PASS",
            reasoning="All database queries use parameterized placeholders ($1, $2); no string interpolation.",
            evidence_specs=["src/routes/orders.js:15::parameterized pool.query call"],
            counterevidence="Checked dynamic order filtering; raw string concatenation was not used.",
            scope_searched=["src/routes", "src/services"],
            limitations="Assumes PostgreSQL driver escaping behaves correctly.",
        )
        prov = c["provisional"]
        self.assertEqual(prov["state"], "PASS")
        self.assertIn("counterevidence", prov)
        self.assertIn("dynamic", prov["counterevidence"])
        self.assertEqual(prov["scope_searched"], ["src/routes", "src/services"])
        self.assertIn("PostgreSQL", prov["limitations"])

    def test_challenge_list_generates_adversarial_questions(self):
        # Record agent PASS on a mandatory check
        record(
            self.ledger_path,
            "BE-AUTH-001",
            state="PASS",
            reasoning="Authentication middleware jwtAuth validates incoming authorization header.",
            evidence_specs=["src/server.js:10::jwt middleware mounted"],
        )
        verified_ledger = verify(self.ledger_path, out_dir=self.temp_dir)
        challenge_content = challenge_list(verified_ledger)

        self.assertIn("Independent verification", challenge_content)
        self.assertIn("Adversarial Challenge Questions", challenge_content)
        # Should include domain-specific adversarial questions
        self.assertIn("bypass", challenge_content.lower())

    def test_hard_mode_pending_mandatory_pass_remains_in_challenge_list(self):
        hard_ledger = audit(self.fixture, "--focus", "security", "--depth", "hard")
        hard_path = hard_ledger["_path"]
        record(
            hard_path,
            "SEC-AUTH-001",
            state="PASS",
            reasoning="Verified jwtAuth middleware enforces token verification.",
            evidence_specs=["src/server.js:10::jwt middleware mounted"],
        )
        verified_ledger = verify(hard_path, out_dir=os.path.dirname(hard_path))
        sec_auth = next(c for c in verified_ledger["checks"] if c["id"] == "SEC-AUTH-001")
        self.assertEqual(sec_auth["final"]["state"], "UNVERIFIED")
        challenge_content = challenge_list(verified_ledger)
        self.assertIn("SEC-AUTH-001", challenge_content)
        self.assertIn("PASS (provisional", challenge_content)


if __name__ == "__main__":
    unittest.main()
