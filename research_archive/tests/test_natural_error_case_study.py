"""Offline validation tests for the targeted natural-error case-study loader."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from config import GenerationConfig
from error_detection import VERIFICATION_VERSION
from run_natural_error_case_study import load_and_reverify_pair


class NaturalErrorCaseStudyTests(unittest.TestCase):
    def write_fixture(self, directory: Path, manual_flag: bool = False) -> None:
        (directory / "summary.json").write_text(
            json.dumps(
                {
                    "verification_version": VERIFICATION_VERSION,
                    "manual_audit_incorporated_as_verification": manual_flag,
                }
            ),
            encoding="utf-8",
        )
        (directory / "newly_verified_pairs.json").write_text(
            json.dumps(
                [
                    {
                        "problem_id": "test/number_theory/598.json",
                        "candidate_error_id": "E3",
                        "error_type": "Arithmetic error",
                        "new_status": "verified",
                        "new_method": "sympy_grounded_numeric_correction",
                        "new_reason": "Exact arithmetic",
                        "validated_correction": r"\frac{672}{10^7} = 0.0000672",
                        "claimed_incorrect_step": "0.000000672",
                        "proposed_correction": "0.000000672",
                        "relevant_reasoning_excerpt": (
                            r"*   $\frac{672}{10^7} = 0.000000672$."
                        ),
                    }
                ]
            ),
            encoding="utf-8",
        )

    def test_saved_pair_is_reverified_and_grounded(self) -> None:
        checkpoint = r"Work: *   $\frac{672}{10^7} = 0.000000672$."
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_fixture(directory)
            saved, outcome = load_and_reverify_pair(
                directory,
                "test/number_theory/598.json",
                "E3",
                checkpoint,
            )
        self.assertEqual(saved["new_status"], "verified")
        self.assertEqual(outcome["verification_status"], "verified")
        self.assertEqual(
            outcome["validated_correction"],
            r"\frac{672}{10^7} = 0.0000672",
        )
        self.assertEqual(
            outcome["claimed_incorrect_step"],
            r"\frac{672}{10^7} = 0.000000672",
        )

    def test_manual_audit_cannot_be_used_as_automatic_verification(self) -> None:
        checkpoint = r"Work: *   $\frac{672}{10^7} = 0.000000672$."
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write_fixture(directory, manual_flag=True)
            with self.assertRaisesRegex(RuntimeError, "manual audit"):
                load_and_reverify_pair(
                    directory,
                    "test/number_theory/598.json",
                    "E3",
                    checkpoint,
                )

    def test_seed_is_sent_only_when_configured(self) -> None:
        self.assertNotIn("seed", GenerationConfig(max_tokens=10).as_dict())
        self.assertEqual(
            GenerationConfig(max_tokens=10, seed=123).as_dict()["seed"], 123
        )

    def test_thinking_budget_is_sent_only_when_configured(self) -> None:
        self.assertNotIn(
            "thinking_budget_tokens", GenerationConfig(max_tokens=10).as_dict()
        )
        self.assertEqual(
            GenerationConfig(
                max_tokens=8192, thinking_budget_tokens=2048
            ).as_dict()["thinking_budget_tokens"],
            2048,
        )


if __name__ == "__main__":
    unittest.main()
