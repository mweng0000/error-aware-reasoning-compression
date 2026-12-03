"""The paired factorial estimate must use problems, with seeds repeated within them."""

import unittest

from analysis.generate_controlled_injection_analysis import paired_effects


class PairedEffectsTests(unittest.TestCase):
    def test_problem_level_interaction(self):
        conditions = ("injected_standard_128", "injected_error_aware_128",
                      "original_standard_128", "original_error_aware_128",
                      "original_uncompressed", "injected_uncompressed")
        rows = []
        for pid in ("p1", "p2"):
            for seed in (42, 43):
                for condition in conditions:
                    correct = (pid == "p1" and condition == "injected_error_aware_128")
                    rows.append({"problem_id": pid, "seed": seed, "condition": condition,
                                 "correctness": "correct" if correct else "incorrect"})
        result = paired_effects(rows, 128)
        self.assertEqual(result["problems"], 2)
        self.assertEqual(result["primary_wins"], 1)
        self.assertEqual(result["primary_ties"], 1)
        self.assertEqual(result["primary_mean_problem_difference"], 0.5)
        self.assertEqual(result["interaction_mean"], 0.5)


if __name__ == "__main__":
    unittest.main()
