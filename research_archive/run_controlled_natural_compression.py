"""Run the separate controlled natural-error compression methodology.

Unlike ``run_natural_error_case_study.py``, this controller performs no LLM
summarization.  All compressed conditions share one deterministically constructed
base and differ only by their verified treatment information.
"""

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
from controlled_natural_compression import (
    CONTROLLED_SUMMARY_VERSION,
    NUMERIC_DISCOVERY_VERSION,
    build_controlled_summaries,
)
from error_detection import (
    REPEATED_ERROR_MATCHER_VERSION,
    VERIFICATION_VERSION,
    classify_repeated_errors,
    verify_error_candidates,
)
from dataset import read_cached_dataset
from evaluation import EVALUATION_VERSION, evaluate_answer
from inference import InferenceError, LlamaCppClient
from run_compression import evaluate_continuation
from run_natural_error_case_study import load_and_reverify_pair, load_source_record
from summary_validation import SUMMARY_VALIDATION_VERSION


CONTROLLED_EXPERIMENT_VERSION = "controlled_natural_compression_v2_manifest_checkpoints"
CONDITIONS = (
    "no_compression",
    "standard_compression",
    "correction_only",
    "error_aware_compression",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, default=None)
    parser.add_argument("--dataset-cache", type=Path, default=PROJECT_ROOT / "data" / "math500.jsonl")
    evidence = parser.add_mutually_exclusive_group(required=True)
    evidence.add_argument("--manifest", type=Path)
    evidence.add_argument("--verification-dir", type=Path)
    parser.add_argument("--problem-id", action="append", default=[])
    parser.add_argument("--candidate-id", default="E3")
    parser.add_argument("--summary-tokens", type=int, default=256)
    parser.add_argument("--continuation-tokens", type=int, default=8192)
    parser.add_argument("--continuation-thinking-tokens", type=int, default=2048)
    parser.add_argument("--continuation-seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "results" / "compression" / "controlled_natural",
    )
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    temporary.replace(path)


