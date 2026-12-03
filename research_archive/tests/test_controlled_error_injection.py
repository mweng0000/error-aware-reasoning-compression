"""Integrity tests for the controlled rejected-product injection."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from controlled_error_injection import inject_rejected_error, inject_rejected_product
from extractive_natural_compression import construct_extractive_summary
from inference import TokenCountResult
from run_controlled_error_injection import audit_pair
from scan_controlled_injection_sources import final_answer_leaked
from run_natural_reasoning_compression import cache_get, cache_put


class WordTokenizer:
    def count_tokens(self, text):
        return TokenCountResult(len(text.split()), True, "mock", None, 0.0)


class InjectionTests(unittest.TestCase):
    def setUp(self):
        self.original = (
            "We simplify the radicals.\n"
            "The first factorization is $80 = 16 \\times 5$.\n"
            "Hence $\\sqrt{80}=4\\sqrt{5}$.\n"
            "The second is $45 = 9 \\times 5$.\n"
            "Next we must simplify the second radical and combine terms."
        )

    def test_false_step_and_original_correction_are_verified(self):
        result = inject_rejected_product(self.original)
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_evidence"]["correct_product"], 80)
        self.assertEqual(result["verification_evidence"]["rejected_product"], 96)
        self.assertFalse(result["verification_evidence"]["rejected_equality_holds"])
        self.assertIn(result["correction"], result["original_span"])
        self.assertEqual(result["injected_checkpoint"].replace(result["insertion"], "", 1), self.original)
        self.assertEqual(result["error_provenance"], "controlled_injection")

    def test_no_unverified_or_ungrounded_correction(self):
        bad = self.original.replace("80 = 16", "81 = 16").replace("45 = 9", "46 = 9")
        self.assertFalse(inject_rejected_product(bad)["valid"])
        self.assertEqual(inject_rejected_product("Only qualitative reasoning.")["reason"],
                         "no_verified_grounded_product")

    def test_no_boxed_answer_introduced(self):
        result = inject_rejected_product(self.original)
        self.assertNotIn("\\boxed", result["injected_checkpoint"])
        self.assertNotIn("final answer", result["injected_checkpoint"].lower())

    def test_matched_treatments_and_budget_enforcement(self):
        injection = inject_rejected_product(self.original)
        for budget in (18, 36):
            standard = construct_extractive_summary(WordTokenizer(), "Simplify radicals",
                injection["injected_checkpoint"], "standard", budget)
            aware = construct_extractive_summary(WordTokenizer(), "Simplify radicals",
                injection["injected_checkpoint"], "error_aware", budget)
            audit = audit_pair(self.original, injection, standard, aware)
            self.assertTrue(audit["source_faithful"])
            self.assertTrue(audit["budget_enforced"])
            self.assertTrue(audit["identical_segmentation"])
            self.assertTrue(audit["identical_ranking_parameters"])
            self.assertTrue(audit["original_preserved"])
            self.assertLessEqual(standard["summary_token_count"], budget)
            self.assertLessEqual(aware["summary_token_count"], budget)

    def test_cache_signature_compatibility(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "checkpoint.json"
            cache_put(path, "source-v1", {"checkpoint_reasoning": self.original})
            self.assertEqual(cache_get(path, "source-v1")["checkpoint_reasoning"], self.original)
            self.assertIsNone(cache_get(path, "different-source-v2"))

    def test_expanded_exact_identity_types(self):
        cases = {
            "addition": r"2+3=5",
            "sign_error": r"9-4=5",
            "multiplication": r"4 \times 5=20",
            "division": r"1800 \div 25=72",
            "rational_arithmetic": r"\frac{1}{2}+\frac{1}{3}=\frac{5}{6}",
            "integer_exponent": r"2^3=8",
            "factorization": r"x^2-5x+6=(x-2)(x-3)",
            "algebraic_expansion_or_simplification": r"2(x+3)=2x+6",
        }
        for kind, equation in cases.items():
            with self.subTest(kind=kind):
                original = (f"We establish ${equation}$.\n"
                            "This relation is useful for the next step.\n"
                            "Let $y=2x+1$ and combine the remaining constraints.\n"
                            "We still need to simplify $y+3$.")
                result = inject_rejected_error(original)
                self.assertTrue(result["valid"], result)
                self.assertEqual(result["error_type"], kind)
                self.assertTrue(result["verification_evidence"]["correct_identity_holds"])
                self.assertFalse(result["verification_evidence"]["rejected_identity_holds"])
                self.assertEqual(result["injected_checkpoint"].replace(result["insertion"], "", 1), original)

    def test_ambiguous_expression_is_skipped(self):
        original = "Let $\\sin(x)=1$ and continue.\nNext $y=x+1$.\nMore $z=y+2$."
        self.assertFalse(inject_rejected_error(original)["valid"])

    def test_equation_transformation_uses_exact_solution_sets(self):
        original = ("Start with $2x+4=10$.\n"
                    "Subtract four: $2x=6$.\n"
                    "The next equation still needs solving.\n"
                    "Check the original equation after solving it.\n"
                    "Let $y=2x$ for the next step.")
        result = inject_rejected_error(original)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["error_type"], "equation_transformation")
        self.assertIn("solution sets", result["verification_evidence"]["rejected_difference"])

    def test_unstated_variable_denominator_domain_is_skipped(self):
        original = (r"Cancel $\frac{(a-b)(a-c)}{(a-b)(a-c)}=1$." "\n"
                    r"Then $x=y+1$." "\n" r"Finally $z=x+2$.")
        result = inject_rejected_error(original)
        self.assertFalse(result["valid"], result)

    def test_unboxed_isolated_final_answer_is_rejected_offline(self):
        self.assertTrue(final_answer_leaked(r"From $r^2=5$ we get $r=\sqrt{5}$.", r"\sqrt{5}"))
        self.assertFalse(final_answer_leaked(r"We have $r^2=5$ and must continue.", r"\sqrt{5}"))


if __name__ == "__main__":
    unittest.main()
