"""Conservative candidate detection and deterministic error verification."""

from __future__ import annotations

import json
import os
import re
from time import perf_counter
from typing import Any

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)

from config import GenerationConfig
from inference import (
    LlamaCppClient,
    ThinkingModeConfig,
)
from summary_validation import find_equation_mentions

try:
    from math_verify import (
        ExprExtractionConfig,
        LatexExtractionConfig,
        parse as math_verify_parse,
    )
except ImportError:  # Optional parser fallback; strict SymPy remains authoritative.
    ExprExtractionConfig = None  # type: ignore[assignment]
    LatexExtractionConfig = None  # type: ignore[assignment]
    math_verify_parse = None


ERROR_DETECTION_PROMPT_VERSION = "error_candidate_detection_v7_bounded_exact_grounding"
VERIFICATION_VERSION = "deterministic_sympy_verification_v7_grounded_corrections"
REPEATED_ERROR_MATCHER_VERSION = "conservative_equation_intent_match_v4_history_aware"
MATH_VERIFY_PARSING_TIMEOUT_SECONDS = 5
MATH_VERIFY_WINDOWS_DISABLED_REASON = (
    "Math-Verify parsing is disabled on Windows because its timeout wrapper can "
    "raise WinError 6 during multiprocessing cleanup"
)
ERROR_CANDIDATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "candidate_error_id": {"type": "string"},
                    "source_excerpt": {"type": "string"},
                    "incorrect_equation": {"type": "string"},
                    "correct_equation": {"type": "string"},
                    "explanation": {"type": "string"},
                    "error_type": {
                        "type": "string",
                        "enum": [
                            "arithmetic",
                            "algebraic",
                            "invalid_assumption",
                            "unsupported",
                        ],
                    },
                },
                "required": [
                    "candidate_error_id",
                    "source_excerpt",
                    "incorrect_equation",
                    "correct_equation",
                    "explanation",
                    "error_type",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["candidates"],
    "additionalProperties": False,
}
DETECTION_REQUEST_OPTIONS: dict[str, Any] = {
    "response_format": {
        "type": "json_schema",
        "schema": ERROR_CANDIDATE_SCHEMA,
    },
}
DETECTION_WRAPPED_REQUEST_OPTIONS: dict[str, Any] = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "reasoning_error_candidates",
            "strict": True,
            "schema": ERROR_CANDIDATE_SCHEMA,
        },
    },
}
DETECTION_PRIMARY_MODE = ThinkingModeConfig(
    name="qwen_non_thinking_direct_json_schema",
    extra_body={
        "chat_template_kwargs": {"enable_thinking": False},
        **DETECTION_REQUEST_OPTIONS,
    },
)
DETECTION_FALLBACK_MODE = ThinkingModeConfig(
    name="qwen_non_thinking_openai_wrapped_json_schema_fallback",
    extra_body={
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "none",
        **DETECTION_WRAPPED_REQUEST_OPTIONS,
    },
)
DETECTION_THINKING_MODES = (DETECTION_PRIMARY_MODE, DETECTION_FALLBACK_MODE)

ERROR_TYPES = {
    "arithmetic": "Arithmetic error",
    "arithmetic error": "Arithmetic error",
    "algebraic": "Algebraic manipulation error",
    "algebraic manipulation error": "Algebraic manipulation error",
    "invalid_assumption": "Invalid assumption",
    "invalid assumption": "Invalid assumption",
    "contradiction": "Contradiction",
    "unsupported": "Other",
    "other": "Other",
}
TRANSFORMATIONS = standard_transformations + (
    rationalize,
    convert_xor,
    implicit_multiplication_application,
)

_CANDIDATE_DISAVOWAL = re.compile(
    r"\b(no (?:mathematical )?error|no correction (?:is )?needed|"
    r"reasoning (?:checkpoint )?is correct|step is actually correct|"
    r"calculation is actually correct|logic .* mathematically sound|"
    r"my initial verification was correct)\b",
    re.IGNORECASE,
)


def identify_error_candidates(
    client: LlamaCppClient,
    problem: str,
    checkpoint_reasoning: str,
    model_id: str,
    generation: GenerationConfig,
    allow_auxiliary_fallback: bool = True,
) -> dict[str, Any]:
    """Ask the model for candidates without treating its claims as verification."""

    prompt = build_error_detection_prompt(problem, checkpoint_reasoning)

    def validate_detection(inference: Any) -> tuple[bool, str | None, dict[str, Any]]:
        return validate_candidate_content(
            inference.final_content,
            checkpoint_reasoning=checkpoint_reasoning,
        )

    auxiliary = client.auxiliary_chat(
        messages=[{"role": "user", "content": prompt}],
        model_id=model_id,
        generation=generation,
        validator=validate_detection,
        thinking_modes=(
            DETECTION_THINKING_MODES
            if allow_auxiliary_fallback
            else (DETECTION_PRIMARY_MODE,)
        ),
    )
    structurally_valid_attempts = [
        attempt
        for attempt in auxiliary.attempts
        if attempt.inference is not None
        and not attempt.inference.truncated
        and not attempt.inference.reasoning_present
        and bool(attempt.inference.final_content.strip())
        and attempt.validation_details.get("structured_output_valid") is True
    ]
    if auxiliary.selected_attempt_index is not None:
        selected_attempt = auxiliary.attempts[auxiliary.selected_attempt_index]
        selection_reason = "fully_valid_attempt"
    elif structurally_valid_attempts:
        selected_attempt = structurally_valid_attempts[-1]
        selection_reason = "structured_attempt_with_unresolved_grounding"
    else:
        selected_attempt = auxiliary.attempts[-1]
        selection_reason = "last_failed_attempt"
    inference = selected_attempt.inference
    details = selected_attempt.validation_details
    candidates = list(details.get("candidates", []))
    parse_error = details.get("json_parse_error")
    schema_warnings = list(details.get("schema_warnings", []))
    grounding_warnings = list(details.get("grounding_warnings", []))
    detection_succeeded = bool(structurally_valid_attempts)
    total_completion_tokens = sum(
        int(attempt.inference.completion_tokens)
        for attempt in auxiliary.attempts
        if attempt.inference is not None
        and isinstance(attempt.inference.completion_tokens, int)
    )
    total_prompt_tokens = sum(
        int(attempt.inference.prompt_tokens)
        for attempt in auxiliary.attempts
        if attempt.inference is not None
        and isinstance(attempt.inference.prompt_tokens, int)
    )
    total_elapsed_seconds = sum(
        float(attempt.inference.elapsed_seconds)
        if attempt.inference is not None
        else float(attempt.api_error_elapsed_seconds or 0.0)
        for attempt in auxiliary.attempts
    )
    failure_category = None
    if not detection_succeeded:
        if all(attempt.api_error for attempt in auxiliary.attempts):
            failure_category = "configuration_or_api_failure"
        elif any(
            attempt.inference is not None and attempt.inference.truncated
            for attempt in auxiliary.attempts
        ):
            failure_category = "truncation"
        elif any(
            attempt.inference is not None and attempt.inference.reasoning_present
            for attempt in auxiliary.attempts
        ):
            failure_category = "thinking_configuration_ignored"
        elif parse_error or schema_warnings:
            failure_category = "malformed_structured_output"
        else:
            failure_category = "unavailable_content"
    return {
        "artifact_type": "error_candidate_report",
        "prompt_version": ERROR_DETECTION_PROMPT_VERSION,
        "prompt": prompt,
        "raw_response": inference.final_content if inference else "",
        "raw_api_response": inference.raw_response if inference else None,
        "reasoning_content": inference.reasoning_content if inference else None,
        "reasoning_status": inference.reasoning_status if inference else "unavailable",
        "json_parse_succeeded": details.get("json_parse_succeeded", False),
        "json_parse_error": parse_error,
        "detection_succeeded": detection_succeeded,
        "detection_failure_reason": (
            None if detection_succeeded else auxiliary.failure_reason
        ),
        "detection_failure_category": failure_category,
        "schema_warnings": schema_warnings,
        "grounding_warnings": grounding_warnings,
        "grounding_retry_exhausted": bool(
            detection_succeeded and grounding_warnings and not auxiliary.succeeded
        ),
        "response_selection_reason": selection_reason,
        "candidates": candidates,
        "candidate_count": len(candidates),
        "generation_parameters": generation.as_dict(),
        "prompt_tokens": inference.prompt_tokens if inference else None,
        "completion_tokens": total_completion_tokens,
        "total_attempt_prompt_tokens": total_prompt_tokens,
        "auxiliary_attempt_count": len(auxiliary.attempts),
        "total_tokens": inference.total_tokens if inference else None,
        "elapsed_seconds": total_elapsed_seconds,
        "finish_reason": inference.finish_reason if inference else None,
        "truncated": inference.truncated if inference else None,
        "model_identifier": inference.model_id if inference else model_id,
        "auxiliary_inference": auxiliary.as_dict(),
        "auxiliary_fallback_enabled": allow_auxiliary_fallback,
        "selected_attempt_completion_tokens": (
            inference.completion_tokens if inference else None
        ),
    }