def fingerprint(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def artifact_key(problem_id: str) -> str:
    safe = "".join(character if character.isalnum() else "_" for character in problem_id).strip("_")
    return f"{safe}_{hashlib.sha256(problem_id.encode()).hexdigest()[:10]}"


def load_manifest_evidence(path: Path, selected: set[str]) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    manifest = read_json(path)
    if not isinstance(manifest, dict):
        raise RuntimeError("Controlled natural-error manifest must be a JSON object")
    if manifest.get("discovery_version") != NUMERIC_DISCOVERY_VERSION:
        raise RuntimeError("Natural-error manifest discovery version is incompatible")
    if manifest.get("verification_version") != VERIFICATION_VERSION:
        raise RuntimeError("Natural-error manifest verification version is incompatible")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in manifest.get("eligible_errors") or []:
        problem_id = str(row.get("problem_id") or "")
        if not problem_id or (selected and problem_id not in selected):
            continue
        outcome = row.get("verification_outcome")
        if not isinstance(outcome, dict) or outcome.get("verification_status") != "verified":
            continue
        grouped[problem_id].append(dict(outcome))
    if not grouped:
        raise RuntimeError("No eligible verified errors match the requested problems")
    return manifest, dict(grouped)


def reverify_outcome(outcome: dict[str, Any], checkpoint: str) -> dict[str, Any]:
    candidate = {
        "candidate_error_id": str(outcome.get("candidate_error_id") or ""),
        "source_excerpt": str(outcome.get("source_excerpt") or outcome.get("relevant_reasoning_excerpt") or ""),
        "incorrect_equation": str(outcome.get("incorrect_equation") or outcome.get("claimed_incorrect_step") or ""),
        "correct_equation": str(outcome.get("validated_correction") or outcome.get("correct_equation") or ""),
        "explanation": "Reverification for controlled natural-error compression.",
        "error_type": str(outcome.get("error_type_code") or "arithmetic"),
    }
    report = verify_error_candidates([candidate], checkpoint)
    rows = report.get("outcomes") or []
    if len(rows) != 1 or rows[0].get("verification_status") != "verified":
        raise RuntimeError(f"Evidence no longer verifies: {candidate['candidate_error_id']}")
    current = dict(rows[0])
    derivation = str((current.get("verification_details") or {}).get("derivation_source") or "")
    if derivation:
        current["incorrect_equation"] = derivation
        current["claimed_incorrect_step"] = derivation
    return current


def load_evidence(args: argparse.Namespace) -> tuple[Path | None, dict[str, list[dict[str, Any]]], str, dict[str, Any] | None]:
    selected = set(args.problem_id)
    if args.manifest:
        manifest, grouped = load_manifest_evidence(args.manifest.resolve(), selected)
        source_run = args.source_run.resolve() if args.source_run else None
        return source_run, grouped, str(args.manifest.resolve()), manifest

    if args.source_run is None:
        raise ValueError("--source-run is required with --verification-dir")
    if len(selected) > 1:
        raise ValueError("Saved verification-pair mode supports one --problem-id")
    problem_id = next(iter(selected), "test/number_theory/598.json")
    source_run = args.source_run.resolve()
    source = load_source_record(source_run, problem_id)
    _, outcome = load_and_reverify_pair(
        args.verification_dir.resolve(),
        problem_id,
        args.candidate_id,
        str(source["checkpoint"]["checkpoint_reasoning"]),
    )
    return source_run, {problem_id: [outcome]}, str(args.verification_dir.resolve()), None


def load_manifest_source(
    problem_id: str,
    manifest: dict[str, Any],
    dataset_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    sources = manifest.get("problem_sources") or {}
    spec = sources.get(problem_id) if isinstance(sources, dict) else None
    if not isinstance(spec, dict):
        raise RuntimeError(f"Manifest has no checkpoint source for {problem_id}")
    checkpoint_path = Path(str(spec.get("source_checkpoint") or ""))
    if not checkpoint_path.is_file():
        raise RuntimeError(f"Manifest checkpoint is missing: {checkpoint_path}")
    envelope = read_json(checkpoint_path)
    checkpoint = envelope.get("payload") if isinstance(envelope, dict) else None
    if not isinstance(checkpoint, dict):
        raise RuntimeError(f"Manifest checkpoint has no payload: {checkpoint_path}")
    reasoning = str(checkpoint.get("checkpoint_reasoning") or "")
    if checkpoint.get("checkpoint_valid") is not True or not reasoning:
        raise RuntimeError(f"Manifest checkpoint is not valid: {checkpoint_path}")
    if hashlib.sha256(reasoning.encode("utf-8")).hexdigest() != str(spec.get("checkpoint_sha256") or ""):
        raise RuntimeError(f"Manifest checkpoint hash mismatch: {checkpoint_path}")
    dataset_record = dataset_by_id.get(problem_id)
    if dataset_record is None:
        raise RuntimeError(f"Problem {problem_id} is absent from the local dataset cache")
    problem_text = str(spec.get("problem_text") or "")
    if problem_text != str(dataset_record.get("problem") or ""):
        raise RuntimeError(f"Manifest problem text differs from the dataset cache: {problem_id}")
    return {
        "problem_id": problem_id,
        "problem_text": problem_text,
        "reference_answer": str(dataset_record.get("answer") or ""),
        "model_identifier": str(spec.get("model_identifier") or envelope.get("model_identifier") or checkpoint.get("model_identifier") or ""),
        "checkpoint": checkpoint,
        "_source_results_path": str(spec.get("source_container") or ""),
        "_source_checkpoint_path": str(checkpoint_path.resolve()),
    }


def cached(path: Path, run_fingerprint: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    envelope = read_json(path)
    if envelope.get("controlled_experiment_fingerprint") != run_fingerprint:
        raise RuntimeError(f"Incompatible cached controlled artifact: {path}")
    payload = envelope.get("payload")
    return payload if isinstance(payload, dict) else None


def save_cached(path: Path, run_fingerprint: str, payload: dict[str, Any]) -> None:
    write_json(
        path,
        {
            "schema_version": 1,
            "controlled_experiment_fingerprint": run_fingerprint,
            "saved_at": utc_now(),
            "payload": payload,
        },
    )


def correction_matches_reference(outcomes: list[dict[str, Any]], reference: str) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    for outcome in outcomes:
        correction = str(outcome.get("validated_correction") or "")
        rhs = correction.rsplit("=", maxsplit=1)[-1].strip().strip("$.")
        grade = evaluate_answer(f"\\boxed{{{rhs}}}", reference).as_dict()
        flags.append(
            {
                "candidate_error_id": outcome.get("candidate_error_id"),
                "correction_rhs": rhs,
                "correction_rhs_matches_reference_answer": grade["correctness"] == "correct",
                "posthoc_evaluation": grade,
                "reference_answer_used_in_summary_construction": False,
            }
        )
    return flags


def row_for(
    problem_id: str,
    trial: int,
    seed: int,
    condition: str,
    summary: dict[str, Any] | None,
    continuation: dict[str, Any],
    evaluation: dict[str, Any],
    repeated: list[dict[str, Any]],
) -> dict[str, Any]:
    repeat_counts = Counter(str(item.get("repeated_error_status") or "unknown") for item in repeated)
    return {
        "problem_id": problem_id,
        "trial_index": trial,
        "seed": seed,
        "condition": condition,
        "summary_valid": None if summary is None else summary.get("summary_valid"),
        "summary_token_count": None if summary is None else summary.get("summary_token_count"),
        "continuation_status": continuation.get("stage_status"),
        "continuation_outcome": evaluation.get("continuation_outcome"),
        "correctness": evaluation.get("correctness"),
        "extracted_answer": evaluation.get("extracted_answer"),
        "truncated": bool(continuation.get("truncated")),
        "finish_reason": continuation.get("finish_reason"),
        "prompt_tokens": continuation.get("prompt_tokens"),
        "completion_tokens": continuation.get("completion_tokens"),
        "elapsed_seconds": continuation.get("elapsed_seconds"),
        "verified_error_count": len(repeated),
        "repeated_count": repeat_counts.get("repeated", 0),
        "not_repeated_count": repeat_counts.get("not_repeated", 0),
        "repeat_unknown_count": repeat_counts.get("unknown", 0),
    }


def aggregate(rows: list[dict[str, Any]], eligible_problem_count: int, summary_failures: int) -> dict[str, Any]:
    conditions: dict[str, Any] = {}
    for condition in CONDITIONS:
        subset = [row for row in rows if row["condition"] == condition]
        counts = Counter(str(row.get("correctness") or "unknown") for row in subset)
        definitive = counts.get("correct", 0) + counts.get("incorrect", 0)
        conditions[condition] = {
            "trial_count": len(subset),
            "independent_problem_count": len({row["problem_id"] for row in subset}),
            "correctness_counts": dict(sorted(counts.items())),
            "conservative_accuracy": counts.get("correct", 0) / len(subset) if subset else None,
            "definitively_graded_accuracy": counts.get("correct", 0) / definitive if definitive else None,
            "completed_count": sum(str(row.get("continuation_outcome", "")).startswith("completed") for row in subset),
            "truncated_count": sum(bool(row.get("truncated")) for row in subset),
            "completion_rate": (
                sum(str(row.get("continuation_outcome", "")).startswith("completed") for row in subset) / len(subset)
                if subset else None
            ),
            "truncation_rate": (
                sum(bool(row.get("truncated")) for row in subset) / len(subset)
                if subset else None
            ),
            "continuation_completion_tokens": sum(int(row.get("completion_tokens") or 0) for row in subset),
            "verified_error_recurrence_count": sum(int(row.get("repeated_count") or 0) for row in subset),
            "verified_error_recurrence_unknown_count": sum(int(row.get("repeat_unknown_count") or 0) for row in subset),
            "summary_token_counts": sorted({int(row["summary_token_count"]) for row in subset if row.get("summary_token_count") is not None}),
        }
    paired = {"both_correct": 0, "error_aware_only_correct": 0, "correction_only_only_correct": 0, "neither_correct": 0}
    by_pair = {(row["problem_id"], row["seed"], row["condition"]): row for row in rows}
    keys = sorted({(row["problem_id"], row["seed"]) for row in rows})
    recurrence_delta: list[int] = []
    for problem_id, seed in keys:
        aware = by_pair.get((problem_id, seed, "error_aware_compression"))
        correction = by_pair.get((problem_id, seed, "correction_only"))
        if not aware or not correction:
            continue
        aware_correct = aware.get("correctness") == "correct"
        correction_correct = correction.get("correctness") == "correct"
        if aware_correct and correction_correct:
            paired["both_correct"] += 1
        elif aware_correct:
            paired["error_aware_only_correct"] += 1
        elif correction_correct:
            paired["correction_only_only_correct"] += 1
        else:
            paired["neither_correct"] += 1
        recurrence_delta.append(int(aware.get("repeated_count") or 0) - int(correction.get("repeated_count") or 0))
    problem_level: list[dict[str, Any]] = []
    for problem_id in sorted({row["problem_id"] for row in rows}):
        aware_rows = [row for row in rows if row["problem_id"] == problem_id and row["condition"] == "error_aware_compression"]
        correction_rows = [row for row in rows if row["problem_id"] == problem_id and row["condition"] == "correction_only"]
        if not aware_rows or not correction_rows:
            continue
        problem_level.append(
            {
                "problem_id": problem_id,
                "trial_count_per_condition": min(len(aware_rows), len(correction_rows)),
                "error_aware_correct_rate": sum(row.get("correctness") == "correct" for row in aware_rows) / len(aware_rows),
                "correction_only_correct_rate": sum(row.get("correctness") == "correct" for row in correction_rows) / len(correction_rows),
                "error_aware_recurrence_count": sum(int(row.get("repeated_count") or 0) for row in aware_rows),
                "correction_only_recurrence_count": sum(int(row.get("repeated_count") or 0) for row in correction_rows),
            }
        )
    return {
        "methodology": "controlled_natural_error_compression",
        "statistical_significance_claimed": False,
        "unique_eligible_problem_count": eligible_problem_count,
        "repeated_trials_are_not_independent_problem_observations": True,
        "summary_validation_failure_count": summary_failures,
        "conditions": conditions,
        "paired_error_aware_vs_correction_only": {
            **paired,
            "matched_problem_seed_pair_count": sum(paired.values()),
            "independent_problem_count": len(problem_level),
            "problem_level_descriptive_results": problem_level,
            "error_recurrence_delta_error_aware_minus_correction_only": recurrence_delta,
        },
    }


def main() -> None:
    args = parse_args()
    if args.summary_tokens != 256:
        raise ValueError("Controlled methodology requires the fixed 256-token summary budget")
    if args.continuation_tokens < 1 or args.continuation_thinking_tokens < 0:
        raise ValueError("Continuation budgets must be nonnegative and leave generation capacity")
    if args.continuation_thinking_tokens >= args.continuation_tokens:
        raise ValueError("Thinking budget must be smaller than the total continuation budget")
    if not args.continuation_seeds or len(set(args.continuation_seeds)) != len(args.continuation_seeds):
        raise ValueError("Continuation seeds must be present and unique")

    source_run, evidence_by_problem, evidence_source, manifest = load_evidence(args)
    if manifest is not None:
        dataset = read_cached_dataset(args.dataset_cache.resolve())
        dataset_by_id = {str(row["unique_id"]): row for row in dataset}
        sources = {
            problem_id: load_manifest_source(problem_id, manifest, dataset_by_id)
            for problem_id in evidence_by_problem
        }
    else:
        if source_run is None:
            raise RuntimeError("No source run is available")
        sources = {
            problem_id: load_source_record(source_run, problem_id)
            for problem_id in evidence_by_problem
        }
    client = LlamaCppClient(args.base_url, args.timeout)
    source_models = {str(source.get("model_identifier") or "") for source in sources.values()}
    source_models.discard("")
    if len(source_models) > 1 and not args.model_id:
        raise RuntimeError("Source checkpoints used different models; pass --model-id explicitly")
    model_id = client.discover_model(args.model_id or (next(iter(source_models)) if source_models else None))

    reverified: dict[str, list[dict[str, Any]]] = {}
    for problem_id, outcomes in evidence_by_problem.items():
        checkpoint = str(sources[problem_id]["checkpoint"]["checkpoint_reasoning"])
        reverified[problem_id] = [reverify_outcome(outcome, checkpoint) for outcome in outcomes]

    signature = {
        "schema_version": 1,
        "experiment_version": CONTROLLED_EXPERIMENT_VERSION,
        "controlled_summary_version": CONTROLLED_SUMMARY_VERSION,
        "verification_version": VERIFICATION_VERSION,
        "summary_validation_version": SUMMARY_VALIDATION_VERSION,
        "evaluation_version": EVALUATION_VERSION,
        "repeated_error_matcher_version": REPEATED_ERROR_MATCHER_VERSION,
        "continuation_prompt_version": CONTINUATION_PROMPT_VERSION,
        "source_run": str(source_run) if source_run else None,
        "dataset_cache_for_evaluation": str(args.dataset_cache.resolve()) if manifest is not None else None,
        "evidence_source": evidence_source,
        "checkpoint_hashes": {problem_id: fingerprint(str(source["checkpoint"]["checkpoint_reasoning"])) for problem_id, source in sources.items()},
        "evidence": reverified,
        "model_id": model_id,
        "summary_token_budget": args.summary_tokens,
        "continuation_token_budget": args.continuation_tokens,
        "continuation_thinking_budget": args.continuation_thinking_tokens,
        "continuation_seeds": args.continuation_seeds,
        "temperature": args.temperature,
        "conditions": CONDITIONS,
    }
    run_fingerprint = fingerprint(signature)
    run_dir = args.output_root.resolve() / f"controlled_{run_fingerprint[:12]}"
    for name in ("evidence", "summaries", "continuations"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    write_json(
        run_dir / "run_metadata.json",
        {
            **signature,
            "controlled_experiment_fingerprint": run_fingerprint,
            "methodology_label": "separate_controlled_natural_error_compression",
            "checkpoint_regenerated": False,
            "llm_summary_generation_used": False,
            "reference_answer_supplied_to_model": False,
            "restart_based_continuation": True,
            "created_or_resumed_at": utc_now(),
        },
    )

    all_rows: list[dict[str, Any]] = []
    detailed: list[dict[str, Any]] = []
    summary_failures = 0
    for problem_id, source in sources.items():
        key = artifact_key(problem_id)
        checkpoint = str(source["checkpoint"]["checkpoint_reasoning"])
        outcomes = reverified[problem_id]
        built = build_controlled_summaries(checkpoint, outcomes, client.count_tokens, args.summary_tokens)
        summaries = built.artifacts
        if not built.valid:
            summary_failures += (
                sum(not bool(row.get("summary_valid")) for row in summaries.values())
                if summaries
                else 3
            )
        write_json(
            run_dir / "summaries" / f"{key}.json",
            {
                "problem_id": problem_id,
                "construction_valid": built.valid,
                "failure_reason": built.failure_reason,
                "shared_base_summary": built.shared_base,
                "shared_base_facts": built.shared_base_facts,
                "conditions": summaries,
            },
        )
        write_json(
            run_dir / "evidence" / f"{key}.json",
            {
                "problem_id": problem_id,
                "source_checkpoint": source["_source_checkpoint_path"],
                "checkpoint_sha256": fingerprint(checkpoint),
                "verified_errors": outcomes,
                "correction_final_answer_flags": correction_matches_reference(outcomes, str(source.get("reference_answer") or "")),
                "manual_audit_used_as_verification": False,
            },
        )
        states: dict[str, str | None] = {"no_compression": checkpoint}
        for condition in CONDITIONS[1:]:
            artifact = summaries.get(condition)
            states[condition] = str(artifact["summary_text"]) if artifact and artifact.get("summary_valid") else None

        problem_trials: list[dict[str, Any]] = []
        for trial, seed in enumerate(args.continuation_seeds, 1):
            generation = GenerationConfig(
                temperature=args.temperature,
                max_tokens=args.continuation_tokens,
                stream=False,
                seed=seed,
                thinking_budget_tokens=args.continuation_thinking_tokens,
            )
            for condition in CONDITIONS:
                path = run_dir / "continuations" / f"{key}_trial_{trial:03d}_seed_{seed}_{condition}.json"
                continuation = cached(path, run_fingerprint)
                if continuation is None:
                    state = states[condition]
                    if state is None:
                        continuation = {"stage_status": "skipped", "skip_reason": "Controlled summary validation failed", "seed": seed}
                    else:
                        try:
                            continuation = {
                                "stage_status": "completed",
                                "seed": seed,
                                **continue_from_state(client, str(source["problem_text"]), state, model_id, generation),
                            }
                        except InferenceError as exc:
                            continuation = {"stage_status": "api_failure", "api_error": str(exc), "elapsed_seconds": exc.elapsed_seconds, "seed": seed}
                    save_cached(path, run_fingerprint, continuation)
                evaluation = evaluate_continuation(continuation, str(source.get("reference_answer") or ""))
                repeated = classify_repeated_errors(outcomes, continuation.get("reasoning_content") if continuation.get("stage_status") == "completed" else None)
                summary = None if condition == "no_compression" else summaries.get(condition)
                row = row_for(problem_id, trial, seed, condition, summary, continuation, evaluation, repeated)
                all_rows.append(row)
                problem_trials.append({**row, "continuation_artifact": str(path), "evaluation": evaluation, "repeated_error_results": repeated})
                write_jsonl(run_dir / "experiment_results.jsonl", detailed + [{"problem_id": problem_id, "trials": problem_trials}])
        detailed.append(
            {
                "problem_id": problem_id,
                "problem_text": source["problem_text"],
                "reference_answer": source.get("reference_answer"),
                "reference_answer_supplied_to_model": False,
                "verified_errors": outcomes,
                "summary_artifact": str(run_dir / "summaries" / f"{key}.json"),
                "trials": problem_trials,
            }
        )
        write_jsonl(run_dir / "experiment_results.jsonl", detailed)

    metrics = aggregate(all_rows, len(sources), summary_failures)
    write_json(run_dir / "metrics.json", metrics)
    fields = list(all_rows[0]) if all_rows else ["problem_id", "seed", "condition"]
    with (run_dir / "experiment_summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Controlled natural-error experiment written to: {run_dir}")


if __name__ == "__main__":
    main()
