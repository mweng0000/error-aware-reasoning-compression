from __future__ import annotations

import json
from pathlib import Path
import unittest

from natural_error_retention.discover_existing import DATASET, candidate_specs, complete_trace_inventory, sha_text, verify_specs
from natural_error_retention.review_corrections import prompt_for
from dataset import read_cached_dataset

HERE = Path(__file__).resolve().parent


class OfflineDiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = {str(row["unique_id"]): row for row in read_cached_dataset(DATASET)}
        cls.inventory, cls.traces = complete_trace_inventory(cls.dataset)
        cls.records = verify_specs(candidate_specs(cls.traces), cls.dataset)

    def test_complete_trace_inventory_is_reproducible(self):
        self.assertEqual(166, len(self.inventory))
        self.assertEqual(144, len({row["problem_id"] for row in self.inventory}))
        self.assertEqual(49, sum(row["level"] in (4, 5) for row in self.inventory))
        candidates = json.loads((HERE / "phase1/complete_trace_numeric_candidates.json").read_text(encoding="utf-8"))["records"]
        self.assertEqual(3, len(candidates))

    def test_eligible_cases_are_independent_and_unfinished(self):
        self.assertEqual(11, len(self.records))
        self.assertEqual(11, len({row["problem_id"] for row in self.records}))
        self.assertTrue(all(row["prefix_is_verbatim"] for row in self.records))
        self.assertTrue(all(row["objective_error_verified"] for row in self.records))
        self.assertTrue(all(row["meaningful_remaining_work"] for row in self.records))
        self.assertTrue(all(not row["answer_leakage"] for row in self.records))

    def test_prefix_hashes_and_cutoffs_are_consistent(self):
        for row in self.records:
            self.assertEqual(row["checkpoint_cutoff"], len(row["checkpoint"]))
            self.assertEqual(row["checkpoint_sha256"], sha_text(row["checkpoint"]))
            self.assertEqual(row["mistake_start"] + len(row["marker"]), row["checkpoint_cutoff"])

    def test_review_prompt_has_only_problem_and_prefix(self):
        for row in self.records:
            prompt = prompt_for(row)
            self.assertIn(row["problem"], prompt)
            self.assertIn(row["checkpoint"], prompt)
            self.assertNotIn(row["reference_answer_sha256"], prompt)

    def test_saved_artifacts_match_fresh_discovery(self):
        saved = json.loads((HERE / "phase1/eligible_cases.json").read_text(encoding="utf-8"))["records"]
        self.assertEqual(self.records, saved)


if __name__ == "__main__":
    unittest.main()