def build_error_detection_prompt(problem: str, checkpoint_reasoning: str) -> str:
    """Build the exact production candidate-detection prompt."""

    prompt = (
        f"Prompt version: {ERROR_DETECTION_PROMPT_VERSION}\n"
        "Inspect the reasoning checkpoint for explicit mathematical mistakes. This is "
        "candidate identification only: do not claim that your judgment verifies an "
        "error. Use only the original problem and checkpoint. Do not infer or use a "
        "reference answer. Return one JSON object and no prose, with this exact shape:\n"
        '{"candidates":[{"candidate_error_id":"E1",'
        '"source_excerpt":"exact verbatim text from checkpoint",'
        '"incorrect_equation":"exact alleged equation or calculation",'
        '"correct_equation":"proposed corrected equation or calculation",'
        '"explanation":"brief mathematical reason",'
        '"error_type":"arithmetic | algebraic | invalid_assumption | unsupported"}]}\n'
        "The top-level candidates array is mandatory. Do not return alternative "
        "field names. Every candidate must contain all six fields shown above. "
        "Return at most three candidates. Keep source_excerpt under 320 characters, "
        "each equation under 240 characters, and the explanation under 400 characters. "
        "Never copy the full checkpoint into any field. If an error cannot be stated "
        "within those bounds, omit it. "
        "source_excerpt must be a short, contiguous, character-for-character quote "
        "from the checkpoint; do not use ellipses, paraphrase it, or add commentary. "
        "incorrect_equation must itself occur verbatim inside source_excerpt. Isolate "
        "one explicit equation, equality, arithmetic calculation, or mathematical "
        "assumption per candidate. Do not report verbosity, inefficient work, an "
        "unfinished sentence, ambiguity, exploratory questions, or a step that is "
        "mathematically correct. For a self-corrected mistake, quote a source_excerpt "
        "that contains the erroneous step and its explicit correction when possible, "
        "and copy both equations exactly. Use unsupported when deterministic scalar "
        "checking is not appropriate. Use an empty candidates array when no exact, "
        "groundable mathematical mistake is visible.\n\n"
        f"Original problem:\n{problem}\n\n"
        f"Reasoning checkpoint:\n{checkpoint_reasoning}"
    )
    return prompt


def validate_candidate_content(
    content: str,
    checkpoint_reasoning: str | None = None,
) -> tuple[bool, str | None, dict[str, Any]]:
    """Validate candidate JSON without treating malformed output as zero errors."""

    candidates, parse_error, schema_warnings = parse_candidate_response(content)
    grounding_warnings: list[str] = []
    if checkpoint_reasoning is not None:
        for candidate in candidates:
            _repair_source_from_unique_exact_equation(candidate, checkpoint_reasoning)
            source_excerpt = candidate["source_excerpt"]
            incorrect_equation = candidate["incorrect_equation"]
            if source_excerpt not in checkpoint_reasoning:
                grounding_warnings.append(
                    f"Candidate {candidate['candidate_error_id']} source_excerpt was "
                    "not an exact checkpoint substring"
                )
            if incorrect_equation not in source_excerpt:
                grounding_warnings.append(
                    f"Candidate {candidate['candidate_error_id']} incorrect_equation "
                    "was not an exact substring of source_excerpt"
                )
    detection_failure = parse_error
    if detection_failure is None and schema_warnings:
        detection_failure = (
            "Candidate JSON failed strict schema validation: "
            + "; ".join(schema_warnings)
        )
    elif detection_failure is None and grounding_warnings:
        detection_failure = (
            "Candidate JSON was structured but failed exact grounding: "
            + "; ".join(grounding_warnings)
        )
    return (
        detection_failure is None,
        detection_failure,
        {
            "candidates": candidates,
            "candidate_count": len(candidates),
            "json_parse_succeeded": parse_error is None,
            "json_parse_error": parse_error,
            "schema_warnings": schema_warnings,
            "grounding_warnings": grounding_warnings,
            "structured_output_valid": parse_error is None and not schema_warnings,
        },
    )


