"""Run Phase 6 controlled compression under 128/256-token context pressure."""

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
from context_pressure_reasoning_errors import (
    CHECKPOINT_FACT_IDS, CONDITIONS, COMPRESSED_CONDITIONS, DATASET_VERSION, DEFAULT_BUDGETS,
    FACT_POLICY_VERSION, STATE_VERSION,
    dataset_fingerprint, error_outcomes, load_dataset, validate_dataset,
)
from error_detection import REPEATED_ERROR_MATCHER_VERSION, classify_repeated_errors
from evaluation import EVALUATION_VERSION
from inference import InferenceError, LlamaCppClient
from run_compression import evaluate_continuation


EXPERIMENT_VERSION = "context_pressure_compression_v4_final_preflight"


def planned_trial_count(problem_count: int, seed_count: int, budget_count: int) -> int:
    """One shared control plus three compressed requests per budget."""
    return problem_count * seed_count * (1 + budget_count * len(COMPRESSED_CONDITIONS))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors.jsonl")
    parser.add_argument("--dataset-metadata", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors_metadata.json")
    parser.add_argument("--preflight-metadata", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors_metadata_preflight.json")
    parser.add_argument("--problem-id", action="append", default=[])
    parser.add_argument("--max-problems", type=int, default=None)
    parser.add_argument("--summary-budgets", type=int, nargs="+", default=list(DEFAULT_BUDGETS))
    parser.add_argument("--continuation-seeds", type=int, nargs="+", default=[42, 43, 44])
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument("--thinking-tokens", type=int, default=2048)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "results" / "compression" / "context_pressure")
    return parser.parse_args()


def fingerprint(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def artifact_key(problem_id: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in problem_id).strip("_")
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


def load_cache(path: Path, run_fingerprint: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    payload = envelope.get("payload")
    if envelope.get("context_pressure_fingerprint") != run_fingerprint or not isinstance(payload, dict):
        return None
    return payload


def save_cache(path: Path, run_fingerprint: str, payload: dict[str, Any]) -> None:
    write_json(path, {"context_pressure_fingerprint": run_fingerprint, "payload": payload})


def _mention_counts(repeated: list[dict[str, Any]]) -> tuple[int, int, int]:
    adopted = rejected = ambiguous = 0
    for result in repeated:
        for mention in result.get("match_evidence") or []:
            if mention.get("intent") == "adopted" and not mention.get("historical_reference"):
                adopted += 1
            elif mention.get("intent") == "rejected" or mention.get("historical_reference"):
                rejected += 1
            else:
                ambiguous += 1
    return adopted, rejected, ambiguous


def make_row(
    record: dict[str, Any], seed: int, condition: str, budget: int | None,
    summary: dict[str, Any] | None, continuation: dict[str, Any],
    evaluation: dict[str, Any], recurrence: list[dict[str, Any]], checkpoint_tokens: int | None,
) -> dict[str, Any]:
    statuses = Counter(str(item.get("repeated_error_status") or "unknown") for item in recurrence)
    adopted, historical, ambiguous = _mention_counts(recurrence)
    total_facts = len(CHECKPOINT_FACT_IDS.get(str(record["problem_id"]), ())) or len(record["facts"])
    retained = total_facts if summary is None else int(summary.get("retained_valid_fact_count") or 0)
    omitted = 0 if summary is None else int(summary.get("omitted_valid_fact_count") or 0)
    return {
        "problem_id": record["problem_id"], "category": record["category"], "difficulty": record["difficulty"],
        "seed": seed, "condition": condition, "summary_budget": budget,
        "summary_valid": None if summary is None else bool(summary.get("summary_valid")),
        "summary_token_count": checkpoint_tokens if summary is None else summary.get("summary_token_count"),
        "original_checkpoint_token_count": checkpoint_tokens,
        "compression_ratio": (summary.get("summary_token_count") / checkpoint_tokens) if summary and checkpoint_tokens else (1.0 if checkpoint_tokens else None),
        "retained_valid_fact_count": retained, "omitted_valid_fact_count": omitted,
        "retained_valid_fact_proportion": (
            retained / total_facts if summary is None and total_facts
            else summary.get("retained_valid_fact_proportion") if summary else None
        ),
        "retained_error_information_token_cost": None if summary is None else summary.get("retained_error_information_token_cost"),
        "valid_fact_displacement_count": None if summary is None else summary.get("valid_fact_displacement_count"),
        "valid_facts_displaced_vs_correction_only": None if summary is None else summary.get("valid_facts_displaced_vs_correction_only"),
        "continuation_status": continuation.get("stage_status"),
        "continuation_outcome": evaluation.get("continuation_outcome"),
        "correctness": evaluation.get("correctness"), "extracted_answer": evaluation.get("extracted_answer"),
        "truncated": bool(continuation.get("truncated")), "finish_reason": continuation.get("finish_reason"),
        "prompt_tokens": continuation.get("prompt_tokens"), "completion_tokens": continuation.get("completion_tokens"),
        "total_tokens": continuation.get("total_tokens"), "elapsed_seconds": continuation.get("elapsed_seconds"),
        "verified_error_repeated": statuses.get("repeated", 0),
        "verified_error_not_repeated": statuses.get("not_repeated", 0),
        "verified_error_repeat_unknown": statuses.get("unknown", 0),
        "adopted_false_error_mentions": adopted,
        "historical_or_rejected_error_mentions": historical,
        "ambiguous_error_mentions": ambiguous,
    }


def _cell_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    correctness = Counter(str(row.get("correctness") or "unknown") for row in rows)
    definitive = correctness.get("correct", 0) + correctness.get("incorrect", 0)
    def average(field: str) -> float | None:
        values = [float(row[field]) for row in rows if row.get(field) is not None]
        return sum(values) / len(values) if values else None
    return {
        "trial_count": len(rows), "independent_problem_count": len({row["problem_id"] for row in rows}),
        "correctness_counts": dict(sorted(correctness.items())),
        "conservative_accuracy": correctness.get("correct", 0) / len(rows) if rows else None,
        "definitively_graded_accuracy": correctness.get("correct", 0) / definitive if definitive else None,
        "completed_count": sum(str(row.get("continuation_outcome", "")).startswith("completed") for row in rows),
        "truncated_count": sum(bool(row.get("truncated")) for row in rows),
        "summary_validation_failure_count": sum(row.get("summary_valid") is False for row in rows),
        "verified_error_recurrence_count": sum(int(row.get("verified_error_repeated") or 0) for row in rows),
        "unknown_recurrence_count": sum(int(row.get("verified_error_repeat_unknown") or 0) for row in rows),
        "historical_or_rejected_mention_count": sum(int(row.get("historical_or_rejected_error_mentions") or 0) for row in rows),
        "average_checkpoint_tokens": average("original_checkpoint_token_count"),
        "average_summary_tokens": average("summary_token_count"), "average_compression_ratio": average("compression_ratio"),
        "average_retained_fact_proportion": average("retained_valid_fact_proportion"),
        "omitted_valid_fact_total": sum(int(row.get("omitted_valid_fact_count") or 0) for row in rows),
        "valid_fact_displacement_total": sum(int(row.get("valid_fact_displacement_count") or 0) for row in rows),
        "average_valid_fact_displacement": average("valid_fact_displacement_count"),
        "error_information_token_total": sum(int(row.get("retained_error_information_token_cost") or 0) for row in rows),
        "prompt_token_total": sum(int(row.get("prompt_tokens") or 0) for row in rows),
        "completion_token_total": sum(int(row.get("completion_tokens") or 0) for row in rows),
        "total_token_usage": sum(int(row.get("total_tokens") or 0) for row in rows),
        "inference_seconds": sum(float(row.get("elapsed_seconds") or 0) for row in rows),
    }


def paired_comparison(rows: list[dict[str, Any]], left: str, right: str, budget: int) -> dict[str, Any]:
    indexed: dict[tuple[str, int, str, int | None], dict[str, Any]] = {
        (row["problem_id"], int(row["seed"]), row["condition"], row["summary_budget"]): row for row in rows
    }
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    keys = sorted({(row["problem_id"], int(row["seed"])) for row in rows})
    for problem_id, seed in keys:
        left_budget = None if left == "no_compression" else budget
        right_budget = None if right == "no_compression" else budget
        a = indexed.get((problem_id, seed, left, left_budget))
        b = indexed.get((problem_id, seed, right, right_budget))
        if a and b:
            pairs.append((a, b))
    by_problem: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for pair in pairs:
        by_problem[pair[0]["problem_id"]].append(pair)
    problem_deltas = {
        pid: {
            "accuracy_delta_right_minus_left": sum(b.get("correctness") == "correct" for a, b in values) / len(values) - sum(a.get("correctness") == "correct" for a, b in values) / len(values),
            "recurrence_delta_right_minus_left": sum(int(b.get("verified_error_repeated") or 0) - int(a.get("verified_error_repeated") or 0) for a, b in values) / len(values),
            "completion_tokens_delta_right_minus_left": sum(int(b.get("completion_tokens") or 0) - int(a.get("completion_tokens") or 0) for a, b in values) / len(values),
            "retained_fact_proportion_delta_right_minus_left": sum(float(b.get("retained_valid_fact_proportion") or 0) - float(a.get("retained_valid_fact_proportion") or 0) for a, b in values) / len(values),
        }
        for pid, values in by_problem.items()
    }
    return {
        "left": left, "right": right, "summary_budget": budget,
        "matched_problem_seed_pairs": len(pairs), "independent_problem_count": len(by_problem),
        "repeated_seeds_are_not_independent": True,
        "left_only_correct": sum(a.get("correctness") == "correct" and b.get("correctness") != "correct" for a, b in pairs),
        "right_only_correct": sum(b.get("correctness") == "correct" and a.get("correctness") != "correct" for a, b in pairs),
        "mean_completion_tokens_delta_right_minus_left": sum(int(b.get("completion_tokens") or 0) - int(a.get("completion_tokens") or 0) for a, b in pairs) / len(pairs) if pairs else None,
        "mean_retained_fact_proportion_delta_right_minus_left": sum(float(b.get("retained_valid_fact_proportion") or 0) - float(a.get("retained_valid_fact_proportion") or 0) for a, b in pairs) / len(pairs) if pairs else None,
        "problem_level_deltas": problem_deltas,
    }


def budget_comparison(rows: list[dict[str, Any]], condition: str, low: int, high: int) -> dict[str, Any]:
    indexed = {(r["problem_id"], r["seed"], r["condition"], r["summary_budget"]): r for r in rows}
    pairs = []
    for pid, seed in sorted({(r["problem_id"], r["seed"]) for r in rows}):
        a = indexed.get((pid, seed, condition, low)); b = indexed.get((pid, seed, condition, high))
        if a and b:
            pairs.append((a, b))
    return {
        "condition": condition, "low_budget": low, "high_budget": high,
        "matched_problem_seed_pairs": len(pairs), "independent_problem_count": len({a["problem_id"] for a, _ in pairs}),
        "low_only_correct": sum(a.get("correctness") == "correct" and b.get("correctness") != "correct" for a, b in pairs),
        "high_only_correct": sum(b.get("correctness") == "correct" and a.get("correctness") != "correct" for a, b in pairs),
    }


def aggregate(rows: list[dict[str, Any]], records: list[dict[str, Any]], budgets: tuple[int, ...], planned: int) -> dict[str, Any]:
    cells: dict[str, Any] = {"no_compression_shared": _cell_metrics([r for r in rows if r["condition"] == "no_compression"])}
    for budget in budgets:
        for condition in COMPRESSED_CONDITIONS:
            cells[f"{condition}_{budget}"] = _cell_metrics([r for r in rows if r["condition"] == condition and r["summary_budget"] == budget])
    comparisons = {}
    for budget in budgets:
        for left, right in (("correction_only", "error_aware_compression"), ("standard_compression", "error_aware_compression"), ("standard_compression", "correction_only"), ("no_compression", "standard_compression"), ("no_compression", "correction_only"), ("no_compression", "error_aware_compression")):
            comparisons[f"{left}_vs_{right}_{budget}"] = paired_comparison(rows, left, right, budget)
    if len(budgets) == 2:
        for condition in COMPRESSED_CONDITIONS:
            comparisons[f"{condition}_{budgets[0]}_vs_{budgets[1]}"] = budget_comparison(rows, condition, budgets[0], budgets[1])
    grouped = {}
    for field in ("category", "difficulty"):
        grouped[field] = {}
        for value in sorted({str(r[field]) for r in rows}):
            subset = [r for r in rows if str(r[field]) == value]
            grouped[field][value] = {
                "no_compression_shared": _cell_metrics([r for r in subset if r["condition"] == "no_compression"]),
                **{f"{c}_{b}": _cell_metrics([r for r in subset if r["condition"] == c and r["summary_budget"] == b]) for b in budgets for c in COMPRESSED_CONDITIONS},
            }
    return {
        "methodology": "phase6_controlled_context_budget_pressure", "statistical_unit": "independent_problem",
        "repeated_seeds_are_not_independent_observations": True, "no_compression_reused_across_budget_comparisons": True,
        "independent_problem_count": len(records), "planned_unique_continuation_trials": planned,
        "recorded_unique_continuation_trials": len(rows), "summary_budgets": list(budgets),
        "cells": cells, "paired_comparisons": comparisons,
        "primary_comparisons": [f"correction_only_vs_error_aware_compression_{b}" for b in budgets],
        "grouped_results": grouped,
        "problem_level_results": {
            record["problem_id"]: {
                "no_compression_shared": _cell_metrics([r for r in rows if r["problem_id"] == record["problem_id"] and r["condition"] == "no_compression"]),
                **{
                    f"{condition}_{budget}": _cell_metrics([
                        r for r in rows
                        if r["problem_id"] == record["problem_id"]
                        and r["condition"] == condition
                        and r["summary_budget"] == budget
                    ])
                    for budget in budgets for condition in COMPRESSED_CONDITIONS
                },
            }
            for record in records
        },
    }


def _require_frozen(
    path: Path, preflight_path: Path, report: dict[str, Any], budgets: tuple[int, ...],
    expected_model_id: str | None = None,
) -> None:
    for candidate, kind in ((path, "offline freeze"), (preflight_path, "tokenizer preflight")):
        if not candidate.is_file():
            raise RuntimeError(f"Missing {kind} metadata: {candidate}")
        data = json.loads(candidate.read_text(encoding="utf-8"))
        if data.get("dataset_fingerprint") != report["dataset_fingerprint"] or data.get("valid") is not True:
            raise RuntimeError(f"{kind} metadata does not match the dataset")
        if kind == "offline freeze" and data.get("dataset_frozen") is not True:
            raise RuntimeError("Dataset has not been frozen")
        if kind == "tokenizer preflight" and (data.get("tokenizer_preflight_completed") is not True or tuple(data.get("summary_budgets", [])) != budgets):
            raise RuntimeError("Tokenizer preflight is missing or used different budgets")
        # Legacy 4B preflight metadata predates model recording and remains
        # reproducible. New model-comparison preflights record and enforce it.
        if kind == "tokenizer preflight" and data.get("model_id") is not None and data.get("model_id") != expected_model_id:
            raise RuntimeError(
                f"Tokenizer preflight model {data.get('model_id')!r} does not match loaded model {expected_model_id!r}"
            )


def main() -> None:
    args = parse_args()
    budgets = tuple(sorted(set(args.summary_budgets)))
    if budgets != DEFAULT_BUDGETS:
        raise ValueError(f"Phase 6 requires the preregistered budgets {DEFAULT_BUDGETS}")
    if len(set(args.continuation_seeds)) != len(args.continuation_seeds) or not args.continuation_seeds:
        raise ValueError("Continuation seeds must be nonempty and unique")
    if args.thinking_tokens < 0 or args.thinking_tokens >= args.continuation_tokens:
        raise ValueError("Thinking budget must be nonnegative and smaller than continuation budget")
    all_records = load_dataset(args.dataset.resolve())
    offline = validate_dataset(all_records)
    if not offline["valid"]:
        raise RuntimeError(f"Offline dataset validation failed: {offline['failures']}")
    records = all_records
    selected = set(args.problem_id)
    if selected:
        unknown = selected - {r["problem_id"] for r in records}
        if unknown:
            raise ValueError(f"Unknown problem IDs: {sorted(unknown)}")
        records = [r for r in records if r["problem_id"] in selected]
    if args.max_problems is not None:
        if args.max_problems < 1:
            raise ValueError("--max-problems must be positive")
        records = records[:args.max_problems]
    client = LlamaCppClient(args.base_url, args.timeout)
    model_id = client.discover_model(args.model_id)
    _require_frozen(args.dataset_metadata, args.preflight_metadata, offline, budgets, model_id)
    measured_report = validate_dataset(all_records, client.count_tokens, budgets)
    selected_ids = {r["problem_id"] for r in records}
    selected_failures = [f for f in measured_report["failures"] if f["problem_id"] in selected_ids or f["problem_id"] == "<dataset>"]
    if selected_failures:
        raise RuntimeError(f"Selected records failed tokenizer validation: {selected_failures}")
    signature = {
        "schema_version": 1, "experiment_version": EXPERIMENT_VERSION,
        "dataset_version": DATASET_VERSION, "dataset_fingerprint": dataset_fingerprint(all_records),
        "fact_policy_version": FACT_POLICY_VERSION, "state_version": STATE_VERSION,
        "selected_problem_ids": [r["problem_id"] for r in records], "conditions": CONDITIONS,
        "summary_budgets": budgets, "continuation_seeds": args.continuation_seeds,
        "continuation_tokens": args.continuation_tokens, "thinking_tokens": args.thinking_tokens,
        "temperature": args.temperature, "model_id": model_id,
        "continuation_prompt_version": CONTINUATION_PROMPT_VERSION,
        "evaluation_version": EVALUATION_VERSION, "repeated_error_matcher_version": REPEATED_ERROR_MATCHER_VERSION,
    }
    run_fingerprint = fingerprint(signature)
    run_dir = args.output_root.resolve() / f"context_pressure_{run_fingerprint[:12]}"
    for name in ("dataset", "summaries", "continuations"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    planned = planned_trial_count(len(records), len(args.continuation_seeds), len(budgets))
    write_json(run_dir / "run_metadata.json", {
        **signature, "context_pressure_fingerprint": run_fingerprint,
        "planned_unique_continuation_trials": planned,
        "expected_full_run_trial_count": 420 if len(records) == 20 and len(args.continuation_seeds) == 3 else None,
        "no_compression_generated_once_per_problem_seed": True,
        "restart_based_continuation": True, "llm_generated_summaries": False,
        "reference_answers_supplied_to_model": False, "created_or_resumed_at": datetime.now(timezone.utc).isoformat(),
    })
    write_json(run_dir / "dataset" / "selected_dataset.json", {"dataset_fingerprint": signature["dataset_fingerprint"], "records": records})
    write_json(run_dir / "dataset" / "validation_report.json", {
        key: value for key, value in measured_report.items() if key != "records"
    })
    rows: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    measured_states = {row["problem_id"]: row["measured_states"] for row in measured_report["records"]}
    generation = lambda seed: GenerationConfig(temperature=args.temperature, max_tokens=args.continuation_tokens, stream=False, seed=seed, thinking_budget_tokens=args.thinking_tokens)
    for record in records:
        key = artifact_key(record["problem_id"])
        state_bundle = measured_states[record["problem_id"]]
        write_json(run_dir / "summaries" / f"{key}.json", state_bundle)
        evidence = error_outcomes(record)
        problem_trials = []
        for seed in args.continuation_seeds:
            trial_specs: list[tuple[str, int | None, str, dict[str, Any] | None]] = [
                ("no_compression", None, state_bundle["checkpoint"], None)
            ]
            for budget in budgets:
                for condition in COMPRESSED_CONDITIONS:
                    summary = state_bundle["summaries"][str(budget)][condition]
                    trial_specs.append((condition, budget, summary["summary_text"], summary))
            for condition, budget, state, summary in trial_specs:
                budget_label = "shared" if budget is None else str(budget)
                path = run_dir / "continuations" / f"{key}_seed_{seed}_{budget_label}_{condition}.json"
                continuation = load_cache(path, run_fingerprint)
                if continuation is None:
                    if summary is not None and not summary["summary_valid"]:
                        continuation = {"stage_status": "skipped", "skip_reason": "summary_validation_failure", "seed": seed}
                    else:
                        try:
                            continuation = {"stage_status": "completed", "seed": seed, **continue_from_state(client, record["problem"], state, model_id, generation(seed))}
                        except InferenceError as exc:
                            continuation = {"stage_status": "api_failure", "api_error": str(exc), "elapsed_seconds": exc.elapsed_seconds, "raw_api_response": exc.raw_response, "seed": seed}
                    save_cache(path, run_fingerprint, continuation)
                evaluation = evaluate_continuation(continuation, record["reference_answer"])
                recurrence = classify_repeated_errors(evidence, continuation.get("reasoning_content") if continuation.get("stage_status") == "completed" else None)
                row = make_row(record, seed, condition, budget, summary, continuation, evaluation, recurrence, state_bundle["checkpoint_token_count"])
                rows.append(row)
                problem_trials.append({**row, "continuation_artifact": str(path), "evaluation": evaluation, "recurrence": recurrence})
                write_jsonl(run_dir / "experiment_results.jsonl", details + [{"problem_id": record["problem_id"], "trials": problem_trials}])
        details.append({
            "problem_id": record["problem_id"], "problem": record["problem"], "reference_answer": record["reference_answer"],
            "reference_answer_supplied_to_model": False, "category": record["category"], "difficulty": record["difficulty"],
            "verified_synthetic_errors": evidence, "summary_artifact": str(run_dir / "summaries" / f"{key}.json"), "trials": problem_trials,
        })
        write_jsonl(run_dir / "experiment_results.jsonl", details)
    metrics = aggregate(rows, records, budgets, planned)
    write_json(run_dir / "metrics.json", metrics)
    fields = list(rows[0]) if rows else ["problem_id", "seed", "condition", "summary_budget"]
    with (run_dir / "experiment_summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    print(f"Phase 6 results written to: {run_dir}")


if __name__ == "__main__":
    main()
