"""Focused offline tests for Phase 3 controlled natural-error compression."""

from __future__ import annotations

import unittest
from dataclasses import dataclass

from controlled_natural_compression import (
    build_controlled_summaries,
    discover_checkpoint_numeric_errors,
)
from run_controlled_natural_compression import aggregate


@dataclass
class Count:
    token_count: int
    available: bool = True
    method: str = "mock_model_tokenizer"
    error: str | None = None
    elapsed_seconds: float = 0.0


def wordish_counter(text: str) -> Count:
    return Count(len(text.split()))


class ControlledNaturalCompressionTests(unittest.TestCase):
    checkpoint = (
        r"Compute $2^5 = 32$. Then $21 \cdot 32 = 672$. "
        r"Thus $\frac{672}{10^7} = 0.000000672$. "
        r"Continue by checking the decimal placement."
    )

    def verified_error(self) -> dict:
        report = discover_checkpoint_numeric_errors("p", self.checkpoint)
        self.assertEqual(len(report["eligible_errors"]), 1)
        return report["eligible_errors"][0]["verification_outcome"]

    def test_discovers_false_grounded_decimal_and_exact_correction(self) -> None:
        report = discover_checkpoint_numeric_errors("p", self.checkpoint)
        self.assertEqual(len(report["eligible_errors"]), 1)
        error = report["eligible_errors"][0]
        self.assertEqual(error["incorrect_equation"], r"\frac{672}{10^7} = 0.000000672")
        self.assertEqual(error["validated_correction"], r"\frac{672}{10^7} = 0.0000672")
        self.assertFalse(error["self_corrected_later"])

    def test_true_numeric_equalities_are_not_discovered_as_errors(self) -> None:
        report = discover_checkpoint_numeric_errors("p", r"Work: $21 \cdot 32 = 672$.")
        self.assertEqual(report["eligible_errors"], [])

    def test_already_rejected_example_is_not_an_eligible_natural_error(self) -> None:
        report = discover_checkpoint_numeric_errors(
            "p", r"Rejected: $\frac{672}{10^7} = 0.000000672$ is false."
        )
        self.assertEqual(report["eligible_errors"], [])
        self.assertEqual(
            report["unsupported_or_ambiguous"][0]["reason"],
            "already_labeled_rejected_not_an_adopted_step",
        )

    def test_decimal_ellipsis_is_a_valid_approximation_not_an_error(self) -> None:
        report = discover_checkpoint_numeric_errors(
            "p", r"Wait, $10^5 = 100000$. $100000 / 41 = 2439.02...$"
        )
        self.assertEqual(report["eligible_errors"], [])
        item = report["unsupported_or_ambiguous"][-1]
        self.assertEqual(item["disposition"], "rejected")
        self.assertEqual(item["category"], "valid_decimal_approximation")

    def test_explicit_rounded_result_is_not_treated_as_exact_equality(self) -> None:
        report = discover_checkpoint_numeric_errors(
            "p", r"Rounded to two places, $10 / 3 = 3.33$."
        )
        self.assertEqual(report["eligible_errors"], [])
        self.assertEqual(
            report["unsupported_or_ambiguous"][0]["category"],
            "valid_decimal_approximation",
        )

    def test_integer_quotient_with_remainder_is_ambiguous_not_verified(self) -> None:
        report = discover_checkpoint_numeric_errors(
            "p", "$9 / 6 = 1$ rem 3.\n$39 / 6 = 6$ remainder 3."
        )
        self.assertEqual(report["eligible_errors"], [])
        self.assertEqual(len(report["unsupported_or_ambiguous"]), 2)
        self.assertTrue(
            all(
                row["category"] == "integer_quotient_with_remainder"
                and row["disposition"] == "ambiguous"
                for row in report["unsupported_or_ambiguous"]
            )
        )

    def test_literal_power_errors_remain_eligible(self) -> None:
        report = discover_checkpoint_numeric_errors(
            "p", r"Count places: $10^1 = 0.1$ and then $10^2 = 0.01$."
        )
        self.assertEqual(len(report["eligible_errors"]), 2)
        self.assertTrue(
            all(row["error_category"] == "exponent_or_power_evaluation" for row in report["eligible_errors"])
        )

    def test_shared_base_and_treatment_policies_are_distinct(self) -> None:
        result = build_controlled_summaries(
            self.checkpoint, [self.verified_error()], wordish_counter, 256
        )
        self.assertTrue(result.valid, result.failure_reason)
        summaries = result.artifacts
        base = result.shared_base
        self.assertEqual(summaries["standard_compression"]["summary_text"], base)
        self.assertTrue(summaries["correction_only"]["summary_text"].startswith(base))
        self.assertTrue(summaries["error_aware_compression"]["summary_text"].startswith(base))
        self.assertNotIn("0.000000672", summaries["standard_compression"]["summary_text"])
        self.assertNotIn("0.000000672", summaries["correction_only"]["summary_text"])
        self.assertIn("Rejected:", summaries["error_aware_compression"]["summary_text"])
        self.assertIn("0.0000672", summaries["correction_only"]["summary_text"])
        self.assertTrue(all(row["summary_token_count"] <= 256 for row in summaries.values()))

    def test_budget_reduction_removes_whole_shared_facts_without_truncation(self) -> None:
        def constrained_counter(text: str) -> Count:
            # Force removal of complete facts; never ask the builder to slice text.
            return Count(300 if "2^5 = 32" in text else 100)

        result = build_controlled_summaries(
            self.checkpoint, [self.verified_error()], constrained_counter, 256
        )
        self.assertTrue(result.valid, result.failure_reason)
        self.assertTrue(all(not row["text_truncated"] for row in result.artifacts.values()))
        bases = {row["shared_base_sha256"] for row in result.artifacts.values()}
        self.assertEqual(len(bases), 1)

    def test_unsupported_symbolic_equality_is_kept_out_of_eligible_set(self) -> None:
        report = discover_checkpoint_numeric_errors("p", r"Claim: $x + 1 = 4$.")
        self.assertEqual(report["eligible_errors"], [])
        self.assertEqual(report["unsupported_or_ambiguous"][0]["reason"], "symbolic_or_context_dependent")

    def test_metrics_distinguish_trials_from_independent_problems(self) -> None:
        rows = []
        for condition in (
            "no_compression", "standard_compression", "correction_only", "error_aware_compression"
        ):
            rows.append(
                {
                    "problem_id": "p",
                    "seed": 42,
                    "condition": condition,
                    "correctness": "correct" if condition == "error_aware_compression" else "incorrect",
                    "continuation_outcome": "completed_with_answer",
                    "truncated": False,
                    "completion_tokens": 10,
                    "repeated_count": 0,
                    "repeat_unknown_count": 0,
                    "summary_token_count": None if condition == "no_compression" else 20,
                }
            )
        metrics = aggregate(rows, 1, 0)
        self.assertEqual(metrics["unique_eligible_problem_count"], 1)
        self.assertTrue(metrics["repeated_trials_are_not_independent_problem_observations"])
        self.assertEqual(
            metrics["paired_error_aware_vs_correction_only"]["error_aware_only_correct"], 1
        )


if __name__ == "__main__":
    unittest.main()
