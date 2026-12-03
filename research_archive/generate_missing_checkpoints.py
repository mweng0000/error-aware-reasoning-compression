"""Generate only missing MATH-500 reasoning checkpoints.

The controller reuses compatible valid checkpoints, performs no error detection,
summarization, or continuation, and writes a standalone resumable catalog.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from compression import CHECKPOINT_PROMPT_VERSION, generate_checkpoint
from config import GenerationConfig, PROJECT_ROOT
from dataset import read_cached_dataset
from inference import InferenceError, LlamaCppClient


CHECKPOINT_COLLECTION_VERSION = "math500_checkpoint_collection_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration-run", type=Path, required=True)
    parser.add_argument("--reuse-run", type=Path, action="append", default=[])
    parser.add_argument("--dataset-cache", type=Path, default=PROJECT_ROOT / "data" / "math500.jsonl")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results" / "checkpoints" / "math500_full",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--model-id", default=None)
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise RuntimeError(f"Expected JSON object at {path}:{line_number}")
        rows.append(value)
    return rows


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


def artifact_key(problem_id: str) -> str:
    readable = re.sub(r"[^A-Za-z0-9]+", "_", problem_id).strip("_")[-80:]
    digest = hashlib.sha256(problem_id.encode("utf-8")).hexdigest()[:10]
    return f"{readable}_{digest}"


def canonical_hash(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generation_from_dict(value: dict[str, Any] | None) -> GenerationConfig | None:
    if value is None:
        return None
    allowed = {"temperature", "max_tokens", "stream", "seed", "thinking_budget_tokens"}
    unknown = set(value) - allowed
    if unknown:
        raise RuntimeError(f"Unsupported saved generation fields: {sorted(unknown)}")
    return GenerationConfig(**value)


def source_configuration(run: Path) -> tuple[GenerationConfig, GenerationConfig | None, str]:
    metadata = load_json(run / "run_metadata.json")
    configuration = metadata.get("configuration") or {}
    primary = generation_from_dict(configuration.get("checkpoint_generation"))
    retry = generation_from_dict(configuration.get("checkpoint_retry_generation"))
    model_id = str(metadata.get("loaded_model_identifier") or "")
    if primary is None or not model_id:
        raise RuntimeError("Configuration run lacks checkpoint settings or loaded model")
    prompt_version = str((metadata.get("experiment_signature") or {}).get("prompt_versions", {}).get("checkpoint") or "")
    if prompt_version != CHECKPOINT_PROMPT_VERSION:
        raise RuntimeError(
            f"Configuration checkpoint prompt {prompt_version!r} is not {CHECKPOINT_PROMPT_VERSION!r}"
        )
    return primary, retry, model_id


def valid_reusable_checkpoints(runs: list[Path], model_id: str, primary: GenerationConfig, retry: GenerationConfig | None) -> dict[str, dict[str, Any]]:
    reusable: dict[str, dict[str, Any]] = {}
    for run in runs:
        for row in load_jsonl(run / "experiment_results.jsonl"):
            problem_id = str(row.get("problem_id") or "")
            checkpoint = row.get("checkpoint") or {}
            path = Path(str((row.get("artifact_paths") or {}).get("checkpoint") or ""))
            attempts = checkpoint.get("attempts") or []
            compatible_attempts = bool(
                attempts
                and attempts[0].get("generation_parameters") == primary.as_dict()
                and (
                    len(attempts) == 1
                    or (retry is not None and attempts[1].get("generation_parameters") == retry.as_dict())
                )
            )
            if (
                problem_id
                and problem_id not in reusable
                and row.get("model_identifier") == model_id
                and checkpoint.get("prompt_version") == CHECKPOINT_PROMPT_VERSION
                and checkpoint.get("stage_status") == "completed"
                and checkpoint.get("checkpoint_valid") is True
                and str(checkpoint.get("checkpoint_reasoning") or "").strip()
                and compatible_attempts
                and path.is_file()
            ):
                reusable[problem_id] = {
                    "checkpoint": checkpoint,
                    "checkpoint_artifact": str(path.resolve()),
                    "source_run": str(run.resolve()),
                }
    return reusable


def result_row(
    problem: dict[str, Any],
    checkpoint: dict[str, Any],
    artifact: Path,
    fingerprint: str,
    model_id: str,
    source_kind: str,
    source_container: str,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "collection_fingerprint": fingerprint,
        "problem_id": str(problem["unique_id"]),
        "problem_text": str(problem["problem"]),
        "subject": problem.get("subject"),
        "difficulty_level": problem.get("level"),
        "checkpoint_stage_status": checkpoint.get("stage_status"),
        "checkpoint_valid": checkpoint.get("checkpoint_valid") is True,
        "checkpoint_invalid_reason": checkpoint.get("invalid_reason") or checkpoint.get("api_error"),
        "checkpoint_artifact": str(artifact.resolve()),
        "source_kind": source_kind,
        "source_container": source_container,
        "model_identifier": model_id,
        "prompt_version": checkpoint.get("prompt_version"),
        "prompt_tokens": checkpoint.get("prompt_tokens"),
        "completion_tokens": checkpoint.get("completion_tokens"),
        "selected_completion_tokens": checkpoint.get("selected_completion_tokens"),
        "elapsed_seconds": checkpoint.get("elapsed_seconds"),
        "attempt_count": checkpoint.get("attempt_count"),
        "retry_used": checkpoint.get("retry_used"),
        "finish_reason": checkpoint.get("finish_reason"),
        "truncated": checkpoint.get("truncated"),
    }


def metrics(rows: list[dict[str, Any]], total: int) -> dict[str, Any]:
    generated = [row for row in rows if row.get("source_kind") == "generated_checkpoint"]
    return {
        "collection_version": CHECKPOINT_COLLECTION_VERSION,
        "dataset_problem_count": total,
        "catalog_record_count": len(rows),
        "valid_checkpoint_count": sum(row.get("checkpoint_valid") is True for row in rows),
        "invalid_checkpoint_count": sum(row.get("checkpoint_valid") is not True for row in rows),
        "reused_checkpoint_count": sum(row.get("source_kind") == "reused_stage2_checkpoint" for row in rows),
        "new_checkpoint_request_count": len(generated),
        "new_checkpoint_completion_tokens": sum(int(row.get("completion_tokens") or 0) for row in generated),
        "new_checkpoint_prompt_tokens": sum(int(row.get("prompt_tokens") or 0) for row in generated),
        "new_checkpoint_inference_seconds": sum(float(row.get("elapsed_seconds") or 0.0) for row in generated),
        "failure_problem_ids": [row["problem_id"] for row in rows if row.get("checkpoint_valid") is not True],
    }


def main() -> None:
    args = parse_args()
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    configuration_run = args.configuration_run.resolve()
    primary, retry, configured_model = source_configuration(configuration_run)
    dataset_path = args.dataset_cache.resolve()
    problems = read_cached_dataset(dataset_path)
    problem_signature = [
        {"problem_id": str(row["unique_id"]), "problem_text": str(row["problem"])}
        for row in problems
    ]
    reuse_runs = [configuration_run, *[path.resolve() for path in args.reuse_run]]
    reuse_runs = list(dict.fromkeys(reuse_runs))

    client = LlamaCppClient(args.base_url, args.timeout)
    model_id = client.discover_model(args.model_id or configured_model)
    if model_id != configured_model:
        raise RuntimeError(
            f"Loaded model {model_id!r} differs from source checkpoint model {configured_model!r}"
        )
    signature = {
        "schema_version": 1,
        "collection_version": CHECKPOINT_COLLECTION_VERSION,
        "dataset_cache": str(dataset_path),
        "dataset_content_sha256": canonical_hash(problem_signature),
        "problem_count": len(problems),
        "checkpoint_prompt_version": CHECKPOINT_PROMPT_VERSION,
        "checkpoint_generation": primary.as_dict(),
        "checkpoint_retry_generation": retry.as_dict() if retry else None,
        "model_identifier": model_id,
        "reuse_runs": [str(path) for path in reuse_runs],
    }
    collection_fingerprint = canonical_hash(signature)
    output_dir = args.output_dir.resolve()
    checkpoint_dir = output_dir / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "checkpoint_results.jsonl"
    metadata_path = output_dir / "run_metadata.json"
    saved = load_jsonl(results_path)
    if metadata_path.is_file():
        prior = load_json(metadata_path)
        if prior.get("collection_fingerprint") != collection_fingerprint:
            raise RuntimeError("Existing checkpoint collection has an incompatible fingerprint")
    if any(row.get("collection_fingerprint") != collection_fingerprint for row in saved):
        raise RuntimeError("Saved checkpoint catalog contains an incompatible fingerprint")
    by_id = {str(row["problem_id"]): row for row in saved}
    reusable = valid_reusable_checkpoints(reuse_runs, model_id, primary, retry)

    write_json(
        metadata_path,
        {
            **signature,
            "collection_fingerprint": collection_fingerprint,
            "output_directory": str(output_dir),
            "updated_at": utc_now(),
            "operation_scope": "checkpoint_generation_only",
            "error_detection_executed": False,
            "summary_generation_executed": False,
            "continuation_executed": False,
            "reference_answers_supplied_to_model": False,
        },
    )
    for problem in problems:
        problem_id = str(problem["unique_id"])
        if problem_id in by_id:
            continue
        if problem_id in reusable:
            reused = reusable[problem_id]
            row = result_row(
                problem,
                reused["checkpoint"],
                Path(reused["checkpoint_artifact"]),
                collection_fingerprint,
                model_id,
                "reused_stage2_checkpoint",
                reused["source_run"],
            )
        else:
            artifact = checkpoint_dir / f"{artifact_key(problem_id)}.json"
            if artifact.is_file():
                envelope = load_json(artifact)
                expected = {
                    "collection_fingerprint": collection_fingerprint,
                    "problem_id": problem_id,
                    "model_identifier": model_id,
                }
                if any(envelope.get(key) != value for key, value in expected.items()):
                    raise RuntimeError(f"Incompatible orphan checkpoint artifact: {artifact}")
                checkpoint = envelope.get("payload")
                if not isinstance(checkpoint, dict):
                    raise RuntimeError(f"Orphan checkpoint artifact has no payload: {artifact}")
            else:
                try:
                    checkpoint = {
                        "stage_status": "completed",
                        **generate_checkpoint(
                            client,
                            str(problem["problem"]),
                            model_id,
                            primary,
                            retry,
                        ),
                    }
                except InferenceError as exc:
                    checkpoint = {
                        "stage_status": "api_failure",
                        "api_error": str(exc),
                        "elapsed_seconds": exc.elapsed_seconds,
                        "raw_response": exc.raw_response,
                        "checkpoint_valid": False,
                        "prompt_version": CHECKPOINT_PROMPT_VERSION,
                        "generation_parameters": primary.as_dict(),
                        "model_identifier": model_id,
                    }
                write_json(
                    artifact,
                    {
                        "schema_version": 1,
                        "artifact_type": "reasoning_checkpoint",
                        "collection_fingerprint": collection_fingerprint,
                        "problem_id": problem_id,
                        "model_identifier": model_id,
                        "saved_at": utc_now(),
                        "payload": checkpoint,
                    },
                )
            row = result_row(
                problem,
                checkpoint,
                artifact,
                collection_fingerprint,
                model_id,
                "generated_checkpoint",
                str(output_dir),
            )
        by_id[problem_id] = row
        ordered = [by_id[str(item["unique_id"])] for item in problems if str(item["unique_id"]) in by_id]
        write_jsonl(results_path, ordered)
        write_json(output_dir / "metrics.json", metrics(ordered, len(problems)))

    final_rows = [by_id[str(item["unique_id"])] for item in problems if str(item["unique_id"]) in by_id]
    write_jsonl(results_path, final_rows)
    write_json(output_dir / "metrics.json", metrics(final_rows, len(problems)))
    print(f"Checkpoint-only collection written to: {output_dir}")


if __name__ == "__main__":
    main()