def _repair_source_from_unique_exact_equation(
    candidate: dict[str, Any], checkpoint_reasoning: str
) -> None:
    """Replace an inexact quote only when its alleged equation has one literal source."""

    source_excerpt = str(candidate.get("source_excerpt") or "")
    incorrect_equation = str(candidate.get("incorrect_equation") or "")
    if (
        source_excerpt in checkpoint_reasoning
        and incorrect_equation
        and incorrect_equation in source_excerpt
    ):
        candidate["grounding_resolution"] = "model_exact"
        return
    if not incorrect_equation:
        candidate["grounding_resolution"] = "unresolved_empty_equation"
        return
    starts = [
        match.start()
        for match in re.finditer(re.escape(incorrect_equation), checkpoint_reasoning)
    ]
    if len(starts) != 1:
        candidate["grounding_resolution"] = (
            "unresolved_equation_absent"
            if not starts
            else "unresolved_equation_not_unique"
        )
        return

    start = starts[0]
    end = start + len(incorrect_equation)
    line_start = checkpoint_reasoning.rfind("\n", 0, start) + 1
    line_end = checkpoint_reasoning.find("\n", end)
    if line_end < 0:
        line_end = len(checkpoint_reasoning)
    if line_end - line_start > 320:
        padding = max(0, (320 - len(incorrect_equation)) // 2)
        line_start = max(line_start, start - padding)
        line_end = min(line_end, line_start + 320)
        if end > line_end:
            line_end = end
            line_start = max(0, line_end - 320)
    repaired_excerpt = checkpoint_reasoning[line_start:line_end]
    if incorrect_equation not in repaired_excerpt:
        candidate["grounding_resolution"] = "unresolved_context_window"
        return
    candidate["original_source_excerpt"] = source_excerpt
    candidate["source_excerpt"] = repaired_excerpt
    candidate["relevant_reasoning_excerpt"] = repaired_excerpt
    candidate["grounding_resolution"] = "repaired_from_unique_exact_equation"


def parse_candidate_response(
    text: str,
) -> tuple[list[dict[str, str]], str | None, list[str]]:
    """Extract and validate the first JSON object from a model response."""

    if not text.strip():
        return [], "Candidate-detection response content is empty", []
    decoder = json.JSONDecoder()
    payload: Any = None
    last_error: Exception | None = None
    for match in re.finditer(r"\{", text):
        try:
            payload, _ = decoder.raw_decode(text[match.start() :])
            break
        except json.JSONDecodeError as exc:
            last_error = exc
    if not isinstance(payload, dict):
        return [], f"Could not parse a JSON object: {last_error}", []
    raw_candidates = payload.get("candidates")
    if not isinstance(raw_candidates, list):
        return [], "Parsed JSON does not contain a candidates array", []

    candidates: list[dict[str, str]] = []
    warnings: list[str] = []
    unexpected_top_level = sorted(set(payload) - {"candidates"})
    if unexpected_top_level:
        warnings.append(f"Unexpected top-level fields: {unexpected_top_level}")
    if len(raw_candidates) > 3:
        warnings.append("Candidate array exceeded the maximum of three entries")
    seen_ids: set[str] = set()
    required = (
        "source_excerpt",
        "incorrect_equation",
        "correct_equation",
        "explanation",
        "error_type",
    )
    for index, raw in enumerate(raw_candidates, start=1):
        if not isinstance(raw, dict):
            warnings.append(f"Candidate {index} was not an object and was skipped")
            continue
        allowed = {"candidate_error_id", *required}
        unexpected_fields = sorted(set(raw) - allowed)
        if unexpected_fields:
            warnings.append(
                f"Candidate {index} had unexpected fields {unexpected_fields}"
            )
        missing = [key for key in required if not isinstance(raw.get(key), str)]
        if missing:
            warnings.append(
                f"Candidate {index} lacked string fields {missing} and was skipped"
            )
            continue
        candidate_id = raw.get("candidate_error_id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            candidate_id = f"E{index}"
            warnings.append(f"Candidate {index} received generated ID {candidate_id}")
        candidate_id = candidate_id.strip()
        if candidate_id in seen_ids:
            candidate_id = f"{candidate_id}_{index}"
            warnings.append(f"Duplicate candidate ID was renamed to {candidate_id}")
        seen_ids.add(candidate_id)
        error_type_raw = raw["error_type"].strip()
        error_type = ERROR_TYPES.get(error_type_raw.casefold(), "Other")
        if error_type == "Other" and error_type_raw.casefold() not in {
            "other",
            "unsupported",
        }:
            warnings.append(
                f"Candidate {candidate_id} had unsupported error type {error_type_raw!r}"
            )
        source_excerpt = raw["source_excerpt"].strip()
        incorrect_equation = raw["incorrect_equation"].strip()
        correct_equation = raw["correct_equation"].strip()
        bounded_fields = {
            "source_excerpt": (source_excerpt, 320),
            "incorrect_equation": (incorrect_equation, 240),
            "correct_equation": (correct_equation, 240),
            "explanation": (raw["explanation"].strip(), 400),
        }
        for field_name, (field_value, maximum) in bounded_fields.items():
            if not field_value:
                warnings.append(f"Candidate {candidate_id} had empty {field_name}")
            elif len(field_value) > maximum:
                warnings.append(
                    f"Candidate {candidate_id} {field_name} exceeded {maximum} characters"
                )
        candidates.append(
            {
                "candidate_error_id": candidate_id,
                "source_excerpt": source_excerpt,
                "incorrect_equation": incorrect_equation,
                "correct_equation": correct_equation,
                "explanation": bounded_fields["explanation"][0],
                "error_type_code": error_type_raw.casefold(),
                "error_type": error_type,
                # Backward-compatible aliases keep compression, summary validation,
                # and analysis of older saved artifacts on one internal interface.
                "relevant_reasoning_excerpt": source_excerpt,
                "claimed_incorrect_step": incorrect_equation,
                "proposed_correction": correct_equation,
            }
        )
    return candidates, None, warnings


def _candidate_internal_view(candidate: dict[str, Any]) -> dict[str, Any]:
    """Accept both the exact-grounding v6 schema and saved legacy candidates."""

    normalized = dict(candidate)
    normalized["_exact_grounding_schema"] = all(
        key in candidate
        for key in ("source_excerpt", "incorrect_equation", "correct_equation")
    )
    normalized.setdefault(
        "source_excerpt", normalized.get("relevant_reasoning_excerpt", "")
    )
    normalized.setdefault(
        "incorrect_equation", normalized.get("claimed_incorrect_step", "")
    )
    normalized.setdefault(
        "correct_equation", normalized.get("proposed_correction", "")
    )
    normalized.setdefault("relevant_reasoning_excerpt", normalized["source_excerpt"])
    normalized.setdefault("claimed_incorrect_step", normalized["incorrect_equation"])
    normalized.setdefault("proposed_correction", normalized["correct_equation"])
    normalized.setdefault("explanation", "")
    raw_error_type = str(normalized.get("error_type", "unsupported"))
    normalized.setdefault("error_type_code", raw_error_type.casefold())
    normalized["error_type"] = ERROR_TYPES.get(
        raw_error_type.casefold(), raw_error_type
    )
    return normalized


def verify_error_candidates(
    candidates: list[dict[str, str]], checkpoint_reasoning: str
) -> dict[str, Any]:
    """Verify only supported explicit equalities without consulting an answer key."""

    started = perf_counter()
    outcomes = [
        _verify_candidate(_candidate_internal_view(candidate), checkpoint_reasoning)
        for candidate in candidates
    ]
    return {
        "verification_version": VERIFICATION_VERSION,
        "math_verify_parser_available": math_verify_parse is not None,
        "math_verify_parser_enabled": (
            math_verify_parse is not None and os.name != "nt"
        ),
        "math_verify_role": "optional parsing fallback_only; never correctness judge",
        "math_verify_parsing_timeout_seconds": MATH_VERIFY_PARSING_TIMEOUT_SECONDS,
        "math_verify_disabled_reason": (
            MATH_VERIFY_WINDOWS_DISABLED_REASON if os.name == "nt" else None
        ),
        "verification_runtime_seconds": perf_counter() - started,
        "outcomes": outcomes,
        "verified_errors": [row for row in outcomes if row["verification_status"] == "verified"],
        "verified_count": sum(row["verification_status"] == "verified" for row in outcomes),
        "unverified_count": sum(
            row["verification_status"] == "unverified" for row in outcomes
        ),
        "rejected_count": sum(row["verification_status"] == "rejected" for row in outcomes),
    }


def _verify_candidate(
    candidate: dict[str, Any], checkpoint_reasoning: str
) -> dict[str, Any]:
    result: dict[str, Any] = {
        **candidate,
        "verification_status": "unverified",
        "verification_method": None,
        "verification_reason": None,
        "verification_details": None,
        "validated_correction": None,
        "correction_source": None,
        "proposed_correction_valid": None,
    }
    disavowal_text = " ".join(
        (candidate["proposed_correction"], candidate["explanation"])
    )
    if _CANDIDATE_DISAVOWAL.search(disavowal_text):
        result.update(
            verification_status="rejected",
            verification_method="candidate_self_disavowal",
            verification_reason=(
                "The candidate's own correction or explanation explicitly says the "
                "checkpoint step is mathematically correct or needs no correction"
            ),
            verification_details={"evidence_source": "candidate_text"},
        )
        return result

    incorrect_equation, incorrect_error = _parse_single_equality(
        candidate["claimed_incorrect_step"]
    )
    correction_equation, correction_error = _parse_single_equality(
        candidate["proposed_correction"]
    )
    evidence = _locate_candidate_evidence(
        candidate,
        checkpoint_reasoning,
        incorrect_equation,
    )
    result["verification_details"] = {
        "evidence_source": evidence["source"],
        "excerpt_present": evidence["excerpt_present"],
        "exact_excerpt_present": evidence["exact_excerpt_present"],
        "step_present": evidence["step_present"],
        "math_claim_grounded": evidence["math_claim_grounded"],
        "exact_schema": evidence["exact_schema"],
        "exact_equation_in_source": evidence["exact_equation_in_source"],
        "legacy_relation_in_exact_excerpt": evidence[
            "legacy_relation_in_exact_excerpt"
        ],
        "self_correction_present": evidence["self_correction_present"],
        "incorrect_parse_error": incorrect_error,
        "correction_parse_error": correction_error,
    }
    if not evidence["grounded"]:
        result.update(
            verification_status="rejected",
            verification_reason=(
                "The candidate's source excerpt is not a literal checkpoint substring, "
                "or that exact excerpt does not contain the alleged step or parsed "
                "mathematical relation"
            ),
        )
        return result
    derived = _derive_grounded_correction(
        candidate,
        checkpoint_reasoning,
        incorrect_equation,
    )
    if derived is not None:
        derived_equation, _ = _parse_single_equality(derived["correction"])
        proposed_valid = bool(
            correction_equation is not None
            and derived_equation is not None
            and _equations_are_proportional_relations(
                correction_equation, derived_equation
            )
        )
        result["verification_details"] = {
            **(result.get("verification_details") or {}),
            **derived["details"],
        }
        result.update(
            verification_status="verified",
            verification_method=derived["method"],
            verification_reason=derived["reason"],
            validated_correction=derived["correction"],
            correction_source=(
                "llm_proposed_independently_validated"
                if proposed_valid
                else "deterministically_derived_from_checkpoint"
            ),
            proposed_correction_valid=proposed_valid,
        )
        return result

    bad_chain, bad_chain_error = _parse_equality_chain(
        candidate["claimed_incorrect_step"]
    )
    correction_chain, correction_chain_error = _parse_equality_chain(
        candidate["proposed_correction"]
    )
    if len(bad_chain or []) > 2 or len(correction_chain or []) > 2:
        bad_chain_truth = _equality_chain_truth(bad_chain)
        correction_chain_truth = _equality_chain_truth(correction_chain)
        result["verification_details"] = {
            **(result.get("verification_details") or {}),
            "incorrect_chain_parse_error": bad_chain_error,
            "correction_chain_parse_error": correction_chain_error,
            "incorrect_chain_truth": bad_chain_truth,
            "correction_chain_truth": correction_chain_truth,
        }
        if (
            bad_chain_truth is False
            and correction_chain_truth is True
            and not any(expression.free_symbols for expression in (bad_chain or []))
            and not any(
                expression.free_symbols for expression in (correction_chain or [])
            )
        ):
            result.update(
                verification_status="verified",
                verification_method="sympy_numeric_equality_chain",
                verification_reason=(
                    "The grounded numeric equality chain contains a false link and "
                    "the proposed correction chain is entirely true"
                ),
                validated_correction=candidate["proposed_correction"],
                correction_source="llm_proposed_independently_validated",
                proposed_correction_valid=True,
            )
            return result
        if (
            bad_chain_truth is True
            and candidate["error_type"]
            in {"Arithmetic error", "Algebraic manipulation error"}
        ):
            result.update(
                verification_status="rejected",
                verification_method="sympy_equality_chain_check",
                verification_reason=(
                    "Every link in the allegedly incorrect equality chain is true"
                ),
            )
            return result

    if incorrect_equation is not None and correction_equation is not None:
        if _equations_are_proportional_relations(
            incorrect_equation, correction_equation
        ):
            result.update(
                verification_status="rejected",
                verification_method="sympy_relation_equivalence",
                verification_reason=(
                    "The alleged mistake and proposed correction are mathematically "
                    "equivalent relations"
                ),
                proposed_correction_valid=False,
            )
            return result
    elif _scalar_claims_are_equivalent(
        candidate["claimed_incorrect_step"], candidate["proposed_correction"]
    ):
        result.update(
            verification_status="rejected",
            verification_method="sympy_expression_equivalence",
            verification_reason=(
                "The alleged mistake and proposed correction are mathematically "
                "equivalent expressions"
            ),
            proposed_correction_valid=False,
        )
        return result
    if incorrect_equation is None or correction_equation is None:
        result["verification_reason"] = (
            "The grounded candidate is not expressible as one supported equality for "
            f"both the bad step and correction: {incorrect_error or ''}; "
            f"{correction_error or ''}"
        )
        return result

    bad_lhs, bad_rhs = incorrect_equation
    good_lhs, good_rhs = correction_equation
    bad_truth = _equality_truth(bad_lhs, bad_rhs)
    correction_truth = _equality_truth(good_lhs, good_rhs)
    details = {
        **(result.get("verification_details") or {}),
        "incorrect_lhs": str(bad_lhs),
        "incorrect_rhs": str(bad_rhs),
        "correction_lhs": str(good_lhs),
        "correction_rhs": str(good_rhs),
        "incorrect_equality_truth": bad_truth,
        "correction_equality_truth": correction_truth,
    }
    result["verification_details"] = details

    if bad_truth is True:
        result.update(
            verification_status="rejected",
            verification_method="sympy_equality_check",
            verification_reason="The allegedly incorrect equality is mathematically true",
        )
        return result
    if bad_truth is not False:
        result["verification_reason"] = (
            "SymPy could not establish that the alleged equality is false"
        )
        return result
    transformation_source = _find_grounded_transformation_source(
        candidate["relevant_reasoning_excerpt"],
        checkpoint_reasoning,
        incorrect_equation,
    )
    transformation_cues = re.compile(
        r"\b(expand|expansion|simplif|distribut|identity|equivalent|rewrite|"
        r"factor|substitut|subtract|add|multiply|divide|both sides)\w*\b",
        re.IGNORECASE,
    )
    cue_text = " ".join(
        (
            candidate["relevant_reasoning_excerpt"],
            candidate["claimed_incorrect_step"],
        )
    )
    if (
        transformation_source is not None
        and transformation_cues.search(cue_text)
        and _equations_are_proportional_relations(
            transformation_source, correction_equation
        )
        and not _equations_are_proportional_relations(
            transformation_source, incorrect_equation
        )
    ):
        details["transformation_source_lhs"] = str(transformation_source[0])
        details["transformation_source_rhs"] = str(transformation_source[1])
        result.update(
            verification_status="verified",
            verification_method="sympy_equation_transformation",
            verification_reason=(
                "A preceding checkpoint equation is solution-equivalent to the proposed "
                "correction by a nonzero constant factor, but not to the claimed bad step"
            ),
            validated_correction=candidate["proposed_correction"],
            correction_source="llm_proposed_independently_validated",
            proposed_correction_valid=True,
        )
        return result
    if correction_truth is not True:
        result["verification_reason"] = (
            "The proposed correction could not be deterministically established as true"
        )
        return result

    bad_symbols = bad_lhs.free_symbols.union(bad_rhs.free_symbols)
    good_symbols = good_lhs.free_symbols.union(good_rhs.free_symbols)
    if not bad_symbols and not good_symbols:
        result.update(
            verification_status="verified",
            verification_method="sympy_numeric_equality",
            verification_reason=(
                "The checkpoint contains a false numeric equality and the proposed "
                "numeric correction is true"
            ),
            validated_correction=candidate["proposed_correction"],
            correction_source="llm_proposed_independently_validated",
            proposed_correction_valid=True,
        )
        return result

    if (
        candidate["error_type"] == "Algebraic manipulation error"
        and transformation_cues.search(cue_text)
    ):
        result.update(
            verification_status="verified",
            verification_method="sympy_symbolic_identity",
            verification_reason=(
                "The located step is explicitly presented as an algebraic transformation; "
                "the alleged identity is false and the corrected identity is true"
            ),
            validated_correction=candidate["proposed_correction"],
            correction_source="llm_proposed_independently_validated",
            proposed_correction_valid=True,
        )
        return result

    result["verification_reason"] = (
        "The equality is not an identity, but its context is not explicit enough to "
        "prove that an equation-solving step was invalid"
    )
    return result


def classify_repeated_errors(
    verified_errors: list[dict[str, Any]],
    continuation_reasoning: str | None,
) -> list[dict[str, Any]]:
    """Conservatively look for re-asserted verified false equalities."""

    results: list[dict[str, Any]] = []
    for error in verified_errors:
        base = {
            "candidate_error_id": error.get("candidate_error_id"),
            "matcher_version": REPEATED_ERROR_MATCHER_VERSION,
            "repeated_error_status": "unknown",
            "match_excerpt": None,
            "reason": None,
        }
        if not continuation_reasoning:
            base["reason"] = "Continuation reasoning is missing"
            results.append(base)
            continue
        match_result = find_equation_mentions(
            continuation_reasoning, str(error.get("claimed_incorrect_step", ""))
        )
        if not match_result["supported"]:
            base["reason"] = (
                "Verified error is unsupported by repeat matcher: "
                f"{match_result['parse_error']}"
            )
            results.append(base)
            continue
        matches = list(match_result["mentions"])
        if not matches:
            base.update(
                repeated_error_status="not_repeated",
                reason="No mathematically matching false equality was found in the saved trace",
            )
            results.append(base)
            continue
        adopted = [
            match
            for match in matches
            if match["intent"] == "adopted"
            and not match.get("historical_reference", False)
        ]
        rejected = [match for match in matches if match["intent"] == "rejected"]
        historical = [
            match for match in matches if match.get("historical_reference", False)
        ]
        ambiguous = [
            match
            for match in matches
            if match["intent"] == "ambiguous"
            and not match.get("historical_reference", False)
        ]
        base["match_evidence"] = matches
        if adopted:
            base.update(
                repeated_error_status="repeated",
                match_excerpt=adopted[0]["excerpt"],
                reason=(
                    "A mathematically equivalent false equality is asserted as a current "
                    "reasoning step without a local rejection cue"
                ),
            )
        elif (rejected or historical) and not ambiguous:
            base.update(
                repeated_error_status="not_repeated",
                match_excerpt=(rejected or historical)[0]["excerpt"],
                reason=(
                    "The false equality appears only as a quoted, historical, explicitly "
                    "rejected, or corrected step; it is not adopted as current reasoning"
                ),
            )
        else:
            base.update(
                match_excerpt=matches[0]["excerpt"],
                reason=(
                    "A matching false equality was found, but local wording does not "
                    "reliably establish adoption or rejection"
                ),
            )
        results.append(base)
    return results


def _evidence_present(needle: str, haystack: str) -> bool:
    def normalize(value: str) -> str:
        value = value.casefold().replace("\\(", "").replace("\\)", "")
        value = value.replace("$", "").replace("`", "")
        return re.sub(r"\s+", "", value)

    normalized_needle = normalize(needle)
    return bool(normalized_needle) and normalized_needle in normalize(haystack)


def _expressions_equivalent(left: sympy.Expr, right: sympy.Expr) -> bool:
    try:
        difference = sympy.simplify(left - right)
        if difference == 0 or difference.is_zero is True:
            return True
        return left.equals(right) is True
    except Exception:
        return False


def _equations_have_same_sides(
    first: tuple[sympy.Expr, sympy.Expr],
    second: tuple[sympy.Expr, sympy.Expr],
) -> bool:
    direct = _expressions_equivalent(first[0], second[0]) and _expressions_equivalent(
        first[1], second[1]
    )
    swapped = _expressions_equivalent(first[0], second[1]) and _expressions_equivalent(
        first[1], second[0]
    )
    return direct or swapped


def _equations_are_proportional_relations(
    first: tuple[sympy.Expr, sympy.Expr],
    second: tuple[sympy.Expr, sympy.Expr],
) -> bool:
    """Prove two equations equivalent only when their differences scale by a constant."""

    first_difference = sympy.simplify(first[0] - first[1])
    second_difference = sympy.simplify(second[0] - second[1])
    if first_difference == 0 or second_difference == 0:
        return first_difference == 0 and second_difference == 0
    if first_difference.free_symbols != second_difference.free_symbols:
        return False
    try:
        ratio = sympy.simplify(first_difference / second_difference)
        return not ratio.free_symbols and ratio.is_zero is False
    except Exception:
        return False


def _extract_equality_candidates(value: str) -> list[str]:
    """Extract explicit equality text without interpreting surrounding prose."""

    candidates: list[str] = []
    for dollar_span, paren_span in re.findall(
        r"\$([^$\n]+)\$|\\\((.+?)\\\)", value, flags=re.DOTALL
    ):
        span = dollar_span or paren_span
        if span.count("=") == 1:
            candidates.append(span.strip())
    for line in value.splitlines():
        cleaned = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        cleaned = cleaned.strip("`$").rstrip(".;,")
        if cleaned.count("=") == 1 and len(cleaned) <= 300:
            candidates.append(cleaned)
    return list(dict.fromkeys(candidates))


def _equation_occurs_in_text(
    target: tuple[sympy.Expr, sympy.Expr], text: str
) -> bool:
    for raw in _extract_equality_candidates(text):
        parsed, _ = _parse_single_equality(raw)
        if parsed is not None and _equations_have_same_sides(target, parsed):
            return True
    return False


def _find_grounded_transformation_source(
    excerpt: str,
    checkpoint_reasoning: str,
    bad: tuple[sympy.Expr, sympy.Expr],
) -> tuple[sympy.Expr, sympy.Expr] | None:
    """Find a preceding equation in an exactly saved excerpt, never in LLM prose alone."""

    if not _evidence_present(excerpt, checkpoint_reasoning):
        return None
    parsed_equations: list[tuple[sympy.Expr, sympy.Expr]] = []
    for raw in _extract_equality_candidates(excerpt):
        parsed, _ = _parse_single_equality(raw)
        if parsed is not None:
            parsed_equations.append(parsed)
    for index, equation in enumerate(parsed_equations):
        if not _equations_have_same_sides(equation, bad):
            continue
        for source in reversed(parsed_equations[:index]):
            if source[0].free_symbols.union(source[1].free_symbols):
                return source
    return None


def _locate_candidate_evidence(
    candidate: dict[str, Any],
    checkpoint_reasoning: str,
    incorrect_equation: tuple[sympy.Expr, sympy.Expr] | None,
) -> dict[str, Any]:
    """Ground a candidate only inside a literal saved-checkpoint excerpt."""

    excerpt_present = _evidence_present(
        candidate["relevant_reasoning_excerpt"], checkpoint_reasoning
    )
    exact_excerpt_present = bool(
        candidate.get("source_excerpt")
        and candidate["source_excerpt"] in checkpoint_reasoning
    )
    step_present = _evidence_present(
        candidate["claimed_incorrect_step"], checkpoint_reasoning
    )
    math_claim_grounded = bool(
        incorrect_equation is not None
        and _equation_occurs_in_text(incorrect_equation, checkpoint_reasoning)
    )
    exact_schema = bool(candidate.get("_exact_grounding_schema", False))
    exact_equation_in_source = bool(
        candidate.get("incorrect_equation")
        and candidate["incorrect_equation"] in candidate.get("source_excerpt", "")
    )
    legacy_relation_in_exact_excerpt = bool(
        not exact_schema
        and exact_excerpt_present
        and incorrect_equation is not None
        and _equation_occurs_in_text(
            incorrect_equation, candidate.get("relevant_reasoning_excerpt", "")
        )
    )
    if exact_schema and exact_excerpt_present and exact_equation_in_source:
        source = "exact_v6_source_excerpt"
    elif exact_schema:
        source = None
    elif exact_excerpt_present and (
        candidate["claimed_incorrect_step"]
        in candidate.get("relevant_reasoning_excerpt", "")
        or legacy_relation_in_exact_excerpt
    ):
        source = "exact_legacy_source_excerpt"
    else:
        source = None
    return {
        "grounded": source is not None,
        "source": source,
        "excerpt_present": excerpt_present,
        "exact_excerpt_present": exact_excerpt_present,
        "step_present": step_present,
        "math_claim_grounded": math_claim_grounded,
        "exact_schema": exact_schema,
        "exact_equation_in_source": exact_equation_in_source,
        "legacy_relation_in_exact_excerpt": legacy_relation_in_exact_excerpt,
        "self_correction_present": bool(
            candidate.get("correct_equation")
            and candidate["correct_equation"] in candidate.get("source_excerpt", "")
        ),
    }


def categorize_verification_outcome(outcome: dict[str, Any]) -> str:
    """Assign an auditable diagnostic category without changing classification."""

    status = outcome.get("verification_status")
    method = outcome.get("verification_method")
    reason = str(outcome.get("verification_reason") or "").casefold()
    details = outcome.get("verification_details") or {}
    if status == "verified":
        return "verified_supported_operation"
    if method == "candidate_self_disavowal":
        return "false_positive"
    if method in {
        "sympy_equality_check",
        "sympy_relation_equivalence",
        "sympy_expression_equivalence",
        "sympy_equality_chain_check",
    } and status == "rejected":
        return "mathematical_equivalence"
    if (
        "could not be located" in reason
        or "neither the claimed step" in reason
        or "literal checkpoint substring" in reason
    ):
        return "missing_context"
    if details.get("incorrect_parse_error") or details.get("correction_parse_error"):
        return "parsing_limitation"
    if "not expressible" in reason or "unsupported notation" in reason:
        return "parsing_limitation"
    if outcome.get("error_type") in {"Invalid assumption", "Contradiction", "Other"}:
        return "unsupported_error_type"
    if "correction could not" in reason or "correction" in reason:
        return "invalid_or_unproved_correction"
    return "other_unresolved"


def _extract_equality_text(value: str) -> str | None:
    math_spans = re.findall(r"\$([^$]+)\$|\\\((.+?)\\\)", value, flags=re.DOTALL)
    for dollar_span, paren_span in math_spans:
        candidate = dollar_span or paren_span
        if candidate.count("=") == 1:
            return candidate.strip()
    cleaned = value.strip().strip("`$").rstrip(".;")
    return cleaned if cleaned.count("=") == 1 else None


def _parse_single_equality(
    value: str,
) -> tuple[tuple[sympy.Expr, sympy.Expr] | None, str | None]:
    equality = _extract_equality_text(value)
    if equality is None:
        return None, "expected exactly one explicit equality"
    left_text, right_text = equality.split("=", maxsplit=1)
    left, left_error = _parse_math_expression(left_text)
    right, right_error = _parse_math_expression(right_text)
    if left is None or right is None:
        return None, f"left: {left_error}; right: {right_error}"
    return (left, right), None


def _parse_equality_chain(
    value: str,
) -> tuple[list[sympy.Expr] | None, str | None]:
    """Parse a pure equality chain without interpreting surrounding prose."""

    math_spans = re.findall(r"\$([^$]+)\$|\\\((.+?)\\\)", value, flags=re.DOTALL)
    relation = None
    for dollar_span, paren_span in math_spans:
        span = (dollar_span or paren_span).strip()
        if span.count("=") >= 1:
            relation = span
            break
    if relation is None:
        cleaned = value.strip().strip("`$").rstrip(".;")
        relation = cleaned if cleaned.count("=") >= 1 else None
    if relation is None:
        return None, "expected an explicit equality or equality chain"
    expressions: list[sympy.Expr] = []
    for part in relation.split("="):
        expression, error = _parse_math_expression(part)
        if expression is None:
            return None, error
        expressions.append(expression)
    return expressions, None


def _equality_chain_truth(expressions: list[sympy.Expr] | None) -> bool | None:
    if not expressions or len(expressions) < 2:
        return None
    truths = [
        _equality_truth(left, right)
        for left, right in zip(expressions, expressions[1:])
    ]
    if any(value is False for value in truths):
        return False
    if all(value is True for value in truths):
        return True
    return None


def _scalar_claims_are_equivalent(first: str, second: str) -> bool:
    first_expression, _ = _parse_math_expression(first)
    second_expression, _ = _parse_math_expression(second)
    if first_expression is None or second_expression is None:
        return False
    try:
        difference = sympy.simplify(first_expression - second_expression)
        return difference == 0 or difference.is_zero is True
    except Exception:
        return False


def _replace_latex_fractions(value: str) -> str:
    """Replace nested ``\\frac{...}{...}`` forms using balanced braces."""

    def braced_group(start: int) -> tuple[str, int] | None:
        if start >= len(value) or value[start] != "{":
            return None
        depth = 0
        for position in range(start, len(value)):
            if value[position] == "{":
                depth += 1
            elif value[position] == "}":
                depth -= 1
                if depth == 0:
                    return value[start + 1 : position], position + 1
        return None

    while "\\frac" in value:
        start = value.rfind("\\frac")
        numerator = braced_group(start + len("\\frac"))
        if numerator is None:
            break
        denominator = braced_group(numerator[1])
        if denominator is None:
            break
        replacement = f"(({numerator[0]})/({denominator[0]}))"
        value = value[:start] + replacement + value[denominator[1] :]
    return value


def _parse_math_expression(value: str) -> tuple[sympy.Expr | None, str | None]:
    original = value
    value = value.strip().strip("$")
    for old, new in {
        "×": "*",
        "·": "*",
        "−": "-",
        "–": "-",
        "—": "-",
        "Ã—": "*",
        "Ã": "*",
        "âˆ’": "-",
        "\\left": "",
        "\\right": "",
    }.items():
        value = value.replace(old, new)
    value = value.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    value = _replace_latex_fractions(value)
    value = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", value)
    value = value.replace("\\cdot", "*").replace("\\times", "*")
    value = value.replace("\\pi", "pi").replace("−", "-")
    greek_commands = {
        "alpha": "greekalpha",
        "beta": "greekbeta",
        "gamma": "greekgamma",
        "delta": "greekdelta",
        "lambda": "greeklambda",
        "mu": "greekmu",
        "omega": "greekomega",
        "theta": "greektheta",
    }
    value = value.replace("\\ln", "log")
    # Saved set-count expressions use n(P) as an atomic scalar. Restrict this
    # normalization to a single identifier so arbitrary functions remain blocked.
    value = re.sub(
        r"(?<![A-Za-z_])n\s*\(\s*([A-Za-z][A-Za-z0-9_]*)\s*\)",
        r"count_\1",
        value,
    )
    # Treat juxtaposition with a parenthesized numeric factor as multiplication,
    # while leaving supported functions such as sqrt(...) and log(...) intact.
    value = re.sub(r"(?<=\d)\s*\(", "*(", value)
    value = re.sub(
        r"(?<![A-Za-z_])(?!sqrt\b|log\b)([A-Za-z_][A-Za-z0-9_]*)\s*"
        r"\(\s*([-+]?\d+(?:\.\d+)?)\s*\)",
        r"\1*(\2)",
        value,
    )
    for command, safe_name in greek_commands.items():
        value = re.sub(rf"\\{command}\b", safe_name, value)
    value = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", value)
    value = re.sub(r"([A-Za-z]+)_\{?([0-9]+)\}?", r"\1\2", value)
    value = value.replace("\\,", "").replace("\\!", "")
    if "\\" in value or not re.fullmatch(r"[0-9A-Za-z_+\-*/^().\s]+", value):
        return _parse_with_math_verify(
            original, f"unsupported notation in {original!r}"
        )
    if "__" in value or re.search(r"(?<!\d)\.|\.(?!\d)", value):
        return None, f"unsafe or invalid token in {original!r}"
    identifiers = set(re.findall(r"[A-Za-z_]+", value))
    function_calls = set(re.findall(r"([A-Za-z_]+)\s*\(", value))
    if any(name not in {"sqrt", "log"} for name in function_calls):
        return None, f"unsupported function in {original!r}"
    if any(name.startswith("_") or name.endswith("_") for name in identifiers):
        return None, f"unsafe identifier in {original!r}"
    local_dict: dict[str, Any] = {
        "pi": sympy.pi,
        "e": sympy.E,
        "sqrt": sympy.sqrt,
        "log": sympy.log,
    }
    for safe_name in greek_commands.values():
        if safe_name in identifiers:
            local_dict[safe_name] = sympy.Symbol(safe_name.removeprefix("greek"))
    for name in identifiers:
        if (
            name not in local_dict
            and (name.startswith("count_") or re.search(r"\d", name))
        ):
            local_dict[name] = sympy.Symbol(name)
    try:
        expression = parse_expr(
            value,
            transformations=TRANSFORMATIONS,
            local_dict=local_dict,
            global_dict={
                "Integer": sympy.Integer,
                "Float": sympy.Float,
                "Rational": sympy.Rational,
                "Symbol": sympy.Symbol,
                # Required internally by implicit-multiplication transforms. Raw
                # function calls other than sqrt/log are rejected above.
                "Function": sympy.Function,
                "sqrt": sympy.sqrt,
                "log": sympy.log,
                "pi": sympy.pi,
                "E": sympy.E,
            },
            evaluate=True,
        )
    except Exception as exc:
        return _parse_with_math_verify(
            original, f"could not parse {original!r}: {exc}"
        )
    if not isinstance(expression, sympy.Expr):
        return None, f"{original!r} is not a scalar expression"
    return expression, None


def _parse_with_math_verify(
    value: str, strict_error: str
) -> tuple[sympy.Expr | None, str | None]:
    """Use Math-Verify only to produce a SymPy expression for strict local checks."""

    if os.name == "nt":
        return None, f"{strict_error}; {MATH_VERIFY_WINDOWS_DISABLED_REASON}"
    if (
        math_verify_parse is None
        or LatexExtractionConfig is None
        or ExprExtractionConfig is None
    ):
        return None, strict_error
    stripped = value.strip().strip("$")
    if not stripped:
        return None, strict_error
    latex_like = "\\" in stripped or any(token in stripped for token in ("^", "_"))
    text = f"${stripped}$" if latex_like else stripped
    extraction_config = (
        [LatexExtractionConfig()]
        if latex_like
        else [ExprExtractionConfig()]
    )
    try:
        parsed = math_verify_parse(
            text,
            extraction_config=extraction_config,
            fallback_mode="no_fallback",
            extraction_mode="first_match",
            parsing_timeout=MATH_VERIFY_PARSING_TIMEOUT_SECONDS,
            raise_on_error=True,
        )
    except Exception as exc:
        return None, f"{strict_error}; Math-Verify parse failed: {exc}"
    for expression in parsed:
        if isinstance(expression, sympy.Expr):
            return expression, None
    return None, f"{strict_error}; Math-Verify returned no scalar SymPy expression"


def _equality_truth(left: sympy.Expr, right: sympy.Expr) -> bool | None:
    try:
        difference = sympy.simplify(left - right)
        if difference == 0 or difference.is_zero is True:
            return True
        if difference.is_zero is False:
            return False
        equals = left.equals(right)
        return equals if equals in (True, False) else None
    except Exception:
        return None


def _format_exact_expression(expression: sympy.Expr) -> str:
    text = str(sympy.simplify(expression)).replace("**", "^")
    return re.sub(r"\bcount_([A-Za-z][A-Za-z0-9_]*)\b", r"n(\1)", text)


def _finite_decimal_text(expression: sympy.Expr) -> str | None:
    """Return an exact terminating decimal, never a rounded approximation."""

    try:
        rational = sympy.Rational(expression)
    except (TypeError, ValueError):
        return None
    denominator = int(rational.q)
    reduced = denominator
    twos = fives = 0
    while reduced % 2 == 0:
        reduced //= 2
        twos += 1
    while reduced % 5 == 0:
        reduced //= 5
        fives += 1
    if reduced != 1:
        return None
    places = max(twos, fives)
    scaled = abs(int(rational.p)) * (10**places // denominator)
    digits = str(scaled).rjust(places + 1, "0")
    if places:
        text = f"{digits[:-places]}.{digits[-places:]}"
        text = text.rstrip("0").rstrip(".")
    else:
        text = digits
    return ("-" if rational < 0 else "") + text


def _derive_grounded_correction(
    candidate: dict[str, Any],
    checkpoint_reasoning: str,
    incorrect_equation: tuple[sympy.Expr, sympy.Expr] | None,
) -> dict[str, Any] | None:
    """Derive only bounded corrections from literal checkpoint mathematics."""

    excerpt = str(candidate.get("source_excerpt") or "")
    if not excerpt or excerpt not in checkpoint_reasoning:
        return None

    # The detector sometimes isolates only the erroneous decimal. Recover the
    # complete closed equality from the exact excerpt and compute it exactly.
    for raw in _extract_equality_candidates(excerpt):
        relation, _ = _parse_single_equality(raw)
        if relation is None:
            continue
        left, right = relation
        if (
            left.free_symbols
            or right.free_symbols
            or _equality_truth(left, right) is not False
        ):
            continue
        raw_relation = _extract_equality_text(raw) or raw
        raw_left, raw_right = (
            part.strip() for part in raw_relation.split("=", maxsplit=1)
        )
        if not re.search(r"[+\-*/^]|\\(?:frac|times|cdot)", raw_left):
            continue
        if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", raw_right):
            continue
        decimal = _finite_decimal_text(left) if "." in raw_relation else None
        corrected_right = decimal or _format_exact_expression(left)
        correction = f"{raw_left} = {corrected_right}"
        corrected_relation, _ = _parse_single_equality(correction)
        if (
            corrected_relation is None
            or _equality_truth(*corrected_relation) is not True
        ):
            continue
        return {
            "method": "sympy_grounded_numeric_correction",
            "correction": correction,
            "reason": (
                "A false closed numeric equality was recovered from the exact source "
                "excerpt and its correction was computed with exact arithmetic"
            ),
            "details": {
                "derivation_source": raw_relation,
                "derived_correction": correction,
                "derived_correction_truth": True,
            },
        }

    if incorrect_equation is None:
        return None
    bad_lhs, bad_rhs = incorrect_equation
    excerpt_position = checkpoint_reasoning.find(excerpt)
    preceding_text = checkpoint_reasoning[
        max(0, excerpt_position - 1800) : excerpt_position
    ]
    preceding = _extract_equality_candidates(preceding_text)
    bad_symbols = bad_lhs.free_symbols.union(bad_rhs.free_symbols)
    for raw in reversed(preceding):
        source, _ = _parse_single_equality(raw)
        if source is None:
            continue
        source_lhs, source_rhs = source
        source_symbols = source_lhs.free_symbols.union(source_rhs.free_symbols)
        if source_symbols != bad_symbols:
            return None
        if _equality_truth(source_lhs, bad_lhs) is not True:
            return None
        # Only the nearest same-variable equation may be used. If it is already
        # equivalent, the candidate is not a consecutive transformation failure.
        if _equations_are_proportional_relations(source, incorrect_equation):
            return None
        if len(re.findall(r"\d+(?:\.\d+)?", raw)) < 2:
            return None
        corrected = (source_lhs, sympy.simplify(source_rhs))
        if not _equations_are_proportional_relations(source, corrected):
            return None
        if _equations_are_proportional_relations(incorrect_equation, corrected):
            return None
        correction = (
            f"{_format_exact_expression(corrected[0])} = "
            f"{_format_exact_expression(corrected[1])}"
        )
        return {
            "method": "sympy_consecutive_step_correction",
            "correction": correction,
            "reason": (
                "The alleged step does not preserve the nearest grounded equation with "
                "the same variables; simplifying that source yields a unique correction"
            ),
            "details": {
                "derivation_source": raw,
                "derived_correction": correction,
                "source_relation_preserved": True,
                "incorrect_relation_preserved": False,
            },
        }
    return None
