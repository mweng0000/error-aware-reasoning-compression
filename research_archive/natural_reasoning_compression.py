"""Natural-checkpoint compression policies for the final 2B experiment."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from typing import Any, Literal

from config import GenerationConfig
from evaluation import extract_boxed_answer
from inference import (
    FALLBACK_AUXILIARY_THINKING_MODE,
    PRIMARY_AUXILIARY_THINKING_MODE,
    InferenceError,
    LlamaCppClient,
)


NATURAL_CHECKPOINT_PROMPT_VERSION = "natural_2b_checkpoint_v2_no_error_cue"
NATURAL_STANDARD_PROMPT_VERSION = "natural_unrestricted_summary_v2_compact"
NATURAL_ERROR_AWARE_PROMPT_VERSION = "natural_error_priority_summary_v2_compact"
NATURAL_SUMMARY_VALIDATION_VERSION = "natural_summary_validation_v3_answer_claims"
NATURAL_ELIGIBILITY_VERSION = "natural_checkpoint_eligibility_v2_plain_answer_claims"

SummaryPolicy = Literal["standard", "error_aware"]


@dataclass(frozen=True)
class SummaryValidation:
    valid: bool
    violations: tuple[str, ...]
    token_count: int | None
    token_count_method: str
    lexical_source_coverage: float | None
    novel_numeric_literals: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def stable_fingerprint(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def checkpoint_prompt(problem: str) -> str:
    return (
        f"Prompt version: {NATURAL_CHECKPOINT_PROMPT_VERSION}\n"
        "Begin solving the mathematics problem carefully. Develop a useful partial "
        "reasoning trace with concrete calculations and intermediate deductions, but "
        "do not provide or state the final answer yet. Stop after meaningful partial "
        "progress so that substantial reasoning remains.\n\n"
        f"Problem:\n{problem}"
    )


def generate_natural_checkpoint(
    client: LlamaCppClient,
    problem: str,
    model_id: str,
    generation: GenerationConfig,
    minimum_tokens: int = 128,
) -> dict[str, Any]:
    prompt = checkpoint_prompt(problem)
    result = client.chat(
        messages=[{"role": "user", "content": prompt}],
        model_id=model_id,
        generation=generation,
    )
    reasoning = (result.reasoning_content or "").strip()
    measurement = client.count_tokens(reasoning) if reasoning else None
    token_count = measurement.token_count if measurement and measurement.available else None
    violations: list[str] = []
    if not reasoning:
        violations.append("empty_reasoning")
    if result.final_content.strip():
        violations.append("final_content_present")
    if extract_boxed_answer(reasoning) is not None:
        violations.append("boxed_answer_in_reasoning")
    if re.search(r"\b(?:so\s+)?(?:the\s+)?(?:final\s+)?answer\s+is\b", reasoning, re.I):
        violations.append("explicit_answer_claim_in_reasoning")
    if token_count is None:
        violations.append("checkpoint_token_count_unavailable")
    elif token_count < minimum_tokens:
        violations.append("insufficient_reasoning")
    return {
        "artifact_type": "natural_partial_reasoning_checkpoint",
        "prompt_version": NATURAL_CHECKPOINT_PROMPT_VERSION,
        "eligibility_version": NATURAL_ELIGIBILITY_VERSION,
        "prompt": prompt,
        "checkpoint_reasoning": reasoning,
        "checkpoint_valid": not violations,
        "eligibility_violations": violations,
        "meaningful_unfinished_reasoning": not violations,
        "checkpoint_token_count": token_count,
        "checkpoint_token_count_method": measurement.method if measurement else None,
        "final_content": result.final_content,
        "reasoning_status": result.reasoning_status,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.completion_tokens,
        "total_tokens": result.total_tokens,
        "finish_reason": result.finish_reason,
        "truncated": result.truncated,
        "elapsed_seconds": result.elapsed_seconds,
        "model_identifier": result.model_id,
        "generation_parameters": generation.as_dict(),
        "raw_api_response": result.raw_response,
    }


def summary_prompt(problem: str, checkpoint: str, policy: SummaryPolicy, budget: int) -> str:
    if policy == "standard":
        version = NATURAL_STANDARD_PROMPT_VERSION
        instruction = (
            "Summarize the previous reasoning, preserving the information most useful "
            "for completing the problem. Remain faithful to the source. Do not solve "
            "additional steps or introduce new mathematical information. Stay within "
            "the specified token budget."
        )
    elif policy == "error_aware":
        version = NATURAL_ERROR_AWARE_PROMPT_VERSION
        instruction = (
            "Summarize the previous reasoning, preserving the information most useful "
            "for completing the problem while explicitly prioritizing previously "
            "identified mistakes, rejected approaches, and corrections when present. "
            "Remain faithful to the source. Do not solve additional steps or introduce "
            "new mathematical information. Stay within the specified token budget."
        )
    else:
        raise ValueError(f"Unsupported summary policy: {policy}")
    return (
        f"Prompt version: {version}\nMaximum final summary length: {budget} model tokens.\n"
        f"{instruction}\nUse at most 70 words in 2-4 compact sentences. Do not provide "
        "a final answer, repeat the problem, show a full derivation, or discuss these "
        f"instructions. Return only the summary.\n\nOriginal problem:\n{problem}\n\n"
        f"Previous reasoning:\n{checkpoint}"
    )


def _words(text: str) -> set[str]:
    return {
        word.casefold()
        for word in re.findall(r"[A-Za-z]{3,}", text)
        if word.casefold() not in {"the", "and", "that", "with", "from", "this", "then"}
    }


def _numbers(text: str) -> set[str]:
    # Formatting commas do not create new mathematical information.
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    # Presentation-only list/step labels are not mathematical claims.
    text = re.sub(r"(?im)^\s*(?:step\s+)?\d+[.):]\s*", "", text)
    return set(re.findall(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?(?:/\d+)?", text))


def validate_natural_summary(
    client: LlamaCppClient,
    summary: str,
    problem: str,
    checkpoint: str,
    budget: int,
) -> SummaryValidation:
    summary = summary.strip()
    measured = client.count_tokens(summary) if summary else None
    token_count = measured.token_count if measured and measured.available else None
    violations: list[str] = []
    if not summary:
        violations.append("empty_summary")
    if token_count is None:
        violations.append("token_count_unavailable")
    elif token_count > budget:
        violations.append("summary_budget_exceeded")
    elif token_count < 8:
        violations.append("summary_too_short_to_preserve_reasoning")
    if extract_boxed_answer(summary) is not None:
        violations.append("boxed_answer_introduced")
    if re.search(
        r"\bfinal\s+answer\b|\b(?:answer|solution)\s+is\b|"
        r"\b(?:thus|therefore)\b[^.\n]{0,100}\b(?:is|equals|equivalent\s+to|was)\b",
        summary,
        re.I,
    ):
        violations.append("explicit_answer_claim")
    source = f"{problem}\n{checkpoint}"
    novel_numbers = tuple(sorted(_numbers(summary) - _numbers(source)))
    if novel_numbers:
        violations.append("novel_numeric_information")
    source_words = _words(source)
    summary_words = _words(summary)
    coverage = (
        len(summary_words & source_words) / len(summary_words)
        if summary_words else None
    )
    # This is a conservative structural faithfulness guard, not a proof of
    # mathematical entailment. Numeric novelty is rejected; lexical coverage is
    # reported for audit and only extremely source-disconnected text is rejected.
    if coverage is not None and len(summary_words) >= 8 and coverage < 0.20:
        violations.append("summary_not_source_grounded")
    return SummaryValidation(
        valid=not violations,
        violations=tuple(violations),
        token_count=token_count,
        token_count_method=measured.method if measured else "unavailable",
        lexical_source_coverage=coverage,
        novel_numeric_literals=novel_numbers,
    )


def generate_natural_summary(
    client: LlamaCppClient,
    problem: str,
    checkpoint: str,
    model_id: str,
    generation: GenerationConfig,
    policy: SummaryPolicy,
    budget: int,
) -> dict[str, Any]:
    """Generate a summary with at most one retry and preserve every raw response."""

    base_prompt = summary_prompt(problem, checkpoint, policy, budget)
    attempts: list[dict[str, Any]] = []
    modes = (PRIMARY_AUXILIARY_THINKING_MODE, FALLBACK_AUXILIARY_THINKING_MODE)
    selected: dict[str, Any] | None = None
    for index, mode in enumerate(modes):
        prompt = base_prompt
        if index:
            prior = attempts[-1]
            prompt = (
                base_prompt
                + "\n\nRetry instruction: The prior draft failed structural validation: "
                + ", ".join(prior.get("validation", {}).get("violations", []))
                + ". Rewrite from scratch in at most 60 words and 2–3 complete sentences. "
                  "Keep only source-grounded partial progress and the unresolved next step."
            )
        try:
            result = client.chat(
                messages=[{"role": "user", "content": prompt}],
                model_id=model_id,
                generation=generation,
                extra_body=mode.extra_body,
            )
            text = result.final_content.strip()
            validation = validate_natural_summary(client, text, problem, checkpoint, budget)
            extra_violations = list(validation.violations)
            if result.reasoning_present:
                extra_violations.append("nonthinking_configuration_ignored")
            if result.truncated:
                extra_violations.append("summary_generation_truncated")
            valid = not extra_violations
            attempt = {
                "attempt_index": index,
                "thinking_mode": mode.as_dict(),
                "prompt": prompt,
                "summary_text": text,
                "valid": valid,
                "validation": {**validation.as_dict(), "violations": extra_violations},
                "reasoning_content": result.reasoning_content,
                "finish_reason": result.finish_reason,
                "truncated": result.truncated,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "total_tokens": result.total_tokens,
                "elapsed_seconds": result.elapsed_seconds,
                "model_identifier": result.model_id,
                "raw_api_response": result.raw_response,
            }
        except InferenceError as exc:
            attempt = {
                "attempt_index": index,
                "thinking_mode": mode.as_dict(),
                "prompt": prompt,
                "summary_text": "",
                "valid": False,
                "validation": {"valid": False, "violations": ["api_failure"]},
                "api_error": str(exc),
                "elapsed_seconds": exc.elapsed_seconds,
                "raw_api_response": exc.raw_response,
            }
        attempts.append(attempt)
        if attempt["valid"]:
            selected = attempt
            break
    selected = selected or attempts[-1]
    return {
        "artifact_type": "natural_reasoning_summary",
        "policy": policy,
        "prompt_version": (
            NATURAL_STANDARD_PROMPT_VERSION if policy == "standard"
            else NATURAL_ERROR_AWARE_PROMPT_VERSION
        ),
        "validation_version": NATURAL_SUMMARY_VALIDATION_VERSION,
        "summary_valid": bool(selected["valid"]),
        "summary_text": selected["summary_text"],
        "summary_token_count": selected.get("validation", {}).get("token_count"),
        "summary_token_budget": budget,
        "attempt_count": len(attempts),
        "retry_used": len(attempts) > 1,
        "generation_parameters": generation.as_dict(),
        "attempts": attempts,
        "selected_attempt_index": selected["attempt_index"],
        "model_identifier": selected.get("model_identifier", model_id),
        "prompt_tokens_total": sum(a.get("prompt_tokens") or 0 for a in attempts),
        "completion_tokens_total": sum(a.get("completion_tokens") or 0 for a in attempts),
        "elapsed_seconds_total": sum(a.get("elapsed_seconds") or 0 for a in attempts),
    }


def treatment_separation(standard: str, error_aware: str) -> dict[str, Any]:
    markers = re.compile(r"\b(?:mistake|incorrect|wrong|reject|correction|instead|wait)\b", re.I)
    return {
        "texts_identical": standard.strip() == error_aware.strip(),
        "sequence_similarity": SequenceMatcher(None, standard, error_aware).ratio(),
        "standard_error_history_markers": len(markers.findall(standard)),
        "error_aware_error_history_markers": len(markers.findall(error_aware)),
        "error_aware_has_more_error_history_markers": (
            len(markers.findall(error_aware)) > len(markers.findall(standard))
        ),
    }


def checkpoint_error_history_signals(checkpoint: str) -> dict[str, Any]:
    patterns = {
        "explicit_error_word": r"\b(?:mistake|incorrect|wrong|error)\b",
        "revision_word": r"\b(?:wait|instead|actually|correction|reconsider)\b",
        "rejection_word": r"\b(?:reject|invalid|cannot|does not work)\b",
    }
    matches = {
        key: re.findall(pattern, checkpoint, flags=re.I)
        for key, pattern in patterns.items()
    }
    return {
        "classification": "candidate_present" if any(matches.values()) else "none_detected",
        "signals": {key: len(values) for key, values in matches.items()},
        "note": "Lexical screening only; this is not deterministic mathematical verification.",
    }
