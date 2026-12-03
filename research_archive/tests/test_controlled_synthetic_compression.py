"""Offline regression tests for the frozen controlled-synthetic methodology."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from run_controlled_synthetic_compression import cached, save_cached
from synthetic_reasoning_errors import (
    CATEGORIES,
    CONDITIONS,
    build_states,
    dataset_fingerprint,
    load_dataset,
    validate_dataset,
    verify_reference_answer,
    verify_record_error,
)


DATASET = Path(__file__).resolve().parents[1] / "data" / "synthetic_reasoning_errors.jsonl"


@dataclass
class Count:
    token_count: int
    available: bool = True
    method: str = "mock_model_tokenizer"


def conservative_mock_counter(text: str) -> Count:
    return Count(len(text.split()) + 16)


class ControlledSyntheticCompressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = load_dataset(DATASET)

    def test_dataset_has_five_problems_in_each_required_category(self) -> None:
        report = validate_dataset(self.records)
        self.assertTrue(report["valid"], report["failures"])
        self.assertEqual(report["record_count"], 30)
        self.assertEqual(set(report["category_distribution"]), set(CATEGORIES))
        self.assertTrue(all(count == 5 for count in report["category_distribution"].values()))

    def test_all_errors_are_false_and_corrections_are_exactly_valid(self) -> None:
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                result = verify_record_error(record)
                self.assertEqual(result["status"], "verified", result)
                self.assertFalse(result["incorrect_claim_truth"])
                self.assertTrue(result["correction_truth"])

    def test_every_checkpoint_exactly_grounds_error_and_correction(self) -> None:
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                self.assertIn(record["injected_mistake"], record["synthetic_checkpoint"])
                self.assertIn(record["verified_correction"], record["synthetic_checkpoint"])
                self.assertIn("reject", record["synthetic_checkpoint"].lower())

    def test_reference_answers_are_independently_derived(self) -> None:
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                check = record["reference_verification"]
                self.assertNotEqual(str(check.get("expression", "")), record["reference_answer"])
                result = verify_reference_answer(record)
                self.assertEqual(result["status"], "verified", result)

    def test_rejected_approaches_are_rule_or_strategy_errors(self) -> None:
        allowed = {
            "rational_operation", "rational_simplification", "exponent_rule",
            "radical_simplification", "sequence_indexing", "series_formula",
            "series_start_index",
        }
        rejected = [record for record in self.records if record["error_structure"] == "rejected_approach"]
        self.assertGreaterEqual(len(rejected), 5)
        self.assertTrue(all(record["error_category"] in allowed for record in rejected))

    def test_remaining_work_and_no_direct_answer_correction(self) -> None:
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                self.assertGreaterEqual(len(record["remaining_reasoning_steps"]), 2)
                self.assertFalse(record["correction_directly_reveals_final_answer"])
                self.assertNotIn("\\boxed", record["synthetic_checkpoint"])
                self.assertNotIn("final answer", record["synthetic_checkpoint"].lower())
                states = build_states(record)
                for condition, state in states.items():
                    self.assertNotIn("reference answer", state.lower(), condition)
                    if condition != "no_compression":
                        for remaining_step in record["remaining_reasoning_steps"]:
                            self.assertNotIn(remaining_step, state)

    def test_treatments_share_progress_and_isolate_rejected_history(self) -> None:
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                states = build_states(record)
                self.assertEqual(set(states), set(CONDITIONS))
                for fact in record["established_valid_progress"]:
                    self.assertIn(fact, states["standard_compression"])
                    self.assertIn(fact, states["correction_only"])
                    self.assertIn(fact, states["error_aware_compression"])
                for condition in CONDITIONS[1:]:
                    self.assertIn(record["verified_correction"], states[condition])
                self.assertNotIn(record["injected_mistake"], states["standard_compression"])
                self.assertNotIn(record["injected_mistake"], states["correction_only"])
                self.assertIn(record["injected_mistake"], states["error_aware_compression"])
                self.assertEqual(
                    states["error_aware_compression"].split("\nRejected error:", 1)[0],
                    states["correction_only"],
                )

    def test_mock_measured_summaries_fit_budget(self) -> None:
        report = validate_dataset(self.records, conservative_mock_counter, 256)
        self.assertTrue(report["valid"], report["failures"])
        for row in report["records"]:
            for condition in CONDITIONS[1:]:
                self.assertLessEqual(row["token_counts"][condition], 256)

    def test_dataset_fingerprint_is_reproducible_and_order_sensitive(self) -> None:
        first = dataset_fingerprint(self.records)
        second = dataset_fingerprint(load_dataset(DATASET))
        self.assertEqual(first, second)
        self.assertNotEqual(first, dataset_fingerprint(list(reversed(self.records))))

    def test_resume_cache_requires_matching_experiment_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "continuation.json"
            payload = {"stage_status": "completed", "final_content": "answer"}
            save_cached(path, "run-a", payload)
            self.assertEqual(cached(path, "run-a"), payload)
            self.assertIsNone(cached(path, "run-b"))


if __name__ == "__main__":
    unittest.main()
