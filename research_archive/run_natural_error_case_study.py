"""Run a single-problem natural-error compression case study.

The controller reuses a saved Stage 2 checkpoint and a separately saved offline
verification artifact. It never generates a checkpoint or performs error detection.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from compression import (
    CONTINUATION_PROMPT_VERSION,
    CORRECTION_ONLY_COMPRESSION_PROMPT_VERSION,
    ERROR_AWARE_COMPRESSION_PROMPT_VERSION,
    STANDARD_COMPRESSION_PROMPT_VERSION,
    continue_from_state,
    generate_summary,
)
from config import GenerationConfig, PROJECT_ROOT
from error_detection import (
    REPEATED_ERROR_MATCHER_VERSION,
    VERIFICATION_VERSION,
    classify_repeated_errors,
    verify_error_candidates,
)
from evaluation import EVALUATION_VERSION
from inference import InferenceError, LlamaCppClient
from run_compression import evaluate_continuation
from summary_validation import SUMMARY_VALIDATION_VERSION


CASE_STUDY_VERSION = "natural_error_case_study_v3_decimal_evaluation_validation"
CONDITIONS = (
    "no_compression",
    "standard_compression",
    "error_aware_compression",
    "correction_only",
)
SUMMARY_MODES = {
    "standard_compression": "standard",
    "error_aware_compression": "error_aware",
    "correction_only": "correction_only",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--verification-dir", type=Path, required=True)
    parser.add_argument(
        "--problem-id", default="test/number_theory/598.json"
    )
    parser.add_argument("--candidate-id", default="E3")
    parser.add_argument("--summary-tokens", type=int, default=256)
    parser.add_argument("--summary-generation-tokens", type=int, default=2048)
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument(
        "--continuation-thinking-tokens",
        type=int,
        default=2048,
        help=(
            "Per-request llama.cpp thinking budget; included inside continuation-tokens"
        ),
    )
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--summary-seed", type=int, default=42)
    parser.add_argument(
        "--continuation-seeds",
        type=int,
        nargs="+",
        default=[42],
        help="One or more matched seeds; every condition is run once per seed",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "results" / "compression" / "natural_case_studies",
    )
    parser.add_argument("--no-auxiliary-fallback", action="store_true")
    parser.add_argument("--no-summary-regeneration", action="store_true")
    return parser.parse_args()


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing required saved artifact: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in saved artifact {path}: {exc}") from exc


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing source results: {path}") from exc
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
        if not isinstance(record, dict):
            raise RuntimeError(f"Expected an object at {path}:{line_number}")
        records.append(record)
    return records


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    temporary.replace(path)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_fingerprint(value: dict[str, Any]) -> str:
    canonical = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return sha256_text(canonical)


def load_source_record(source_run: Path, problem_id: str) -> dict[str, Any]:
    results_path = source_run / "experiment_results.jsonl"
    matches = [
        record
        for record in load_jsonl(results_path)
        if str(record.get("problem_id")) == problem_id
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one source record for {problem_id!r}; found {len(matches)}"
        )
    record = matches[0]
    checkpoint = record.get("checkpoint") or {}
    if (
        checkpoint.get("stage_status") != "completed"
        or checkpoint.get("checkpoint_valid") is not True
        or not str(checkpoint.get("checkpoint_reasoning") or "").strip()
    ):
        raise RuntimeError("The saved source checkpoint is absent or invalid")

    checkpoint_path_text = str(
        (record.get("artifact_paths") or {}).get("checkpoint") or ""
    )
    if not checkpoint_path_text:
        raise RuntimeError("The source record does not identify its checkpoint artifact")
    checkpoint_path = Path(checkpoint_path_text)
    if not checkpoint_path.is_file():
        raise RuntimeError(f"The original checkpoint artifact is missing: {checkpoint_path}")
    checkpoint_envelope = load_json(checkpoint_path)
    saved_payload = (
        checkpoint_envelope.get("payload")
        if isinstance(checkpoint_envelope, dict)
        else None
    )
    if not isinstance(saved_payload, dict):
        raise RuntimeError("The original checkpoint artifact has no payload")
    if saved_payload.get("checkpoint_reasoning") != checkpoint.get(
        "checkpoint_reasoning"
    ):
        raise RuntimeError(
            "Checkpoint text differs between the source result and checkpoint artifact"
        )
    record["_source_results_path"] = str(results_path.resolve())
    record["_source_checkpoint_path"] = str(checkpoint_path.resolve())
    return record


def load_and_reverify_pair(
    verification_dir: Path,
    problem_id: str,
    candidate_id: str,
    checkpoint_reasoning: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    summary = load_json(verification_dir / "summary.json")
    if not isinstance(summary, dict):
        raise RuntimeError("Offline verification summary must be a JSON object")
    if summary.get("verification_version") != VERIFICATION_VERSION:
        raise RuntimeError(
            "Saved verification version is incompatible: "
            f"{summary.get('verification_version')!r} != {VERIFICATION_VERSION!r}"
        )
    if summary.get("manual_audit_incorporated_as_verification") is not False:
        raise RuntimeError(
            "Verification artifact does not explicitly separate manual audit evidence"
        )

    pairs = load_json(verification_dir / "newly_verified_pairs.json")
    if not isinstance(pairs, list):
        raise RuntimeError("newly_verified_pairs.json must contain a list")
    matches = [
        row
        for row in pairs
        if isinstance(row, dict)
        and str(row.get("problem_id")) == problem_id
        and str(row.get("candidate_error_id")) == candidate_id
    ]
    if len(matches) != 1:
        raise RuntimeError(
            "Expected exactly one saved verified pair for "
            f"{problem_id}/{candidate_id}; found {len(matches)}"
        )
    saved_pair = matches[0]
    if saved_pair.get("new_status") != "verified":
        raise RuntimeError("The saved pair is not automatically verified")
    if not str(saved_pair.get("validated_correction") or "").strip():
        raise RuntimeError("The saved pair has no independently validated correction")

    raw_candidate = {
        "candidate_error_id": candidate_id,
        "source_excerpt": str(saved_pair.get("relevant_reasoning_excerpt") or ""),
        "incorrect_equation": str(saved_pair.get("claimed_incorrect_step") or ""),
        "correct_equation": str(saved_pair.get("proposed_correction") or ""),
        "explanation": str(saved_pair.get("new_reason") or ""),
        "error_type": str(saved_pair.get("error_type") or "unsupported"),
    }
    verification = verify_error_candidates([raw_candidate], checkpoint_reasoning)
    if verification.get("verification_version") != VERIFICATION_VERSION:
        raise RuntimeError("Current verifier returned an unexpected version")
    outcomes = verification.get("outcomes") or []
    if len(outcomes) != 1 or outcomes[0].get("verification_status") != "verified":
        raise RuntimeError("The saved pair no longer passes the current verifier")
    outcome = dict(outcomes[0])
    if outcome.get("verification_method") != saved_pair.get("new_method"):
        raise RuntimeError("Saved and current verification methods differ")
    if outcome.get("validated_correction") != saved_pair.get("validated_correction"):
        raise RuntimeError("Saved and current validated corrections differ")

    derivation_source = str(
        (outcome.get("verification_details") or {}).get("derivation_source") or ""
    ).strip()
    if not derivation_source or derivation_source not in checkpoint_reasoning:
        raise RuntimeError("The verified false equation is not grounded in the checkpoint")
    outcome["detector_claimed_incorrect_step"] = outcome.get(
        "claimed_incorrect_step"
    )
    outcome["claimed_incorrect_step"] = derivation_source
    outcome["incorrect_equation"] = derivation_source
    return saved_pair, outcome


def cached_payload(path: Path, fingerprint: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    value = load_json(path)
    if not isinstance(value, dict) or value.get("case_study_fingerprint") != fingerprint:
        raise RuntimeError(f"Incompatible cached case-study artifact: {path}")
    payload = value.get("payload")
    return payload if isinstance(payload, dict) else None


def save_payload(
    path: Path, fingerprint: str, artifact_type: str, payload: dict[str, Any]
) -> None:
    write_json_atomic(
        path,
        {
            "schema_version": 1,
            "case_study_fingerprint": fingerprint,
            "artifact_type": artifact_type,
            "saved_at": utc_now(),
            "payload": payload,
        },
    )


def failure_payload(exc: Exception) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "stage_status": "api_failure",
        "api_error": str(exc),
    }
    if isinstance(exc, InferenceError):
        payload["elapsed_seconds"] = exc.elapsed_seconds
        payload["raw_response"] = exc.raw_response
    return payload


def trial_row(
    trial_index: int,
    seed: int,
    condition: str,
    summary: dict[str, Any] | None,
    continuation: dict[str, Any],
    evaluation: dict[str, Any],
    repeated: list[dict[str, Any]],
    summary_token_budget: int,
) -> dict[str, Any]:
    return {
        "trial_index": trial_index,
        "seed": seed,
        "condition": condition,
        "summary_valid": None if summary is None else summary.get("summary_valid"),
        "summary_policy_status": (
            None if summary is None else summary.get("information_policy_status")
        ),
        "summary_token_count": (
            None if summary is None else summary.get("summary_token_count")
        ),
        "summary_token_budget": (
            None if summary is None else summary_token_budget
        ),
        "continuation_stage_status": continuation.get("stage_status"),
        "continuation_outcome": evaluation.get("continuation_outcome"),
        "correctness": evaluation.get("correctness"),
        "extracted_answer": evaluation.get("extracted_answer"),
        "truncated": continuation.get("truncated"),
        "finish_reason": continuation.get("finish_reason"),
        "prompt_tokens": continuation.get("prompt_tokens"),
        "completion_tokens": continuation.get("completion_tokens"),
        "requested_thinking_budget_tokens": continuation.get(
            "requested_thinking_budget_tokens"
        ),
        "reasoning_token_count": continuation.get("reasoning_token_count"),
        "reasoning_budget_status": continuation.get("reasoning_budget_status"),
        "reasoning_boxed_answer_present": bool(
            re.search(r"\\boxed\s*\{", str(continuation.get("reasoning_content") or ""))
        ),
        "final_content_present": bool(
            str(continuation.get("final_content") or "").strip()
        ),
        "elapsed_seconds": continuation.get("elapsed_seconds"),
        "repeated_error_status": (
            repeated[0].get("repeated_error_status") if len(repeated) == 1 else "unknown"
        ),
        "repeated_error_reason": repeated[0].get("reason") if len(repeated) == 1 else None,
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_condition: dict[str, Any] = {}
    for condition in CONDITIONS:
        subset = [row for row in rows if row["condition"] == condition]
        correctness = Counter(str(row.get("correctness") or "unknown") for row in subset)
        repeated = Counter(
            str(row.get("repeated_error_status") or "unknown") for row in subset
        )
        by_condition[condition] = {
            "trial_count": len(subset),
            "correctness_counts": dict(sorted(correctness.items())),
            "conservative_accuracy": (
                correctness.get("correct", 0) / len(subset) if subset else None
            ),
            "truncated_count": sum(bool(row.get("truncated")) for row in subset),
            "reasoning_boxed_without_final_count": sum(
                bool(row.get("reasoning_boxed_answer_present"))
                and not bool(row.get("final_content_present"))
                for row in subset
            ),
            "reasoning_budget_status_counts": dict(
                sorted(
                    Counter(
                        str(row.get("reasoning_budget_status") or "unknown")
                        for row in subset
                    ).items()
                )
            ),
            "summary_valid": (
                None if condition == "no_compression" else all(
                    row.get("summary_valid") is True for row in subset
                )
            ),
            "summary_token_count": (
                None if condition == "no_compression" or not subset
                else subset[0].get("summary_token_count")
            ),
            "repeated_error_counts": dict(sorted(repeated.items())),
        }
    return {
        "case_study_label": "single_problem_natural_error_case_study",
        "statistical_significance_claimed": False,
        "conditions": by_condition,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = list(rows[0]) if rows else ["trial_index", "seed", "condition"]
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main() -> None:
    args = parse_args()
    if args.summary_tokens != 256:
        raise ValueError("This case study requires the fixed 256-token summary budget")
    if args.summary_generation_tokens < 1 or args.continuation_tokens < 1:
        raise ValueError("Generation token budgets must be positive")
    if args.continuation_thinking_tokens < 0:
        raise ValueError("Continuation thinking budget cannot be negative")
    if args.continuation_thinking_tokens >= args.continuation_tokens:
        raise ValueError(
            "Continuation thinking budget must leave tokens for final response content"
        )
    if args.temperature < 0 or args.timeout <= 0:
        raise ValueError("Temperature must be nonnegative and timeout must be positive")
    if not args.continuation_seeds:
        raise ValueError("At least one continuation seed is required")
    if len(set(args.continuation_seeds)) != len(args.continuation_seeds):
        raise ValueError("Continuation seeds must be unique")

    source_run = args.source_run.resolve()
    verification_dir = args.verification_dir.resolve()
    source = load_source_record(source_run, args.problem_id)
    checkpoint = source["checkpoint"]
    checkpoint_reasoning = str(checkpoint["checkpoint_reasoning"])
    saved_pair, verified_outcome = load_and_reverify_pair(
        verification_dir,
        args.problem_id,
        args.candidate_id,
        checkpoint_reasoning,
    )

    client = LlamaCppClient(args.base_url, args.timeout)
    source_model = str(source.get("model_identifier") or "") or None
    model_id = client.discover_model(args.model_id or source_model)

    summary_generation = GenerationConfig(
        temperature=args.temperature,
        max_tokens=args.summary_generation_tokens,
        stream=False,
        seed=args.summary_seed,
    )
    signature = {
        "schema_version": 1,
        "case_study_version": CASE_STUDY_VERSION,
        "case_study_label": "single_problem_natural_error_case_study",
        "problem_id": args.problem_id,
        "candidate_id": args.candidate_id,
        "source_results": source["_source_results_path"],
        "source_checkpoint": source["_source_checkpoint_path"],
        "checkpoint_sha256": sha256_text(checkpoint_reasoning),
        "verification_dir": str(verification_dir),
        "verification_version": VERIFICATION_VERSION,
        "verification_method": verified_outcome.get("verification_method"),
        "validated_correction": verified_outcome.get("validated_correction"),
        "saved_verification_pair_sha256": canonical_fingerprint(saved_pair),
        "problem_text_sha256": sha256_text(str(source["problem_text"])),
        "summary_validation_version": SUMMARY_VALIDATION_VERSION,
        "evaluation_version": EVALUATION_VERSION,
        "prompt_versions": {
            "standard_compression": STANDARD_COMPRESSION_PROMPT_VERSION,
            "error_aware_compression": ERROR_AWARE_COMPRESSION_PROMPT_VERSION,
            "correction_only_compression": CORRECTION_ONLY_COMPRESSION_PROMPT_VERSION,
            "continuation": CONTINUATION_PROMPT_VERSION,
        },
        "repeated_error_matcher_version": REPEATED_ERROR_MATCHER_VERSION,
        "model_id": model_id,
        "summary_generation": summary_generation.as_dict(),
        "summary_text_token_budget": args.summary_tokens,
        "continuation_tokens": args.continuation_tokens,
        "continuation_thinking_tokens": args.continuation_thinking_tokens,
        "continuation_seeds": args.continuation_seeds,
        "temperature": args.temperature,
        "auxiliary_fallback_enabled": not args.no_auxiliary_fallback,
        "summary_regeneration_enabled": not args.no_summary_regeneration,
        "conditions": list(CONDITIONS),
    }
    fingerprint = canonical_fingerprint(signature)
    run_dir = args.output_root.resolve() / f"case_{fingerprint[:12]}"
    for directory in ("summaries", "continuations", "evidence"):
        (run_dir / directory).mkdir(parents=True, exist_ok=True)

    write_json_atomic(
        run_dir / "run_metadata.json",
        {
            **signature,
            "case_study_fingerprint": fingerprint,
            "run_directory": str(run_dir),
            "created_or_resumed_at": utc_now(),
            "restart_based_continuation": True,
            "seed_control_note": (
                "Seeds are requested through llama.cpp; deterministic behavior is not claimed."
            ),
            "thinking_budget_note": (
                "The requested thinking budget is included within the continuation "
                "generation budget; observed reasoning is measured separately."
            ),
            "answer_grading_source": "message.content only; reasoning_content is diagnostic",
            "reference_answer_supplied_to_model": False,
            "checkpoint_regenerated": False,
            "synthetic_error_injected": False,
        },
    )
    write_json_atomic(
        run_dir / "evidence" / "checkpoint_source.json",
        {
            "problem_id": args.problem_id,
            "source_results": source["_source_results_path"],
            "source_checkpoint": source["_source_checkpoint_path"],
            "checkpoint_sha256": sha256_text(checkpoint_reasoning),
            "checkpoint": checkpoint,
        },
    )
    write_json_atomic(
        run_dir / "evidence" / "verified_error.json",
        {
            "verification_source": str(verification_dir),
            "saved_pair": saved_pair,
            "current_verification_version": VERIFICATION_VERSION,
            "reverified_outcome": verified_outcome,
            "manual_audit_used_as_verification": False,
        },
    )

    summaries: dict[str, dict[str, Any]] = {}
    for condition, mode in SUMMARY_MODES.items():
        path = run_dir / "summaries" / f"{condition}.json"
        cached = cached_payload(path, fingerprint)
        if cached is not None:
            summaries[condition] = cached
            continue
        try:
            summary = {
                "stage_status": "completed",
                **generate_summary(
                    client,
                    str(source["problem_text"]),
                    checkpoint_reasoning,
                    model_id,
                    summary_generation,
                    mode,  # type: ignore[arg-type]
                    args.summary_tokens,
                    candidate_outcomes=[verified_outcome],
                    allow_auxiliary_fallback=not args.no_auxiliary_fallback,
                    retry_oversized_summary=not args.no_summary_regeneration,
                ),
            }
        except InferenceError as exc:
            summary = failure_payload(exc)
        summaries[condition] = summary
        save_payload(path, fingerprint, "reasoning_summary", summary)

    states: dict[str, str | None] = {"no_compression": checkpoint_reasoning}
    for condition in SUMMARY_MODES:
        summary = summaries[condition]
        states[condition] = (
            str(summary.get("summary_text"))
            if summary.get("stage_status") == "completed"
            and summary.get("summary_valid") is True
            else None
        )

    trial_rows: list[dict[str, Any]] = []
    trial_records: list[dict[str, Any]] = []
    for trial_index, seed in enumerate(args.continuation_seeds, start=1):
        generation = GenerationConfig(
            temperature=args.temperature,
            max_tokens=args.continuation_tokens,
            stream=False,
            seed=seed,
            thinking_budget_tokens=args.continuation_thinking_tokens,
        )
        for condition in CONDITIONS:
            path = (
                run_dir
                / "continuations"
                / f"trial_{trial_index:03d}_seed_{seed}_{condition}.json"
            )
            continuation = cached_payload(path, fingerprint)
            if continuation is None:
                state = states[condition]
                if state is None:
                    continuation = {
                        "stage_status": "skipped",
                        "skip_reason": "Required summary is invalid or unavailable",
                        "seed": seed,
                    }
                else:
                    try:
                        continuation = {
                            "stage_status": "completed",
                            "seed": seed,
                            **continue_from_state(
                                client,
                                str(source["problem_text"]),
                                state,
                                model_id,
                                generation,
                            ),
                        }
                    except InferenceError as exc:
                        continuation = {"seed": seed, **failure_payload(exc)}
                save_payload(path, fingerprint, "restart_based_continuation", continuation)

            evaluation = evaluate_continuation(
                continuation, str(source.get("reference_answer") or "")
            )
            repeated = classify_repeated_errors(
                [verified_outcome],
                continuation.get("reasoning_content")
                if continuation.get("stage_status") == "completed"
                else None,
            )
            summary = None if condition == "no_compression" else summaries[condition]
            row = trial_row(
                trial_index,
                seed,
                condition,
                summary,
                continuation,
                evaluation,
                repeated,
                args.summary_tokens,
            )
            trial_rows.append(row)
            trial_records.append(
                {
                    **row,
                    "continuation_artifact": str(path),
                    "evaluation": evaluation,
                    "repeated_error_results": repeated,
                }
            )
            write_jsonl_atomic(run_dir / "trial_results.jsonl", trial_records)

    metrics = aggregate(trial_rows)
    detailed = {
        "schema_version": 1,
        "case_study_version": CASE_STUDY_VERSION,
        "case_study_label": "single_problem_natural_error_case_study",
        "statistical_significance_claimed": False,
        "case_study_fingerprint": fingerprint,
        "problem_id": args.problem_id,
        "problem_text": source["problem_text"],
        "reference_answer": source["reference_answer"],
        "reference_answer_supplied_to_model": False,
        "checkpoint_regenerated": False,
        "synthetic_error_injected": False,
        "verified_error": verified_outcome,
        "summaries": summaries,
        "trials": trial_records,
        "metrics": metrics,
        "completed_at": utc_now(),
    }
    write_json_atomic(run_dir / "case_study_results.json", detailed)
    write_json_atomic(run_dir / "metrics.json", metrics)
    write_csv(run_dir / "experiment_summary.csv", trial_rows)
    print(f"Natural-error case study written to: {run_dir}")


if __name__ == "__main__":
    main()
