from fractions import Fraction
import json
from pathlib import Path
import unittest

from evaluation import extract_boxed_answer


HERE = Path(__file__).resolve().parent


class RankedCompressionRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.statements = json.loads((HERE / "phase1_ranked/statements.json").read_text(encoding="utf-8"))
        cls.ids = [row["id"] for row in cls.statements]
        cls.records = {
            policy: json.loads((HERE / "phase1_ranked" / f"{policy}.json").read_text(encoding="utf-8"))
            for policy in ("standard", "correction_only", "error_aware")
        }
        cls.audit = json.loads((HERE / "phase1_ranked/audit.json").read_text(encoding="utf-8"))

    def test_all_rankings_are_complete_permutations(self):
        for record in self.records.values():
            self.assertEqual(set(record["ranking"]), set(self.ids))
            self.assertEqual(len(record["ranking"]), len(set(record["ranking"])))
            self.assertEqual(record["ranking_violations"], [])

    def test_python_packing_is_source_exact_chronological_and_in_budget(self):
        order = {row["id"]: row["order"] for row in self.statements}
        for record in self.records.values():
            packed = record["packed"]
            selected = packed["selected_ids"]
            rebuilt = "\n".join(row["text"] for row in self.statements if row["id"] in selected)
            self.assertEqual(packed["summary"], rebuilt)
            self.assertEqual(selected, sorted(selected, key=order.get))
            self.assertLessEqual(packed["summary_token_count"], 256)
            self.assertIsNone(extract_boxed_answer(packed["summary"]))

    def test_dependency_groups_are_atomic(self):
        groups = {}
        for row in self.statements:
            groups.setdefault(row["group"], set()).add(row["id"])
        for record in self.records.values():
            selected = set(record["packed"]["selected_ids"])
            for members in groups.values():
                self.assertIn(len(selected & members), (0, len(members)))

    def test_observed_no_separation_is_preserved(self):
        summaries = {record["packed"]["summary"] for record in self.records.values()}
        self.assertEqual(len(summaries), 1)
        self.assertFalse(self.audit["meaningful_treatment_separation"])
        self.assertFalse(self.audit["policies"]["correction_only"]["policy_valid"])
        self.assertTrue(self.audit["policies"]["correction_only"]["rejected_numeric_value_retained"])
        self.assertFalse(self.audit["policies"]["error_aware"]["explicit_rejected_error_retained"])

    def test_exact_rate_verification(self):
        self.assertEqual(Fraction(1, 15) - Fraction(1, 48), Fraction(11, 240))
        self.assertNotEqual(Fraction(1, 33), Fraction(11, 240))


class NaturalErrorDiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = json.loads((HERE / "phase2/cohort.json").read_text(encoding="utf-8"))
        cls.audit = json.loads((HERE / "phase2/audit.json").read_text(encoding="utf-8"))

    def test_frozen_cohort_is_independent_unfinished_and_level_4_or_5(self):
        self.assertEqual(len(self.cohort), 40)
        self.assertEqual(len({row["problem_id"] for row in self.cohort}), 40)
        for row in self.cohort:
            self.assertIn(row["level"], (4, 5))
            self.assertLessEqual(row["checkpoint_tokens"], 1024)
            self.assertIsNone(extract_boxed_answer(row["checkpoint"]))

    def test_request_accounting_and_outcomes(self):
        self.assertEqual(self.audit["new_review_requests"], 39)
        self.assertEqual(self.audit["reused_reviews"], 1)
        self.assertEqual(self.audit["assessment_counts"], {
            "ambiguous": 12,
            "genuine_error": 1,
            "invalid_json": 5,
            "no_genuine_error": 22,
        })
        self.assertEqual(self.audit["structured_candidates"], 8)

    def test_only_verified_case_is_fuel_rate_error(self):
        self.assertEqual(self.audit["verified_error_count"], 1)
        case = self.audit["verified_natural_errors"][0]
        self.assertEqual(case["problem_id"], "test/prealgebra/2037.json")
        self.assertEqual(case["correct_value"], "11/240")
        self.assertTrue(case["checkpoint_unfinished"])
        self.assertFalse(case["final_answer_leakage"])
        self.assertEqual(self.audit["readiness"], "NO-GO")


if __name__ == "__main__":
    unittest.main()
