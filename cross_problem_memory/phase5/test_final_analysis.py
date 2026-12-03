"""Focused regression checks for problem-level paired analysis."""
import unittest

from cross_problem_memory.phase5.final_analysis import paired_stats


class PairedAnalysisTests(unittest.TestCase):
    def test_seeds_remain_with_their_problem(self):
        rows = {}
        for number in range(21, 31):
            values = {("a", 42): False, ("a", 43): False,
                      ("b", 42): False, ("b", 43): False}
            if number == 21:
                values[("a", 42)] = True
            if number == 22:
                values[("b", 43)] = True
            rows[("rate_problems", f"rate_problems_{number:02d}")] = values
        result = paired_stats(rows, ("rate_problems",), "a", "b")
        self.assertEqual(result["difference"], 0)
        self.assertEqual((result["a_better"], result["b_better"], result["tie"]), (1, 1, 8))
        self.assertEqual(result["sign_test_p_two_sided"], 1)
        self.assertEqual(result, paired_stats(rows, ("rate_problems",), "a", "b"))


if __name__ == "__main__":
    unittest.main()
