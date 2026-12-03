"""Focused deterministic checks. Intentionally not run during implementation."""
from __future__ import annotations

import unittest
import json
import tempfile
from fractions import Fraction
from math import comb
from pathlib import Path
from unittest.mock import patch

from . import dataset
from .workflow import CONDITIONS, GENERATION, memory_texts
from evaluation import evaluate_answer
from .regrade import regrade
from .binary_grade import REVIEW_PATH, extract_final, grade_response
from .binary_regrade import regrade_binary
from .workflow import EVALUATION_PROMPT_VERSION, evaluation_prompt_for
from .prepare_proposed_memories import CONTENT, SOURCE_SPANS, independent_checks, source_text, span


class DatasetVerificationTests(unittest.TestCase):
    def test_every_generated_reference_has_independent_exact_check(self):
        for family in dataset.FAMILIES:
            for j in range(30):
                question, answer, method = dataset.generated(family, j)
                self.assertTrue(question and answer and method)

    def test_frozen_splits_and_selective_expansion(self):
        cal10, evaluation = dataset.rows(10)
        cal20, evaluation_again = dataset.rows(20, ("geometry",))
        self.assertEqual(len(cal10), 100)
        self.assertEqual(len(cal20), 110)
        self.assertEqual(evaluation, evaluation_again)
        self.assertEqual(len(evaluation), 100)
        self.assertFalse({r["id"] for r in cal20} & {r["id"] for r in evaluation})
        self.assertFalse({r["question"] for r in cal20} & {r["question"] for r in evaluation})

    def test_only_primary_model_generation_protocol(self):
        self.assertEqual(set(GENERATION), {42, 43})
        self.assertEqual({x["max_tokens"] for x in GENERATION.values()}, {4096})
        self.assertEqual(len(CONDITIONS), 7)


class MemoryIsolationTests(unittest.TestCase):
    def test_reconstructed_correction_is_labeled_and_matched(self):
        spec = {"correct_source":[{"excerpt":"Original step."}],
                "rejected_source":[{"excerpt":"Original wrong step."}],
                "reconstructed_correction":"Independent calculation.",
                "verified_correction":"Transferable principle.",
                "rejected_mistake":"Rejected explanation.",
                "compressed_correction":"Transferable principle.",
                "compressed_rejected":"Rejected explanation.",
                "compressed_error_only":"Previous step was wrong.",
                "compressed_conceptual":"Check quantities."}
        texts = memory_texts(spec)
        self.assertIn("Reconstructed correction (independently verified; not verbatim model reasoning):", texts["full_correction_only"])
        self.assertTrue(texts["full_error_aware"].startswith(texts["full_correction_only"]))
        self.assertNotIn("Independent calculation.", texts["compressed_error_only"])

    def test_proposed_memory_source_spans_and_exact_corrections(self):
        run = Path(__file__).parent / "runs" / "bb1ef360cee1e9fa"
        if not run.exists():
            self.skipTest("Expanded calibration run is unavailable")
        self.assertEqual(independent_checks()["calibration_answers_checked"], 8)
        for family, selectors in SOURCE_SPANS.items():
            self.assertIn(family, CONTENT)
            for rid, start, end in selectors:
                trace = source_text(run, rid)
                excerpt = span(trace, start, end)
                self.assertIn(excerpt, trace)

    def test_proposed_error_only_and_conceptual_are_distinct(self):
        for spec in CONTENT.values():
            self.assertNotEqual(spec["compressed_error_only"], spec["compressed_conceptual"])
            self.assertNotIn("divide", spec["compressed_error_only"].lower())
            self.assertNotIn("add the", spec["compressed_error_only"].lower())

    def test_matched_information_and_rejected_suffix(self):
        spec = {"correct_source": [{"excerpt": "A verified step."}],
                "rejected_source": [{"excerpt": "A mistaken step."}],
                "verified_correction": "Verified correction.",
                "rejected_mistake": "The mistaken step was invalid.",
                "compressed_correction": "Transferable correction.",
                "compressed_rejected": "Rejected: mistaken step.",
                "compressed_error_only": "The earlier step was invalid.",
                "compressed_conceptual": "Consider the underlying quantity."}
        texts = memory_texts(spec)
        self.assertTrue(texts["full_error_aware"].startswith(texts["full_correction_only"]))
        self.assertTrue(texts["compressed_error_aware"].startswith(texts["compressed_correction_only"]))
        self.assertNotIn("Transferable correction", texts["compressed_error_only"])
        self.assertEqual(texts["no_memory"], "")


