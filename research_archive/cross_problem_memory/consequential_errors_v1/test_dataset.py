"""Exact-reference and calibration-isolation checks for the frozen cohort."""
import hashlib
import json
import unittest
from fractions import Fraction

from cross_problem_memory.consequential_errors_v1 import build_dataset as data
from cross_problem_memory.consequential_errors_v1.run_calibration import PROMPT, frozen_rows
from cross_problem_memory.consequential_errors_v1.run_evaluation import plan
from cross_problem_memory.run_evaluation import prompt_for


class DatasetTest(unittest.TestCase):
    def test_all_exact_references_and_split(self):
        cal, ev = data.rows()  # solve() uses a separate derivation for each family.
        self.assertEqual((len(cal), len(ev)), (40, 60))
        self.assertEqual(len({r["id"] for r in cal + ev}), 100)
        for family in data.SPECS:
            self.assertEqual(sum(r["family"] == family for r in cal), 4)
            self.assertEqual(sum(r["family"] == family for r in ev), 6)
        for row in cal + ev:
            _, answer, check = data.solve(row["family"], tuple(row["parameters"]))
            self.assertEqual(answer, check)
            self.assertEqual(Fraction(row["answer"]), answer)

    def test_frozen_hashes(self):
        manifest = json.loads((data.HERE / "dataset_manifest.json").read_text())
        for name in ("calibration.json", "evaluation.json"):
            raw = (data.HERE / name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest[name + "_sha256"])
        self.assertEqual(frozen_rows()[1], manifest["calibration.json_sha256"])

    def test_prompts_exclude_researcher_metadata(self):
        cal, ev = data.rows()
        for row in cal + ev:
            prompt = PROMPT.format(question=row["question"])
            self.assertNotIn("expected_reasoning", prompt)
            self.assertNotIn("plausible_misconception", prompt)
            self.assertNotIn(row["expected_reasoning"], prompt)
            self.assertNotIn(row["plausible_misconception"], prompt)
            self.assertNotIn("Reference answer:", prompt)

    def test_selected_transfer_plan_and_memory_isolation(self):
        dataset, _, selected, memories, trials = plan()
        self.assertEqual(selected, ["unequal_base_bayes"])
        self.assertEqual(len(dataset), 60)
        self.assertEqual(len(trials), 36)
        self.assertEqual({r["id"] for r, _, _ in trials},
                         {r["id"] for r in dataset if r["family"] in selected})
        for family in selected:
            correction = memories[family]["correction_only"]
            aware = memories[family]["error_aware"]
            self.assertTrue(aware.startswith(correction + "\n"))
            self.assertIn("Previous mistake, rejected:", aware)
            self.assertNotIn("Previous mistake", correction)
        counts = json.loads((data.HERE / "memory_token_counts.json").read_text())["counts"]
        for family in selected:
            self.assertLessEqual(counts[family]["correction_only"], 256)
            self.assertLessEqual(counts[family]["error_aware"], 256)
        for row, condition, _ in trials:
            memory = "" if condition == "no_memory" else memories[row["family"]][condition]
            prompt = prompt_for(row["question"], memory)
            self.assertIn(row["question"], prompt)
            self.assertNotIn(row["expected_reasoning"], prompt)
            self.assertNotIn(row["plausible_misconception"], prompt)


if __name__ == "__main__":
    unittest.main()
