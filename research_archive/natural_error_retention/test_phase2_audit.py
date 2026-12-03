from __future__ import annotations

import unittest

from natural_error_retention.audit_phase2_corrections import audit


class Phase2CorrectionAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = audit()
        cls.by_id = {row["case_id"]: row for row in cls.records}

    def test_all_frozen_cases_are_audited_once(self):
        self.assertEqual(11, len(self.records))
        self.assertEqual(11, len(self.by_id))
        self.assertTrue(all(row["original_mistake_genuinely_incorrect"] for row in self.records))
        self.assertTrue(all(not row["checkpoint_reveals_final_answer"] for row in self.records))

    def test_only_three_strictly_eligible_reviews_survive(self):
        accepted = {row["case_id"] for row in self.records if row["accepted"]}
        self.assertEqual({"natural_04", "natural_08", "natural_11"}, accepted)

    def test_decimal_case_is_rejected_for_wrong_target_and_no_remaining_work(self):
        row = self.by_id["natural_09"]
        self.assertFalse(row["accepted"])
        self.assertFalse(row["correction_addresses_original_mistake"])
        self.assertFalse(row["meaningful_reasoning_remains"])

    def test_final_answer_leaks_are_rejected(self):
        leaking = {row["case_id"] for row in self.records if row["correction_or_review_reveals_final_answer"]}
        self.assertEqual({"natural_01", "natural_02", "natural_03", "natural_05", "natural_06"}, leaking)
        self.assertTrue(all(not self.by_id[case_id]["accepted"] for case_id in leaking))

    def test_readiness_threshold_is_not_met(self):
        self.assertLess(sum(row["accepted"] for row in self.records), 10)


if __name__ == "__main__":
    unittest.main()
