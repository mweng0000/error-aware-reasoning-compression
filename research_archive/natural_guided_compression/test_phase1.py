from fractions import Fraction
import json
from pathlib import Path
import unittest

from natural_guided_compression.phase1 import reconstruct


HERE = Path(__file__).resolve().parent


class Phase1ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.statements = json.loads((HERE / "phase1/statements.json").read_text(encoding="utf-8"))

    def load(self, policy):
        return json.loads((HERE / "phase1" / f"{policy}.json").read_text(encoding="utf-8"))

    def test_exact_math_verification(self):
        self.assertEqual(Fraction(1, 15) - Fraction(1, 48), Fraction(11, 240))
        self.assertNotEqual(Fraction(1, 33), Fraction(11, 240))

    def test_reconstruction_is_selected_source_only(self):
        for policy in ("standard", "correction_only", "error_aware"):
            record = self.load(policy)
            attempt = record["attempts"][-1]
            self.assertEqual(
                attempt["reconstructed_summary"],
                reconstruct(self.statements, attempt["parsed_selected_ids"]),
            )

    def test_policy_outcomes(self):
        correction = self.load("correction_only")
        self.assertTrue(correction["valid"])
        self.assertNotIn("S09", correction["selected_ids"])
        self.assertIn("S10", correction["selected_ids"])
        self.assertLessEqual(correction["summary_token_count"], 256)
        error_aware = self.load("error_aware")
        self.assertFalse(error_aware["valid"])
        self.assertIn("over_budget:314", error_aware["attempts"][-1]["violations"])

    def test_request_limit_and_no_silent_truncation(self):
        records = [self.load(policy) for policy in ("standard", "correction_only", "error_aware")]
        self.assertEqual(sum(len(row["attempts"]) for row in records), 5)
        for row in records:
            for attempt in row["attempts"]:
                self.assertEqual(attempt["response"]["finish_reason"], "stop")
                self.assertFalse(attempt["response"]["truncated"])


if __name__ == "__main__":
    unittest.main()
