"""Run the final natural-reasoning compression experiment on MATH-500."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

from compression import CONTINUATION_PROMPT_VERSION, continue_from_state
from config import GenerationConfig, PROJECT_ROOT
from dataset import load_or_download_dataset, read_cached_dataset
from evaluation import EVALUATION_VERSION, evaluate_answer
from inference import InferenceError, LlamaCppClient
from natural_reasoning_compression import (
    NATURAL_CHECKPOINT_PROMPT_VERSION,
    NATURAL_ELIGIBILITY_VERSION,
    NATURAL_ERROR_AWARE_PROMPT_VERSION,
    NATURAL_STANDARD_PROMPT_VERSION,
    NATURAL_SUMMARY_VALIDATION_VERSION,
    checkpoint_error_history_signals,
    generate_natural_checkpoint,
    generate_natural_summary,
    stable_fingerprint,
    treatment_separation,
)


EXPERIMENT_VERSION = "two_model_natural_reasoning_v1"
DEFAULT_MODEL = r"<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf"
DEFAULT_SUMMARY_MODEL = r"<LOCAL_USER>\models\Qwen3.5-4B-Q4_K_M.gguf"
CONDITIONS = ("no_compression", "standard_compression", "error_aware_compression")


class RequestLimitExceeded(RuntimeError):
    pass


class BudgetedClient(LlamaCppClient):
    def __init__(self, base_url: str, timeout_seconds: float, request_limit: int | None) -> None:
        super().__init__(base_url, timeout_seconds)
        self.request_limit = request_limit
        self.chat_request_count = 0
        self.prior_chat_request_count = 0
        self.request_ledger_path: Path | None = None

    def attach_request_ledger(self, path: Path) -> None:
        self.request_ledger_path = path
        existing = load_json(path)
        self.prior_chat_request_count = int(existing.get("chat_requests", 0)) if existing else 0

    def remaining_requests(self) -> int | None:
        if self.request_limit is None:
            return None
        return self.request_limit - self.prior_chat_request_count - self.chat_request_count

    def chat(self, *args: Any, **kwargs: Any):  # type: ignore[override]
        cumulative = self.prior_chat_request_count + self.chat_request_count
        if self.request_limit is not None and cumulative >= self.request_limit:
            raise RequestLimitExceeded(
                f"Cumulative chat request limit {self.request_limit} reached"
            )
        self.chat_request_count += 1
        if self.request_ledger_path is not None:
            write_json(self.request_ledger_path, {
                "chat_requests": self.prior_chat_request_count + self.chat_request_count,
                "updated_at": utc_now(),
            })
        return super().chat(*args, **kwargs)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("development", "evaluation"), default="development")
    parser.add_argument("--num-problems", type=int, default=None)
    parser.add_argument("--selection-seed", type=int, default=7301)
    parser.add_argument("--checkpoint-tokens", type=int, default=1024)
    parser.add_argument("--checkpoint-minimum-tokens", type=int, default=128)
    parser.add_argument("--summary-tokens", type=int, default=128)
    parser.add_argument("--summary-generation-tokens", type=int, default=256)
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument("--thinking-tokens", type=int, default=2048)
    parser.add_argument("--continuation-seeds", type=int, nargs="+", default=None)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--error-aware-summary-subset", type=int, default=3)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument(
        "--pilot-count", type=int, default=None,
        help="Process only the first N frozen selections; does not change the experiment fingerprint",
    )
    parser.add_argument(
        "--checkpoint-source-run", type=Path, default=None,
        help="Reuse immutable checkpoints (and compatible no-compression continuations) from a prior development run",
    )
    parser.add_argument("--request-limit", type=int, default=None)
    parser.add_argument("--model-id", default=None,
                        help="Legacy alias that sets all three stage models")
    parser.add_argument("--checkpoint-model-id", default=DEFAULT_MODEL)
    parser.add_argument("--summary-model-id", default=DEFAULT_SUMMARY_MODEL)
    parser.add_argument("--continuation-model-id", default=DEFAULT_MODEL)
    parser.add_argument(
        "--execution-stage", choices=("all", "checkpoints", "summaries", "continuations"),
        default="all", help="Run one model-specific batch or all stages with one loaded model",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--dataset-cache", type=Path, default=PROJECT_ROOT / "data" / "math500.jsonl")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "results" / "compression" / "two_model_natural_final",
    )
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def artifact_key(problem_id: str) -> str:
    readable = "".join(c if c.isalnum() else "_" for c in problem_id).strip("_")[-70:]
    return f"{readable}_{hashlib.sha256(problem_id.encode()).hexdigest()[:10]}"


def challenging_pool(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [record for record in records if int(record.get("level", 0)) in {4, 5}]


def select_records(
    records: list[dict[str, Any]], phase: str, count: int, seed: int, manifest_path: Path,
    excluded_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    excluded_ids = excluded_ids or set()
    by_id = {str(row["unique_id"]): row for row in records}
    existing = load_json(manifest_path)
    if existing:
        expected = {"phase": phase, "selection_seed": seed, "requested_problem_count": count}
        if any(existing.get(key) != value for key, value in expected.items()):
            raise RuntimeError(f"Selection manifest conflicts with current settings: {manifest_path}")
        ids = existing.get("selected_problem_ids")
        if not isinstance(ids, list) or any(str(item) not in by_id for item in ids):
            raise RuntimeError(f"Invalid selection manifest: {manifest_path}")
        return [by_id[str(item)] for item in ids]
    pool = [row for row in challenging_pool(records) if str(row["unique_id"]) not in excluded_ids]
    if count > len(pool):
        raise ValueError(f"Requested {count} problems from a pool of {len(pool)}")
    rng = random.Random(seed)
    selected = rng.sample(pool, count)
    manifest = {
        "schema_version": 1,
        "phase": phase,
        "selection_seed": seed,
        "selection_rule": "MATH-500 levels 4-5, random.sample without replacement",
        "requested_problem_count": count,
        "selected_problem_ids": [str(row["unique_id"]) for row in selected],
        "excluded_development_ids": sorted(excluded_ids),
        "created_at": utc_now(),
    }
    manifest["selection_fingerprint"] = stable_fingerprint(manifest)
    write_json(manifest_path, manifest)
    return selected


def cache_get(path: Path, fingerprint: str) -> dict[str, Any] | None:
    envelope = load_json(path)
    if not envelope or envelope.get("fingerprint") != fingerprint:
        return None
    payload = envelope.get("payload")
    return payload if isinstance(payload, dict) else None


def cache_put(path: Path, fingerprint: str, payload: dict[str, Any]) -> None:
    write_json(path, {"fingerprint": fingerprint, "saved_at": utc_now(), "payload": payload})


def prior_payload(path: Path) -> dict[str, Any] | None:
    envelope = load_json(path)
    if not envelope:
        return None
    payload = envelope.get("payload")
    return payload if isinstance(payload, dict) else None


def main() -> int:
    args = parse_args()
    if args.model_id:
        args.checkpoint_model_id = args.model_id
        args.summary_model_id = args.model_id
        args.continuation_model_id = args.model_id
    if min(args.checkpoint_tokens, args.summary_tokens, args.summary_generation_tokens,
           args.continuation_tokens, args.thinking_tokens) < 1:
        raise ValueError("All token budgets must be positive")
    count = args.num_problems or (10 if args.phase == "development" else 30)
    seeds = args.continuation_seeds or ([42] if args.phase == "development" else [42, 43])
    request_limit = args.request_limit
    if request_limit is None and args.phase == "development":
        request_limit = 60
    records = (
        read_cached_dataset(args.dataset_cache.resolve())
        if args.dataset_cache.exists()
        else load_or_download_dataset("HuggingFaceH4/MATH-500", "test", args.dataset_cache.resolve())
    )
    root = args.output_root.resolve()
    manifests = root / "manifests"
    dev_manifest = manifests / "development_selection.json"
    excluded: set[str] = set()
    if args.phase == "evaluation":
        prior = load_json(dev_manifest)
        if not prior:
            raise RuntimeError("Development selection must exist before freezing evaluation selection")
        excluded = {str(item) for item in prior.get("selected_problem_ids", [])}
    selection_path = manifests / f"{args.phase}_selection.json"
    selected = select_records(records, args.phase, count, args.selection_seed, selection_path, excluded)

    client = BudgetedClient(args.base_url, args.timeout, request_limit)
    configured_models = {
        "checkpoints": args.checkpoint_model_id,
        "summaries": args.summary_model_id,
        "continuations": args.continuation_model_id,
    }
    if args.execution_stage == "all":
        if len(set(configured_models.values())) != 1:
            raise RuntimeError(
                "--execution-stage all requires one loaded model. Run checkpoints, summaries, "
                "and continuations as separate batches for a two-model experiment."
            )
        expected_live_model = args.checkpoint_model_id
    else:
        expected_live_model = configured_models[args.execution_stage]
    active_model_id = client.discover_model(expected_live_model)
    checkpoint_generation = GenerationConfig(
        temperature=args.temperature, max_tokens=args.checkpoint_tokens,
        thinking_budget_tokens=args.checkpoint_tokens,
    )
    summary_generation = GenerationConfig(
        temperature=args.temperature, max_tokens=args.summary_generation_tokens, seed=args.selection_seed,
    )
    continuation_generation_template = {
        "temperature": args.temperature, "max_tokens": args.continuation_tokens,
        "thinking_budget_tokens": args.thinking_tokens,
    }
    source_checkpoint_hashes: dict[str, str] = {}
    if args.checkpoint_source_run is not None:
        for record in selected:
            source = prior_payload(
                args.checkpoint_source_run.resolve() / "checkpoints"
                / f"{artifact_key(str(record['unique_id']))}.json"
            )
            if source and isinstance(source.get("checkpoint_reasoning"), str):
                source_checkpoint_hashes[str(record["unique_id"])] = hashlib.sha256(
                    source["checkpoint_reasoning"].encode()
                ).hexdigest()
    signature = {
        "experiment_version": EXPERIMENT_VERSION,
        "phase": args.phase,
        "selection_fingerprint": load_json(selection_path)["selection_fingerprint"],
        "checkpoint_model_id": args.checkpoint_model_id,
        "summary_model_id": args.summary_model_id,
        "continuation_model_id": args.continuation_model_id,
        "checkpoint_generation": checkpoint_generation.as_dict(),
        "summary_generation": summary_generation.as_dict(),
        "summary_budget": args.summary_tokens,
        "continuation_generation": continuation_generation_template,
        "continuation_seeds": seeds,
        "source_checkpoint_content_sha256": source_checkpoint_hashes,
        "prompt_versions": {
            "checkpoint": NATURAL_CHECKPOINT_PROMPT_VERSION,
            "standard": NATURAL_STANDARD_PROMPT_VERSION,
            "error_aware": NATURAL_ERROR_AWARE_PROMPT_VERSION,
            "continuation": CONTINUATION_PROMPT_VERSION,
        },
        "eligibility_version": NATURAL_ELIGIBILITY_VERSION,
        "summary_validation_version": NATURAL_SUMMARY_VALIDATION_VERSION,
        "evaluation_version": EVALUATION_VERSION,
    }
    fingerprint = stable_fingerprint(signature)
    run_dir = root / args.phase / f"run_{fingerprint[:12]}"
    client.attach_request_ledger(run_dir / "request_ledger.json")
    checkpoints_dir = run_dir / "checkpoints"
    summaries_dir = run_dir / "summaries"
    continuations_dir = run_dir / "continuations"
    checkpoint_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    trial_rows: list[dict[str, Any]] = []

    work_selected = selected[: args.pilot_count] if args.pilot_count is not None else selected

    try:
        for index, record in enumerate(work_selected):
            problem_id = str(record["unique_id"])
            key = artifact_key(problem_id)
            cp_signature = stable_fingerprint({
                "model": args.checkpoint_model_id, "problem": record["problem"],
                "prompt": NATURAL_CHECKPOINT_PROMPT_VERSION,
                "generation": checkpoint_generation.as_dict(),
                "minimum_tokens": args.checkpoint_minimum_tokens,
            })
            cp_path = checkpoints_dir / f"{key}.json"
            checkpoint = cache_get(cp_path, cp_signature)
            if checkpoint is None and args.checkpoint_source_run is not None:
                source_path = args.checkpoint_source_run.resolve() / "checkpoints" / f"{key}.json"
                source = prior_payload(source_path)
                if (
                    source
                    and source.get("checkpoint_valid") is True
                    and source.get("model_identifier") == args.checkpoint_model_id
                    and source.get("generation_parameters") == checkpoint_generation.as_dict()
                    and str(record["problem"]) in str(source.get("prompt", ""))
                ):
                    checkpoint = dict(source)
                    checkpoint["reused_from_prior_run"] = str(source_path)
                    checkpoint["reused_checkpoint_content_sha256"] = hashlib.sha256(
                        str(checkpoint.get("checkpoint_reasoning", "")).encode()
                    ).hexdigest()
                    cache_put(cp_path, cp_signature, checkpoint)
            if checkpoint is None and args.execution_stage in {"all", "checkpoints"}:
                try:
                    checkpoint = generate_natural_checkpoint(
                        client, record["problem"], args.checkpoint_model_id, checkpoint_generation,
                        args.checkpoint_minimum_tokens,
                    )
                except InferenceError as exc:
                    checkpoint = {"checkpoint_valid": False, "eligibility_violations": ["api_failure"],
                                  "api_error": str(exc), "elapsed_seconds": exc.elapsed_seconds}
                cache_put(cp_path, cp_signature, checkpoint)
            if checkpoint is None:
                raise RuntimeError(f"Missing checkpoint for {problem_id}; run --execution-stage checkpoints first")
            checkpoint_rows.append({"problem_id": problem_id, "level": record["level"],
                                    "subject": record["subject"], **checkpoint})
            if not checkpoint.get("checkpoint_valid"):
                continue
            state = str(checkpoint["checkpoint_reasoning"])
            policies = ["standard"]
            if args.phase == "evaluation" or index < args.error_aware_summary_subset:
                policies.append("error_aware")
            summaries: dict[str, dict[str, Any]] = {}
            for policy in policies:
                sum_signature = stable_fingerprint({
                    "model": args.summary_model_id, "problem": record["problem"],
                    "checkpoint_sha256": hashlib.sha256(state.encode()).hexdigest(),
                    "policy": policy, "generation": summary_generation.as_dict(),
                    "budget": args.summary_tokens,
                    "validation": NATURAL_SUMMARY_VALIDATION_VERSION,
                })
                sum_path = summaries_dir / f"{key}_{policy}.json"
                summary = cache_get(sum_path, sum_signature)
                if summary is None and args.execution_stage in {"all", "summaries"}:
                    # Reserve enough capacity for the policy's one permitted retry.
                    # This prevents a cap from interrupting a two-attempt artifact
                    # after its first raw response but before it can be saved.
                    remaining = client.remaining_requests()
                    if remaining is not None and remaining < 2:
                        raise RequestLimitExceeded(
                            "Fewer than two requests remain; refusing to start an unsavable summary artifact"
                        )
                    summary = generate_natural_summary(
                        client, record["problem"], state, args.summary_model_id, summary_generation,
                        policy, args.summary_tokens,
                    )
                    cache_put(sum_path, sum_signature, summary)
                if summary is None:
                    if args.execution_stage == "continuations":
                        raise RuntimeError(
                            f"Missing {policy} summary for {problem_id}; run --execution-stage summaries first"
                        )
                    continue
                summaries[policy] = summary
                summary_rows.append({"problem_id": problem_id, **summary})
            if args.prepare_only or args.execution_stage in {"checkpoints", "summaries"}:
                continue
            run_conditions = ["no_compression", "standard_compression"]
            if args.phase == "evaluation":
                run_conditions.append("error_aware_compression")
            for seed in seeds:
                for condition in run_conditions:
                    if condition == "no_compression":
                        continuation_state = state
                        state_valid = True
                    else:
                        policy = "standard" if condition == "standard_compression" else "error_aware"
                        summary = summaries.get(policy, {})
                        continuation_state = str(summary.get("summary_text", ""))
                        state_valid = summary.get("summary_valid") is True
                    if not state_valid:
                        trial_rows.append({
                            "problem_id": problem_id, "condition": condition, "seed": seed,
                            "status": "invalid_summary", "correctness": "unknown",
                        })
                        continue
                    cont_generation = GenerationConfig(seed=seed, **continuation_generation_template)
                    cont_signature = stable_fingerprint({
                        "model": args.continuation_model_id, "problem": record["problem"], "state": continuation_state,
                        "condition": condition, "generation": cont_generation.as_dict(),
                        "prompt": CONTINUATION_PROMPT_VERSION, "evaluation": EVALUATION_VERSION,
                    })
                    cont_path = continuations_dir / f"{key}_seed_{seed}_{condition}.json"
                    continuation = cache_get(cont_path, cont_signature)
                    if (
                        continuation is None
                        and condition == "no_compression"
                        and args.checkpoint_source_run is not None
                    ):
                        source_path = (
                            args.checkpoint_source_run.resolve() / "continuations"
                            / f"{key}_seed_{seed}_{condition}.json"
                        )
                        source = prior_payload(source_path)
                        if (
                            source
                            and source.get("model_identifier") == args.continuation_model_id
                            and source.get("generation_parameters") == cont_generation.as_dict()
                            and str(record["problem"]) in str(source.get("prompt", ""))
                            and continuation_state in str(source.get("prompt", ""))
                        ):
                            continuation = dict(source)
                            continuation["reused_from_prior_run"] = str(source_path)
                            cache_put(cont_path, cont_signature, continuation)
                    if continuation is None:
                        try:
                            continuation = continue_from_state(
                                client, record["problem"], continuation_state,
                                args.continuation_model_id, cont_generation
                            )
                            continuation["status"] = "completed"
                        except InferenceError as exc:
                            continuation = {"status": "api_failure", "api_error": str(exc),
                                            "elapsed_seconds": exc.elapsed_seconds,
                                            "final_content": "", "truncated": False}
                        cache_put(cont_path, cont_signature, continuation)
                    evaluation = evaluate_answer(
                        str(continuation.get("final_content", "")), str(record["answer"]),
                        bool(continuation.get("truncated")),
                    ).as_dict()
                    trial_rows.append({
                        "problem_id": problem_id, "level": record["level"], "subject": record["subject"],
                        "condition": condition, "seed": seed, "status": continuation.get("status"),
                        **evaluation, "truncated": continuation.get("truncated"),
                        "finish_reason": continuation.get("finish_reason"),
                        "prompt_tokens": continuation.get("prompt_tokens"),
                        "completion_tokens": continuation.get("completion_tokens"),
                        "elapsed_seconds": continuation.get("elapsed_seconds"),
                    })
    except RequestLimitExceeded as exc:
        print(str(exc))

    valid_checkpoints = [row for row in checkpoint_rows if row.get("checkpoint_valid")]
    summary_valid = [row for row in summary_rows if row.get("summary_valid")]
    condition_metrics: dict[str, Any] = {}
    for condition in CONDITIONS:
        rows = [row for row in trial_rows if row.get("condition") == condition]
        if not rows:
            continue
        counts = Counter(str(row.get("correctness", "unknown")) for row in rows)
        condition_metrics[condition] = {
            "assigned_trials": len(rows), "correct": counts["correct"],
            "incorrect": counts["incorrect"], "unknown": counts["unknown"],
            "end_to_end_accuracy": counts["correct"] / len(rows),
            "completion_rate": sum(row.get("status") == "completed" for row in rows) / len(rows),
            "truncation_rate": sum(bool(row.get("truncated")) for row in rows) / len(rows),
            "mean_completion_tokens": mean([row["completion_tokens"] for row in rows
                                             if isinstance(row.get("completion_tokens"), int)])
                if any(isinstance(row.get("completion_tokens"), int) for row in rows) else None,
            "total_inference_seconds": sum(float(row.get("elapsed_seconds") or 0) for row in rows),
        }
    separations: list[dict[str, Any]] = []
    by_problem_policy = {(row["problem_id"], row["policy"]): row for row in summary_rows}
    for row in valid_checkpoints:
        pair = (by_problem_policy.get((row["problem_id"], "standard")),
                by_problem_policy.get((row["problem_id"], "error_aware")))
        if all(pair):
            separations.append({"problem_id": row["problem_id"], **treatment_separation(
                str(pair[0]["summary_text"]), str(pair[1]["summary_text"]))})
    metrics = {
        "experiment_version": EXPERIMENT_VERSION, "fingerprint": fingerprint,
        "phase": args.phase, "active_model_id": active_model_id,
        "checkpoint_model_id": args.checkpoint_model_id,
        "summary_model_id": args.summary_model_id,
        "continuation_model_id": args.continuation_model_id,
        "execution_stage": args.execution_stage, "selected_problems": len(selected),
        "valid_checkpoints": len(valid_checkpoints),
        "checkpoint_exclusion_reasons": dict(Counter(reason for row in checkpoint_rows
            for reason in row.get("eligibility_violations", []))),
        "summary_attempts": len(summary_rows), "valid_summaries": len(summary_valid),
        "summary_token_counts": [row.get("summary_token_count") for row in summary_valid],
        "condition_metrics": condition_metrics, "treatment_separation": separations,
        "checkpoint_error_history_screening": [
            {"problem_id": row["problem_id"], **checkpoint_error_history_signals(
                str(row.get("checkpoint_reasoning", "")))} for row in valid_checkpoints
        ],
        "chat_requests_this_invocation": client.chat_request_count,
        "chat_requests_cumulative": client.prior_chat_request_count + client.chat_request_count,
        "request_limit": request_limit, "generated_at": utc_now(),
        "methodology_notes": {
            "restart_based": True,
            "reference_answers_used_only_for_evaluation": True,
            "error_history_screening_is_not_verification": True,
            "development_error_aware_accuracy_not_run": args.phase == "development",
        },
    }
    write_json(run_dir / "run_metadata.json", {"signature": signature, "fingerprint": fingerprint,
                                                "run_dir": str(run_dir),
                                                "active_model_id": active_model_id,
                                                "configured_models": configured_models})
    write_json(run_dir / "checkpoint_audit.json", checkpoint_rows)
    write_json(run_dir / "summary_audit.json", summary_rows)
    write_json(run_dir / "trial_results.json", trial_rows)
    write_json(run_dir / "metrics.json", metrics)
    print(json.dumps({"run_dir": str(run_dir), **metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
