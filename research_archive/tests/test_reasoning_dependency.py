"""Unit checks for the frozen problem-only diagnostic and paired analysis."""

from __future__ import annotations

import unittest

from analysis.generate_reasoning_dependency_analysis import compare, validate_rows
from run_reasoning_dependency_baseline import problem_only_prompt


class ReasoningDependencyTests(unittest.TestCase):
    def test_problem_only_prompt_has_boxed_answer_without_state(self) -> None:
        prompt = problem_only_prompt("Find 2+3.")
        self.assertIn("Find 2+3.", prompt)
        self.assertIn(r"\boxed{}", prompt)
        for forbidden in ("checkpoint", "prior reasoning", "prior state", "summary", "error history"):
            self.assertNotIn(forbidden, prompt.lower())

    def test_paired_accuracy_uses_problem_as_unit(self) -> None:
        rows = []
        for pid, baseline, assisted in (("a", (False, False), (True, True)),
                                        ("b", (True, True), (False, False))):
            for seed, b, a in zip((42, 43), baseline, assisted):
                for condition, correct in (("problem_only", b), ("original_uncompressed", a)):
                    rows.append({"problem_id": pid, "condition": condition, "seed": seed,
                                 "correctness": "correct" if correct else "incorrect",
                                 "completion_tokens": 100})
        effect = compare(rows, "original_uncompressed")
        self.assertEqual(effect["problems"], 2)
        self.assertEqual((effect["wins"], effect["losses"], effect["ties"]), (1, 1, 0))
        self.assertEqual(effect["mean_accuracy_difference"], 0)
        self.assertEqual(effect["consistent_help_both_seeds"], ["a"])
        self.assertEqual(effect["consistent_harm_both_seeds"], ["b"])

    def test_complete_factorial_row_validation(self) -> None:
        from analysis.generate_reasoning_dependency_analysis import CONDITIONS
        rows = [{"problem_id": str(i), "condition": condition, "seed": seed}
                for i in range(30) for condition in CONDITIONS for seed in (42, 43)]
        validate_rows(rows, {str(i) for i in range(30)})
        with self.assertRaises(RuntimeError):
            validate_rows(rows[:-1], {str(i) for i in range(30)})


if __name__ == "__main__":
    unittest.main()
