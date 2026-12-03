"""Offline tests for the final natural-reasoning compression experiment."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from natural_reasoning_compression import (
    checkpoint_prompt,
    summary_prompt,
    treatment_separation,
    validate_natural_summary,
)
from config import GenerationConfig
from inference import InferenceResult
from natural_reasoning_compression import generate_natural_checkpoint
from run_natural_reasoning_compression import challenging_pool, select_records


class Count:
    available = True
    method = "mock_model_tokenizer"

    def __init__(self, count: int) -> None:
        self.token_count = count


class Client:
    def count_tokens(self, text: str) -> Count:
        return Count(len(text.split()))


class CheckpointClient(Client):
    def chat(self, **kwargs):
        return InferenceResult(
            reasoning_content="After several useful deductions, so the answer is 40.",
            final_content="", reasoning_present=True, reasoning_status="present",
            prompt_tokens=10, completion_tokens=12, total_tokens=22,
            elapsed_seconds=0.1, model_id="mock", finish_reason="length",
            truncated=True, raw_response={},
        )


class NaturalReasoningCompressionTests(unittest.TestCase):
    def test_checkpoint_prompt_requests_natural_partial_reasoning_without_hints(self) -> None:
        prompt = checkpoint_prompt("Find x.")
        self.assertIn("do not provide or state the final answer", prompt)
        self.assertNotIn("mistake", prompt.casefold())
        self.assertNotIn("correction", prompt.casefold())
        self.assertNotIn("reference answer", prompt.casefold())

    def test_checkpoint_rejects_plain_unboxed_answer_claim(self) -> None:
        artifact = generate_natural_checkpoint(
            CheckpointClient(), "Find the value.", "mock",
            GenerationConfig(max_tokens=1024), minimum_tokens=1,
        )
        self.assertFalse(artifact["checkpoint_valid"])
        self.assertIn("explicit_answer_claim_in_reasoning", artifact["eligibility_violations"])

    def test_prompt_fairness_differs_only_in_error_priority_policy(self) -> None:
        standard = summary_prompt("P", "R", "standard", 128)
        aware = summary_prompt("P", "R", "error_aware", 128)
        self.assertIn("Original problem:\nP\n\nPrevious reasoning:\nR", standard)
        self.assertIn("Original problem:\nP\n\nPrevious reasoning:\nR", aware)
        self.assertIn("explicitly prioritizing", aware)
        self.assertNotIn("explicitly prioritizing", standard)
        for text in (standard, aware):
            self.assertIn("Do not solve additional steps", text)
            self.assertIn("128 model tokens", text)

    def test_summary_budget_and_numeric_faithfulness(self) -> None:
        source = "Let x=3. Substitution gives 2x=6, and the quadratic still needs solving."
        valid = validate_natural_summary(Client(), "We have x=3 and 2x=6; solve the quadratic next.", "Find x", source, 128)
        self.assertTrue(valid.valid, valid)
        oversized = validate_natural_summary(Client(), " ".join(["reasoning"] * 129), "P", source, 128)
        self.assertIn("summary_budget_exceeded", oversized.violations)
        novelty = validate_natural_summary(Client(), "The new calculation is 2x=17 and needs checking.", "P", source, 128)
        self.assertIn("novel_numeric_information", novelty.violations)
        answer = validate_natural_summary(Client(), "Thus, the original price was 36.", "Price problem", "Set up 0.4x=14.4.", 128)
        self.assertIn("explicit_answer_claim", answer.violations)

    def test_error_aware_is_not_required_to_contain_error_markers(self) -> None:
        separation = treatment_separation("Continue by factoring x squared.", "Continue by factoring x squared.")
        self.assertTrue(separation["texts_identical"])
        self.assertFalse(separation["error_aware_has_more_error_history_markers"])

    def test_level_filter_and_development_evaluation_separation(self) -> None:
        records = [
            {"unique_id": f"p{i}", "problem": "P", "solution": "S", "answer": "1",
             "subject": "Algebra", "level": level}
            for i, level in enumerate([2, 4, 5, 4, 5, 4])
        ]
        self.assertEqual({row["level"] for row in challenging_pool(records)}, {4, 5})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dev = select_records(records, "development", 2, 7, root / "dev.json")
            dev_ids = {row["unique_id"] for row in dev}
            evaluation = select_records(records, "evaluation", 2, 8, root / "eval.json", dev_ids)
            self.assertTrue(dev_ids.isdisjoint({row["unique_id"] for row in evaluation}))


if __name__ == "__main__":
    unittest.main()
