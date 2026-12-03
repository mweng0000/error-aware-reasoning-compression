"""Run deterministic extractive compression on natural MATH-500 checkpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any

from compression import CONTINUATION_PROMPT_VERSION, continue_from_state
from config import GenerationConfig, PROJECT_ROOT
from dataset import load_or_download_dataset, read_cached_dataset
from evaluation import EVALUATION_VERSION, evaluate_answer
from extractive_natural_compression import (
    ERROR_WEIGHT, EXTRACTIVE_VERSION, RANKING_VERSION, SEGMENTATION_VERSION,
    checkpoint_eligibility, construct_extractive_summary, fingerprint,
)
from inference import InferenceError
from natural_reasoning_compression import NATURAL_CHECKPOINT_PROMPT_VERSION, generate_natural_checkpoint
from run_natural_reasoning_compression import (
    BudgetedClient, RequestLimitExceeded, artifact_key, cache_get, cache_put,
    load_json, prior_payload, select_records, utc_now, write_json,
)


EXPERIMENT_VERSION = "extractive_natural_compression_v6_complete_spans"
DEFAULT_MODEL = r"<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("development", "evaluation"), default="development")
    parser.add_argument("--num-problems", type=int, default=None)
    parser.add_argument("--selection-seed", type=int, default=7301)
    parser.add_argument("--checkpoint-tokens", type=int, default=1024)
    parser.add_argument("--checkpoint-minimum-tokens", type=int, default=128)
    parser.add_argument("--summary-budgets", type=int, nargs="+", default=[128, 256])
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument("--thinking-tokens", type=int, default=2048)
    parser.add_argument("--continuation-seeds", type=int, nargs="+", default=None)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--error-weight", type=float, default=ERROR_WEIGHT)
    parser.add_argument("--offline-only", action="store_true")
    parser.add_argument("--pilot-count", type=int, default=None)
    parser.add_argument("--checkpoint-source-run", type=Path, default=None)
    parser.add_argument("--request-limit", type=int, default=None)
    parser.add_argument("--model-id", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--dataset-cache", type=Path, default=PROJECT_ROOT / "data" / "math500.jsonl")
    parser.add_argument("--output-root", type=Path,
                        default=PROJECT_ROOT / "results" / "compression" / "extractive_natural_final")
    return parser.parse_args()


def _source_payload(source_run: Path | None, problem_id: str) -> tuple[dict[str, Any] | None, Path | None]:
    if source_run is None:
        return None, None
    path = source_run.resolve() / "checkpoints" / f"{artifact_key(problem_id)}.json"
    return prior_payload(path), path


def main() -> int:
    args = parse_args()
    if any(value < 1 for value in args.summary_budgets):
        raise ValueError("Summary budgets must be positive")
    count = args.num_problems or (10 if args.phase == "development" else 30)
    seeds = args.continuation_seeds or ([42] if args.phase == "development" else [42, 43])
    request_limit = args.request_limit
    if request_limit is None and args.phase == "development":
        request_limit = 40
    records = (read_cached_dataset(args.dataset_cache.resolve()) if args.dataset_cache.exists()
               else load_or_download_dataset("HuggingFaceH4/MATH-500", "test", args.dataset_cache.resolve()))
    root = args.output_root.resolve()
    manifests = root / "manifests"
    dev_manifest = manifests / "development_selection.json"
    excluded: set[str] = set()
    if args.phase == "evaluation":
        prior = load_json(dev_manifest)
        if not prior:
            raise RuntimeError("Development selection must be frozen before evaluation")
        excluded = {str(item) for item in prior.get("selected_problem_ids", [])}
    selection_path = manifests / f"{args.phase}_selection.json"
    selected = select_records(records, args.phase, count, args.selection_seed, selection_path, excluded)
    selected = selected[:args.pilot_count] if args.pilot_count else selected

    client = BudgetedClient(args.base_url, args.timeout, request_limit)
    model_id = client.discover_model(args.model_id)
    checkpoint_generation = GenerationConfig(
        temperature=args.temperature, max_tokens=args.checkpoint_tokens,
        thinking_budget_tokens=args.checkpoint_tokens,
    )
    continuation_template = {"temperature": args.temperature,
                             "max_tokens": args.continuation_tokens,
                             "thinking_budget_tokens": args.thinking_tokens}
    source_hashes: dict[str, str] = {}
    for record in selected:
        payload, _ = _source_payload(args.checkpoint_source_run, str(record["unique_id"]))
        if payload and isinstance(payload.get("checkpoint_reasoning"), str):
            source_hashes[str(record["unique_id"])] = hashlib.sha256(
                payload["checkpoint_reasoning"].encode()).hexdigest()
    signature = {
        "experiment_version": EXPERIMENT_VERSION, "phase": args.phase,
        "selection_fingerprint": load_json(selection_path)["selection_fingerprint"],
        "selected_ids": [str(row["unique_id"]) for row in selected],
        "model_id": model_id, "checkpoint_generation": checkpoint_generation.as_dict(),
        "summary_budgets": sorted(set(args.summary_budgets)), "error_weight": args.error_weight,
        "continuation": continuation_template, "seeds": seeds,
        "versions": {"extractive": EXTRACTIVE_VERSION, "segmentation": SEGMENTATION_VERSION,
                     "ranking": RANKING_VERSION, "checkpoint": NATURAL_CHECKPOINT_PROMPT_VERSION,
                     "continuation": CONTINUATION_PROMPT_VERSION, "evaluation": EVALUATION_VERSION},
        "source_checkpoint_hashes": source_hashes,
    }
    run_fingerprint = fingerprint(signature)
    run_dir = root / args.phase / f"run_{run_fingerprint[:12]}"
    client.attach_request_ledger(run_dir / "request_ledger.json")
    checkpoint_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    trial_rows: list[dict[str, Any]] = []
    try:
        for record in selected:
            problem_id = str(record["unique_id"])
            key = artifact_key(problem_id)
            cp_sig = fingerprint({"model": model_id, "problem": record["problem"],
                                  "generation": checkpoint_generation.as_dict(),
                                  "prompt": NATURAL_CHECKPOINT_PROMPT_VERSION})
            cp_path = run_dir / "checkpoints" / f"{key}.json"
            checkpoint = cache_get(cp_path, cp_sig)
            if checkpoint is None:
                source, source_path = _source_payload(args.checkpoint_source_run, problem_id)
                if source and isinstance(source.get("checkpoint_reasoning"), str):
                    checkpoint = dict(source)
                    checkpoint["reused_from_prior_run"] = str(source_path)
                elif args.offline_only:
                    checkpoint = {"checkpoint_valid": False, "eligibility_violations": ["missing_offline_checkpoint"]}
                else:
                    try:
                        checkpoint = generate_natural_checkpoint(
                            client, str(record["problem"]), model_id, checkpoint_generation,
                            args.checkpoint_minimum_tokens)
                    except InferenceError as exc:
                        checkpoint = {"checkpoint_valid": False,
                                      "eligibility_violations": ["api_failure"], "api_error": str(exc)}
                cache_put(cp_path, cp_sig, checkpoint)
            state = str(checkpoint.get("checkpoint_reasoning", ""))
            eligibility = checkpoint_eligibility(state)
            checkpoint_tokens = client.count_tokens(state)
            cp_row = {"problem_id": problem_id, "level": record.get("level"),
                      "subject": record.get("subject"), **checkpoint,
                      "extractive_eligibility": eligibility,
                      "measured_checkpoint_tokens": checkpoint_tokens.token_count}
            checkpoint_rows.append(cp_row)
            if not eligibility["eligible"]:
                continue
            summaries: dict[tuple[str, int], dict[str, Any]] = {}
            for budget in sorted(set(args.summary_budgets)):
                for policy in ("standard", "error_aware"):
                    summary = construct_extractive_summary(
                        client, str(record["problem"]), state, policy, budget, args.error_weight)
                    summary["problem_id"] = problem_id
                    if checkpoint_tokens.available and checkpoint_tokens.token_count:
                        summary["compression_ratio"] = summary["summary_token_count"] / checkpoint_tokens.token_count
                    summaries[(policy, budget)] = summary
                    summary_rows.append(summary)
                    summary_path = run_dir / "summaries" / f"{key}_{policy}_{budget}.json"
                    write_json(summary_path, summary)
            if args.offline_only:
                continue
            conditions: list[tuple[str, int | None, str]] = [("no_compression", None, state)]
            for budget in sorted(set(args.summary_budgets)):
                conditions.append(("standard_compression", budget,
                                   str(summaries[("standard", budget)]["summary_text"])))
                if args.phase == "evaluation":
                    conditions.append(("error_aware_compression", budget,
                                       str(summaries[("error_aware", budget)]["summary_text"])))
            for seed in seeds:
                for condition, budget, continuation_state in conditions:
                    summary = None if budget is None else summaries[(
                        "standard" if condition == "standard_compression" else "error_aware", budget)]
                    if summary is not None and not summary["valid"]:
                        trial_rows.append({"problem_id": problem_id, "condition": condition,
                                           "summary_budget": budget, "seed": seed,
                                           "status": "invalid_summary", "correctness": "unknown"})
                        continue
                    generation = GenerationConfig(seed=seed, **continuation_template)
                    cont_sig = fingerprint({"model": model_id, "problem": record["problem"],
                                            "state": continuation_state, "condition": condition,
                                            "budget": budget, "generation": generation.as_dict(),
                                            "prompt": CONTINUATION_PROMPT_VERSION,
                                            "evaluation": EVALUATION_VERSION})
                    suffix = "shared" if budget is None else str(budget)
                    cont_path = run_dir / "continuations" / f"{key}_{condition}_{suffix}_seed_{seed}.json"
                    continuation = cache_get(cont_path, cont_sig)
                    if continuation is None and condition == "no_compression" and args.checkpoint_source_run:
                        source_path = (args.checkpoint_source_run.resolve() / "continuations" /
                                       f"{key}_seed_{seed}_no_compression.json")
                        source = prior_payload(source_path)
                        if source and source.get("model_identifier") == model_id:
                            continuation = dict(source)
                            continuation["reused_from_prior_run"] = str(source_path)
                            cache_put(cont_path, cont_sig, continuation)
                    if continuation is None:
                        try:
                            continuation = continue_from_state(client, str(record["problem"]),
                                                               continuation_state, model_id, generation)
                            continuation["status"] = "completed"
                        except InferenceError as exc:
                            continuation = {"status": "api_failure", "api_error": str(exc),
                                            "final_content": "", "truncated": False}
                        cache_put(cont_path, cont_sig, continuation)
                    evaluation = evaluate_answer(str(continuation.get("final_content", "")),
                                                 str(record["answer"]),
                                                 bool(continuation.get("truncated"))).as_dict()
                    trial_rows.append({
                        "problem_id": problem_id, "level": record.get("level"),
                        "subject": record.get("subject"), "condition": condition,
                        "summary_budget": budget, "seed": seed,
                        "status": continuation.get("status", "completed"), **evaluation,
                        "truncated": continuation.get("truncated"),
                        "prompt_tokens": continuation.get("prompt_tokens"),
                        "completion_tokens": continuation.get("completion_tokens"),
                        "elapsed_seconds": continuation.get("elapsed_seconds"),
                    })
    except RequestLimitExceeded as exc:
        print(str(exc))

    by_policy_budget: dict[str, Any] = {}
    for policy in ("standard", "error_aware"):
        for budget in sorted(set(args.summary_budgets)):
            rows = [r for r in summary_rows if r["policy"] == policy and r["budget"] == budget]
            key = f"{policy}_{budget}"
            by_policy_budget[key] = {
                "count": len(rows), "valid": sum(bool(r["valid"]) for r in rows),
                "mean_tokens": mean([r["summary_token_count"] for r in rows]) if rows else None,
                "mean_compression_ratio": mean([r["compression_ratio"] for r in rows]) if rows else None,
                "mean_error_retention": mean([
                    r["error_spans_retained"] / r["error_spans_total"]
                    for r in rows if r["error_spans_total"]]) if any(r["error_spans_total"] for r in rows) else None,
                "mean_progress_retention_proxy": mean([
                    r["correct_progress_retention_proxy"] for r in rows
                    if r["correct_progress_retention_proxy"] is not None]) if rows else None,
            }
    condition_metrics: dict[str, Any] = {}
    for condition in {str(r["condition"]) for r in trial_rows}:
        for budget in {r.get("summary_budget") for r in trial_rows if r["condition"] == condition}:
            rows = [r for r in trial_rows if r["condition"] == condition and r.get("summary_budget") == budget]
            counts = Counter(str(r.get("correctness", "unknown")) for r in rows)
            condition_metrics[f"{condition}_{budget or 'shared'}"] = {
                "trials": len(rows), **dict(counts),
                "end_to_end_accuracy": counts["correct"] / len(rows) if rows else None,
                "truncation_rate": sum(bool(r.get("truncated")) for r in rows) / len(rows) if rows else None,
            }
    differing = []
    grouped = {(r["problem_id"], r["budget"], r["policy"]): r for r in summary_rows}
    for cp in checkpoint_rows:
        for budget in sorted(set(args.summary_budgets)):
            standard = grouped.get((cp["problem_id"], budget, "standard"))
            aware = grouped.get((cp["problem_id"], budget, "error_aware"))
            if standard and aware:
                differing.append({"problem_id": cp["problem_id"], "budget": budget,
                                  "different": standard["selected_span_ids"] != aware["selected_span_ids"],
                                  "standard_spans": standard["selected_span_ids"],
                                  "error_aware_spans": aware["selected_span_ids"]})
    metrics = {
        "experiment_version": EXPERIMENT_VERSION, "fingerprint": run_fingerprint,
        "phase": args.phase, "model_id": model_id, "selected_problems": len(selected),
        "eligible_checkpoints": sum(r["extractive_eligibility"]["eligible"] for r in checkpoint_rows),
        "exclusion_reasons": dict(Counter(reason for r in checkpoint_rows
                                           for reason in r["extractive_eligibility"]["violations"])),
        "summaries": by_policy_budget, "treatment_separation": differing,
        "different_summary_pairs": sum(r["different"] for r in differing),
        "condition_metrics": condition_metrics,
        "chat_requests_this_invocation": client.chat_request_count,
        "chat_requests_cumulative": client.prior_chat_request_count + client.chat_request_count,
        "request_limit": request_limit, "generated_at": utc_now(),
    }
    write_json(run_dir / "run_metadata.json", {"signature": signature, "fingerprint": run_fingerprint})
    write_json(run_dir / "checkpoint_audit.json", checkpoint_rows)
    write_json(run_dir / "summary_audit.json", summary_rows)
    write_json(run_dir / "trial_results.json", trial_rows)
    write_json(run_dir / "metrics.json", metrics)
    print(json.dumps({"run_dir": str(run_dir), **metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
