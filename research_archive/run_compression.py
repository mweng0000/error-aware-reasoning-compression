"""Run the paired Stage 2 reasoning-compression experiment."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter
from typing import Any, Callable

from compression import (
    CHECKPOINT_PROMPT_VERSION,
    CONTINUATION_PROMPT_VERSION,
    CORRECTION_ONLY_COMPRESSION_PROMPT_VERSION,
    ERROR_AWARE_COMPRESSION_PROMPT_VERSION,
    STANDARD_COMPRESSION_PROMPT_VERSION,
    SUMMARY_BUDGET_RETRY_VERSION,
    continue_from_state,
    generate_checkpoint,
    generate_summary,
    revalidate_summary_artifact,
    summary_source_fingerprint,
)
from config import CompressionExperimentConfig, GenerationConfig, PROJECT_ROOT
from controlled_errors import CONTROLLED_ERROR_SET_VERSION, controlled_error_problems
from dataset import DatasetError, load_or_download_dataset, select_problems
from error_detection import (
    ERROR_DETECTION_PROMPT_VERSION,
    REPEATED_ERROR_MATCHER_VERSION,
    VERIFICATION_VERSION,
    classify_repeated_errors,
    identify_error_candidates,
    verify_error_candidates,
)
from evaluation import EVALUATION_VERSION, EvaluationResult, evaluate_answer
from inference import InferenceError, LlamaCppClient
from summary_validation import SUMMARY_VALIDATION_VERSION


BASE_CONDITIONS = (
    "no_compression",
    "standard_compression",
    "error_aware_compression",
)
CSV_FIELDS = [
    "problem_id",
    "evaluation_mode",
    "subject",
    "difficulty_level",
    "run_status",
    "checkpoint_valid",
    "checkpoint_completion_tokens",
    "candidate_error_count",
    "detection_succeeded",
    "detection_failure_reason",
    "verified_error_count",
    "unverified_error_count",
    "rejected_error_count",
    "standard_summary_token_count",
    "error_aware_summary_token_count",
    "correction_only_summary_token_count",
    "standard_summary_policy_status",
    "error_aware_summary_policy_status",
    "correction_only_summary_policy_status",
    "standard_summary_regeneration_attempts",
    "error_aware_summary_regeneration_attempts",
    "correction_only_summary_regeneration_attempts",
    "verified_error_information_available",
    "summary_token_counts_available",
    "no_compression_correctness",
    "standard_compression_correctness",
    "error_aware_compression_correctness",
    "correction_only_correctness",
    "no_compression_extracted_answer",
    "standard_compression_extracted_answer",
    "error_aware_compression_extracted_answer",
    "correction_only_extracted_answer",
    "no_compression_prompt_tokens",
    "standard_compression_prompt_tokens",
    "error_aware_compression_prompt_tokens",
    "correction_only_prompt_tokens",
    "no_compression_completion_tokens",
    "standard_compression_completion_tokens",
    "error_aware_compression_completion_tokens",
    "correction_only_completion_tokens",
    "no_compression_truncated",
    "standard_compression_truncated",
    "error_aware_compression_truncated",
    "correction_only_truncated",
    "no_compression_continuation_outcome",
    "standard_compression_continuation_outcome",
    "error_aware_compression_continuation_outcome",
    "correction_only_continuation_outcome",
    "no_compression_finish_reason",
    "standard_compression_finish_reason",
    "error_aware_compression_finish_reason",
    "correction_only_finish_reason",
    "total_pipeline_generated_tokens",
    "total_recorded_inference_seconds",
    "timestamp",
    "experiment_fingerprint",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--num-problems", type=int, default=5)
    size.add_argument(
        "--all", action="store_true", help="Use all records in the selected evaluation mode"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-tokens", type=int, default=2048)
    parser.add_argument(
        "--checkpoint-retry-tokens",
        type=int,
        default=1024,
        help="Retry cap after an invalid completed checkpoint; use 0 to disable",
    )
    parser.add_argument("--detection-tokens", type=int, default=2048)
    parser.add_argument(
        "--summary-tokens",
        type=int,
        default=256,
        help="Maximum measured tokens in the final summary text",
    )
    parser.add_argument(
        "--summary-generation-tokens",
        type=int,
        default=2048,
        help="Total completion budget available to produce each summary",
    )
    parser.add_argument("--continuation-tokens", type=int, default=4096)
    parser.add_argument(
        "--include-correction-only",
        action="store_true",
        help="Add a fourth condition retaining corrections but not rejected steps",
    )
    parser.add_argument(
        "--no-auxiliary-fallback",
        action="store_true",
        help="Disable the single reasoning_effort=none auxiliary fallback",
    )
    parser.add_argument(
        "--no-summary-regeneration",
        "--no-summary-budget-retry",
        dest="no_summary_regeneration",
        action="store_true",
        help="Disable the single retry for an oversized or policy-invalid summary",
    )
    parser.add_argument(
        "--controlled-errors",
        action="store_true",
        help="Use the separate controlled-error fixture cohort instead of MATH-500",
    )
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--dataset-id", default="HuggingFaceH4/MATH-500")
    parser.add_argument("--dataset-split", default="test")
    parser.add_argument(
        "--dataset-cache",
        type=Path,
        default=PROJECT_ROOT / "data" / "math500.jsonl",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=PROJECT_ROOT / "results" / "compression",
        help="Root directory; a configuration-specific run subdirectory is created",
    )
    return parser.parse_args()


def build_config(
    args: argparse.Namespace, dataset_size: int | None = None
) -> CompressionExperimentConfig:
    budgets = {
        "--checkpoint-tokens": args.checkpoint_tokens,
        "--detection-tokens": args.detection_tokens,
        "--summary-tokens": args.summary_tokens,
        "--summary-generation-tokens": args.summary_generation_tokens,
        "--continuation-tokens": args.continuation_tokens,
    }
    invalid = [name for name, value in budgets.items() if value < 1]
    if invalid:
        raise ValueError(f"Token budgets must be positive: {invalid}")
    if args.checkpoint_retry_tokens < 0:
        raise ValueError("--checkpoint-retry-tokens cannot be negative")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    if args.temperature < 0:
        raise ValueError("--temperature cannot be negative")
    num_problems = dataset_size if args.all and dataset_size is not None else args.num_problems
    if num_problems is None or num_problems < 1:
        raise ValueError("--num-problems must be at least 1")

    def generation(max_tokens: int) -> GenerationConfig:
        return GenerationConfig(
            temperature=args.temperature,
            max_tokens=max_tokens,
            stream=False,
        )

    return CompressionExperimentConfig(
        dataset_id=(
            CONTROLLED_ERROR_SET_VERSION if args.controlled_errors else args.dataset_id
        ),
        dataset_split="controlled" if args.controlled_errors else args.dataset_split,
        dataset_cache_path=args.dataset_cache.resolve(),
        results_root=args.results_dir.resolve(),
        base_url=args.base_url,
        request_timeout_seconds=args.timeout,
        num_problems=num_problems,
        seed=args.seed,
        model_id=args.model_id,
        checkpoint_generation=generation(args.checkpoint_tokens),
        checkpoint_retry_generation=(
            generation(args.checkpoint_retry_tokens)
            if args.checkpoint_retry_tokens > 0
            else None
        ),
        detection_generation=generation(args.detection_tokens),
        summary_generation=generation(args.summary_generation_tokens),
        summary_text_token_budget=args.summary_tokens,
        continuation_generation=generation(args.continuation_tokens),
        include_correction_only=args.include_correction_only,
        auxiliary_fallback_enabled=not args.no_auxiliary_fallback,
        summary_regeneration_enabled=not args.no_summary_regeneration,
        evaluation_mode=(
            "controlled_errors" if args.controlled_errors else "math500"
        ),
    )


def condition_names(config: CompressionExperimentConfig) -> tuple[str, ...]:
    if config.include_correction_only:
        return (*BASE_CONDITIONS, "correction_only")
    return BASE_CONDITIONS


def experiment_signature(
    config: CompressionExperimentConfig, selected: list[dict[str, Any]]
) -> dict[str, Any]:
    selected_content = [
        {
            "problem_id": str(problem["unique_id"]),
            "problem_text": problem["problem"],
            "reference_answer": problem["answer"],
            "subject": problem["subject"],
            "difficulty_level": problem["level"],
            "controlled_checkpoint": problem.get("controlled_checkpoint"),
            "controlled_candidates": problem.get("controlled_candidates"),
        }
        for problem in selected
    ]
    selected_json = json.dumps(
        selected_content,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return {
        "schema_version": 5,
        "stage": 2,
        "evaluation_mode": config.evaluation_mode,
        "controlled_error_set_version": (
            CONTROLLED_ERROR_SET_VERSION
            if config.evaluation_mode == "controlled_errors"
            else None
        ),
        "dataset_id": config.dataset_id,
        "dataset_split": config.dataset_split,
        "experiment_seed": config.seed,
        "selected_problem_ids": [str(row["unique_id"]) for row in selected],
        "selected_problem_content_sha256": hashlib.sha256(
            selected_json.encode("utf-8")
        ).hexdigest(),
        "requested_model_id": config.model_id,
        "generation": {
            "checkpoint": config.checkpoint_generation.as_dict(),
            "checkpoint_retry": (
                config.checkpoint_retry_generation.as_dict()
                if config.checkpoint_retry_generation is not None
                else None
            ),
            "error_detection": config.detection_generation.as_dict(),
            "summary_generation": config.summary_generation.as_dict(),
            "summary_text_token_budget": config.summary_text_token_budget,
            "continuation": config.continuation_generation.as_dict(),
        },
        "conditions": list(condition_names(config)),
        "auxiliary_fallback_enabled": config.auxiliary_fallback_enabled,
        "summary_regeneration_enabled": config.summary_regeneration_enabled,
        "summary_budget_retry_version": SUMMARY_BUDGET_RETRY_VERSION,
        "summary_validation_version": SUMMARY_VALIDATION_VERSION,
        "evaluation_version": EVALUATION_VERSION,
        "prompt_versions": {
            "checkpoint": CHECKPOINT_PROMPT_VERSION,
            "error_detection": ERROR_DETECTION_PROMPT_VERSION,
            "standard_compression": STANDARD_COMPRESSION_PROMPT_VERSION,
            "error_aware_compression": ERROR_AWARE_COMPRESSION_PROMPT_VERSION,
            "correction_only_compression": CORRECTION_ONLY_COMPRESSION_PROMPT_VERSION,
            "continuation": CONTINUATION_PROMPT_VERSION,
        },
        "verification_version": VERIFICATION_VERSION,
        "repeated_error_matcher_version": REPEATED_ERROR_MATCHER_VERSION,
        "continuation_method": "restart_based_not_kv_cache_resume",
        "auxiliary_thinking_modes": {
            "primary": {
                "chat_template_kwargs": {"enable_thinking": False}
            },
            "fallback": (
                {
                    "chat_template_kwargs": {"enable_thinking": False},
                    "reasoning_effort": "none",
                }
                if config.auxiliary_fallback_enabled
                else None
            ),
            "acceptance_requires_no_reasoning_content": True,
        },
        "error_detection_structured_output": {
            "primary": "llama_cpp_direct_json_schema",
            "fallback": (
                "openai_wrapped_json_schema"
                if config.auxiliary_fallback_enabled
                else None
            ),
        },
    }


def signature_fingerprint(signature: dict[str, Any]) -> str:
    canonical = json.dumps(
        signature,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def artifact_key(problem_id: str) -> str:
    readable = re.sub(r"[^A-Za-z0-9]+", "_", problem_id).strip("_")[-80:]
    digest = hashlib.sha256(problem_id.encode("utf-8")).hexdigest()[:10]
    return f"{readable}_{digest}"


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_results(path: Path, fingerprint: str) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
            problem_id = str(row.get("problem_id", ""))
            if not problem_id or problem_id in seen:
                raise RuntimeError(
                    f"Missing or duplicate problem_id at {path}:{line_number}"
                )
            if row.get("experiment_fingerprint") != fingerprint:
                raise RuntimeError(
                    f"Saved result {problem_id} has an incompatible fingerprint"
                )
            seen.add(problem_id)
            rows.append(row)
    return rows


def load_artifact(
    path: Path,
    problem_id: str,
    fingerprint: str,
    model_id: str,
) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read cached artifact {path}: {exc}") from exc
    expected = {
        "problem_id": problem_id,
        "experiment_fingerprint": fingerprint,
        "model_identifier": model_id,
    }
    mismatches = [key for key, value in expected.items() if envelope.get(key) != value]
    if mismatches:
        raise RuntimeError(
            f"Cached artifact {path} is incompatible in fields {mismatches}; "
            "use its original configuration or a new results directory"
        )
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise RuntimeError(f"Cached artifact {path} has no object payload")
    return payload


def find_reusable_summary_artifact(
    results_root: Path,
    target_path: Path,
    artifact_filename: str,
    model_id: str,
    source_fingerprint: str,
    prompt_version: str,
    mode: str,
    problem: str,
    checkpoint_reasoning: str,
    generation: GenerationConfig,
    summary_token_budget: int,
    verified_errors: list[dict[str, Any]],
) -> tuple[dict[str, Any], Path] | None:
    """Find generation-compatible raw output from another validation fingerprint."""

    source_marker = (
        f"Original problem:\n{problem}\n\n"
        f"Shared reasoning checkpoint:\n{checkpoint_reasoning}"
    )
    candidates = sorted(
        results_root.glob(f"run_*/summaries/{artifact_filename}"), reverse=True
    )
    for path in candidates:
        if path.resolve() == target_path.resolve():
            continue
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if envelope.get("model_identifier") != model_id:
            continue
        payload = envelope.get("payload")
        if not isinstance(payload, dict) or payload.get("stage_status") != "completed":
            continue
        exact_fingerprint = payload.get("summary_source_fingerprint") == source_fingerprint
        legacy_compatible = (
            payload.get("summary_source_fingerprint") is None
            and payload.get("prompt_version") == prompt_version
            and payload.get("summary_mode") == mode
            and payload.get("generation_parameters") == generation.as_dict()
            and payload.get("requested_summary_token_budget") == summary_token_budget
            and source_marker in str(payload.get("prompt", ""))
            and (
                mode == "standard"
                or (
                    payload.get("verified_error_count") == len(verified_errors)
                    and all(
                        str(error.get("claimed_incorrect_step", ""))
                        in str(payload.get("prompt", ""))
                        and str(
                            error.get("validated_correction")
                            or error.get("proposed_correction", "")
                        )
                        in str(payload.get("prompt", ""))
                        for error in verified_errors
                    )
                )
            )
        )
        if exact_fingerprint or legacy_compatible:
            return payload, path
    return None


def find_compatible_prior_payload(
    results_root: Path,
    target_path: Path,
    subdirectory: str,
    artifact_filename: str,
    model_id: str,
    compatible: Callable[[dict[str, Any]], bool],
) -> tuple[dict[str, Any], Path] | None:
    """Find a component whose inference inputs are unchanged across fingerprints."""

    for path in sorted(
        results_root.glob(f"run_*/{subdirectory}/{artifact_filename}"), reverse=True
    ):
        if path.resolve() == target_path.resolve():
            continue
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if envelope.get("model_identifier") != model_id:
            continue
        payload = envelope.get("payload")
        if (
            isinstance(payload, dict)
            and payload.get("stage_status") == "completed"
            and compatible(payload)
        ):
            reused = dict(payload)
            reused["reused_from_compatible_artifact"] = str(path)
            return reused, path
    return None


def save_artifact(
    path: Path,
    problem_id: str,
    fingerprint: str,
    model_id: str,
    payload: dict[str, Any],
) -> None:
    write_json_atomic(
        path,
        {
            "schema_version": 1,
            "stage": 2,
            "problem_id": problem_id,
            "experiment_fingerprint": fingerprint,
            "model_identifier": model_id,
            "saved_at": utc_now(),
            "payload": payload,
        },
    )


def cached_request(
    path: Path,
    problem_id: str,
    fingerprint: str,
    model_id: str,
    operation: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    cached = load_artifact(path, problem_id, fingerprint, model_id)
    if cached is not None:
        return cached
    try:
        payload = {"stage_status": "completed", **operation()}
    except InferenceError as exc:
        payload = {
            "stage_status": "api_failure",
            "api_error": str(exc),
            "elapsed_seconds": exc.elapsed_seconds,
            "model_identifier": model_id,
        }
    save_artifact(path, problem_id, fingerprint, model_id, payload)
    return payload


def skipped_artifact(reason: str) -> dict[str, Any]:
    return {"stage_status": "skipped", "skip_reason": reason}


def controlled_checkpoint_artifact(problem: dict[str, Any]) -> dict[str, Any]:
    reasoning = str(problem["controlled_checkpoint"]).strip()
    return {
        "artifact_type": "reasoning_checkpoint",
        "prompt_version": f"{CONTROLLED_ERROR_SET_VERSION}_checkpoint",
        "checkpoint_source": "preauthored_controlled_fixture",
        "checkpoint_reasoning": reasoning,
        "checkpoint_final_content": "",
        "reasoning_present": bool(reasoning),
        "reasoning_status": "present" if reasoning else "empty",
        "final_answer_content_exists": False,
        "boxed_answer_in_reasoning": False,
        "boxed_answer_in_final_content": False,
        "checkpoint_completed_answer_present": False,
        "checkpoint_valid": bool(reasoning),
        "invalid_reason": None if reasoning else "Controlled checkpoint is empty",
        "generation_parameters": None,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "elapsed_seconds": 0.0,
        "finish_reason": "controlled_fixture",
        "truncated": False,
        "attempt_count": 0,
        "retry_used": False,
    }


def controlled_error_report(problem: dict[str, Any]) -> dict[str, Any]:
    candidates = list(problem.get("controlled_candidates", []))
    verification = verify_error_candidates(
        candidates, str(problem["controlled_checkpoint"])
    )
    verification["verification_performed"] = True
    verification["verification_skipped_reason"] = None
    return {
        "artifact_type": "controlled_error_report",
        "prompt_version": f"{CONTROLLED_ERROR_SET_VERSION}_declared_candidates",
        "detection_source": "preauthored_candidate_then_deterministic_verification",
        "detection_succeeded": True,
        "detection_failure_reason": None,
        "json_parse_succeeded": True,
        "candidates": candidates,
        "candidate_count": len(candidates),
        "verification": verification,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_attempt_prompt_tokens": 0,
        "elapsed_seconds": 0.0,
        "controlled_fixture_note": (
            "Candidate identification is controlled, but verified status is assigned "
            "only by the unchanged deterministic verifier."
        ),
    }


def evaluate_continuation(
    continuation: dict[str, Any], reference_answer: str
) -> dict[str, Any]:
    if continuation.get("stage_status") != "completed":
        evaluation = EvaluationResult(
            extracted_answer=None,
            correctness="unknown",
            evaluation_method=None,
            unknown_reason=(
                continuation.get("api_error")
                or continuation.get("skip_reason")
                or "Continuation did not complete"
            ),
        )
    else:
        evaluation = evaluate_answer(
            str(continuation.get("final_content", "")),
            reference_answer,
            truncated=bool(continuation.get("truncated")),
        )
    result = evaluation.as_dict()
    stage_status = continuation.get("stage_status")
    if stage_status == "skipped":
        outcome = "not_requested"
    elif stage_status == "api_failure":
        outcome = "api_failure"
    elif stage_status != "completed":
        outcome = "continuation_failure"
    else:
        answer_suffix = (
            "with_answer" if result.get("extracted_answer") is not None else "without_answer"
        )
        completion_prefix = "truncated" if continuation.get("truncated") else "completed"
        outcome = f"{completion_prefix}_{answer_suffix}"
    result.update(
        continuation_outcome=outcome,
        answer_present=result.get("extracted_answer") is not None,
        generation_truncated=bool(continuation.get("truncated")),
        finish_reason=continuation.get("finish_reason"),
    )
    return result


def process_problem(
    problem: dict[str, Any],
    config: CompressionExperimentConfig,
    run_dir: Path,
    fingerprint: str,
    model_id: str,
    client: LlamaCppClient,
) -> dict[str, Any]:
    item_started = perf_counter()
    conditions = condition_names(config)
    problem_id = str(problem["unique_id"])
    key = artifact_key(problem_id)
    checkpoint_path = run_dir / "checkpoints" / f"{key}.json"
    error_path = run_dir / "error_reports" / f"{key}.json"
    standard_summary_path = run_dir / "summaries" / f"{key}_standard.json"
    error_summary_path = run_dir / "summaries" / f"{key}_error_aware.json"
    correction_summary_path = run_dir / "summaries" / f"{key}_correction_only.json"
    continuation_paths = {
        condition: run_dir / "continuations" / f"{key}_{condition}.json"
        for condition in conditions
    }

    def checkpoint_compatible(payload: dict[str, Any]) -> bool:
        if config.evaluation_mode == "controlled_errors":
            return (
                payload.get("checkpoint_source") == "preauthored_controlled_fixture"
                and payload.get("checkpoint_reasoning")
                == str(problem["controlled_checkpoint"]).strip()
            )
        attempts = payload.get("attempts", [])
        if not isinstance(attempts, list) or not attempts:
            return False
        if attempts[0].get("generation_parameters") != config.checkpoint_generation.as_dict():
            return False
        if len(attempts) > 1:
            if config.checkpoint_retry_generation is None:
                return False
            if attempts[1].get(
                "generation_parameters"
            ) != config.checkpoint_retry_generation.as_dict():
                return False
        return (
            payload.get("prompt_version") == CHECKPOINT_PROMPT_VERSION
            and f"Problem:\n{problem['problem']}" in str(payload.get("prompt", ""))
        )

    def checkpoint_operation() -> dict[str, Any]:
        reusable = find_compatible_prior_payload(
            config.results_root,
            checkpoint_path,
            "checkpoints",
            checkpoint_path.name,
            model_id,
            checkpoint_compatible,
        )
        if reusable is not None:
            return reusable[0]
        if config.evaluation_mode == "controlled_errors":
            return controlled_checkpoint_artifact(problem)
        return generate_checkpoint(
            client,
            str(problem["problem"]),
            model_id,
            config.checkpoint_generation,
            config.checkpoint_retry_generation,
        )
    checkpoint = cached_request(
        checkpoint_path,
        problem_id,
        fingerprint,
        model_id,
        checkpoint_operation,
    )
    checkpoint_valid = (
        checkpoint.get("stage_status") == "completed"
        and checkpoint.get("checkpoint_valid") is True
    )

    if checkpoint_valid:
        checkpoint_reasoning = str(checkpoint["checkpoint_reasoning"])

        def detection_operation() -> dict[str, Any]:
            if config.evaluation_mode == "controlled_errors":
                return controlled_error_report(problem)
            reusable = find_compatible_prior_payload(
                config.results_root,
                error_path,
                "error_reports",
                error_path.name,
                model_id,
                lambda payload: (
                    payload.get("prompt_version") == ERROR_DETECTION_PROMPT_VERSION
                    and payload.get("generation_parameters")
                    == config.detection_generation.as_dict()
                    and payload.get("auxiliary_fallback_enabled")
                    == config.auxiliary_fallback_enabled
                    and f"Original problem:\n{problem['problem']}\n\n"
                    f"Reasoning checkpoint:\n{checkpoint_reasoning}"
                    in str(payload.get("prompt", ""))
                ),
            )
            if reusable is not None:
                reused_report, reused_path = reusable
                previous_version = reused_report.get("verification", {}).get(
                    "verification_version"
                )
                if reused_report.get("detection_succeeded") is True:
                    verification = verify_error_candidates(
                        list(reused_report.get("candidates", [])),
                        checkpoint_reasoning,
                    )
                    verification["verification_performed"] = True
                    verification["verification_skipped_reason"] = None
                else:
                    verification = {
                        "verification_version": VERIFICATION_VERSION,
                        "verification_performed": False,
                        "verification_skipped_reason": reused_report.get(
                            "detection_failure_reason"
                        ),
                        "verification_runtime_seconds": 0.0,
                        "outcomes": [],
                        "verified_errors": [],
                        "verified_count": None,
                        "unverified_count": None,
                        "rejected_count": None,
                    }
                reused_report["verification"] = verification
                reused_report["verification_recomputed_offline"] = True
                reused_report["previous_verification_version"] = previous_version
                reused_report["candidate_response_reused_from"] = str(reused_path)
                return reused_report
            report = identify_error_candidates(
                client,
                str(problem["problem"]),
                checkpoint_reasoning,
                model_id,
                config.detection_generation,
                config.auxiliary_fallback_enabled,
            )
            if report.get("detection_succeeded") is True:
                verification = verify_error_candidates(
                    list(report.get("candidates", [])), checkpoint_reasoning
                )
                verification["verification_performed"] = True
                verification["verification_skipped_reason"] = None
            else:
                verification = {
                    "verification_version": VERIFICATION_VERSION,
                    "verification_performed": False,
                    "verification_skipped_reason": report.get(
                        "detection_failure_reason"
                    ),
                    "verification_runtime_seconds": 0.0,
                    "outcomes": [],
                    "verified_errors": [],
                    "verified_count": None,
                    "unverified_count": None,
                    "rejected_count": None,
                }
            return {**report, "verification": verification}

        error_report = cached_request(
            error_path,
            problem_id,
            fingerprint,
            model_id,
            detection_operation,
        )
        verification = error_report.get("verification", {})
        verified_errors = (
            list(verification.get("verified_errors", []))
            if isinstance(verification, dict)
            else []
        )
        candidate_outcomes = (
            list(verification.get("outcomes", []))
            if isinstance(verification, dict)
            else []
        )

        def summary_operation(
            mode: Any, target_path: Path, prompt_version: str
        ) -> dict[str, Any]:
            source_fingerprint = summary_source_fingerprint(
                str(problem["problem"]),
                checkpoint_reasoning,
                mode,
                config.summary_generation,
                config.summary_text_token_budget,
                candidate_outcomes,
            )
            reusable = find_reusable_summary_artifact(
                config.results_root,
                target_path,
                target_path.name,
                model_id,
                source_fingerprint,
                prompt_version,
                mode,
                str(problem["problem"]),
                checkpoint_reasoning,
                config.summary_generation,
                config.summary_text_token_budget,
                verified_errors,
            )
            revalidated: dict[str, Any] | None = None
            if reusable is not None:
                saved_payload, saved_path = reusable
                revalidated = revalidate_summary_artifact(
                    client,
                    saved_payload,
                    mode,
                    config.summary_text_token_budget,
                    candidate_outcomes,
                    str(saved_path),
                )
                revalidated["summary_source_fingerprint"] = source_fingerprint
                if revalidated.get("summary_valid") is True:
                    revalidated["raw_generation_reused_after_revalidation"] = True
                    return revalidated

            generated = generate_summary(
                client,
                str(problem["problem"]),
                checkpoint_reasoning,
                model_id,
                config.summary_generation,
                mode,
                config.summary_text_token_budget,
                candidate_outcomes=candidate_outcomes,
                allow_auxiliary_fallback=config.auxiliary_fallback_enabled,
                retry_oversized_summary=config.summary_regeneration_enabled,
            )
            if revalidated is not None:
                generated["rejected_revalidated_summary"] = revalidated
                generated["raw_generation_reused_after_revalidation"] = False
            return generated

        standard_summary = cached_request(
            standard_summary_path,
            problem_id,
            fingerprint,
            model_id,
            lambda: summary_operation(
                "standard",
                standard_summary_path,
                STANDARD_COMPRESSION_PROMPT_VERSION,
            ),
        )
        error_summary = cached_request(
            error_summary_path,
            problem_id,
            fingerprint,
            model_id,
            lambda: summary_operation(
                "error_aware",
                error_summary_path,
                ERROR_AWARE_COMPRESSION_PROMPT_VERSION,
            ),
        )
        correction_summary = (
            cached_request(
                correction_summary_path,
                problem_id,
                fingerprint,
                model_id,
                lambda: summary_operation(
                    "correction_only",
                    correction_summary_path,
                    CORRECTION_ONLY_COMPRESSION_PROMPT_VERSION,
                ),
            )
            if config.include_correction_only
            else skipped_artifact("Optional correction_only condition was not requested")
        )

        states: dict[str, str | None] = {
            "no_compression": checkpoint_reasoning,
            "standard_compression": (
                str(standard_summary.get("summary_text"))
                if standard_summary.get("stage_status") == "completed"
                and standard_summary.get("summary_valid") is True
                else None
            ),
            "error_aware_compression": (
                str(error_summary.get("summary_text"))
                if error_summary.get("stage_status") == "completed"
                and error_summary.get("summary_valid") is True
                else None
            ),
        }
        if config.include_correction_only:
            states["correction_only"] = (
                str(correction_summary.get("summary_text"))
                if correction_summary.get("stage_status") == "completed"
                and correction_summary.get("summary_valid") is True
                else None
            )
    else:
        reason = checkpoint.get("api_error") or checkpoint.get("invalid_reason") or (
            "Checkpoint generation did not produce a valid partial reasoning trace"
        )
        error_report = skipped_artifact(str(reason))
        standard_summary = skipped_artifact(str(reason))
        error_summary = skipped_artifact(str(reason))
        correction_summary = skipped_artifact(str(reason))
        verified_errors = []
        states = {condition: None for condition in conditions}

    continuations: dict[str, dict[str, Any]] = {}
    for condition in conditions:
        state = states[condition]
        if state is None:
            continuations[condition] = skipped_artifact(
                "Required checkpoint or summary state is unavailable"
            )
            continue
        continuation_path = continuation_paths[condition]

        def continuation_operation(
            state_value: str = state,
            path_value: Path = continuation_path,
        ) -> dict[str, Any]:
            marker = (
                f"Original problem:\n{problem['problem']}\n\n"
                f"Prior reasoning state:\n{state_value}"
            )
            reusable = find_compatible_prior_payload(
                config.results_root,
                path_value,
                "continuations",
                path_value.name,
                model_id,
                lambda payload: (
                    payload.get("prompt_version") == CONTINUATION_PROMPT_VERSION
                    and payload.get("generation_parameters")
                    == config.continuation_generation.as_dict()
                    and marker in str(payload.get("prompt", ""))
                ),
            )
            if reusable is not None:
                return reusable[0]
            return continue_from_state(
                client,
                str(problem["problem"]),
                state_value,
                model_id,
                config.continuation_generation,
            )

        continuations[condition] = cached_request(
            continuation_path,
            problem_id,
            fingerprint,
            model_id,
            continuation_operation,
        )

    condition_records: dict[str, Any] = {}
    for condition in conditions:
        continuation = continuations[condition]
        evaluation = evaluate_continuation(continuation, str(problem["answer"]))
        repeated_errors = classify_repeated_errors(
            verified_errors,
            continuation.get("reasoning_content")
            if continuation.get("stage_status") == "completed"
            else None,
        )
        condition_records[condition] = {
            "state_source": {
                "no_compression": "shared_reasoning_checkpoint",
                "standard_compression": "standard_summary",
                "error_aware_compression": "error_aware_summary",
                "correction_only": "correction_only_summary",
            }[condition],
            "continuation": continuation,
            "evaluation": evaluation,
            "repeated_error_results": repeated_errors,
        }

    component_payloads = [checkpoint, error_report, standard_summary, error_summary]
    if config.include_correction_only:
        component_payloads.append(correction_summary)
    component_payloads.extend(continuations.values())
    total_generated = sum(
        int(payload["completion_tokens"])
        for payload in component_payloads
        if isinstance(payload.get("completion_tokens"), int)
    )
    total_inference_seconds = sum(
        float(payload["elapsed_seconds"])
        for payload in component_payloads
        if isinstance(payload.get("elapsed_seconds"), (int, float))
    )
    stage_failures = [
        payload.get("stage_status")
        for payload in component_payloads
        if payload.get("stage_status") != "completed"
    ]
    semantic_failures = []
    if config.evaluation_mode == "controlled_errors" and not verified_errors:
        semantic_failures.append("controlled_injected_error_not_deterministically_verified")
    if error_report.get("stage_status") == "completed" and error_report.get(
        "detection_succeeded"
    ) is not True:
        semantic_failures.append("candidate_detection_failed")
    for name, summary in (
        ("standard", standard_summary),
        ("error_aware", error_summary),
        ("correction_only", correction_summary),
    ):
        if name == "correction_only" and not config.include_correction_only:
            continue
        if summary.get("stage_status") == "completed" and summary.get(
            "summary_valid"
        ) is not True:
            semantic_failures.append(f"{name}_summary_invalid")
    run_status = (
        "completed"
        if not stage_failures and not semantic_failures
        else "completed_with_missing_stages"
    )

    return {
        "schema_version": 4,
        "stage": 2,
        "evaluation_mode": config.evaluation_mode,
        "synthetic_error_checkpoint": config.evaluation_mode == "controlled_errors",
        "error_provenance": (
            "manually_authored_injected_error"
            if config.evaluation_mode == "controlled_errors"
            else "naturally_generated_checkpoint_candidate"
        ),
        "problem_id": problem_id,
        "problem_text": problem["problem"],
        "subject": problem["subject"],
        "difficulty_level": problem["level"],
        "reference_answer": problem["answer"],
        "experiment_seed": config.seed,
        "experiment_fingerprint": fingerprint,
        "model_identifier": model_id,
        "run_status": run_status,
        "semantic_failures": semantic_failures,
        "checkpoint": checkpoint,
        "error_report": error_report,
        "standard_summary": standard_summary,
        "error_aware_summary": error_summary,
        "correction_only_summary": correction_summary,
        "verified_error_information_available": (
            error_report.get("detection_succeeded") is True
            and len(verified_errors) > 0
        ),
        "conditions": condition_records,
        "efficiency": {
            "total_pipeline_generated_tokens": total_generated,
            "total_recorded_inference_seconds": total_inference_seconds,
            "verification_runtime_seconds": (
                error_report.get("verification", {}).get("verification_runtime_seconds")
                if isinstance(error_report.get("verification"), dict)
                else None
            ),
            "item_orchestration_wall_seconds_this_invocation": (
                perf_counter() - item_started
            ),
        },
        "artifact_paths": {
            "checkpoint": str(checkpoint_path),
            "error_report": str(error_path),
            "standard_summary": str(standard_summary_path),
            "error_aware_summary": str(error_summary_path),
            "correction_only_summary": (
                str(correction_summary_path) if config.include_correction_only else None
            ),
            "continuations": {
                key: str(value) for key, value in continuation_paths.items()
            },
        },
        "timestamp": utc_now(),
    }


def _numeric(records: list[dict[str, Any]], path: tuple[str, ...]) -> list[float]:
    values: list[float] = []
    for record in records:
        value: Any = record
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    return values


def _mean_or_none(values: list[float]) -> float | None:
    return mean(values) if values else None


def condition_metrics(records: list[dict[str, Any]], condition: str) -> dict[str, Any]:
    evaluations = [
        row.get("conditions", {}).get(condition, {}).get("evaluation", {})
        for row in records
    ]
    counts = {status: 0 for status in ("correct", "incorrect", "unknown")}
    for evaluation in evaluations:
        status = evaluation.get("correctness", "unknown")
        counts[status if status in counts else "unknown"] += 1
    graded = counts["correct"] + counts["incorrect"]
    continuations = [
        row.get("conditions", {}).get(condition, {}).get("continuation", {})
        for row in records
    ]
    requested = sum(
        item.get("stage_status") in {"completed", "api_failure"}
        for item in continuations
    )
    completed = sum(item.get("stage_status") == "completed" for item in continuations)
    outcome_counts = {
        outcome: sum(
            evaluation.get("continuation_outcome") == outcome
            for evaluation in evaluations
        )
        for outcome in (
            "completed_with_answer",
            "completed_without_answer",
            "truncated_with_answer",
            "truncated_without_answer",
            "api_failure",
            "not_requested",
            "continuation_failure",
        )
    }
    nontruncated = (
        outcome_counts["completed_with_answer"]
        + outcome_counts["completed_without_answer"]
    )
    truncated = (
        outcome_counts["truncated_with_answer"]
        + outcome_counts["truncated_without_answer"]
    )
    answer_bearing = (
        outcome_counts["completed_with_answer"]
        + outcome_counts["truncated_with_answer"]
    )
    prompt_tokens = [
        float(row["prompt_tokens"])
        for row in continuations
        if isinstance(row.get("prompt_tokens"), int)
    ]
    completion_tokens = [
        float(row["completion_tokens"])
        for row in continuations
        if isinstance(row.get("completion_tokens"), int)
    ]
    elapsed = [
        float(row["elapsed_seconds"])
        for row in continuations
        if isinstance(row.get("elapsed_seconds"), (int, float))
    ]
    summary_key = {
        "standard_compression": "standard_summary",
        "error_aware_compression": "error_aware_summary",
        "correction_only": "correction_only_summary",
    }.get(condition)
    summary_tokens = (
        _numeric(records, (summary_key, "summary_token_count"))
        if summary_key is not None
        else []
    )
    invalid_summaries = (
        sum(
            row.get(summary_key, {}).get("stage_status") == "completed"
            and row.get(summary_key, {}).get("summary_valid") is not True
            for row in records
        )
        if summary_key is not None
        else 0
    )
    repeated_rows: list[dict[str, Any]] = []
    condition_total_tokens: list[float] = []
    condition_total_seconds: list[float] = []
    preprocessing_tokens: list[float] = []
    preprocessing_seconds: list[float] = []
    for record in records:
        condition_record = record.get("conditions", {}).get(condition, {})
        repeated_rows.extend(condition_record.get("repeated_error_results", []))
        overhead_components = [record.get("checkpoint", {})]
        if condition == "standard_compression":
            overhead_components.append(record.get("standard_summary", {}))
        elif condition == "error_aware_compression":
            overhead_components.extend(
                [record.get("error_report", {}), record.get("error_aware_summary", {})]
            )
        elif condition == "correction_only":
            overhead_components.extend(
                [record.get("error_report", {}), record.get("correction_only_summary", {})]
            )
        components = [*overhead_components, condition_record.get("continuation", {})]
        token_values = [
            float(item["completion_tokens"])
            for item in components
            if isinstance(item.get("completion_tokens"), int)
        ]
        time_values = [
            float(item["elapsed_seconds"])
            for item in components
            if isinstance(item.get("elapsed_seconds"), (int, float))
        ]
        condition_total_tokens.append(sum(token_values))
        condition_total_seconds.append(sum(time_values))
        preprocessing_tokens.append(
            sum(
                float(item["completion_tokens"])
                for item in overhead_components
                if isinstance(item.get("completion_tokens"), int)
            )
        )
        preprocessing_seconds.append(
            sum(
                float(item["elapsed_seconds"])
                for item in overhead_components
                if isinstance(item.get("elapsed_seconds"), (int, float))
            )
        )
    repeat_counts = {
        status: sum(item.get("repeated_error_status") == status for item in repeated_rows)
        for status in ("repeated", "not_repeated", "unknown")
    }
    verified_cohort = [
        record
        for record in records
        if record.get("verified_error_information_available") is True
    ]
    verified_cohort_counts = {status: 0 for status in ("correct", "incorrect", "unknown")}
    for record in verified_cohort:
        status = (
            record.get("conditions", {})
            .get(condition, {})
            .get("evaluation", {})
            .get("correctness", "unknown")
        )
        verified_cohort_counts[
            status if status in verified_cohort_counts else "unknown"
        ] += 1
    return {
        "selected_problem_records": len(records),
        "continuation_requests": requested,
        "attempted_continuations": requested,
        "api_responses_received": completed,
        "completed_continuations": nontruncated,
        "nontruncated_continuations": nontruncated,
        "answer_bearing_continuations": answer_bearing,
        "valid_final_answers": answer_bearing,
        "continuation_outcomes": outcome_counts,
        "skipped_or_failed_continuations": len(records) - completed,
        "correct_answers": counts["correct"],
        "incorrect_answers": counts["incorrect"],
        "unknown_evaluations": counts["unknown"],
        "accuracy_over_definitively_graded": (
            counts["correct"] / graded if graded else None
        ),
        "conservative_accuracy_unknown_as_not_correct": (
            counts["correct"] / len(records) if records else None
        ),
        "conservative_accuracy_over_requested_continuations": (
            counts["correct"] / requested if requested else None
        ),
        "missing_reasoning_traces": sum(
            item.get("stage_status") == "completed"
            and not item.get("reasoning_present", False)
            for item in continuations
        ),
        "truncated_continuations": truncated,
        "skipped_continuations": outcome_counts["not_requested"],
        "api_failed_continuations": outcome_counts["api_failure"],
        "invalid_summaries": invalid_summaries,
        "completed_without_boxed_answer": outcome_counts["completed_without_answer"],
        "truncated_without_boxed_answer": outcome_counts["truncated_without_answer"],
        "accuracy_reporting_note": (
            "Incorrect counts contain only definitively graded wrong boxed answers. "
            "Missing answers, truncations, skipped requests, and API failures remain "
            "separate unknown outcomes. Use conservative accuracy for the full requested "
            "cohort and accuracy_over_definitively_graded only for answer grading."
        ),
        "average_active_prompt_tokens": _mean_or_none(prompt_tokens),
        "mean_prompt_tokens": _mean_or_none(prompt_tokens),
        "mean_summary_tokens": _mean_or_none(summary_tokens),
        "average_continuation_tokens": _mean_or_none(completion_tokens),
        "mean_continuation_tokens": _mean_or_none(completion_tokens),
        "total_continuation_tokens": sum(completion_tokens),
        "average_continuation_inference_seconds": _mean_or_none(elapsed),
        "mean_continuation_inference_seconds": _mean_or_none(elapsed),
        "average_total_condition_generated_tokens_including_preprocessing": (
            _mean_or_none(condition_total_tokens)
        ),
        "total_condition_generated_tokens_including_preprocessing": sum(
            condition_total_tokens
        ),
        "average_total_condition_inference_seconds_including_preprocessing": (
            _mean_or_none(condition_total_seconds)
        ),
        "total_pipeline_overhead_generated_tokens": sum(preprocessing_tokens),
        "mean_pipeline_overhead_generated_tokens": _mean_or_none(
            preprocessing_tokens
        ),
        "total_pipeline_overhead_inference_seconds": sum(preprocessing_seconds),
        "repeated_error_classifications": repeat_counts,
        "verified_error_cohort": {
            "problem_count": len(verified_cohort),
            "correct_answers": verified_cohort_counts["correct"],
            "incorrect_answers": verified_cohort_counts["incorrect"],
            "unknown_evaluations": verified_cohort_counts["unknown"],
            "conservative_accuracy": (
                verified_cohort_counts["correct"] / len(verified_cohort)
                if verified_cohort
                else None
            ),
            "interpretation": (
                "Only this cohort contains deterministically verified error information; "
                "error-preservation effects are not tested outside it."
            ),
        },
    }


def aggregate_metrics(
    records: list[dict[str, Any]], conditions: tuple[str, ...]
) -> dict[str, Any]:
    verification_rows = [
        row.get("error_report", {}).get("verification", {}) for row in records
    ]
    standard_counts = _numeric(records, ("standard_summary", "summary_token_count"))
    error_counts = _numeric(records, ("error_aware_summary", "summary_token_count"))
    correction_counts = _numeric(
        records, ("correction_only_summary", "summary_token_count")
    )
    checkpoint_tokens = _numeric(records, ("checkpoint", "completion_tokens"))
    detection_tokens = _numeric(records, ("error_report", "completion_tokens"))
    detection_prompt_tokens = _numeric(
        records, ("error_report", "total_attempt_prompt_tokens")
    )
    standard_generation_tokens = _numeric(
        records, ("standard_summary", "completion_tokens")
    )
    error_generation_tokens = _numeric(
        records, ("error_aware_summary", "completion_tokens")
    )
    correction_generation_tokens = _numeric(
        records, ("correction_only_summary", "completion_tokens")
    )
    summary_prompt_tokens = _numeric(
        records, ("standard_summary", "total_attempt_prompt_tokens")
    ) + _numeric(records, ("error_aware_summary", "total_attempt_prompt_tokens"))
    summary_prompt_tokens += _numeric(
        records, ("correction_only_summary", "total_attempt_prompt_tokens")
    )
    total_pipeline_tokens = _numeric(
        records, ("efficiency", "total_pipeline_generated_tokens")
    )
    total_inference_seconds = _numeric(
        records, ("efficiency", "total_recorded_inference_seconds")
    )
    verification_seconds = _numeric(
        records, ("efficiency", "verification_runtime_seconds")
    )
    tokenization_seconds = _numeric(
        records, ("standard_summary", "tokenization_elapsed_seconds")
    ) + _numeric(records, ("error_aware_summary", "tokenization_elapsed_seconds"))
    tokenization_seconds += _numeric(
        records, ("correction_only_summary", "tokenization_elapsed_seconds")
    )
    orchestration_seconds = _numeric(
        records,
        ("efficiency", "item_orchestration_wall_seconds_this_invocation"),
    )
    requested_summary_budget = None
    if records:
        requested_summary_budget = records[0].get("standard_summary", {}).get(
            "requested_summary_token_budget"
        )
    all_four = (*BASE_CONDITIONS, "correction_only")
    all_four_enabled = all(condition in conditions for condition in all_four)
    all_four_executed = (
        sum(
            all(
                row.get("conditions", {})
                .get(condition, {})
                .get("continuation", {})
                .get("stage_status")
                == "completed"
                for condition in all_four
            )
            for row in records
        )
        if all_four_enabled
        else 0
    )
    all_four_nontruncated_answers = (
        sum(
            all(
                row.get("conditions", {})
                .get(condition, {})
                .get("evaluation", {})
                .get("continuation_outcome")
                == "completed_with_answer"
                for condition in all_four
            )
            for row in records
        )
        if all_four_enabled
        else 0
    )
    all_four_verified_error_executed = (
        sum(
            row.get("verified_error_information_available") is True
            and all(
                row.get("conditions", {})
                .get(condition, {})
                .get("continuation", {})
                .get("stage_status")
                == "completed"
                for condition in all_four
            )
            for row in records
        )
        if all_four_enabled
        else 0
    )
    enabled_summary_keys = ["standard_summary", "error_aware_summary"]
    if "correction_only" in conditions:
        enabled_summary_keys.append("correction_only_summary")
    length_complete_records = [
        row
        for row in records
        if all(
            row.get(key, {}).get("summary_valid") is True
            and isinstance(row.get(key, {}).get("summary_token_count"), int)
            for key in enabled_summary_keys
        )
    ]
    within_record_length_ranges = [
        float(
            max(int(row[key]["summary_token_count"]) for key in enabled_summary_keys)
            - min(int(row[key]["summary_token_count"]) for key in enabled_summary_keys)
        )
        for row in length_complete_records
    ]
    return {
        "schema_version": 4,
        "stage": 2,
        "total_problem_records": len(records),
        "conditions": {
            condition: condition_metrics(records, condition) for condition in conditions
        },
        "paired_cohorts": {
            "all_four_conditions_enabled": all_four_enabled,
            "all_four_conditions_successfully_executed": all_four_executed,
            "all_four_conditions_executed_with_verified_error_information": (
                all_four_verified_error_executed
            ),
            "all_four_conditions_with_nontruncated_answers": (
                all_four_nontruncated_answers
            ),
            "main_comparison_denominator_note": (
                "Use the successfully executed paired cohort for request-level paired "
                "comparisons. Use the stricter nontruncated-answer cohort when comparing "
                "accuracy only among four-way answer-bearing cases; always report both "
                "denominators."
            ),
        },
        "summary_length_balance": {
            "records_with_all_enabled_summaries_valid_and_measured": len(
                length_complete_records
            ),
            "mean_within_problem_max_minus_min_tokens": _mean_or_none(
                within_record_length_ranges
            ),
            "maximum_within_problem_max_minus_min_tokens": (
                max(within_record_length_ranges)
                if within_record_length_ranges
                else None
            ),
            "exactly_length_matched_records": sum(
                difference == 0 for difference in within_record_length_ranges
            ),
            "analysis_note": (
                "Equal maximum budgets do not imply equal realized lengths. The CSV "
                "contains each condition's actual length for optional matched-length "
                "subsetting; summaries are never padded."
            ),
        },
        "reasoning_errors": {
            "candidate_errors": sum(
                int(row.get("error_report", {}).get("candidate_count", 0) or 0)
                for row in records
            ),
            "verified_errors": sum(
                int(row.get("verified_count", 0) or 0) for row in verification_rows
            ),
            "unverified_candidates": sum(
                int(row.get("unverified_count", 0) or 0) for row in verification_rows
            ),
            "rejected_candidates": sum(
                int(row.get("rejected_count", 0) or 0) for row in verification_rows
            ),
            "problems_with_verified_errors": sum(
                int(row.get("verified_count", 0) or 0) > 0 for row in verification_rows
            ),
            "successful_candidate_detection": sum(
                row.get("error_report", {}).get("detection_succeeded") is True
                for row in records
            ),
            "candidate_detection_failures": sum(
                row.get("error_report", {}).get("stage_status") == "completed"
                and row.get("error_report", {}).get("detection_succeeded") is False
                for row in records
            ),
            "candidate_detection_api_failures": sum(
                row.get("error_report", {}).get("stage_status") == "api_failure"
                for row in records
            ),
            "problems_with_successful_detection_and_no_verified_errors": sum(
                row.get("error_report", {}).get("detection_succeeded") is True
                and row.get("error_report", {})
                .get("verification", {})
                .get("verified_count") == 0
                for row in records
            ),
            "interpretation": (
                "A detection failure is missing evidence, not evidence that zero errors "
                "were present. Error-aware preservation is evaluated only on records "
                "with at least one deterministically verified error."
            ),
        },
        "summaries": {
            "requested_token_budget_each": requested_summary_budget,
            "standard_average_measured_tokens": _mean_or_none(standard_counts),
            "error_aware_average_measured_tokens": _mean_or_none(error_counts),
            "correction_only_average_measured_tokens": _mean_or_none(correction_counts),
            "standard_precisely_counted": len(standard_counts),
            "error_aware_precisely_counted": len(error_counts),
            "correction_only_precisely_counted": len(correction_counts),
            "standard_budget_exceeded": sum(
                row.get("standard_summary", {}).get("summary_exceeded_budget") is True
                for row in records
            ),
            "error_aware_budget_exceeded": sum(
                row.get("error_aware_summary", {}).get("summary_exceeded_budget") is True
                for row in records
            ),
            "correction_only_budget_exceeded": sum(
                row.get("correction_only_summary", {}).get(
                    "summary_exceeded_budget"
                )
                is True
                for row in records
            ),
            "summaries_with_any_oversized_attempt": sum(
                summary.get("any_summary_attempt_exceeded_budget") is True
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "invalid_standard_summaries": sum(
                row.get("standard_summary", {}).get("stage_status") == "completed"
                and row.get("standard_summary", {}).get("summary_valid") is not True
                for row in records
            ),
            "invalid_error_aware_summaries": sum(
                row.get("error_aware_summary", {}).get("stage_status") == "completed"
                and row.get("error_aware_summary", {}).get("summary_valid") is not True
                for row in records
            ),
            "invalid_correction_only_summaries": sum(
                row.get("correction_only_summary", {}).get("stage_status") == "completed"
                and row.get("correction_only_summary", {}).get("summary_valid") is not True
                for row in records
            ),
            "standard_budget_retries": sum(
                row.get("standard_summary", {}).get("summary_budget_retry_attempted")
                is True
                for row in records
            ),
            "error_aware_budget_retries": sum(
                row.get("error_aware_summary", {}).get(
                    "summary_budget_retry_attempted"
                )
                is True
                for row in records
            ),
            "correction_only_budget_retries": sum(
                row.get("correction_only_summary", {}).get(
                    "summary_budget_retry_attempted"
                )
                is True
                for row in records
            ),
            "successful_budget_retries": sum(
                summary.get("summary_budget_retry_succeeded") is True
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "policy_regeneration_attempts": sum(
                summary.get("summary_policy_retry_attempted") is True
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "successful_policy_regenerations": sum(
                summary.get("summary_policy_retry_succeeded") is True
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "final_ambiguous_policy_validations": sum(
                summary.get("information_policy_status") == "ambiguous"
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "raw_generations_reused_after_revalidation": sum(
                summary.get("raw_generation_reused_after_revalidation") is True
                for row in records
                for summary in (
                    row.get("standard_summary", {}),
                    row.get("error_aware_summary", {}),
                    row.get("correction_only_summary", {}),
                )
            ),
            "budget_control_note": (
                "Compression conditions use the same generation cap and final text cap. "
                "Each nonempty summary must have a successful llama.cpp token count at "
                "or below the final text cap; equal caps do not imply equal lengths."
            ),
        },
        "efficiency": {
            "total_checkpoint_generation_tokens": sum(checkpoint_tokens),
            "total_error_detection_tokens": sum(detection_tokens),
            "total_error_detection_prompt_tokens_all_attempts": sum(
                detection_prompt_tokens
            ),
            "total_standard_compression_generation_tokens": sum(
                standard_generation_tokens
            ),
            "total_error_aware_compression_generation_tokens": sum(
                error_generation_tokens
            ),
            "total_correction_only_compression_generation_tokens": sum(
                correction_generation_tokens
            ),
            "total_compression_prompt_tokens_all_attempts": sum(
                summary_prompt_tokens
            ),
            "total_pipeline_generated_tokens_all_calls": sum(total_pipeline_tokens),
            "average_pipeline_generated_tokens_per_problem": _mean_or_none(
                total_pipeline_tokens
            ),
            "total_recorded_inference_seconds_all_calls": sum(total_inference_seconds),
            "total_deterministic_verification_seconds": sum(verification_seconds),
            "total_summary_tokenization_seconds": sum(tokenization_seconds),
            "reconstructed_pipeline_processing_seconds": (
                sum(total_inference_seconds)
                + sum(verification_seconds)
                + sum(tokenization_seconds)
            ),
            "total_item_orchestration_wall_seconds_as_recorded": sum(
                orchestration_seconds
            ),
            "cost_note": (
                "Pipeline totals include checkpoint attempts, detection, enabled summaries, "
                "and enabled continuations. Condition totals include required preprocessing. "
                "Reconstructed time is stable across resumption; per-item orchestration wall "
                "time can exclude work cached during an earlier interrupted invocation."
            ),
        },
        "methodological_notes": {
            "evaluation_mode": (
                records[0].get("evaluation_mode") if records else None
            ),
            "controlled_errors": (
                "Controlled mode uses pre-authored partial checkpoints and declared error "
                "candidates, but the normal deterministic verifier must still verify each "
                "candidate. Its results must be reported separately from MATH-500."
            ),
            "continuation": "Restart-based; no original KV cache is restored.",
            "context": (
                "Active prompt tokens come from API usage and are not GPU-memory or "
                "KV-cache memory measurements."
            ),
            "randomness": (
                "The dataset selection is seeded; model sampling may remain nondeterministic."
            ),
        },
    }


def csv_row(record: dict[str, Any]) -> dict[str, Any]:
    verification = record.get("error_report", {}).get("verification", {})
    conditions = record.get("conditions", {})
    row: dict[str, Any] = {
        "problem_id": record.get("problem_id"),
        "evaluation_mode": record.get("evaluation_mode"),
        "subject": record.get("subject"),
        "difficulty_level": record.get("difficulty_level"),
        "run_status": record.get("run_status"),
        "checkpoint_valid": record.get("checkpoint", {}).get("checkpoint_valid"),
        "checkpoint_completion_tokens": record.get("checkpoint", {}).get(
            "completion_tokens"
        ),
        "candidate_error_count": record.get("error_report", {}).get("candidate_count"),
        "detection_succeeded": record.get("error_report", {}).get(
            "detection_succeeded"
        ),
        "detection_failure_reason": record.get("error_report", {}).get(
            "detection_failure_reason"
        ),
        "verified_error_count": verification.get("verified_count"),
        "unverified_error_count": verification.get("unverified_count"),
        "rejected_error_count": verification.get("rejected_count"),
        "standard_summary_token_count": record.get("standard_summary", {}).get(
            "summary_token_count"
        ),
        "error_aware_summary_token_count": record.get("error_aware_summary", {}).get(
            "summary_token_count"
        ),
        "correction_only_summary_token_count": record.get(
            "correction_only_summary", {}
        ).get("summary_token_count"),
        "standard_summary_policy_status": record.get("standard_summary", {}).get(
            "information_policy_status"
        ),
        "error_aware_summary_policy_status": record.get(
            "error_aware_summary", {}
        ).get("information_policy_status"),
        "correction_only_summary_policy_status": record.get(
            "correction_only_summary", {}
        ).get("information_policy_status"),
        "standard_summary_regeneration_attempts": record.get(
            "standard_summary", {}
        ).get("summary_regeneration_attempt_count"),
        "error_aware_summary_regeneration_attempts": record.get(
            "error_aware_summary", {}
        ).get("summary_regeneration_attempt_count"),
        "correction_only_summary_regeneration_attempts": record.get(
            "correction_only_summary", {}
        ).get("summary_regeneration_attempt_count"),
        "verified_error_information_available": record.get(
            "verified_error_information_available"
        ),
        "summary_token_counts_available": (
            record.get("standard_summary", {}).get("summary_token_count_available") is True
            and record.get("error_aware_summary", {}).get(
                "summary_token_count_available"
            )
            is True
        ),
        "total_pipeline_generated_tokens": record.get("efficiency", {}).get(
            "total_pipeline_generated_tokens"
        ),
        "total_recorded_inference_seconds": record.get("efficiency", {}).get(
            "total_recorded_inference_seconds"
        ),
        "timestamp": record.get("timestamp"),
        "experiment_fingerprint": record.get("experiment_fingerprint"),
    }
    for condition in (*BASE_CONDITIONS, "correction_only"):
        condition_record = conditions.get(condition, {})
        continuation = condition_record.get("continuation", {})
        evaluation = condition_record.get("evaluation", {})
        row[f"{condition}_correctness"] = evaluation.get("correctness")
        row[f"{condition}_extracted_answer"] = evaluation.get("extracted_answer")
        row[f"{condition}_prompt_tokens"] = continuation.get("prompt_tokens")
        row[f"{condition}_completion_tokens"] = continuation.get("completion_tokens")
        row[f"{condition}_truncated"] = continuation.get("truncated")
        row[f"{condition}_continuation_outcome"] = evaluation.get(
            "continuation_outcome"
        )
        row[f"{condition}_finish_reason"] = continuation.get("finish_reason")
    return row


def refresh_outputs(
    run_dir: Path, fingerprint: str, conditions: tuple[str, ...]
) -> list[dict[str, Any]]:
    results_path = run_dir / "experiment_results.jsonl"
    records = read_results(results_path, fingerprint)
    summary_path = run_dir / "experiment_summary.csv"
    temporary = summary_path.with_suffix(summary_path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow(csv_row(record))
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(summary_path)
    metrics = aggregate_metrics(records, conditions)
    metrics.update(
        {
            "generated_at": utc_now(),
            "experiment_fingerprint": fingerprint,
            "source_results_file": str(results_path),
        }
    )
    write_json_atomic(run_dir / "metrics.json", metrics)
    return records


def validate_existing_model(
    records: list[dict[str, Any]], run_metadata_path: Path, model_id: str
) -> None:
    recorded = {
        str(row["model_identifier"])
        for row in records
        if row.get("model_identifier")
    }
    if run_metadata_path.exists():
        try:
            metadata = json.loads(run_metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Could not read existing run metadata: {exc}") from exc
        prior_model = metadata.get("loaded_model_identifier")
        if prior_model:
            recorded.add(str(prior_model))
    if recorded and recorded != {model_id}:
        raise RuntimeError(
            f"This run contains model identifiers {sorted(recorded)}, but the server "
            f"loaded {model_id!r}. Use the original model or a different configuration."
        )


def main() -> int:
    invocation_started = perf_counter()
    invocation_started_at = utc_now()
    args = parse_args()
    try:
        provisional = build_config(args)
        if provisional.evaluation_mode == "controlled_errors":
            dataset_records = controlled_error_problems()
        else:
            dataset_records = load_or_download_dataset(
                provisional.dataset_id,
                provisional.dataset_split,
                provisional.dataset_cache_path,
            )
        config = build_config(args, dataset_size=len(dataset_records))
        conditions = condition_names(config)
        selected = select_problems(
            dataset_records,
            config.num_problems,
            config.seed,
            config.selection_path,
            config.dataset_id,
            config.dataset_split,
        )
        signature = experiment_signature(config, selected)
        fingerprint = signature_fingerprint(signature)
        run_dir = config.run_dir(fingerprint)
        for directory in (
            run_dir / "checkpoints",
            run_dir / "summaries",
            run_dir / "error_reports",
            run_dir / "continuations",
        ):
            directory.mkdir(parents=True, exist_ok=True)

        results_path = run_dir / "experiment_results.jsonl"
        metadata_path = run_dir / "run_metadata.json"
        saved = read_results(results_path, fingerprint)
        selected_ids = {str(problem["unique_id"]) for problem in selected}
        unrelated = [row["problem_id"] for row in saved if row["problem_id"] not in selected_ids]
        if unrelated:
            raise RuntimeError(f"Result file contains problems outside selection: {unrelated}")

        client = LlamaCppClient(config.base_url, config.request_timeout_seconds)
        model_id = client.discover_model(config.model_id)
        validate_existing_model(saved, metadata_path, model_id)
        completed_ids = {str(row["problem_id"]) for row in saved}
        pending = [
            problem
            for problem in selected
            if str(problem["unique_id"]) not in completed_ids
        ]
        metadata = {
            "schema_version": 4,
            "stage": 2,
            "evaluation_mode": config.evaluation_mode,
            "controlled_error_set_version": (
                CONTROLLED_ERROR_SET_VERSION
                if config.evaluation_mode == "controlled_errors"
                else None
            ),
            "invocation_started_at": invocation_started_at,
            "updated_at": utc_now(),
            "configuration": config.as_dict(),
            "experiment_signature": signature,
            "experiment_fingerprint": fingerprint,
            "run_directory": str(run_dir),
            "selection_manifest": str(config.selection_path),
            "loaded_model_identifier": model_id,
            "selected_problem_count": len(selected),
            "already_completed_count": len(saved),
            "pending_at_invocation_start": len(pending),
            "continuation_method": "restart_based_not_kv_cache_resume",
            "summary_budget_enforcement": (
                "Every summary is measured with the llama.cpp tokenizer. An oversized "
                "or policy-invalid draft receives at most two bounded regeneration attempts "
                "when enabled; a still-invalid summary cannot seed a continuation."
            ),
            "summary_validation_version": SUMMARY_VALIDATION_VERSION,
            "evaluation_version": EVALUATION_VERSION,
            "summary_regeneration_enabled": config.summary_regeneration_enabled,
            "raw_summary_reuse": (
                "Generation-compatible saved raw summaries are revalidated under the "
                "current validation version. Only newly valid summaries are reused; "
                "failed revalidations are preserved and regenerated."
            ),
            "conditions": list(conditions),
            "auxiliary_thinking_handling": (
                "Detection and summary calls first request chat-template "
                "enable_thinking=false, with one optional reasoning_effort=none "
                "fallback. Any nonempty reasoning_content makes that attempt invalid."
            ),
            "determinism_note": (
                "Dataset selection is deterministic; model sampling may not be."
            ),
        }
        write_json_atomic(metadata_path, metadata)

        if not pending:
            refresh_outputs(run_dir, fingerprint, conditions)
            metadata["completed_count"] = len(saved)
            metadata["invocation_elapsed_seconds"] = perf_counter() - invocation_started
            metadata["updated_at"] = utc_now()
            write_json_atomic(metadata_path, metadata)
            print(f"All selected Stage 2 problems are already saved in {run_dir}")
            return 0

        print(f"Using model: {model_id}")
        print(f"Stage 2 run directory: {run_dir}")
        print(f"Processing {len(pending)} of {len(selected)} selected problems")
        for position, problem in enumerate(pending, start=1):
            problem_id = str(problem["unique_id"])
            print(f"[{position}/{len(pending)}] Processing {problem_id}")
            record = process_problem(
                problem,
                config,
                run_dir,
                fingerprint,
                model_id,
                client,
            )
            append_jsonl(results_path, record)
            refresh_outputs(run_dir, fingerprint, conditions)

        metadata["updated_at"] = utc_now()
        metadata["completed_count"] = len(read_results(results_path, fingerprint))
        metadata["invocation_elapsed_seconds"] = perf_counter() - invocation_started
        write_json_atomic(metadata_path, metadata)
        print(f"Detailed results: {results_path}")
        print(f"CSV summary: {run_dir / 'experiment_summary.csv'}")
        print(f"Metrics: {run_dir / 'metrics.json'}")
        return 0
    except (DatasetError, InferenceError, RuntimeError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
