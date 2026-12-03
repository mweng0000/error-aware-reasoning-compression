import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class ExploratoryControlledStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = json.loads((HERE / "exploratory_development_v1/candidate_cohort.json").read_text(encoding="utf-8"))
        cls.artifact = json.loads((HERE / "exploratory_development_v1/controlled_states.json").read_text(encoding="utf-8"))

    def test_eight_candidates_are_frozen_but_threshold_remains_ten(self):
        self.assertEqual(self.cohort["recovery_candidates_frozen"], 8)
        self.assertEqual(self.cohort["readiness_threshold_for_expanded_evaluation"], 10)
        self.assertFalse(self.cohort["expanded_evaluation_ready"])

    def test_answer_leaking_candidate_is_rejected(self):
        row = next(x for x in self.cohort["records"] if x["case_id"] == "natural_02")
        self.assertFalse(row["accepted_for_states"])
        self.assertIn("sum as 14", row["failure"])

    def test_seven_independent_five_condition_records(self):
        rows = self.artifact["records"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(len({x["problem_id"] for x in rows}), 7)
        self.assertTrue(all(len(x["states"]) == 5 for x in rows))

    def test_compressed_pair_diff_is_only_rejected_history(self):
        for row in self.artifact["records"]:
            co = row["states"]["compressed_correction_only"]
            ea = row["states"]["compressed_error_aware"]
            suffix = row["compressed_pair_audit"]["error_history_suffix"]
            self.assertEqual(ea, co + suffix)
            self.assertNotIn("Rejected natural-error history:", co)

    def test_token_budget_and_manual_audit(self):
        for row in self.artifact["records"]:
            self.assertLessEqual(row["token_counts"]["compressed_correction_only"], 256)
            self.assertLessEqual(row["token_counts"]["compressed_error_aware"], 256)
            self.assertTrue(all(row["compressed_pair_audit"].values()))

    def test_provenance_is_preserved(self):
        values = {x["correction_provenance"] for x in self.artifact["records"]}
        self.assertEqual(values, {"model_generated", "extracted_from_model_review", "independently_constructed"})


if __name__ == "__main__":
    unittest.main()
