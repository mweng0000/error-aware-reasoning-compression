"""Verify frozen transfer execution and audited metric accounting."""
import hashlib
import json
import unittest

from cross_problem_memory.run_evaluation import prompt_for
from .build_dataset import HERE


class TransferResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((HERE / "dataset_manifest.json").read_text())
        cls.refs = {r["id"]: r for r in json.loads((HERE / "evaluation.json").read_text())}
        cls.memories = json.loads((HERE / "memories.json").read_text())["families"]
        cls.audit = json.loads((HERE / "recurrence_audit.json").read_text())["trials"]
        cls.results = json.loads((HERE / "results.json").read_text())

    def test_all_36_trials_match_frozen_inputs(self):
        self.assertEqual(len(self.audit), 36)
        fingerprint = hashlib.sha256((HERE / "evaluation.json").read_bytes()).hexdigest()
        self.assertEqual(fingerprint, self.manifest["evaluation.json_sha256"])
        for key, reviewed in self.audit.items():
            saved = json.loads((HERE / "evaluation_responses" / f"{key}.json").read_text())
            memory = "" if saved["condition"] == "no_memory" else self.memories[saved["family"]][saved["condition"]]
            self.assertEqual(saved["dataset_fingerprint"], fingerprint)
            self.assertEqual(saved["model"], "<LOCAL_USER>\\models\\Qwen3.5-2B-Q4_K_M.gguf")
            self.assertEqual(saved["response"]["model_id"], saved["model"])
            self.assertEqual(saved["memory"], memory)
            self.assertEqual(saved["prompt"], prompt_for(self.refs[saved["id"]]["question"], memory))
            self.assertEqual(saved["generation"]["temperature"], 0.6)
            self.assertEqual(saved["generation"]["max_tokens"], 4096)
            self.assertEqual(saved["generation"]["thinking_budget_tokens"], 2048)
            self.assertIn(saved["seed"], (42, 43))
            self.assertEqual(reviewed["total_tokens"], reviewed["input_tokens"] + reviewed["generated_tokens"])
            self.assertEqual(reviewed["memory_tokens"], saved["memory_tokens"])
        self.assertEqual(len(list((HERE / "evaluation_responses").glob("*.json"))), 36)

    def test_condition_and_problem_accounting(self):
        for condition in ("no_memory", "correction_only", "error_aware"):
            rows = [r for r in self.audit.values() if r["condition"] == condition]
            summary = self.results["conditions"][condition]
            self.assertEqual(len(rows), 12)
            self.assertEqual(summary["input_tokens"], sum(r["input_tokens"] for r in rows))
            self.assertEqual(summary["generated_tokens"], sum(r["generated_tokens"] for r in rows))
            self.assertEqual(summary["total_tokens"], sum(r["total_tokens"] for r in rows))
        for problem, conditions in self.results["problems"].items():
            for condition in ("no_memory", "correction_only", "error_aware"):
                self.assertEqual(conditions[condition]["seed_42"]["final_answer_status"],
                                 self.audit[f"{problem}__{condition}__seed_42"]["final_answer_status"])
                self.assertEqual(conditions[condition]["seed_43"]["recurrence"],
                                 self.audit[f"{problem}__{condition}__seed_43"]["recurrence"])

    def test_unsettled_boxed_answer_is_unknown(self):
        row = self.audit["unequal_base_bayes_06__error_aware__seed_42"]
        self.assertEqual(row["automatic_answer_status"], "incorrect")
        self.assertEqual(row["final_answer_status"], "unknown")
        self.assertTrue(row["truncated"])


if __name__ == "__main__":
    unittest.main()