class AnswerNormalizationTests(unittest.TestCase):
    def test_complete_mixed_fraction(self):
        grade = evaluate_answer(r"\boxed{31\frac{16}{17}}", "543/17")
        self.assertEqual(grade.correctness, "correct")

    def test_negative_mixed_fraction(self):
        grade = evaluate_answer(r"\boxed{-2\frac{1}{3}}", "-7/3")
        self.assertEqual(grade.correctness, "correct")

    def test_invalid_mixed_fraction_remains_unknown(self):
        grade = evaluate_answer(r"\boxed{2\frac{3}{2}}", "7/2")
        self.assertEqual(grade.correctness, "unknown")

    def test_exact_decimal_with_hour_suffix(self):
        grade = evaluate_answer(r"\boxed{7.125 \text{ hours}}", "57/8")
        self.assertEqual(grade.correctness, "correct")

    def test_unrelated_unit_is_not_discarded(self):
        grade = evaluate_answer(r"\boxed{7.125 \text{ minutes}}", "57/8")
        self.assertEqual(grade.correctness, "unknown")

    def test_offline_regrade_preserves_raw_response_and_original_grade(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            raw_dir = run / "calibration_responses"
            raw_dir.mkdir()
            raw = {"id": "statistics_08", "family": "statistics",
                   "dataset_fingerprint": "frozen", "model": "Qwen3.5-2B-Q4_K_M.gguf",
                   "response": {"final_content": r"\boxed{31\frac{16}{17}}", "truncated": False},
                   "answer_evaluation": {"correctness": "incorrect"}}
            source = raw_dir / "statistics_08.json"
            source.write_text(json.dumps(raw), encoding="utf-8")
            before = source.read_bytes()
            with patch("cross_problem_memory.phase5.regrade.checked_run",
                       return_value=({"fingerprint": "frozen"},
                                     [{"id": "statistics_08", "family": "statistics", "answer": "543/17"}], [])):
                regrade(run)
            self.assertEqual(source.read_bytes(), before)
            saved = json.loads((run / "calibration_regrade_v3.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["records"][0]["original_grade"]["correctness"], "incorrect")
            self.assertEqual(saved["records"][0]["regraded"]["correctness"], "correct")


class BinaryAnswerTests(unittest.TestCase):
    def test_equivalent_unboxed_final_answer_and_units(self):
        response = {"final_content": "Work shown.\nFinal answer: $7.125 \\text{ hours}$", "truncated": False}
        grade = grade_response(response, "57/8", "How many hours does the trip take?")
        self.assertEqual(grade["score"], "PASS")
        self.assertEqual(grade["failure_category"], None)

    def test_mixed_fraction_and_expression_are_exact(self):
        self.assertEqual(grade_response({"final_content": r"Final answer: $31\frac{16}{17}$"},
                                        "543/17")["score"], "PASS")
        self.assertEqual(grade_response({"final_content": "Final answer: 31 16/17"},
                                        "543/17")["score"], "PASS")
        self.assertEqual(grade_response({"final_content": "Final answer: 2*(3+4)"},
                                        "14")["score"], "PASS")

    def test_intermediate_reference_match_is_not_extracted(self):
        response = {"final_content": "Intermediate subtotal = 42.\nThen the remaining case is unfinished.",
                    "truncated": True}
        self.assertEqual(extract_final(response["final_content"])[0], None)
        grade = grade_response(response, "42")
        self.assertEqual((grade["score"], grade["failure_category"]),
                         ("FAIL", "truncated_without_correct_final_answer"))

    def test_unboxed_prose_without_required_format(self):
        grade = grade_response({"final_content": "The answer is 35/64."}, "35/64")
        self.assertEqual(grade["score"], "PASS")

    def test_conflicting_explicit_answers_are_not_cherry_picked(self):
        grade = grade_response({"final_content": "The answer is 2. Later, the answer is 3."}, "2")
        self.assertEqual((grade["score"], grade["failure_category"]),
                         ("FAIL", "extraction_or_parsing_failure"))

    def test_rejected_boxed_work_is_not_final(self):
        grade = grade_response({"final_content": r"Try \boxed{42}. Wait, that is wrong; continue."}, "42")
        self.assertEqual(grade["score"], "FAIL")

    def test_wrong_final_and_ungradable_units_fail_separately(self):
        self.assertEqual(grade_response({"final_content": "Final answer: 13"}, "14")
                         ["failure_category"], "incorrect_mathematical_answer")
        self.assertEqual(grade_response({"final_content": "Final answer: 7.125 minutes"},
                                        "57/8", "How many hours?")["failure_category"],
                         "extraction_or_parsing_failure")
        self.assertEqual(grade_response({"final_content": "Final answer: 7.125 hours"},
                                        "57/8", "How many minutes?")["score"], "FAIL")

    def test_all_44_frozen_unknowns_have_one_review_decision(self):
        review = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
        identified = {item["id"] for item in review["identified"]}
        absent = {rid for ids in review["not_identified"].values() for rid in ids}
        self.assertFalse(identified & absent)
        self.assertEqual(len(identified | absent), 44)

    def test_future_prompt_version_is_shared_across_conditions(self):
        plain = evaluation_prompt_for("What is 2+2?", "")
        memory = evaluation_prompt_for("What is 2+2?", "Prior correction")
        self.assertIn("Final answer:", plain)
        self.assertTrue(memory.startswith(plain))
        self.assertEqual(EVALUATION_PROMPT_VERSION, "phase5_evaluation_prompt_v2_clear_final_answer")

    def test_boxed_answer_reaffirmed_after_recheck(self):
        response = {"final_content": "Conclusion: \\boxed{14}\nWait, check it.\nFinal Answer is 14.",
                    "truncated": True}
        self.assertEqual(grade_response(response, "14")["score"], "PASS")

    def test_explicit_final_line_may_contain_box(self):
        self.assertEqual(grade_response({"final_content": r"Final answer: \boxed{14}"},
                                        "14")["score"], "PASS")

    def test_binary_regrade_keeps_cached_response_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            raw_dir = run / "calibration_responses"
            raw_dir.mkdir()
            raw = {"id": "statistics_08", "family": "statistics",
                   "dataset_fingerprint": "frozen", "model": "Qwen3.5-2B-Q4_K_M.gguf",
                   "response": {"final_content": r"\boxed{31\frac{16}{17}}", "truncated": False},
                   "answer_evaluation": {"correctness": "unknown"}}
            source = raw_dir / "statistics_08.json"
            source.write_text(json.dumps(raw), encoding="utf-8")
            before = source.read_bytes()
            rows = [{"id": "statistics_08", "family": "statistics", "answer": "543/17",
                     "question": "What is the mean?"}]
            with patch("cross_problem_memory.phase5.binary_regrade.checked_run",
                       return_value=({"fingerprint": "frozen"}, rows, [])):
                target = regrade_binary(run)
            self.assertEqual(source.read_bytes(), before)
            output = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(output["totals"], {"PASS": 1, "FAIL": 0})


class QualificationAuditTests(unittest.TestCase):
    def test_proposed_evidence_is_verbatim_and_grades_match(self):
        run = Path(__file__).parent / "runs" / "bb1ef360cee1e9fa"
        audit = json.loads((run / "proposed_binary_qualification_v2.json").read_text(encoding="utf-8"))
        grades = json.loads((run / "calibration_binary_regrade_v2.json").read_text(encoding="utf-8"))
        by_id = {item["id"]: item["binary_grade"] for item in grades["records"]}
        rows = {item["id"]: item for item in json.loads((run / "calibration.json").read_text(encoding="utf-8"))}
        self.assertEqual(audit["dataset_fingerprint"], grades["dataset_fingerprint"])
        for family, proposal in audit["proposed_qualifying_families"].items():
            self.assertGreaterEqual(len({item["id"] for item in proposal["evidence"]}), 2)
            self.assertTrue(any(item["wrong_final_caused_by_mistake"] for item in proposal["evidence"]))
            for item in proposal["evidence"]:
                self.assertEqual(rows[item["id"]]["family"], family)
                self.assertEqual(rows[item["id"]]["answer"], item["correct_answer"])
                raw = json.loads((run / "calibration_responses" / (item["id"] + ".json")).read_text(encoding="utf-8"))
                self.assertIn(item["excerpt"], raw["response"]["final_content"])
                self.assertEqual(by_id[item["id"]]["score"], "FAIL")
                if item["wrong_final_caused_by_mistake"]:
                    self.assertEqual(by_id[item["id"]]["failure_category"], "incorrect_mathematical_answer")

    def test_qualifying_family_corrections_have_independent_exact_checks(self):
        self.assertEqual(Fraction(80*3, 4) + Fraction(720, 10), 132)
        self.assertEqual(Fraction(132, 132+276), Fraction(11, 34))
        self.assertEqual(Fraction(375, 2) / (Fraction(375, 2)+175), Fraction(15, 29))
        self.assertEqual(Fraction(918, 918+1491), Fraction(306, 803))
        self.assertEqual(2 + (1-2*(Fraction(1, 9)+Fraction(1, 15))) /
                         (Fraction(1, 9)+Fraction(1, 12)), Fraction(186, 35))
        self.assertEqual(3 + (1-3*(Fraction(1, 11)+Fraction(1, 15))) /
                         (Fraction(1, 11)+Fraction(1, 13)), Fraction(737, 120))
        self.assertEqual(2*(comb(5, 2)*comb(6, 2)+comb(5, 3)*comb(6, 1)), 420)
        self.assertEqual(2*(comb(7, 2)*comb(6, 2)+comb(7, 3)*comb(6, 1)), 1050)


if __name__ == "__main__":
    unittest.main()
