"""Check fixed-memory and request-plan isolation without inference."""
from __future__ import annotations

import json
import unittest

from .build_dataset import HERE
from .run_evaluation import CONDITIONS, SEEDS, memory_for, prompt_for


class IsolationTests(unittest.TestCase):
    def test_memories_share_identical_correction(self):
        specs = json.loads((HERE / "memories.json").read_text(encoding="utf-8"))["families"]
        counts = json.loads((HERE / "memory_token_counts.json").read_text(encoding="utf-8"))["counts"]
        for family, spec in specs.items():
            core = memory_for(spec, "correction_only")
            error_aware = memory_for(spec, "error_aware")
            self.assertTrue(error_aware.startswith(core + "\n"), family)
            self.assertEqual(memory_for(spec, "no_memory"), "")
            self.assertIn("rejected", error_aware)
            self.assertNotIn("rejected", core)
            self.assertLessEqual(counts[family]["error_aware"], 256)
            self.assertLessEqual(counts[family]["correction_only"], 256)

    def test_evaluation_plan_is_frozen_and_bounded(self):
        calibration = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
        evaluation = json.loads((HERE / "evaluation.json").read_text(encoding="utf-8"))
        selected = json.loads((HERE / "misconception_records.json").read_text(encoding="utf-8"))["selected_families"]
        planned = [row for family in selected for row in [x for x in evaluation if x["family"] == family][:3]]
        self.assertEqual(len(planned), 3 * len(selected))
        self.assertFalse({x["id"] for x in planned} & {x["id"] for x in calibration})
        self.assertLessEqual(len(planned) * len(CONDITIONS) * len(SEEDS), 54)

    def test_prompt_exposes_only_question_and_assigned_memory(self):
        row = json.loads((HERE / "evaluation.json").read_text(encoding="utf-8"))[0]
        memory = "A fixed transferable correction."
        plain = prompt_for(row["question"], "")
        with_memory = prompt_for(row["question"], memory)
        self.assertEqual(with_memory, plain + "\n\nMemory from a previous related problem:\n" + memory)
        self.assertNotIn("expected_reasoning", plain)
        self.assertNotIn(row["plausible_misconception"], plain)

    def test_saved_requests_match_frozen_plan(self):
        dataset = {r["id"]: r for r in json.loads((HERE / "evaluation.json").read_text(encoding="utf-8"))}
        specs = json.loads((HERE / "memories.json").read_text(encoding="utf-8"))["families"]
        saved = [json.loads(p.read_text(encoding="utf-8")) for p in (HERE / "evaluation_responses").glob("*.json")]
        self.assertEqual(len(saved), 36)
        self.assertEqual(len({r["key"] for r in saved}), 36)
        for trial in saved:
            row = dataset[trial["id"]]
            assigned = memory_for(specs[row["family"]], trial["condition"])
            self.assertEqual(trial["memory"], assigned)
            self.assertEqual(trial["prompt"], prompt_for(row["question"], assigned))
            self.assertIn(trial["seed"], SEEDS)
            self.assertEqual(trial["generation"]["temperature"], 0.6)
            self.assertEqual(trial["generation"]["max_tokens"], 4096)


if __name__ == "__main__":
    unittest.main()
