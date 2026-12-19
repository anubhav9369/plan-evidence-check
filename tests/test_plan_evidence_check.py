import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from plan_evidence_check import check, main  # noqa: E402

REF = "2026-12-19"


def plan(steps):
    return {"plan_id": "p", "reference_date": REF, "steps": steps}


def step(claims, risk="low", irreversible=False, sid="s1"):
    return {"id": sid, "risk": risk, "irreversible": irreversible,
            "claims": claims}


def claim(evidence, text="c"):
    return {"text": text, "evidence": evidence}


def ev(source="src", date="2026-12-18", confidence=0.95):
    return {"source": source, "date": date, "confidence": confidence}


class TestEvidenceCheck(unittest.TestCase):
    def test_supported_plan(self):
        verdict, findings = check(plan([step([claim([ev()])])]))
        self.assertEqual(verdict, "SUPPORTED")
        self.assertEqual(findings, [])

    def test_no_claims_is_warning(self):
        verdict, findings = check(plan([step([])]))
        self.assertEqual(verdict, "REVIEW")
        self.assertIn("no claims", findings[0]["message"])

    def test_missing_evidence_low_risk_warns(self):
        verdict, _ = check(plan([step([claim([])])]))
        self.assertEqual(verdict, "REVIEW")

    def test_missing_evidence_irreversible_blocks(self):
        verdict, findings = check(plan([step([claim([])], irreversible=True)]))
        self.assertEqual(verdict, "UNSUPPORTED")
        self.assertEqual(findings[0]["level"], "blocker")

    def test_missing_evidence_high_risk_blocks(self):
        verdict, _ = check(plan([step([claim([])], risk="high")]))
        self.assertEqual(verdict, "UNSUPPORTED")

    def test_unnamed_source_does_not_count(self):
        verdict, findings = check(plan([step(
            [claim([ev(source="")])], irreversible=True)]))
        self.assertEqual(verdict, "UNSUPPORTED")
        self.assertTrue(any("no named source" in f["message"] for f in findings))

    def test_future_evidence_rejected(self):
        verdict, findings = check(plan([step([claim([ev(date="2027-01-01")])])]))
        self.assertEqual(verdict, "REVIEW")
        self.assertTrue(any("future" in f["message"] for f in findings))

    def test_stale_evidence_warns(self):
        verdict, findings = check(plan([step([claim([ev(date="2026-08-01")])])]))
        self.assertEqual(verdict, "REVIEW")
        self.assertTrue(any("days old" in f["message"] for f in findings))

    def test_very_stale_on_strict_step_blocks(self):
        verdict, _ = check(plan([step(
            [claim([ev(date="2026-01-01")])], irreversible=True)]))
        self.assertEqual(verdict, "UNSUPPORTED")

    def test_low_confidence_strict_blocks(self):
        verdict, findings = check(plan([step(
            [claim([ev(confidence=0.5)])], risk="high")]))
        self.assertEqual(verdict, "UNSUPPORTED")
        self.assertTrue(any("below" in f["message"] for f in findings))

    def test_best_evidence_wins(self):
        verdict, _ = check(plan([step(
            [claim([ev(confidence=0.4), ev(source="b", confidence=0.9)])],
            risk="high")]))
        self.assertEqual(verdict, "SUPPORTED")

    def test_max_age_configurable(self):
        p = plan([step([claim([ev(date="2026-11-19")])])])
        self.assertEqual(check(p)[0], "SUPPORTED")
        self.assertEqual(check(p, max_age_days=10)[0], "REVIEW")

    def test_bad_plan_raises(self):
        with self.assertRaises(ValueError):
            check({"steps": "nope"})

    def test_cli_exit_codes(self):
        here = os.path.join(os.path.dirname(__file__), "..", "examples")
        self.assertEqual(main([os.path.join(here, "supported-plan.json")]), 0)
        self.assertEqual(main([os.path.join(here, "unsupported-plan.json")]), 2)
        self.assertEqual(main(["/nonexistent.json"]), 3)


if __name__ == "__main__":
    unittest.main()
