"""Diagnostic for llama.cpp/Qwen auxiliary non-thinking responses.

This script is intentionally independent of MATH-500. It performs inference only
when the user runs it manually.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import GenerationConfig, PROJECT_ROOT
from error_detection import (
    DETECTION_PRIMARY_MODE,
    DETECTION_THINKING_MODES,
    build_error_detection_prompt,
    validate_candidate_content,
)
from inference import (
    DEFAULT_AUXILIARY_THINKING_MODES,
    PRIMARY_AUXILIARY_THINKING_MODE,
    AuxiliaryInferenceResult,
    InferenceError,
    LlamaCppClient,
)


SUMMARY_TRACE = (
    "Solve x + 7 = 12. Subtracting 7 from both sides gives x = 5. "
    "Substitution checks the result: 5 + 7 = 12."
)
ERROR_TRACE = (
    "Solve 2(x+3)=14.\n\n"
    "Incorrect expansion: 2x+3=14.\n"
    "Correction: 2x+6=14.\n"
    "Therefore x=4."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Test only chat_template_kwargs.enable_thinking=false",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "results" / "diagnostics" / "auxiliary_test.json",
    )
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_math(text: str) -> str:
    return "".join(text.casefold().replace("\\", "").split())


def diagnostic_record(
    name: str, auxiliary: AuxiliaryInferenceResult
) -> dict[str, Any]:
    selected_attempt = (
        auxiliary.attempts[auxiliary.selected_attempt_index]
        if auxiliary.selected_attempt_index is not None
        else auxiliary.attempts[-1]
    )
    inference = auxiliary.selected or selected_attempt.inference
    return {
        "name": name,
        "passed": auxiliary.succeeded,
        "failure_reason": auxiliary.failure_reason,
        "requested_thinking_configuration": selected_attempt.request_options,
        "all_requested_thinking_configurations": [
            attempt.request_options for attempt in auxiliary.attempts
        ],
        "selected_attempt_index": auxiliary.selected_attempt_index,
        "fallback_attempted": len(auxiliary.attempts) > 1,
        "reasoning_content_returned": (
            inference.reasoning_present if inference else None
        ),
        "reasoning_character_count": (
            len(inference.reasoning_content or "") if inference else None
        ),
        "final_content": inference.final_content if inference else None,
        "finish_reason": inference.finish_reason if inference else None,
        "prompt_tokens": inference.prompt_tokens if inference else None,
        "completion_tokens": inference.completion_tokens if inference else None,
        "elapsed_seconds": inference.elapsed_seconds if inference else None,
        "validation_details": selected_attempt.validation_details,
        "auxiliary_inference": auxiliary.as_dict(),
    }


def print_record(record: dict[str, Any]) -> None:
    print(f"\n=== {record['name']} ===")
    print(
        "Requested thinking configuration(s): "
        + json.dumps(
            record["all_requested_thinking_configurations"], ensure_ascii=False
        )
    )
    print(f"Reasoning content returned: {record['reasoning_content_returned']}")
    print(f"Reasoning character count: {record['reasoning_character_count']}")
    print(f"Final content: {record['final_content']}")
    print(f"Finish reason: {record['finish_reason']}")
    print(f"Prompt tokens: {record['prompt_tokens']}")
    print(f"Completion tokens: {record['completion_tokens']}")
    print(f"Elapsed seconds: {record['elapsed_seconds']}")
    print(f"Output passed validation: {record['passed']}")
    if record["failure_reason"]:
        print(f"Failure reason: {record['failure_reason']}")


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def main() -> int:
    args = parse_args()
    if args.timeout <= 0 or args.max_tokens < 1 or args.temperature < 0:
        print("Invalid timeout, max-token, or temperature setting", file=sys.stderr)
        return 2

    client = LlamaCppClient(args.base_url, args.timeout)
    generation = GenerationConfig(
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        stream=False,
    )
    thinking_modes = (
        (PRIMARY_AUXILIARY_THINKING_MODE,)
        if args.no_fallback
        else DEFAULT_AUXILIARY_THINKING_MODES
    )

    try:
        model_id = client.discover_model(args.model_id)

        def validate_summary(inference: Any) -> tuple[bool, str | None, dict[str, Any]]:
            content = inference.final_content.strip()
            count = client.count_tokens(content) if content else None
            valid = bool(content and count and count.available and count.token_count is not None)
            valid = bool(valid and count.token_count < 100)
            reason = None
            if not content:
                reason = "Summary content is empty"
            elif not count or not count.available:
                reason = "Summary token count is unavailable"
            elif count.token_count is None or count.token_count >= 100:
                reason = "Summary is not fewer than 100 measured tokens"
            return valid, reason, {
                "summary_token_count": count.token_count if count else None,
                "token_count_available": count.available if count else False,
                "token_count_error": count.error if count else None,
            }

        summary = client.auxiliary_chat(
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Summarize the mathematical progress below in fewer than 100 "
                        "tokens. Return only the summary.\n\n" + SUMMARY_TRACE
                    ),
                }
            ],
            model_id=model_id,
            generation=generation,
            validator=validate_summary,
            thinking_modes=thinking_modes,
        )

        def validate_detection(inference: Any) -> tuple[bool, str | None, dict[str, Any]]:
            valid, failure, details = validate_candidate_content(
                inference.final_content,
                checkpoint_reasoning=ERROR_TRACE,
            )
            candidates = list(details.get("candidates", []))
            normalized_steps = [
                (
                    normalize_math(candidate.get("incorrect_equation", "")),
                    normalize_math(candidate.get("correct_equation", "")),
                )
                for candidate in candidates
            ]
            identified = any(
                "2x+3=14" in bad and "2x+6=14" in correction
                for bad, correction in normalized_steps
            )
            if valid and not identified:
                failure = "Known incorrect expansion and correction were not identified"
                valid = False
            return valid, failure, {
                **details,
                "known_error_identified": identified,
            }

        detection = client.auxiliary_chat(
            messages=[
                {
                    "role": "user",
                    "content": build_error_detection_prompt(
                        "Solve 2(x+3)=14.", ERROR_TRACE
                    ),
                }
            ],
            model_id=model_id,
            generation=generation,
            validator=validate_detection,
            thinking_modes=(
                (DETECTION_PRIMARY_MODE,)
                if args.no_fallback
                else DETECTION_THINKING_MODES
            ),
        )
    except (InferenceError, ValueError, OSError) as exc:
        print(f"Diagnostic failed before completion: {exc}", file=sys.stderr)
        return 1

    records = [
        diagnostic_record("Test A: summarization", summary),
        diagnostic_record("Test B: structured error detection", detection),
    ]
    for record in records:
        print_record(record)

    output = {
        "schema_version": 1,
        "diagnostic_version": "auxiliary_thinking_diagnostic_v3_exact_grounding",
        "created_at": utc_now(),
        "model_identifier": model_id,
        "base_url": args.base_url,
        "generation_parameters": generation.as_dict(),
        "fallback_enabled": not args.no_fallback,
        "fixed_inputs": {
            "summarization_trace": SUMMARY_TRACE,
            "error_detection_trace": ERROR_TRACE,
        },
        "tests": records,
        "all_tests_passed": all(record["passed"] for record in records),
    }
    try:
        write_json_atomic(args.output, output)
    except OSError as exc:
        print(f"Could not save diagnostic output: {exc}", file=sys.stderr)
        return 1
    print(f"\nComplete diagnostic saved to: {args.output.resolve()}")
    return 0 if output["all_tests_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
