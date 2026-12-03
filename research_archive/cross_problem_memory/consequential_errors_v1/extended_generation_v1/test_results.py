"""Check frozen-input isolation and audited 8192-token result accounting."""
import json
import unittest

from .run import HERE, PARENT


class ExtendedGenerationTests(unittest.TestCase):
    def test_all_requests_change_only_generation_limit(self):
        new_paths = sorted((HERE / "evaluation_responses").glob("*.json"))
        self.assertEqual(len(new_paths), 36)
        for path in new_paths:
            new = json.loads(path.read_text(encoding="utf-8"))
            old = json.loads((PARENT / "evaluation_responses" / path.name).read_text(encoding="utf-8"))
            for field in ("key", "id", "family", "condition", "seed", "model",
                          "dataset_fingerprint", "memory_fingerprint", "memory", "memory_tokens", "prompt"):
                self.assertEqual(new[field], old[field], (path.name, field))
            self.assertEqual(new["generation"], {**old["generation"], "max_tokens": 8192})
            self.assertEqual(new["response"]["model_id"], old["model"])
            self.assertNotIn("request_failure", new)

    def test_audit_and_results_accounting(self):
        audit = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
        results = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(len(audit), 36)
        self.assertEqual(len(results["problems"]), 6)
        for key, row in audit.items():
            saved = json.loads((HERE / row["response_path"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["key"], key)
            self.assertEqual(row["total_tokens"], row["input_tokens"] + row["generated_tokens"])
            self.assertEqual(row["memory_tokens"], saved["memory_tokens"])
            self.assertEqual(row["truncated"], saved["response"]["truncated"])
        for condition in ("no_memory", "correction_only", "error_aware"):
            rows = [r for r in audit.values() if r["condition"] == condition]
            summary = results["conditions"]["8192"][condition]
            self.assertEqual(len(rows), 12)
            self.assertEqual(summary["generated_tokens"], sum(r["generated_tokens"] for r in rows))
            self.assertEqual(summary["total_tokens"], sum(r["total_tokens"] for r in rows))

    def test_unsettled_provisional_box_is_unknown(self):
        audit = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
        row = audit["unequal_base_bayes_09__no_memory__seed_43"]
        self.assertEqual(row["automatic_answer_status"], "incorrect")
        self.assertEqual(row["final_answer_status"], "unknown")
        self.assertTrue(row["truncated"])


if __name__ == "__main__":
    unittest.main()
