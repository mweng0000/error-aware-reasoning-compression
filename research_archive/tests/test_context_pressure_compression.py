"""Offline tests for Phase 6; no server or inference is used."""

from __future__ import annotations

import unittest
import uuid
from dataclasses import dataclass
from pathlib import Path

from context_pressure_reasoning_errors import (
    CATEGORIES, CHECKPOINT_FACT_IDS, COMPRESSED_CONDITIONS, contains_exact_error_claim, construct_checkpoint, construct_summary,
    dataset_fingerprint, load_dataset, validate_dataset, verify_errors, verify_reference,
)
from run_context_pressure_compression import (
    _require_frozen, fingerprint, load_cache, make_row, paired_comparison,
    planned_trial_count, save_cache,
)


DATASET = Path(__file__).resolve().parents[1] / "data" / "context_pressure_reasoning_errors.jsonl"


@dataclass
class Count:
    token_count: int
    available: bool = True
    method: str = "mock_tokenizer"
    error: str | None = None
    elapsed_seconds: float = 0.0


def word_counter(text: str) -> Count:
    return Count(len(text.split()))


class ContextPressureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = load_dataset(DATASET)

    def test_dataset_shape_and_offline_mathematics(self) -> None:
        report = validate_dataset(self.records)
        self.assertTrue(report["valid"], report["failures"])
        self.assertEqual(len(self.records), 20)
        self.assertEqual(set(report["category_distribution"]), set(CATEGORIES))
        self.assertTrue(all(count == 4 for count in report["category_distribution"].values()))
        for record in self.records:
            with self.subTest(record=record["problem_id"]):
                self.assertEqual(verify_reference(record)["status"], "verified")
                self.assertTrue(all(row["status"] == "verified" for row in verify_errors(record)))

    def test_reference_expressions_are_derivations_not_answer_self_comparisons(self) -> None:
        for record in self.records:
            check = record["reference_verification"]
            if check["method"] == "sympy_expression":
                self.assertNotEqual(str(check["expression"]).replace(" ", ""), str(record["reference_answer"]).replace(" ", ""))

    def test_checkpoint_exact_grounding_and_no_answer_marker(self) -> None:
        for record in self.records:
            checkpoint = construct_checkpoint(record)
            self.assertNotIn("\\boxed", checkpoint)
            self.assertNotIn("reference answer", checkpoint.lower())
            self.assertNotIn("priority ", checkpoint.lower())
            self.assertNotIn("depends on", checkpoint.lower())
            # Established intermediate work may legitimately reappear in the
            # complete solution; only its concluding answer step must be absent.
            self.assertNotIn(record["complete_solution"][-1], checkpoint)
            for error in record["errors"]:
                self.assertIn(error["mistake"], checkpoint)
                self.assertIn(error["correction"], checkpoint)
                self.assertIn("Rejected mistake:", checkpoint)
            for fact in record["facts"]:
                marker = f"[{fact['fact_id']}] "
                expected = fact["fact_id"] in CHECKPOINT_FACT_IDS[record["problem_id"]]
                self.assertEqual(marker in checkpoint, expected)

    def test_dependency_closed_deterministic_selection(self) -> None:
        record = self.records[0]
        first = construct_summary(record, "standard_compression", 256, word_counter)
        second = construct_summary(record, "standard_compression", 256, word_counter)
        self.assertEqual(first["summary_text"], second["summary_text"])
        self.assertEqual(first["retained_fact_ids"], second["retained_fact_ids"])
        retained = set(first["retained_fact_ids"])
        facts = {fact["fact_id"]: fact for fact in record["facts"]}
        for fact_id in retained:
            self.assertTrue(set(facts[fact_id]["dependencies"]).issubset(retained))

    def test_treatment_separation_and_shared_correction_wording(self) -> None:
        for record in self.records:
            artifacts = {condition: construct_summary(record, condition, 256, word_counter) for condition in COMPRESSED_CONDITIONS}
            for error in record["errors"]:
                self.assertFalse(contains_exact_error_claim(artifacts["standard_compression"]["summary_text"], error["mistake"]))
                self.assertFalse(contains_exact_error_claim(artifacts["correction_only"]["summary_text"], error["mistake"]))
                self.assertTrue(contains_exact_error_claim(artifacts["error_aware_compression"]["summary_text"], error["mistake"]))
                correction_line = f"Verified correction {error['correction_fact_id']}: {error['correction']}"
                self.assertIn(correction_line, artifacts["correction_only"]["summary_text"])
                self.assertIn(correction_line, artifacts["error_aware_compression"]["summary_text"])
                # Standard carries the same corrected mathematics, but no
                # correction-history label or rejected false claim.
                standard_line = f"{error['correction_fact_id']}: {error['correction']}"
                self.assertIn(standard_line, artifacts["standard_compression"]["summary_text"])
                self.assertNotIn("Verified correction", artifacts["standard_compression"]["summary_text"])

    def test_summary_budget_and_complete_fact_omission(self) -> None:
        pressured = 0
        for record in self.records:
            for condition in COMPRESSED_CONDITIONS:
                artifact = construct_summary(record, condition, 128, word_counter)
                self.assertLessEqual(artifact["summary_token_count"], 128)
                self.assertTrue(artifact["summary_valid"], artifact)
                # A deliberately tighter mock budget exercises whole-fact
                # omission. Real 128/256 pressure is measured by llama.cpp in
                # preflight; whitespace words are not model tokens.
                tight = construct_summary(record, condition, 80, word_counter)
                self.assertTrue(tight["summary_valid"], tight)
                self.assertLessEqual(tight["summary_token_count"], 80)
                pressured += int(tight["omitted_valid_fact_count"] > 0)
        self.assertGreater(pressured, 0)

    def test_error_history_cost_reports_valid_fact_displacement(self) -> None:
        from context_pressure_reasoning_errors import build_all_states

        for record in self.records:
            artifacts = build_all_states(record, (128, 256), word_counter)["summaries"]
            for budget in ("128", "256"):
                correction = set(artifacts[budget]["correction_only"]["retained_fact_ids"])
                error_aware = artifacts[budget]["error_aware_compression"]
                expected = sorted(correction - set(error_aware["retained_fact_ids"]))
                self.assertEqual(error_aware["valid_facts_displaced_vs_correction_only"], expected)
                self.assertEqual(error_aware["valid_fact_displacement_count"], len(expected))

    def test_fingerprint_is_stable_and_content_sensitive(self) -> None:
        self.assertEqual(dataset_fingerprint(self.records), dataset_fingerprint(load_dataset(DATASET)))
        changed = [dict(row) for row in self.records]
        changed[0] = {**changed[0], "difficulty": "changed"}
        self.assertNotEqual(dataset_fingerprint(self.records), dataset_fingerprint(changed))

    def test_unique_trial_plan_reuses_no_compression(self) -> None:
        self.assertEqual(planned_trial_count(20, 3, 2), 420)
        self.assertEqual(planned_trial_count(1, 1, 2), 7)

    def test_resume_cache_requires_exact_fingerprint(self) -> None:
        path = DATASET.parent.parent / "results" / f".phase6_cache_test_{uuid.uuid4().hex}.json"
        temporary = path.with_suffix(path.suffix + ".tmp")
        self.addCleanup(path.unlink, missing_ok=True)
        self.addCleanup(temporary.unlink, missing_ok=True)
        payload = {"stage_status": "completed", "final_content": "x"}
        save_cache(path, "run-a", payload)
        self.assertEqual(load_cache(path, "run-a"), payload)
        self.assertIsNone(load_cache(path, "run-b"))

    def test_model_identity_is_part_of_run_fingerprint(self) -> None:
        common = {"dataset": dataset_fingerprint(self.records), "seeds": [42, 43, 44]}
        self.assertNotEqual(
            fingerprint({**common, "model_id": "Qwen3.5-4B-Q4_K_M.gguf"}),
            fingerprint({**common, "model_id": "Qwen3.5-2B-Q4_K_M.gguf"}),
        )

    def test_model_specific_preflight_rejects_different_loaded_model(self) -> None:
        import json

        report = validate_dataset(self.records)
        base = DATASET.parent.parent / "results"
        marker = uuid.uuid4().hex
        frozen = base / f".model_preflight_frozen_{marker}.json"
        preflight = base / f".model_preflight_{marker}.json"
        self.addCleanup(frozen.unlink, missing_ok=True)
        self.addCleanup(preflight.unlink, missing_ok=True)
        frozen.write_text(json.dumps({
            "dataset_fingerprint": report["dataset_fingerprint"], "valid": True,
            "dataset_frozen": True,
        }), encoding="utf-8")
        preflight.write_text(json.dumps({
            "dataset_fingerprint": report["dataset_fingerprint"], "valid": True,
            "tokenizer_preflight_completed": True, "summary_budgets": [128, 256],
            "model_id": "Qwen3.5-2B-Q4_K_M.gguf",
        }), encoding="utf-8")
        _require_frozen(frozen, preflight, report, (128, 256), "Qwen3.5-2B-Q4_K_M.gguf")
        with self.assertRaisesRegex(RuntimeError, "does not match loaded model"):
            _require_frozen(frozen, preflight, report, (128, 256), "Qwen3.5-4B-Q4_K_M.gguf")

    def test_unknown_recurrence_is_preserved(self) -> None:
        continuation = {"stage_status": "api_failure", "truncated": False}
        evaluation = {"continuation_outcome": "api_failure", "correctness": "unknown", "extracted_answer": None}
        recurrence = [{"repeated_error_status": "unknown", "match_evidence": []}]
        row = make_row(self.records[0], 42, "no_compression", None, None, continuation, evaluation, recurrence, 700)
        self.assertEqual(row["verified_error_repeat_unknown"], 1)
        self.assertEqual(row["verified_error_repeated"], 0)

    def test_paired_comparison_uses_problem_as_independent_unit(self) -> None:
        rows = []
        for seed in (42, 43, 44):
            for condition in ("correction_only", "error_aware_compression"):
                rows.append({
                    "problem_id": "p1", "seed": seed, "condition": condition,
                    "summary_budget": 128, "correctness": "correct",
                    "verified_error_repeated": 0,
                })
        report = paired_comparison(rows, "correction_only", "error_aware_compression", 128)
        self.assertEqual(report["matched_problem_seed_pairs"], 3)
        self.assertEqual(report["independent_problem_count"], 1)
        self.assertTrue(report["repeated_seeds_are_not_independent"])


if __name__ == "__main__":
    unittest.main()
