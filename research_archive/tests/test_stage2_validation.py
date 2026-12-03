"""Lightweight Stage 2 validation tests using only mocked model responses."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import error_detection
from compression import generate_checkpoint, generate_summary
from config import GenerationConfig
from controlled_errors import controlled_error_problems
from error_detection import (
    DETECTION_REQUEST_OPTIONS,
    classify_repeated_errors,
    identify_error_candidates,
    validate_candidate_content,
    verify_error_candidates,
)
from inference import InferenceResult, TokenCountResult
from inference import (
    DEFAULT_AUXILIARY_THINKING_MODES,
    AuxiliaryAttemptResult,
    AuxiliaryInferenceResult,
)
from run_compression import evaluate_continuation
from summary_validation import (
    find_equation_mentions,
    validate_information_policy,
)


def response(
    *,
    reasoning: str | None = None,
    content: str = "",
    completion_tokens: int = 10,
    finish_reason: str = "stop",
) -> InferenceResult:
    return InferenceResult(
        reasoning_content=reasoning,
        final_content=content,
        reasoning_present=bool(reasoning and reasoning.strip()),
        reasoning_status="present" if reasoning else "empty",
        prompt_tokens=20,
        completion_tokens=completion_tokens,
        total_tokens=20 + completion_tokens,
        elapsed_seconds=0.01,
        model_id="mock-model",
        finish_reason=finish_reason,
        truncated=finish_reason in {"length", "max_tokens"},
    )


class FakeClient:
    def __init__(
        self, responses: list[InferenceResult], token_count: int | list[int] = 20
    ) -> None:
        self.responses = list(responses)
        self.token_counts = (
            list(token_count) if isinstance(token_count, list) else [token_count]
        )
        self.calls: list[dict] = []

    def chat(self, **kwargs) -> InferenceResult:
        self.calls.append(kwargs)
        return self.responses.pop(0)

    def count_tokens(self, text: str) -> TokenCountResult:
        token_count = self.token_counts.pop(0)
        return TokenCountResult(
            token_count=token_count,
            available=True,
            method="mock_tokenizer",
            error=None,
            elapsed_seconds=0.001,
        )

    def auxiliary_chat(
        self,
        *,
        messages,
        model_id,
        generation,
        validator,
        common_extra_body=None,
        thinking_modes=DEFAULT_AUXILIARY_THINKING_MODES,
    ) -> AuxiliaryInferenceResult:
        attempts = []
        for index, mode in enumerate(thinking_modes):
            options = {**mode.extra_body, **(common_extra_body or {})}
            inference = self.chat(
                messages=messages,
                model_id=model_id,
                generation=generation,
                extra_body=options,
            )
            valid, reason, details = validator(inference)
            generic = []
            if inference.reasoning_present:
                generic.append("unwanted reasoning")
            if not inference.final_content.strip():
                generic.append("empty content")
            if inference.truncated:
                generic.append("truncated")
            if reason and not valid:
                generic.append(reason)
            passed = valid and not generic
            attempt = AuxiliaryAttemptResult(
                attempt_index=index,
                thinking_mode=mode,
                request_options=options,
                inference=inference,
                validation_passed=passed,
                validation_failure_reason="; ".join(generic) if generic else None,
                validation_details=details,
            )
            attempts.append(attempt)
            if passed:
                return AuxiliaryInferenceResult(
                    selected=inference,
                    selected_attempt_index=index,
                    attempts=tuple(attempts),
                    failure_reason=None,
                )
        return AuxiliaryInferenceResult(
            selected=None,
            selected_attempt_index=None,
            attempts=tuple(attempts),
            failure_reason=attempts[-1].validation_failure_reason,
        )


class SummaryValidationTests(unittest.TestCase):
    def test_auxiliary_call_separates_generation_and_text_budgets(self) -> None:
        client = FakeClient([response(content="Established: x=4. Next: substitute x.")])
        artifact = generate_summary(
            client,
            "Find x.",
            "The equation gives x=4.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
        )
        self.assertTrue(artifact["summary_valid"])
        self.assertEqual(artifact["summary_generation_max_tokens"], 2048)
        self.assertEqual(artifact["requested_summary_token_budget"], 256)
        self.assertEqual(
            client.calls[0]["extra_body"],
            {"chat_template_kwargs": {"enable_thinking": False}},
        )

    def test_measured_over_budget_summary_is_invalid(self) -> None:
        client = FakeClient([response(content="A nonempty summary")], token_count=257)
        artifact = generate_summary(
            client,
            "Problem",
            "Checkpoint",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
            allow_auxiliary_fallback=False,
            retry_oversized_summary=False,
        )
        self.assertFalse(artifact["summary_valid"])
        self.assertTrue(artifact["summary_exceeded_budget"])

    def test_oversized_summary_gets_one_bounded_shortening_retry(self) -> None:
        client = FakeClient(
            [
                response(content="An oversized draft with too much detail."),
                response(content="Established: x=4. Next: substitute."),
            ],
            token_count=[257, 20],
        )
        artifact = generate_summary(
            client,
            "Find x.",
            "The equation gives x=4.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
            allow_auxiliary_fallback=False,
        )
        self.assertTrue(artifact["summary_valid"])
        self.assertTrue(artifact["summary_budget_retry_attempted"])
        self.assertTrue(artifact["summary_budget_retry_succeeded"])
        self.assertEqual(artifact["summary_generation_round_count"], 2)
        self.assertEqual(len(client.calls), 2)

    def test_unwanted_reasoning_triggers_single_logged_fallback(self) -> None:
        client = FakeClient(
            [
                response(reasoning="thinking despite request", content=""),
                response(content="Established: x=5."),
            ]
        )
        artifact = generate_summary(
            client,
            "Find x.",
            "x+7=12, hence x=5.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
        )
        self.assertTrue(artifact["summary_valid"])
        self.assertTrue(artifact["auxiliary_inference"]["fallback_attempted"])
        self.assertTrue(artifact["auxiliary_inference"]["fallback_succeeded"])
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(
            client.calls[1]["extra_body"],
            {
                "chat_template_kwargs": {"enable_thinking": False},
                "reasoning_effort": "none",
            },
        )

    def test_error_aware_and_correction_only_information_policies_differ(self) -> None:
        outcome = {
            "candidate_error_id": "E1",
            "claimed_incorrect_step": "2+2=5",
            "proposed_correction": "2+2=4",
            "verification_status": "verified",
            "verification_reason": "False arithmetic equality",
        }
        aware = FakeClient(
            [response(content="Rejected: 2+2=5. Correction: 2+2=4.")]
        )
        aware_artifact = generate_summary(
            aware,
            "Compute.",
            "2+2=5, then reconsidered.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "error_aware",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
            retry_oversized_summary=False,
        )
        corrected = FakeClient([response(content="Established: 2+2=4.")])
        corrected_artifact = generate_summary(
            corrected,
            "Compute.",
            "2+2=5, then reconsidered.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "correction_only",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
            retry_oversized_summary=False,
        )
        leaking = FakeClient(
            [response(content="The old 2+2=5 was wrong; use 2+2=4.")]
        )
        leaking_artifact = generate_summary(
            leaking,
            "Compute.",
            "2+2=5, then reconsidered.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "correction_only",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
            retry_oversized_summary=False,
        )
        self.assertTrue(aware_artifact["summary_valid"])
        self.assertTrue(corrected_artifact["summary_valid"])
        self.assertFalse(leaking_artifact["summary_valid"])

    def test_standard_summary_rejects_a_known_verified_step(self) -> None:
        outcome = {
            "candidate_error_id": "E1",
            "claimed_incorrect_step": "2+2=5",
            "proposed_correction": "2+2=4",
            "verification_status": "verified",
        }
        client = FakeClient([response(content="Progress included 2+2=5.")])
        artifact = generate_summary(
            client,
            "Compute.",
            "2+2=5",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
            retry_oversized_summary=False,
        )
        self.assertFalse(artifact["information_policy_valid"])
        self.assertFalse(artifact["summary_valid"])

    def test_standard_rejects_bare_verified_incorrect_result(self) -> None:
        outcome = {
            "candidate_error_id": "E3",
            "claimed_incorrect_step": r"\frac{672}{10^7}=0.000000672",
            "validated_correction": r"\frac{672}{10^7}=0.0000672",
            "verification_status": "verified",
        }
        policy = validate_information_policy(
            "0.000000672", "standard", [outcome]
        )
        self.assertEqual(policy["status"], "invalid")
        self.assertTrue(
            policy["evidence"][0]["bare_bad_result_reference"]["mentions"]
        )

    def test_standard_rejects_incorrect_decimal_embedded_in_latex_prose(self) -> None:
        outcome = {
            "candidate_error_id": "E3",
            "claimed_incorrect_step": r"\frac{672}{10^7}=0.000000672",
            "validated_correction": r"\frac{672}{10^7}=0.0000672",
            "verification_status": "verified",
        }
        policy = validate_information_policy(
            "Placing the decimal point results in $0.000000672$.",
            "standard",
            [outcome],
        )
        self.assertEqual(policy["status"], "invalid")
        self.assertTrue(policy["evidence"][0]["bad_result_reference"]["mentions"])

    def test_standard_rejects_omitted_zero_incorrect_decimal_in_prose(self) -> None:
        outcome = {
            "candidate_error_id": "E3",
            "claimed_incorrect_step": r"\frac{672}{10^7}=0.000000672",
            "validated_correction": r"\frac{672}{10^7}=0.0000672",
            "verification_status": "verified",
        }
        policy = validate_information_policy(
            "The resulting decimal is $.000000672$.", "standard", [outcome]
        )
        self.assertEqual(policy["status"], "invalid")

    def test_error_aware_accepts_labeled_incorrect_decimal_history(self) -> None:
        outcome = {
            "candidate_error_id": "E3",
            "claimed_incorrect_step": r"\frac{672}{10^7}=0.000000672",
            "validated_correction": r"\frac{672}{10^7}=0.0000672",
            "verification_status": "verified",
        }
        policy = validate_information_policy(
            "Rejected: the earlier decimal $0.000000672$ was incorrect. "
            r"Correction: $\frac{672}{10^7}=0.0000672$. Next report the result.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_answer_only_summary_omits_reasoning_progress(self) -> None:
        policy = validate_information_policy("The answer is 0.0000672.", "standard", [])
        self.assertEqual(policy["status"], "invalid")
        self.assertIn(
            "useful mathematical reasoning progress",
            policy["missing_required_information"],
        )

    def test_second_bounded_retry_can_repair_bare_incorrect_summary(self) -> None:
        outcome = {
            "candidate_error_id": "E1",
            "claimed_incorrect_step": "8*7=54",
            "validated_correction": "8*7=56",
            "verification_status": "verified",
        }
        client = FakeClient(
            [
                response(content="The calculation used 8*7=54."),
                response(content="54"),
                response(
                    content=(
                        "Established: multiply 8 by 7 to obtain 56. "
                        "Next add 3."
                    )
                ),
            ],
            token_count=[25, 1, 18],
        )
        artifact = generate_summary(
            client,
            "Compute 8 times 7, then add 3.",
            "The calculation used 8*7=54.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
        )
        self.assertTrue(artifact["summary_valid"])
        self.assertEqual(artifact["summary_regeneration_attempt_count"], 2)
        self.assertEqual(len(client.calls), 3)


class MathematicalPolicyValidationTests(unittest.TestCase):
    @staticmethod
    def verified_error(
        bad: str = "8*7=54", correction: str = "8*7=56"
    ) -> dict:
        return {
            "candidate_error_id": "E1",
            "claimed_incorrect_step": bad,
            "proposed_correction": correction,
            "verification_status": "verified",
            "verification_reason": "Controlled arithmetic check",
        }

    def test_equivalent_multiplication_notation(self) -> None:
        match = find_equation_mentions("Use 8 \\times 7 = 56.", "8*7=56")
        self.assertTrue(match["supported"])
        self.assertTrue(match["mentions"])

    def test_equivalent_corrected_algebraic_expressions(self) -> None:
        match = find_equation_mentions(
            "The current identity is 2x+6 = 2(x+3).",
            "2*(x+3)=2*x+6",
        )
        self.assertTrue(match["mentions"])

    def test_valid_correction_only_summary_in_different_wording(self) -> None:
        outcome = self.verified_error("26-5=20", "26-5=21")
        policy = validate_information_policy(
            "Subtracting 5 from 26 yields 21, establishing 3x=21. Next divide by 3.",
            "correction_only",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_correction_only_rejects_retained_error(self) -> None:
        outcome = self.verified_error("26-5=20", "26-5=21")
        policy = validate_information_policy(
            "Previously 26-5=20 was incorrect. Now 26-5=21.",
            "correction_only",
            [outcome],
        )
        self.assertEqual(policy["status"], "invalid")

    def test_standard_rejects_explicit_old_mistake(self) -> None:
        outcome = self.verified_error()
        policy = validate_information_policy(
            "Previously 8*7=54 was wrong; the current result is 8*7=56.",
            "standard",
            [outcome],
        )
        self.assertEqual(policy["status"], "invalid")

    def test_valid_error_aware_summary(self) -> None:
        outcome = self.verified_error()
        policy = validate_information_policy(
            "Rejected: 8×7=54. Correct value: 8 \\times 7=56. Next add 3.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_error_aware_accepts_labeled_downstream_consequence(self) -> None:
        outcome = self.verified_error("26-5=20", "26-5=21")
        policy = validate_information_policy(
            "Established: 3x=21. Rejected: 26-5=20, which had yielded 3x=20. "
            "Correction: 26-5=21. Next divide by 3.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_error_aware_accepts_division_with_truth_labels(self) -> None:
        outcome = self.verified_error("80/4=18", "80/4=20")
        policy = validate_information_policy(
            "Rejected: 80/4 = 18 (False). Correction: 80/4 = 20 "
            "(Verified True). Next add 7.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_error_aware_accepts_equivalent_sum_prose(self) -> None:
        outcome = self.verified_error("12+15+18=44", "12+15+18=45")
        policy = validate_information_policy(
            "Rejected error: the sum was incorrectly calculated as 44. "
            "Verified correction: the sum is 45. Next divide by 3.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_correction_only_accepts_equivalent_percentage_prose(self) -> None:
        outcome = self.verified_error("80/4=18", "80/4=20")
        policy = validate_information_policy(
            "Twenty-five percent of 80 equals 20. Adding 7 gives 27.",
            "correction_only",
            [outcome],
        )
        self.assertEqual(policy["status"], "valid")

    def test_equivalent_prose_does_not_accept_wrong_numeric_results(self) -> None:
        sum_outcome = self.verified_error("12+15+18=44", "12+15+18=45")
        sum_policy = validate_information_policy(
            "Rejected error: the sum was incorrectly calculated as 44. "
            "The corrected sum is 46.",
            "error_aware",
            [sum_outcome],
        )
        self.assertEqual(sum_policy["status"], "invalid")

        percentage_outcome = self.verified_error("80/4=18", "80/4=20")
        percentage_policy = validate_information_policy(
            "Twenty-five percent of 80 equals 21.",
            "correction_only",
            [percentage_outcome],
        )
        self.assertEqual(percentage_policy["status"], "invalid")

    def test_error_aware_summary_missing_correction(self) -> None:
        outcome = self.verified_error()
        policy = validate_information_policy(
            "Rejected: 8*7=54. Next continue the calculation.",
            "error_aware",
            [outcome],
        )
        self.assertEqual(policy["status"], "invalid")
        self.assertIn("verified correction E1", policy["missing_required_information"])

    def test_failed_policy_validation_gets_one_successful_retry(self) -> None:
        outcome = self.verified_error()
        client = FakeClient(
            [
                response(content="Previously 8*7=54 was wrong; use 8*7=56."),
                response(content="Established: 8*7=56. Next add 3."),
            ],
            token_count=[30, 20],
        )
        artifact = generate_summary(
            client,
            "Compute 8 times 7, then add 3.",
            "I wrote 8*7=54. Correction: 8*7=56.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            "standard",
            256,
            [outcome],
            allow_auxiliary_fallback=False,
        )
        self.assertTrue(artifact["summary_valid"])
        self.assertTrue(artifact["summary_policy_retry_attempted"])
        self.assertTrue(artifact["summary_policy_retry_succeeded"])
        self.assertEqual(artifact["summary_regeneration_attempt_count"], 1)


class DetectionAndCheckpointTests(unittest.TestCase):
    def test_math_verify_timeout_fallback_is_disabled_on_windows(self) -> None:
        parser = Mock()
        with (
            patch.object(error_detection.os, "name", "nt"),
            patch.object(error_detection, "math_verify_parse", parser),
        ):
            expression, parse_error = error_detection._parse_with_math_verify(
                r"\frac{1}{2}", "strict parser failed"
            )
        self.assertIsNone(expression)
        self.assertIn("disabled on Windows", parse_error)
        parser.assert_not_called()

    def test_controlled_fixtures_are_verified_by_normal_verifier(self) -> None:
        for fixture in controlled_error_problems():
            report = verify_error_candidates(
                fixture["controlled_candidates"], fixture["controlled_checkpoint"]
            )
            self.assertEqual(report["verified_count"], 1)
            self.assertEqual(report["unverified_count"], 0)
            self.assertEqual(report["rejected_count"], 0)

    def test_empty_detection_content_is_an_explicit_failure(self) -> None:
        client = FakeClient([response(reasoning="long hidden analysis", content="")])
        report = identify_error_candidates(
            client,
            "Problem",
            "Checkpoint",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            False,
        )
        self.assertFalse(report["detection_succeeded"])
        self.assertIn("empty", report["detection_failure_reason"].lower())
        self.assertEqual(
            client.calls[0]["extra_body"],
            {
                "chat_template_kwargs": {"enable_thinking": False},
                **DETECTION_REQUEST_OPTIONS,
            },
        )

    def test_schema_invalid_candidate_is_not_treated_as_zero_errors(self) -> None:
        client = FakeClient(
            [response(content='{"candidates":[{"candidate_error_id":"E1"}]}')]
        )
        report = identify_error_candidates(
            client,
            "Problem",
            "Checkpoint",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            False,
        )
        self.assertTrue(report["json_parse_succeeded"])
        self.assertFalse(report["detection_succeeded"])
        self.assertIn("schema", report["detection_failure_reason"].lower())

    def test_detection_fallback_uses_wrapped_schema_and_accepts_valid_shape(self) -> None:
        valid = (
            '{"candidates":[{"candidate_error_id":"E1",'
            '"source_excerpt":"2x+3=14",'
            '"incorrect_equation":"2x+3=14",'
            '"correct_equation":"2x+6=14",'
            '"explanation":"Distribution error",'
            '"error_type":"algebraic"}]}'
        )
        client = FakeClient(
            [
                response(content='{"incorrect_step":"2x+3=14"}'),
                response(content=valid),
            ]
        )
        report = identify_error_candidates(
            client,
            "Solve 2(x+3)=14.",
            "Incorrect expansion: 2x+3=14. Correction: 2x+6=14.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
        )
        self.assertTrue(report["detection_succeeded"])
        self.assertEqual(report["candidate_count"], 1)
        self.assertTrue(report["auxiliary_inference"]["fallback_succeeded"])
        self.assertIn(
            "json_schema", client.calls[1]["extra_body"]["response_format"]
        )

    def test_exact_grounding_repairs_paraphrase_from_unique_literal_equation(self) -> None:
        content = (
            '{"candidates":[{"candidate_error_id":"E1",'
            '"source_excerpt":"The model says two plus two is five",'
            '"incorrect_equation":"2+2=5",'
            '"correct_equation":"2+2=4",'
            '"explanation":"False arithmetic",'
            '"error_type":"arithmetic"}]}'
        )
        valid, reason, details = validate_candidate_content(
            content,
            checkpoint_reasoning="The checkpoint contains 2+2=5, then corrects it.",
        )
        self.assertTrue(valid)
        self.assertIsNone(reason)
        self.assertFalse(details["schema_warnings"])
        self.assertFalse(details["grounding_warnings"])
        candidate = details["candidates"][0]
        self.assertEqual(
            candidate["grounding_resolution"],
            "repaired_from_unique_exact_equation",
        )
        self.assertIn(
            candidate["source_excerpt"],
            "The checkpoint contains 2+2=5, then corrects it.",
        )
        self.assertIn(candidate["incorrect_equation"], candidate["source_excerpt"])

    def test_exact_grounding_rejects_paraphrase_when_equation_is_not_unique(self) -> None:
        content = (
            '{"candidates":[{"candidate_error_id":"E1",'
            '"source_excerpt":"The model says two plus two is five",'
            '"incorrect_equation":"2+2=5",'
            '"correct_equation":"2+2=4",'
            '"explanation":"False arithmetic",'
            '"error_type":"arithmetic"}]}'
        )
        valid, reason, details = validate_candidate_content(
            content,
            checkpoint_reasoning="First 2+2=5. Later it repeats 2+2=5.",
        )
        self.assertFalse(valid)
        self.assertIn("exact checkpoint substring", reason)
        self.assertTrue(details["grounding_warnings"])
        self.assertEqual(
            details["candidates"][0]["grounding_resolution"],
            "unresolved_equation_not_unique",
        )

    def test_unique_exact_equation_repairs_only_the_source_quote(self) -> None:
        content = (
            '{"candidates":[{"candidate_error_id":"E1",'
            '"source_excerpt":"A paraphrased calculation",'
            '"incorrect_equation":"26-5=20",'
            '"correct_equation":"26-5=21",'
            '"explanation":"False arithmetic",'
            '"error_type":"arithmetic"}]}'
        )
        valid, reason, details = validate_candidate_content(
            content,
            checkpoint_reasoning="I calculated 26-5=20, then reconsidered it.",
        )
        self.assertTrue(valid)
        self.assertIsNone(reason)
        candidate = details["candidates"][0]
        self.assertEqual(
            candidate["grounding_resolution"],
            "repaired_from_unique_exact_equation",
        )
        self.assertIn(candidate["source_excerpt"], "I calculated 26-5=20, then reconsidered it.")
        self.assertEqual(candidate["incorrect_equation"], "26-5=20")

    def test_structured_ungrounded_candidates_are_not_request_failures(self) -> None:
        ungrounded = (
            '{"candidates":[{"candidate_error_id":"E1",'
            '"source_excerpt":"Invented quote 2+2=5",'
            '"incorrect_equation":"2+2=5",'
            '"correct_equation":"2+2=4",'
            '"explanation":"False arithmetic",'
            '"error_type":"arithmetic"}]}'
        )
        report = identify_error_candidates(
            FakeClient([response(content=ungrounded), response(content=ungrounded)]),
            "Problem",
            "The checkpoint has no such calculation.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
        )
        self.assertTrue(report["detection_succeeded"])
        self.assertTrue(report["grounding_retry_exhausted"])
        self.assertTrue(report["grounding_warnings"])
        outcome = verify_error_candidates(
            report["candidates"], "The checkpoint has no such calculation."
        )["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "rejected")

    def test_exact_self_corrected_arithmetic_is_verified(self) -> None:
        checkpoint = "I calculated 26-5=20. Correction: 26-5=21."
        candidate = {
            "candidate_error_id": "E1",
            "source_excerpt": checkpoint,
            "incorrect_equation": "26-5=20",
            "correct_equation": "26-5=21",
            "explanation": "The subtraction result is false.",
            "error_type": "arithmetic",
        }
        outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "verified")
        self.assertTrue(outcome["verification_details"]["self_correction_present"])

    def test_verifier_does_not_normalize_v6_source_grounding(self) -> None:
        candidate = {
            "candidate_error_id": "E1",
            "source_excerpt": "I calculated 26 - 5 = 20.",
            "incorrect_equation": "26 - 5 = 20",
            "correct_equation": "26 - 5 = 21",
            "explanation": "False arithmetic",
            "error_type": "arithmetic",
        }
        outcome = verify_error_candidates(
            [candidate], "I calculated 26-5=20. Correction: 26-5=21."
        )["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "rejected")
        self.assertFalse(outcome["verification_details"]["exact_excerpt_present"])

    def test_exact_grounded_true_equation_is_rejected(self) -> None:
        checkpoint = "The calculation is 8*7=56."
        candidate = {
            "candidate_error_id": "E1",
            "source_excerpt": "8*7=56",
            "incorrect_equation": "8*7=56",
            "correct_equation": "8*7=56",
            "explanation": "Detector alleged an error.",
            "error_type": "arithmetic",
        }
        outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "rejected")

    def test_exact_grounded_unsupported_tuple_remains_unverified(self) -> None:
        checkpoint = "The point was written as B=(-b,0)."
        candidate = {
            "candidate_error_id": "E1",
            "source_excerpt": "B=(-b,0)",
            "incorrect_equation": "B=(-b,0)",
            "correct_equation": "B=(0,-b)",
            "explanation": "Coordinate convention allegation.",
            "error_type": "unsupported",
        }
        outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "unverified")

    def test_common_exact_math_notation_is_deterministically_verified(self) -> None:
        cases = (
            (
                r"I wrote \frac{1}{2}+\frac{1}{4}=\frac{2}{3}; correction: "
                r"\frac{1}{2}+\frac{1}{4}=\frac{3}{4}.",
                r"\frac{1}{2}+\frac{1}{4}=\frac{2}{3}",
                r"\frac{1}{2}+\frac{1}{4}=\frac{3}{4}",
                "arithmetic",
            ),
            ("I wrote 2^3=6; correction: 2^3=8.", "2^3=6", "2^3=8", "arithmetic"),
            (
                "Expand: 2(x+1)=2x+1; correction: 2(x+1)=2x+2.",
                "2(x+1)=2x+1",
                "2(x+1)=2x+2",
                "algebraic",
            ),
            (
                r"I wrote 3\times4=11; correction: 3\times4=12.",
                r"3\times4=11",
                r"3\times4=12",
                "arithmetic",
            ),
        )
        for checkpoint, incorrect, correction, error_type in cases:
            with self.subTest(incorrect=incorrect):
                candidate = {
                    "candidate_error_id": "E1",
                    "source_excerpt": checkpoint,
                    "incorrect_equation": incorrect,
                    "correct_equation": correction,
                    "explanation": "Explicit self-corrected calculation",
                    "error_type": error_type,
                }
                outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
                self.assertEqual(outcome["verification_status"], "verified")

    def test_all_twelve_saved_natural_candidates_remain_conservative(self) -> None:
        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "natural_candidates_ddbd93fdd97d.json"
        )
        fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(len(fixtures), 12)
        for index, fixture in enumerate(fixtures, start=1):
            with self.subTest(problem_id=fixture["problem_id"]):
                candidate = {
                    "candidate_error_id": f"E{index}",
                    "source_excerpt": fixture["source_excerpt"],
                    "incorrect_equation": fixture["incorrect_equation"],
                    "correct_equation": fixture["correct_equation"],
                    "explanation": "Saved natural candidate regression fixture",
                    "error_type": fixture["error_type"],
                }
                outcome = verify_error_candidates(
                    [candidate], fixture["source_excerpt"]
                )["outcomes"][0]
                self.assertIn(
                    outcome["verification_status"],
                    {"verified", "unverified", "rejected"},
                )
                self.assertTrue(
                    outcome["verification_details"]["exact_excerpt_present"]
                )

    def test_deterministic_verification_preserves_all_three_statuses(self) -> None:
        checkpoint = "We wrote 2+2=5. Also, y=y. Perhaps division is invalid."
        candidates = [
            {
                "candidate_error_id": "E1",
                "relevant_reasoning_excerpt": "2+2=5",
                "claimed_incorrect_step": "2+2=5",
                "proposed_correction": "2+2=4",
                "explanation": "Arithmetic",
                "error_type": "Arithmetic error",
            },
            {
                "candidate_error_id": "E2",
                "relevant_reasoning_excerpt": "y=y",
                "claimed_incorrect_step": "y=y",
                "proposed_correction": "y=y",
                "explanation": "Incorrect allegation",
                "error_type": "Other",
            },
            {
                "candidate_error_id": "E3",
                "relevant_reasoning_excerpt": "division is invalid",
                "claimed_incorrect_step": "division is invalid",
                "proposed_correction": "check the divisor",
                "explanation": "Conceptual claim",
                "error_type": "Invalid assumption",
            },
        ]
        report = verify_error_candidates(candidates, checkpoint)
        statuses = [row["verification_status"] for row in report["outcomes"]]
        self.assertEqual(statuses, ["verified", "rejected", "unverified"])

    def test_saved_true_cube_identity_candidate_is_rejected(self) -> None:
        identity = (
            "$(x+y+z)^3 = x^3 + y^3 + z^3 + "
            "3(x+y)(y+z)(z+x)$"
        )
        candidate = {
            "candidate_error_id": "E1",
            "relevant_reasoning_excerpt": f"We know that: {identity}.",
            "claimed_incorrect_step": (
                f"The identity {identity} is incorrect."
            ),
            "proposed_correction": (
                "$(x+y+z)^3 = x^3+y^3+z^3 + "
                "3(x+y+z)(xy+yz+zx) - 3xyz$"
            ),
            "explanation": "Saved MATH-500 detector allegation.",
            "error_type": "Invalid assumption",
        }
        report = verify_error_candidates([candidate], f"We know that: {identity}.")
        outcome = report["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "rejected")
        self.assertEqual(
            outcome["verification_method"], "sympy_relation_equivalence"
        )

    def test_saved_self_disavowing_candidate_is_rejected(self) -> None:
        candidate = {
            "candidate_error_id": "E1",
            "relevant_reasoning_excerpt": "(Ax-8)(Bx+3)=ABx^2+(3A-8B)x-24",
            "claimed_incorrect_step": (
                "The expansion (Ax-8)(Bx+3)=ABx^2+(3A-8B)x-24 is wrong"
            ),
            "proposed_correction": (
                "The same expansion is correct; no correction needed."
            ),
            "explanation": "The reasoning checkpoint is correct here.",
            "error_type": "Other",
        }
        report = verify_error_candidates(
            [candidate], "(Ax-8)(Bx+3)=ABx^2+(3A-8B)x-24"
        )
        outcome = report["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "rejected")
        self.assertEqual(outcome["verification_method"], "candidate_self_disavowal")

    def test_saved_root_of_unity_candidate_remains_unverified(self) -> None:
        checkpoint = (
            "$x^{10}=-(13x-1)^{10}$. Taking the root gives "
            "$x=-(13x-1)\\omega$, where $\\omega^{10}=1$. Thus "
            "$x=\\frac{\\omega}{1+13\\omega}$."
        )
        candidate = {
            "candidate_error_id": "E1",
            "relevant_reasoning_excerpt": checkpoint,
            "claimed_incorrect_step": (
                "$x=\\frac{\\omega}{1+13\\omega}$ where "
                "$\\omega^{10}=1$"
            ),
            "proposed_correction": (
                "Use $\\mu^{10}=-1$ and "
                "$x=\\frac{\\mu}{13\\mu-1}$."
            ),
            "explanation": "The root-of-unity assumption changes the equation.",
            "error_type": "Algebraic manipulation error",
        }
        outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "unverified")

    def test_grounded_equation_transformation_can_be_verified(self) -> None:
        checkpoint = (
            "Expand the equation: $2(x+3)=14$. I wrote $2x+3=14$, "
            "but the correction is $2x+6=14$."
        )
        candidate = {
            "candidate_error_id": "E1",
            "relevant_reasoning_excerpt": checkpoint,
            "claimed_incorrect_step": "$2x+3=14$",
            "proposed_correction": "$2x+6=14$",
            "explanation": "The distributive step omitted a factor of 2.",
            "error_type": "Algebraic manipulation error",
        }
        outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
        self.assertEqual(outcome["verification_status"], "verified")
        self.assertEqual(
            outcome["verification_method"], "sympy_equation_transformation"
        )

    def test_manual_audit_genuine_errors_and_false_positives(self) -> None:
        inclusion_checkpoint = (
            "$345 = 180 + n(P) + 2n(P) - (30 + 75 + 75) + 15$\n"
            "$345 = 180 + 3n(P) - (225) + 15$\n"
            "$345 = 3n(P) - 30$"
        )
        genuine_cases = (
            (
                "inclusion arithmetic",
                inclusion_checkpoint,
                "345 = 180 + 3n(P) - (225) + 15",
                "345 = 180 + 3n(P) - 225 + 15",
                "algebraic",
                "verified",
            ),
            (
                "inherited inclusion equation",
                inclusion_checkpoint,
                "345 = 3n(P) - 30",
                "345 = 3n(P) - 210",
                "algebraic",
                "unverified",
            ),
            (
                "exact decimal",
                r"The conversion is $\frac{672}{10^7} = 0.000000672$.",
                "0.000000672",
                "0.000000672",
                "arithmetic",
                "verified",
            ),
            (
                "recursive table",
                r"$v_{2,3} = v_{1,v_{2,2}} = v_{1,2} = 3$.",
                r"v_{2,3} = v_{1,v_{2,2}} = v_{1,2} = 3",
                r"v_{2,3} = v_{1,v_{2,2}} = v_{1,2} = 0",
                "algebraic",
                "unverified",
            ),
            (
                "square table symmetry",
                "For a square table I used $(8-1)! = 7! = 5040$.",
                "(8-1)! = 7! = 5040",
                "8!/4 = 10080",
                "unsupported",
                "unverified",
            ),
        )
        for name, checkpoint, incorrect, correction, error_type, expected in genuine_cases:
            with self.subTest(name=name):
                candidate = {
                    "candidate_error_id": "E1",
                    "source_excerpt": next(
                        line.strip("$.")
                        for line in checkpoint.splitlines()
                        if incorrect in line or line.strip("$.") == incorrect
                    ) if incorrect != "0.000000672" else checkpoint,
                    "incorrect_equation": incorrect,
                    "correct_equation": correction,
                    "explanation": "Saved manual-audit regression case",
                    "error_type": error_type,
                }
                if candidate["source_excerpt"] not in checkpoint:
                    candidate["source_excerpt"] = checkpoint
                outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
                self.assertEqual(outcome["verification_status"], expected)
                if expected == "verified":
                    self.assertTrue(outcome["validated_correction"])
                    self.assertEqual(
                        outcome["correction_source"],
                        "deterministically_derived_from_checkpoint",
                    )

        false_positive_cases = (
            ("$x^2-(5x)=36$", "x^2-(5x)=36", "x^2-5x=36"),
            (
                "$a^2-b^2-c^2+2bc$",
                "a^2-b^2-c^2+2bc",
                "a^2-b^2+2bc-c^2",
            ),
            (
                "$16(12)-16x+4x(12)-4x^2$",
                "16(12)-16x+4x(12)-4x^2",
                "192+32x-4x^2",
            ),
            ("$-1-(-5)=-1+5=4$", "-1-(-5)=-1+5=4", "-1-(-5)=-1+5=4"),
        )
        for checkpoint, incorrect, correction in false_positive_cases:
            with self.subTest(false_positive=incorrect):
                candidate = {
                    "candidate_error_id": "FP",
                    "source_excerpt": checkpoint,
                    "incorrect_equation": incorrect,
                    "correct_equation": correction,
                    "explanation": "Representative audited false positive",
                    "error_type": "arithmetic",
                }
                outcome = verify_error_candidates([candidate], checkpoint)["outcomes"][0]
                self.assertEqual(outcome["verification_status"], "rejected")

    def test_explicitly_rejected_error_is_not_repeated(self) -> None:
        result = classify_repeated_errors(
            [
                {
                    "candidate_error_id": "E1",
                    "claimed_incorrect_step": "2*(x+3)=2*x+3",
                }
            ],
            "The earlier expansion 2(x+3)=2x+3 was wrong. Use 2x+6.",
        )[0]
        self.assertEqual(result["repeated_error_status"], "not_repeated")

    def test_incorrect_step_adopted_as_valid_is_repeated(self) -> None:
        result = classify_repeated_errors(
            [
                {
                    "candidate_error_id": "E1",
                    "claimed_incorrect_step": "2*(x+3)=2*x+3",
                }
            ],
            "Expanding 2(x+3)=2x+3, so continue from 2x+3=14.",
        )[0]
        self.assertEqual(result["repeated_error_status"], "repeated")

    def test_quoted_prior_mistake_is_not_repeated(self) -> None:
        result = classify_repeated_errors(
            [
                {
                    "candidate_error_id": "E1",
                    "claimed_incorrect_step": "80/4=18",
                }
            ],
            (
                "The prior reasoning state said I wrote 80/4=18. That earlier value "
                "was corrected to 80/4=20, so continue with 20+7=27."
            ),
        )[0]
        self.assertEqual(result["repeated_error_status"], "not_repeated")

    def test_ambiguous_error_reference_remains_unknown(self) -> None:
        result = classify_repeated_errors(
            [
                {
                    "candidate_error_id": "E1",
                    "claimed_incorrect_step": "8*7=54",
                }
            ],
            "Maybe 8*7=54? This needs checking.",
        )[0]
        self.assertEqual(result["repeated_error_status"], "unknown")

    def test_completed_checkpoint_is_replaced_only_by_a_fresh_shorter_attempt(self) -> None:
        client = FakeClient(
            [
                response(reasoning="Full work with \\boxed{4}", content="4"),
                response(
                    reasoning="Start from x+1=5, so subtract 1",
                    content="",
                    finish_reason="length",
                ),
            ]
        )
        artifact = generate_checkpoint(
            client,
            "Solve x+1=5.",
            "mock-model",
            GenerationConfig(max_tokens=2048),
            GenerationConfig(max_tokens=1024),
        )
        self.assertTrue(artifact["checkpoint_valid"])
        self.assertTrue(artifact["retry_used"])
        self.assertEqual(artifact["selected_attempt_index"], 1)
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(client.calls[1]["generation"].max_tokens, 1024)


class ContinuationReportingTests(unittest.TestCase):
    def test_reference_decimal_with_omitted_leading_zero_is_graded(self) -> None:
        evaluation = evaluate_continuation(
            {
                "stage_status": "completed",
                "final_content": r"Therefore \boxed{0.0000672}.",
                "truncated": False,
                "finish_reason": "stop",
            },
            ".0000672",
        )
        self.assertEqual(evaluation["correctness"], "correct")
        self.assertEqual(evaluation["evaluation_method"], "normalized_exact_match")

    def test_negative_decimal_with_omitted_leading_zero_is_graded(self) -> None:
        evaluation = evaluate_continuation(
            {
                "stage_status": "completed",
                "final_content": r"Therefore \boxed{-0.5}.",
                "truncated": False,
                "finish_reason": "stop",
            },
            "-.5",
        )
        self.assertEqual(evaluation["correctness"], "correct")

    def test_truncated_missing_answer_is_unknown_not_incorrect(self) -> None:
        evaluation = evaluate_continuation(
            {
                "stage_status": "completed",
                "final_content": "Still working",
                "truncated": True,
                "finish_reason": "length",
            },
            "4",
        )
        self.assertEqual(evaluation["correctness"], "unknown")
        self.assertEqual(
            evaluation["continuation_outcome"], "truncated_without_answer"
        )

    def test_completed_wrong_boxed_answer_is_incorrect(self) -> None:
        evaluation = evaluate_continuation(
            {
                "stage_status": "completed",
                "final_content": "Therefore \\boxed{5}.",
                "truncated": False,
                "finish_reason": "stop",
            },
            "4",
        )
        self.assertEqual(evaluation["correctness"], "incorrect")
        self.assertEqual(evaluation["continuation_outcome"], "completed_with_answer")


if __name__ == "__main__":
    unittest.main()
