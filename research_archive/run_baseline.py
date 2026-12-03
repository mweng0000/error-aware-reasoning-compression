"""Run the Stage 1 MATH-500 baseline with incremental, resumable storage."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from config import ExperimentConfig, GenerationConfig, PROJECT_ROOT
from dataset import DatasetError, load_or_download_dataset, select_problems
from evaluation import EvaluationResult, aggregate_metrics, evaluate_answer
from inference import InferenceError, LlamaCppClient


CSV_FIELDS = [
    "problem_id",
    "subject",
    "difficulty_level",
    "reference_answer",
    "extracted_final_answer",
    "correctness",
    "unknown_reason",
    "run_status",
    "api_error",
    "reasoning_status",
    "reasoning_char_count",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "request_elapsed_seconds",
    "item_wall_clock_seconds",
    "model_identifier",
    "response_finish_reason",
    "truncated",
    "timestamp",
    "experiment_seed",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--num-problems", type=int, default=20)
    size.add_argument(
        "--all",
        action="store_true",
        help="Use every cached/downloaded MATH-500 problem.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--max-tokens", type=int, default=16384)
    parser.add_argument(
        "--model-id",
        default=None,
        help="Select an exact ID from /v1/models; by default, use the first loaded model.",
    )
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
        default=PROJECT_ROOT / "results" / "baseline",
    )
    return parser.parse_args()


def build_config(args: argparse.Namespace, dataset_size: int | None = None) -> ExperimentConfig:
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    if args.max_tokens < 1:
        raise ValueError("--max-tokens must be at least 1")
    if args.temperature < 0:
        raise ValueError("--temperature cannot be negative")
    num_problems = dataset_size if args.all and dataset_size is not None else args.num_problems
    return ExperimentConfig(
        dataset_id=args.dataset_id,
        dataset_split=args.dataset_split,
        dataset_cache_path=args.dataset_cache.resolve(),
        results_dir=args.results_dir.resolve(),
        base_url=args.base_url,
        request_timeout_seconds=args.timeout,
        num_problems=num_problems,
        seed=args.seed,
        model_id=args.model_id,
        generation=GenerationConfig(
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            stream=False,
        ),
    )


def read_saved_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"Invalid saved result at {path}:{line_number}: {exc}"
                ) from exc
            problem_id = str(row.get("problem_id", ""))
            if not problem_id:
                raise RuntimeError(f"Saved result at {path}:{line_number} lacks problem_id")
            if problem_id in seen:
                raise RuntimeError(f"Duplicate problem_id in saved results: {problem_id}")
            seen.add(problem_id)
            records.append(row)
    return records


def experiment_signature(
    config: ExperimentConfig, selected: list[dict[str, Any]]
) -> dict[str, Any]:
    """Return the settings that must remain fixed when resuming a result file."""

    selected_content = [
        {
            "problem_id": str(problem["unique_id"]),
            "problem_text": problem["problem"],
            "reference_answer": problem["answer"],
            "subject": problem["subject"],
            "difficulty_level": problem["level"],
        }
        for problem in selected
    ]
    selected_content_json = json.dumps(
        selected_content,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return {
        "schema_version": 1,
        "prompt_version": 1,
        "dataset_id": config.dataset_id,
        "dataset_split": config.dataset_split,
        "experiment_seed": config.seed,
        "selected_problem_ids": [str(problem["unique_id"]) for problem in selected],
        "selected_problem_content_sha256": hashlib.sha256(
            selected_content_json.encode("utf-8")
        ).hexdigest(),
        "requested_model_id": config.model_id,
        "generation_parameters": config.generation.as_dict(),
    }


def signature_fingerprint(signature: dict[str, Any]) -> str:
    canonical = json.dumps(signature, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_resume_compatibility(
    config: ExperimentConfig,
    selected: list[dict[str, Any]],
    saved: list[dict[str, Any]],
    fingerprint: str,
) -> None:
    """Reject result reuse when settings could produce a different experiment."""

    if not saved:
        return

    expected_generation = config.generation.as_dict()
    problems_by_id = {str(problem["unique_id"]): problem for problem in selected}
    problems_with_mismatches: list[str] = []
    for row in saved:
        problem_id = str(row["problem_id"])
        mismatch_fields: list[str] = []
        if row.get("experiment_seed") != config.seed:
            mismatch_fields.append("experiment_seed")
        if row.get("generation_parameters") != expected_generation:
            mismatch_fields.append("generation_parameters")
        saved_fingerprint = row.get("experiment_fingerprint")
        if saved_fingerprint is not None and saved_fingerprint != fingerprint:
            mismatch_fields.append("experiment_fingerprint")

        problem = problems_by_id.get(problem_id)
        if problem is not None:
            if row.get("problem_text") != problem.get("problem"):
                mismatch_fields.append("problem_text")
            if str(row.get("reference_answer")) != str(problem.get("answer")):
                mismatch_fields.append("reference_answer")
        if mismatch_fields:
            problems_with_mismatches.append(
                f"{problem_id} ({', '.join(mismatch_fields)})"
            )

    if problems_with_mismatches:
        details = "; ".join(problems_with_mismatches[:5])
        if len(problems_with_mismatches) > 5:
            details += f"; and {len(problems_with_mismatches) - 5} more"
        raise RuntimeError(
            "Existing results are incompatible with this invocation: "
            f"{details}. Use the original settings or choose a new --results-dir."
        )

    model_ids = {
        str(row["model_identifier"])
        for row in saved
        if row.get("model_identifier")
    }
    if len(model_ids) > 1:
        raise RuntimeError(
            "Existing results contain multiple model identifiers and cannot be safely "
            f"resumed: {sorted(model_ids)}"
        )
    if config.model_id is not None and model_ids and model_ids != {config.model_id}:
        raise RuntimeError(
            f"The requested model is {config.model_id!r}, but existing results use "
            f"{sorted(model_ids)}. Use the original model or choose a new "
            "--results-dir."
        )


def validate_resume_model(saved: list[dict[str, Any]], model_id: str) -> None:
    """Prevent newly generated rows from mixing models with existing rows."""

    saved_model_ids = {
        str(row["model_identifier"])
        for row in saved
        if row.get("model_identifier")
    }
    if saved_model_ids and saved_model_ids != {model_id}:
        raise RuntimeError(
            f"The server loaded model {model_id!r}, but existing results use "
            f"{sorted(saved_model_ids)}. Load the original model or choose a new "
            "--results-dir."
        )


def append_checkpoint(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def write_csv_atomic(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow(record)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def refresh_derived_outputs(config: ExperimentConfig) -> list[dict[str, Any]]:
    records = read_saved_records(config.results_jsonl_path)
    write_csv_atomic(config.summary_csv_path, records)
    metrics = aggregate_metrics(records)
    metrics.update(
        {
            "schema_version": 1,
            "generated_at": utc_now(),
            "source_results_file": str(config.results_jsonl_path),
            "experiment_seed": config.seed,
            "requested_problem_count": config.num_problems,
        }
    )
    write_json_atomic(config.metrics_json_path, metrics)
    return records


def make_base_record(
    problem: dict[str, Any],
    config: ExperimentConfig,
    model_id: str,
    experiment_fingerprint: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "stage": 1,
        "condition": "baseline_no_compression",
        "problem_id": str(problem["unique_id"]),
        "problem_text": problem["problem"],
        "subject": problem["subject"],
        "difficulty_level": problem["level"],
        "reference_answer": problem["answer"],
        "model_reasoning_trace": None,
        "model_final_response": None,
        "extracted_final_answer": None,
        "correctness": "unknown",
        "evaluation_method": None,
        "unknown_reason": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "request_elapsed_seconds": None,
        "item_wall_clock_seconds": None,
        "reasoning_present": False,
        "reasoning_status": "not_requested",
        "reasoning_char_count": 0,
        "model_identifier": model_id,
        "generation_parameters": config.generation.as_dict(),
        "response_finish_reason": None,
        "truncated": False,
        "timestamp": utc_now(),
        "experiment_seed": config.seed,
        "experiment_fingerprint": experiment_fingerprint,
        "selection_manifest": str(config.selection_path),
        "run_status": "pending",
        "api_error": None,
    }


def run_problem(
    problem: dict[str, Any],
    config: ExperimentConfig,
    client: LlamaCppClient,
    model_id: str,
    experiment_fingerprint: str,
) -> dict[str, Any]:
    item_started = perf_counter()
    record = make_base_record(problem, config, model_id, experiment_fingerprint)
    try:
        inference = client.solve(
            problem=str(problem["problem"]),
            model_id=model_id,
            generation=config.generation,
        )
    except InferenceError as exc:
        record.update(
            {
                "run_status": "api_failure",
                "api_error": str(exc),
                "unknown_reason": f"Inference failed: {exc}",
                "reasoning_status": "not_available_due_to_api_failure",
                "request_elapsed_seconds": exc.elapsed_seconds,
                "item_wall_clock_seconds": perf_counter() - item_started,
            }
        )
        return record

    if inference.truncated and not inference.final_content.strip():
        evaluation = EvaluationResult(
            extracted_answer=None,
            correctness="unknown",
            evaluation_method=None,
            unknown_reason="Generation reached the token limit without a final response",
        )
    else:
        evaluation = evaluate_answer(
            inference.final_content,
            str(problem["answer"]),
            truncated=inference.truncated,
        )
    reasoning_length = len(inference.reasoning_content or "")
    record.update(
        {
            "model_reasoning_trace": inference.reasoning_content,
            "model_final_response": inference.final_content,
            "extracted_final_answer": evaluation.extracted_answer,
            "correctness": evaluation.correctness,
            "evaluation_method": evaluation.evaluation_method,
            "unknown_reason": evaluation.unknown_reason,
            "prompt_tokens": inference.prompt_tokens,
            "completion_tokens": inference.completion_tokens,
            "total_tokens": inference.total_tokens,
            "request_elapsed_seconds": inference.elapsed_seconds,
            "item_wall_clock_seconds": perf_counter() - item_started,
            "reasoning_present": inference.reasoning_present,
            "reasoning_status": inference.reasoning_status,
            "reasoning_char_count": reasoning_length,
            "model_identifier": inference.model_id,
            "response_finish_reason": inference.finish_reason,
            "truncated": inference.truncated,
            "run_status": "completed",
        }
    )
    return record


def main() -> int:
    args = parse_args()
    try:
        provisional = build_config(args)
        dataset_records = load_or_download_dataset(
            provisional.dataset_id,
            provisional.dataset_split,
            provisional.dataset_cache_path,
        )
        config = build_config(args, dataset_size=len(dataset_records))
        selected = select_problems(
            dataset_records,
            config.num_problems,
            config.seed,
            config.selection_path,
            config.dataset_id,
            config.dataset_split,
        )
        config.results_dir.mkdir(parents=True, exist_ok=True)

        saved = read_saved_records(config.results_jsonl_path)
        selected_ids = {str(problem["unique_id"]) for problem in selected}
        unrelated = [row["problem_id"] for row in saved if row["problem_id"] not in selected_ids]
        if unrelated:
            raise RuntimeError(
                "The result file contains problems outside the current selection: "
                f"{unrelated}"
            )
        signature = experiment_signature(config, selected)
        fingerprint = signature_fingerprint(signature)
        validate_resume_compatibility(config, selected, saved, fingerprint)
        completed_ids = {str(row["problem_id"]) for row in saved}
        pending = [p for p in selected if str(p["unique_id"]) not in completed_ids]

        metadata = {
            "schema_version": 1,
            "stage": 1,
            "condition": "baseline_no_compression",
            "updated_at": utc_now(),
            "configuration": config.as_dict(),
            "selection_manifest": str(config.selection_path),
            "results_jsonl": str(config.results_jsonl_path),
            "selected_problem_count": len(selected),
            "already_saved_count": len(saved),
            "pending_at_invocation_start": len(pending),
            "determinism_note": (
                "The dataset sample is deterministic; model generation may not be."
            ),
            "experiment_signature": signature,
            "experiment_fingerprint": fingerprint,
            "recorded_model_identifiers": sorted(
                {
                    str(row["model_identifier"])
                    for row in saved
                    if row.get("model_identifier")
                }
            ),
        }
        write_json_atomic(config.run_metadata_path, metadata)

        if not pending:
            refresh_derived_outputs(config)
            print(f"All selected problems are already saved in {config.results_jsonl_path}")
            return 0

        client = LlamaCppClient(config.base_url, config.request_timeout_seconds)
        model_id = client.discover_model(config.model_id)
        validate_resume_model(saved, model_id)
        metadata["loaded_model_identifier"] = model_id
        metadata["recorded_model_identifiers"] = sorted(
            {
                model_id,
                *(
                    str(row["model_identifier"])
                    for row in saved
                    if row.get("model_identifier")
                ),
            }
        )
        metadata["updated_at"] = utc_now()
        write_json_atomic(config.run_metadata_path, metadata)
        print(f"Using model: {model_id}")
        print(f"Resuming with {len(pending)} of {len(selected)} problems pending")

        for position, problem in enumerate(pending, start=1):
            problem_id = str(problem["unique_id"])
            print(f"[{position}/{len(pending)}] Processing {problem_id}")
            record = run_problem(problem, config, client, model_id, fingerprint)
            append_checkpoint(config.results_jsonl_path, record)
            refresh_derived_outputs(config)

        metadata["updated_at"] = utc_now()
        metadata["completed_count"] = len(read_saved_records(config.results_jsonl_path))
        write_json_atomic(config.run_metadata_path, metadata)
        print(f"Results: {config.results_jsonl_path}")
        print(f"Summary: {config.summary_csv_path}")
        print(f"Metrics: {config.metrics_json_path}")
        return 0
    except (DatasetError, InferenceError, RuntimeError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
