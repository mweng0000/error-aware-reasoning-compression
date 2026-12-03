from __future__ import annotations

import unittest

from natural_error_retention.audit_correction_recovery import recovered_records


class CorrectionRecoveryAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = recovered_records()
        cls.by_id = {row["case_id"]: row for row in cls.records}

    def test_original_model_review_success_rate_is_unchanged(self):
        self.assertEqual(3, sum(row["original_phase2_model_review_accepted"] for row in self.records))

    def test_eight_cases_are_eligible_after_recovery(self):
        eligible = {row["case_id"] for row in self.records if row["eligible_after_offline_recovery"]}
        self.assertEqual({"natural_01", "natural_02", "natural_03", "natural_04", "natural_07", "natural_08", "natural_10", "natural_11"}, eligible)

    def test_five_recoveries_are_reported_separately(self):
        recovered = {row["case_id"] for row in self.records if row["newly_recovered"]}
        self.assertEqual({"natural_01", "natural_02", "natural_03", "natural_07", "natural_10"}, recovered)

    def test_answer_revealing_cases_remain_rejected(self):
        self.assertFalse(self.by_id["natural_06"]["eligible_after_offline_recovery"])
        self.assertFalse(self.by_id["natural_09"]["eligible_after_offline_recovery"])

    def test_tangram_case_remains_rejected_for_false_surrounding_context(self):
        self.assertFalse(self.by_id["natural_05"]["eligible_after_offline_recovery"])
        self.assertIn("materially false", self.by_id["natural_05"]["meaningful_remaining_work"])

    def test_two_more_cases_are_needed(self):
        self.assertEqual(2, 10 - sum(row["eligible_after_offline_recovery"] for row in self.records))


if __name__ == "__main__":
    unittest.main()
