import unittest

from extractive_natural_compression import (
    checkpoint_eligibility, construct_extractive_summary, segment_checkpoint,
)
from inference import TokenCountResult


class WordTokenizer:
    def count_tokens(self, text):
        return TokenCountResult(len(text.split()), True, "mock", None, 0.0)


class ExtractiveNaturalCompressionTests(unittest.TestCase):
    def setUp(self):
        self.problem = "Solve for x subject to the equation and check the result."
        self.checkpoint = (
            "Thinking Process:\n"
            "Analyze the Request: provide partial reasoning and no final answer.\n"
            "Let x satisfy 3x + 5 = 20.\n"
            "Subtracting 5 gives 3x = 15.\n"
            "Wait, dividing by 5 would give x = 3, but that uses the wrong divisor.\n"
            "The coefficient is 3, so divide both sides by 3.\n"
            "Next, solve the corrected equation and check the original constraint."
        )

    def test_meta_is_consistently_excluded(self):
        spans = segment_checkpoint(self.problem, self.checkpoint)
        self.assertTrue(any(span.is_meta for span in spans))
        for policy in ("standard", "error_aware"):
            result = construct_extractive_summary(
                WordTokenizer(), self.problem, self.checkpoint, policy, 35)
            self.assertNotIn("Analyze the Request", result["summary_text"])
            self.assertNotIn("Thinking Process", result["summary_text"])

    def test_summaries_are_verbatim_ordered_and_budgeted(self):
        result = construct_extractive_summary(
            WordTokenizer(), self.problem, self.checkpoint, "standard", 30)
        self.assertTrue(result["valid"])
        self.assertLessEqual(result["summary_token_count"], 30)
        positions = [self.checkpoint.index(span["text"]) for span in result["selected_spans"]]
        self.assertEqual(positions, sorted(positions))
        self.assertTrue(all(span["text"] in self.checkpoint for span in result["selected_spans"]))

    def test_error_weight_can_change_selection_without_changing_algorithm(self):
        checkpoint = (
            "Substitute y = x + 4 into the equation and simplify.\n"
            "The remaining equation is quadratic.\n"
            "Wait, x = 3 was wrong.\n"
            "Use x = 4.\n"
            "Next factor the resulting polynomial."
        )
        standard = construct_extractive_summary(
            WordTokenizer(), self.problem, checkpoint, "standard", 12)
        aware = construct_extractive_summary(
            WordTokenizer(), self.problem, checkpoint, "error_aware", 12)
        self.assertNotEqual(standard["selected_span_ids"], aware["selected_span_ids"])
        self.assertGreaterEqual(aware["error_spans_retained"], standard["error_spans_retained"])

    def test_completed_then_suppressed_checkpoint_is_ineligible(self):
        result = checkpoint_eligibility(
            "We obtain P = 36. Wait, I should not state the final answer yet."
        )
        self.assertFalse(result["eligible"])
        self.assertIn("internally_completed_then_suppressed", result["violations"])


if __name__ == "__main__":
    unittest.main()
