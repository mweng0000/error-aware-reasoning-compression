"""Run the frozen 30-problem controlled synthetic compression experiment."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from compression import CONTINUATION_PROMPT_VERSION, continue_from_state
from config import GenerationConfig, PROJECT_ROOT
from error_detection import REPEATED_ERROR_MATCHER_VERSION, classify_repeated_errors
from evaluation import EVALUATION_VERSION
from inference import InferenceError, LlamaCppClient
from run_compression import evaluate_continuation
from synthetic_reasoning_errors import (
    CONDITIONS,
    SYNTHETIC_DATASET_VERSION,
    SYNTHETIC_STATE_VERSION,
    build_states,
    dataset_fingerprint,
    load_dataset,
    synthetic_verification_outcome,
    validate_dataset,
)


EXPERIMENT_VERSION = "controlled_synthetic_compression_v2_grounded_references"
PAIR_COMPARISONS = (
    ("no_compression", "standard_compression"),
    ("standard_compression", "correction_only"),
    ("standard_compression", "error_aware_compression"),
    ("correction_only", "error_aware_compression"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT_ROOT / "data" / "synthetic_reasoning_errors.jsonl")
    parser.add_argument("--dataset-metadata", type=Path, default=PROJECT_ROOT / "data" / "synthetic_reasoning_errors_metadata.json")
    parser.add_argument("--problem-id", action="append", default=[])
    parser.add_argument("--max-problems", type=int, default=None)
    parser.add_argument("--conditions", nargs="+", choices=CONDITIONS, default=list(CONDITIONS))
    parser.add_argument("--summary-tokens", type=int, default=256)
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument("--thinking-tokens", type=int, default=2048)
    parser.add_argument("--continuation-seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "results" / "compression" / "controlled_synthetic")
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fingerprint(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def artifact_key(problem_id: str) -> str:
    safe = "".join(character if character.isalnum() else "_" for character in problem_id).strip("_")
    return f"{safe}_{hashlib.sha256(problem_id.encode()).hexdigest()[:10]}"


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(path)


def cached(path: Path, run_fingerprint: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if envelope.get("controlled_synthetic_fingerprint") != run_fingerprint:
        return None
    payload = envelope.get("payload")
    return payload if isinstance(payload, dict) else None


def save_cached(path: Path, run_fingerprint: str, payload: dict[str, Any]) -> None:
    write_json(path, {"controlled_synthetic_fingerprint": run_fingerprint, "payload": payload})


def _summary_artifacts(record: dict[str, Any], client: LlamaCppClient, budget: int) -> tuple[dict[str, Any], int]:
    states = build_states(record)
    conditions: dict[str, Any] = {}
    failures = 0
    for condition in CONDITIONS[1:]:
        text = states[condition]
        measured = client.count_tokens(text)
        count = measured.token_count if measured.available else None
        violations: list[str] = []
        if not text.strip():
            violations.append("empty_summary")
        if count is None:
            violations.append("tokenization_unavailable")
        elif int(count) > budget:
            violations.append("summary_budget_exceeded")
        if record["verified_correction"] not in text:
            violations.append("corrected_fact_missing")
        contains_bad = record["injected_mistake"] in text
        if condition == "error_aware_compression" and not contains_bad:
            violations.append("rejected_error_missing")
        if condition != "error_aware_compression" and contains_bad:
            violations.append("rejected_error_policy_violation")
        if condition == "standard_compression" and "Correction status:" in text:
            violations.append("standard_contains_correction_history")
        if condition == "correction_only" and not text.startswith(states["standard_compression"] + "\n"):
            violations.append("correction_only_does_not_extend_standard_verbatim")
        if condition == "error_aware_compression" and not text.startswith(states["correction_only"] + "\n"):
            violations.append("error_aware_does_not_extend_correction_only_verbatim")
        valid = not violations
        failures += int(not valid)
        conditions[condition] = {
            "artifact_type": "controlled_synthetic_reasoning_state",
            "construction_version": SYNTHETIC_STATE_VERSION,
            "condition": condition,
            "summary_text": text,
            "summary_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "summary_token_count": int(count) if count is not None else None,
            "summary_token_budget": budget,
            "token_count_method": measured.method,
            "summary_valid": valid,
            "validation_violations": violations,
            "reference_answer_used_in_construction": False,
            "llm_generated": False,
            "artificial_padding_used": False,
            "text_truncated": False,
        }
    return {
        "problem_id": record["problem_id"],
        "state_construction_version": SYNTHETIC_STATE_VERSION,
        "shared_underlying_progress": list(record["established_valid_progress"]),
        "conditions": conditions,
        "all_compressed_conditions_valid": failures == 0,
    }, failures


def _mention_counts(repeated: list[dict[str, Any]]) -> tuple[int, int, int]:
    adopted = rejected = ambiguous = 0
    for row in repeated:
        for mention in row.get("match_evidence") or []:
            if mention.get("intent") == "adopted" and not mention.get("historical_reference"):
                adopted += 1
            elif mention.get("intent") == "rejected" or mention.get("historical_reference"):
                rejected += 1
            else:
                ambiguous += 1
    return adopted, rejected, ambiguous


def result_row(
    record: dict[str, Any], trial: int, seed: int, condition: str,
    summary: dict[str, Any] | None, continuation: dict[str, Any],
    evaluation: dict[str, Any], repeated: list[dict[str, Any]],
) -> dict[str, Any]:
    repeat_counts = Counter(str(item.get("repeated_error_status") or "unknown") for item in repeated)
    adopted_mentions, rejected_mentions, ambiguous_mentions = _mention_counts(repeated)
    return {
        "problem_id": record["problem_id"], "category": record["category"],
        "difficulty": record["difficulty"], "error_category": record["error_category"],
        "trial_index": trial, "seed": seed, "condition": condition,
        "summary_valid": None if summary is None else summary.get("summary_valid"),
        "summary_token_count": None if summary is None else summary.get("summary_token_count"),
        "continuation_status": continuation.get("stage_status"),
        "continuation_outcome": evaluation.get("continuation_outcome"),
        "correctness": evaluation.get("correctness"), "extracted_answer": evaluation.get("extracted_answer"),
        "truncated": bool(continuation.get("truncated")), "finish_reason": continuation.get("finish_reason"),
        "prompt_tokens": continuation.get("prompt_tokens"), "completion_tokens": continuation.get("completion_tokens"),
        "elapsed_seconds": continuation.get("elapsed_seconds"),
        "verified_error_repeated": repeat_counts.get("repeated", 0),
        "verified_error_not_repeated": repeat_counts.get("not_repeated", 0),
        "verified_error_repeat_unknown": repeat_counts.get("unknown", 0),
        "adopted_false_equation_mentions": adopted_mentions,
        "explicit_rejected_or_historical_mentions": rejected_mentions,
        "ambiguous_false_equation_mentions": ambiguous_mentions,
    }


def _condition_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(str(row.get("correctness") or "unknown") for row in rows)
    definitive = counts.get("correct", 0) + counts.get("incorrect", 0)
    return {
        "trial_count": len(rows),
        "independent_problem_count": len({row["problem_id"] for row in rows}),
        "correctness_counts": dict(sorted(counts.items())),
        "conservative_accuracy": counts.get("correct", 0) / len(rows) if rows else None,
        "definitively_graded_accuracy": counts.get("correct", 0) / definitive if definitive else None,
        "completed_count": sum(str(row.get("continuation_outcome", "")).startswith("completed") for row in rows),
        "truncated_count": sum(bool(row.get("truncated")) for row in rows),
        "completion_rate": sum(str(row.get("continuation_outcome", "")).startswith("completed") for row in rows) / len(rows) if rows else None,
        "truncation_rate": sum(bool(row.get("truncated")) for row in rows) / len(rows) if rows else None,
        "summary_validation_failure_count": sum(row.get("summary_valid") is False for row in rows),
        "summary_token_total": sum(int(row.get("summary_token_count") or 0) for row in rows),
        "summary_token_counts": sorted({int(row["summary_token_count"]) for row in rows if row.get("summary_token_count") is not None}),
        "continuation_prompt_tokens": sum(int(row.get("prompt_tokens") or 0) for row in rows),
        "continuation_completion_tokens": sum(int(row.get("completion_tokens") or 0) for row in rows),
        "inference_seconds": sum(float(row.get("elapsed_seconds") or 0.0) for row in rows),
        "verified_error_recurrence_count": sum(int(row.get("verified_error_repeated") or 0) for row in rows),
        "verified_error_recurrence_unknown_count": sum(int(row.get("verified_error_repeat_unknown") or 0) for row in rows),
        "explicit_rejected_or_historical_mention_count": sum(int(row.get("explicit_rejected_or_historical_mentions") or 0) for row in rows),
    }


def _paired(rows: list[dict[str, Any]], left: str, right: str) -> dict[str, Any]:
    indexed = {(row["problem_id"], row["seed"], row["condition"]): row for row in rows}
    pairs = []
    for problem_id, seed in sorted({(row["problem_id"], row["seed"]) for row in rows}):
        first, second = indexed.get((problem_id, seed, left)), indexed.get((problem_id, seed, right))
        if first and second:
            pairs.append((first, second))
    return {
        "left_condition": left, "right_condition": right,
        "matched_problem_seed_pair_count": len(pairs),
        "independent_problem_count": len({first["problem_id"] for first, _ in pairs}),
        "both_correct": sum(a.get("correctness") == b.get("correctness") == "correct" for a, b in pairs),
        "left_only_correct": sum(a.get("correctness") == "correct" and b.get("correctness") != "correct" for a, b in pairs),
        "right_only_correct": sum(b.get("correctness") == "correct" and a.get("correctness") != "correct" for a, b in pairs),
        "neither_correct": sum(a.get("correctness") != "correct" and b.get("correctness") != "correct" for a, b in pairs),
        "recurrence_delta_right_minus_left": [int(b.get("verified_error_repeated") or 0) - int(a.get("verified_error_repeated") or 0) for a, b in pairs],
    }


def aggregate(rows: list[dict[str, Any]], records: list[dict[str, Any]], planned: int) -> dict[str, Any]:
    conditions = {condition: _condition_metrics([row for row in rows if row["condition"] == condition]) for condition in CONDITIONS}
    grouped: dict[str, Any] = {}
    for field in ("category", "error_category", "difficulty"):
        grouped[field] = {}
        for value in sorted({str(row[field]) for row in rows}):
            subset = [row for row in rows if row[field] == value]
            grouped[field][value] = {condition: _condition_metrics([row for row in subset if row["condition"] == condition]) for condition in CONDITIONS}
    problem_level = {}
    for record in records:
        subset = [row for row in rows if row["problem_id"] == record["problem_id"]]
        problem_level[record["problem_id"]] = {condition: _condition_metrics([row for row in subset if row["condition"] == condition]) for condition in CONDITIONS}
    comparisons = {f"{left}_vs_{right}": _paired(rows, left, right) for left, right in PAIR_COMPARISONS}
    return {
        "methodology": "controlled_synthetic_reasoning_error_compression",
        "synthetic_errors_artificially_constructed": True,
        "statistical_unit": "independent_problem",
        "repeated_trials_are_not_independent_problem_observations": True,
        "independent_problem_count": len(records), "planned_continuation_trial_count": planned,
        "recorded_continuation_trial_count": len(rows), "conditions": conditions,
        "unique_summary_validation_failure_count": len({
            (row["problem_id"], row["condition"])
            for row in rows if row.get("summary_valid") is False
        }),
        "grouped_results": grouped, "problem_level_results": problem_level,
        "paired_comparisons": comparisons,
        "primary_comparison": "correction_only_vs_error_aware_compression",
    }


def main() -> None:
    args = parse_args()
    if not 1 <= args.summary_tokens <= 256:
        raise ValueError("Synthetic controlled summaries must use a maximum budget from 1 to 256 tokens")
    if args.thinking_tokens < 0 or args.thinking_tokens >= args.continuation_tokens:
        raise ValueError("Thinking tokens must be nonnegative and smaller than continuation tokens")
    if not args.continuation_seeds or len(set(args.continuation_seeds)) != len(args.continuation_seeds):
        raise ValueError("Continuation seeds must be nonempty and unique")
    selected_conditions = tuple(args.conditions)
    if len(set(selected_conditions)) != len(selected_conditions):
        raise ValueError("Conditions must be unique")
    records = load_dataset(args.dataset.resolve())
    offline_report = validate_dataset(records)
    if not offline_report["valid"]:
        raise RuntimeError(f"Frozen synthetic dataset failed offline validation: {offline_report['failures']}")
    if not args.dataset_metadata.is_file():
        raise RuntimeError("Frozen dataset metadata is missing; run build_synthetic_reasoning_errors.py --freeze --validate first")
    try:
        frozen_metadata = json.loads(args.dataset_metadata.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Frozen dataset metadata is unreadable") from exc
    if (
        frozen_metadata.get("dataset_fingerprint") != offline_report["dataset_fingerprint"]
        or frozen_metadata.get("dataset_version") != SYNTHETIC_DATASET_VERSION
        or frozen_metadata.get("valid") is not True
        or frozen_metadata.get("dataset_frozen") is not True
    ):
        raise RuntimeError("Dataset content does not match its validated frozen metadata; freeze it again before inference")
    selected = set(args.problem_id)
    if selected:
        unknown = selected - {record["problem_id"] for record in records}
        if unknown:
            raise ValueError(f"Unknown synthetic problem IDs: {sorted(unknown)}")
        records = [record for record in records if record["problem_id"] in selected]
    if args.max_problems is not None:
        if args.max_problems < 1:
            raise ValueError("--max-problems must be positive")
        records = records[: args.max_problems]
    client = LlamaCppClient(args.base_url, args.timeout)
    model_id = client.discover_model(args.model_id)
    token_report = validate_dataset(load_dataset(args.dataset.resolve()), client.count_tokens, args.summary_tokens)
    selected_ids = {record["problem_id"] for record in records}
    selected_token_failures = [row for row in token_report["failures"] if row["problem_id"] in selected_ids]
    if selected_token_failures:
        raise RuntimeError(f"Selected summaries failed model-token validation: {selected_token_failures}")
    signature = {
        "schema_version": 1, "experiment_version": EXPERIMENT_VERSION,
        "dataset_version": SYNTHETIC_DATASET_VERSION,
        "dataset_fingerprint": dataset_fingerprint(load_dataset(args.dataset.resolve())),
        "dataset_metadata": str(args.dataset_metadata.resolve()),
        "selected_problem_ids": [record["problem_id"] for record in records],
        "state_version": SYNTHETIC_STATE_VERSION, "evaluation_version": EVALUATION_VERSION,
        "repeated_error_matcher_version": REPEATED_ERROR_MATCHER_VERSION,
        "continuation_prompt_version": CONTINUATION_PROMPT_VERSION,
        "model_id": model_id, "conditions": selected_conditions,
        "summary_token_budget": args.summary_tokens, "continuation_token_budget": args.continuation_tokens,
        "thinking_token_budget": args.thinking_tokens, "continuation_seeds": args.continuation_seeds,
        "temperature": args.temperature,
    }
    run_fingerprint = fingerprint(signature)
    run_dir = args.output_root.resolve() / f"controlled_synthetic_{run_fingerprint[:12]}"
    for name in ("dataset", "summaries", "continuations"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    planned = len(records) * len(args.continuation_seeds) * len(selected_conditions)
    write_json(run_dir / "run_metadata.json", {
        **signature, "controlled_synthetic_fingerprint": run_fingerprint,
        "methodology_label": "separate_controlled_synthetic_error_compression",
        "independent_problem_count": len(records), "planned_continuation_trial_count": planned,
        "llm_summary_generation_used": False, "reference_answer_supplied_to_model": False,
        "checkpoints_artificially_constructed": True, "restart_based_continuation": True,
        "created_or_resumed_at": utc_now(),
    })
    write_json(run_dir / "dataset" / "selected_dataset.json", {
        "dataset_fingerprint": signature["dataset_fingerprint"], "records": records,
    })
    write_json(run_dir / "dataset" / "validation_report.json", {
        key: value for key, value in token_report.items() if key != "records"
    })
    all_rows: list[dict[str, Any]] = []
    detailed: list[dict[str, Any]] = []
    for record in records:
        problem_id = record["problem_id"]
        key = artifact_key(problem_id)
        evidence = synthetic_verification_outcome(record)
        summary_bundle, _ = _summary_artifacts(record, client, args.summary_tokens)
        write_json(run_dir / "summaries" / f"{key}.json", summary_bundle)
        states = build_states(record)
        problem_trials: list[dict[str, Any]] = []
        for trial_index, seed in enumerate(args.continuation_seeds, 1):
            generation = GenerationConfig(temperature=args.temperature, max_tokens=args.continuation_tokens, stream=False, seed=seed, thinking_budget_tokens=args.thinking_tokens)
            for condition in selected_conditions:
                summary = None if condition == "no_compression" else summary_bundle["conditions"][condition]
                path = run_dir / "continuations" / f"{key}_trial_{trial_index:03d}_seed_{seed}_{condition}.json"
                continuation = cached(path, run_fingerprint)
                if continuation is None:
                    if summary is not None and not summary["summary_valid"]:
                        continuation = {"stage_status": "skipped", "skip_reason": "Synthetic summary validation failed", "seed": seed}
                    else:
                        try:
                            continuation = {"stage_status": "completed", "seed": seed, **continue_from_state(client, record["problem"], states[condition], model_id, generation)}
                        except InferenceError as exc:
                            continuation = {
                                "stage_status": "api_failure", "api_error": str(exc),
                                "elapsed_seconds": exc.elapsed_seconds,
                                "raw_api_response": exc.raw_response, "seed": seed,
                            }
                    save_cached(path, run_fingerprint, continuation)
                evaluation = evaluate_continuation(continuation, record["reference_answer"])
                repeated = classify_repeated_errors([evidence], continuation.get("reasoning_content") if continuation.get("stage_status") == "completed" else None)
                row = result_row(record, trial_index, seed, condition, summary, continuation, evaluation, repeated)
                all_rows.append(row)
                problem_trials.append({**row, "continuation_artifact": str(path), "evaluation": evaluation, "repeated_error_results": repeated})
                write_jsonl(run_dir / "experiment_results.jsonl", detailed + [{"problem_id": problem_id, "trials": problem_trials}])
        detailed.append({
            "problem_id": problem_id, "problem": record["problem"], "reference_answer": record["reference_answer"],
            "reference_answer_supplied_to_model": False, "category": record["category"], "difficulty": record["difficulty"],
            "synthetic_evidence": evidence, "summary_artifact": str(run_dir / "summaries" / f"{key}.json"), "trials": problem_trials,
        })
        write_jsonl(run_dir / "experiment_results.jsonl", detailed)
    metrics = aggregate(all_rows, records, planned)
    write_json(run_dir / "metrics.json", metrics)
    fields = list(all_rows[0]) if all_rows else ["problem_id", "seed", "condition"]
    with (run_dir / "experiment_summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Controlled synthetic experiment written to: {run_dir}")


if __name__ == "__main__":
    main()
