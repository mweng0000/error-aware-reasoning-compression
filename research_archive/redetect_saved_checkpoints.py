"""Redetect and deterministically verify errors in saved Stage 2 checkpoints.

This diagnostic contacts the configured llama.cpp server, but never modifies the
source run. Results are incrementally saved under results/diagnostics.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from config import GenerationConfig
from error_detection import (
    ERROR_DETECTION_PROMPT_VERSION,
    VERIFICATION_VERSION,
    categorize_verification_outcome,
    identify_error_candidates,
    verify_error_candidates,
)
from inference import InferenceError, LlamaCppClient


PROJECT_ROOT = Path(__file__).resolve().parent


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument(
        "--no-auxiliary-fallback",
        action="store_true",
        help="Disable the one bounded non-thinking fallback request",
    )
    args = parser.parse_args()
    if args.max_tokens < 1:
        parser.error("--max-tokens must be positive")
    if args.temperature < 0:
        parser.error("--temperature cannot be negative")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    return args


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise RuntimeError(f"Expected an object at {path}:{line_number}")
            records.append(value)
    return records


def write_json_atomic(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def configuration_signature(
    args: argparse.Namespace,
    source_run: Path,
    model_id: str,
    generation: GenerationConfig,
) -> dict[str, Any]:
    return {
        "schema_version": 2,
        "diagnostic": "saved_checkpoint_exact_grounding_redetection_v2",
        "source_run": str(source_run),
        "model_identifier": model_id,
        "base_url": args.base_url,
        "generation": generation.as_dict(),
        "auxiliary_fallback_enabled": not args.no_auxiliary_fallback,
        "detection_prompt_version": ERROR_DETECTION_PROMPT_VERSION,
        "verification_version": VERIFICATION_VERSION,
    }


def signature_hash(signature: dict[str, Any]) -> str:
    encoded = json.dumps(signature, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:12]


def result_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in records:
        verification = record.get("verification") or {}
        for outcome in verification.get("outcomes") or []:
            rows.append(
                {
                    "problem_id": record.get("problem_id"),
                    "candidate_error_id": outcome.get("candidate_error_id"),
                    "source_excerpt": outcome.get("source_excerpt"),
                    "incorrect_equation": outcome.get("incorrect_equation"),
                    "correct_equation": outcome.get("correct_equation"),
                    "error_type": outcome.get("error_type_code")
                    or outcome.get("error_type"),
                    "verification_status": outcome.get("verification_status"),
                    "verification_method": outcome.get("verification_method"),
                    "verification_reason": outcome.get("verification_reason"),
                    "diagnostic_category": categorize_verification_outcome(outcome),
                    "self_correction_present": (
                        outcome.get("verification_details") or {}
                    ).get("self_correction_present"),
                }
            )
    return rows


def count_by(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    return dict(sorted(Counter(str(row.get(key) or "missing") for row in rows).items()))


def rates_by_error_type(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    rates: dict[str, dict[str, Any]] = {}
    for error_type in sorted({str(row.get("error_type") or "missing") for row in rows}):
        subset = [
            row for row in rows if str(row.get("error_type") or "missing") == error_type
        ]
        verified = sum(
            row.get("verification_status") == "verified" for row in subset
        )
        rates[error_type] = {
            "candidate_count": len(subset),
            "verified_count": verified,
            "verification_rate": verified / len(subset) if subset else None,
            "status_counts": count_by(subset, "verification_status"),
        }
    return rates


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    rows = result_rows(records)
    succeeded = sum(
        (record.get("detection") or {}).get("detection_succeeded") is True
        for record in records
    )
    failure_categories = Counter()
    grounding_warning_count = 0
    truncated_attempt_count = 0
    for record in records:
        detection = record.get("detection") or {}
        if detection.get("detection_succeeded") is not True:
            failure_categories[
                str(detection.get("detection_failure_category") or "uncategorized")
            ] += 1
        grounding_warning_count += len(detection.get("grounding_warnings") or [])
        attempts = ((detection.get("auxiliary_inference") or {}).get("attempts") or [])
        truncated_attempt_count += sum(
            bool((attempt.get("inference") or {}).get("truncated"))
            for attempt in attempts
        )
    return {
        "schema_version": 2,
        "generated_at": utc_now(),
        "processed_problem_count": len(records),
        "detection_success_count": succeeded,
        "detection_failure_count": len(records) - succeeded,
        "detection_failure_category_counts": dict(sorted(failure_categories.items())),
        "grounding_warning_count": grounding_warning_count,
        "truncated_attempt_count": truncated_attempt_count,
        "candidate_count": len(rows),
        "verification_status_counts": count_by(rows, "verification_status"),
        "diagnostic_category_counts": count_by(rows, "diagnostic_category"),
        "error_type_counts": count_by(rows, "error_type"),
        "verification_rates_by_error_type": rates_by_error_type(rows),
        "verification_method_counts": count_by(rows, "verification_method"),
        "problems_with_verified_errors": len(
            {
                str(row["problem_id"])
                for row in rows
                if row.get("verification_status") == "verified"
            }
        ),
        "source_experiment_modified": False,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "problem_id",
        "candidate_error_id",
        "error_type",
        "verification_status",
        "verification_method",
        "diagnostic_category",
        "self_correction_present",
        "verification_reason",
        "incorrect_equation",
        "correct_equation",
        "source_excerpt",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def detection_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in records:
        detection = record.get("detection") or {}
        attempts = ((detection.get("auxiliary_inference") or {}).get("attempts") or [])
        rows.append(
            {
                "problem_id": record.get("problem_id"),
                "checkpoint_valid": record.get("checkpoint_valid"),
                "detection_succeeded": detection.get("detection_succeeded"),
                "failure_category": detection.get("detection_failure_category"),
                "failure_reason": detection.get("detection_failure_reason"),
                "candidate_count": detection.get("candidate_count", 0),
                "grounding_warning_count": len(
                    detection.get("grounding_warnings") or []
                ),
                "grounding_warnings": " | ".join(
                    detection.get("grounding_warnings") or []
                ),
                "attempt_count": len(attempts),
                "truncated_attempt_count": sum(
                    bool((attempt.get("inference") or {}).get("truncated"))
                    for attempt in attempts
                ),
            }
        )
    return rows


def write_detection_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "problem_id",
        "checkpoint_valid",
        "detection_succeeded",
        "failure_category",
        "failure_reason",
        "candidate_count",
        "grounding_warning_count",
        "grounding_warnings",
        "attempt_count",
        "truncated_attempt_count",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def compact(value: Any, limit: int = 130) -> str:
    text = " ".join(str(value or "").split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 3] + "..."


def write_report(path: Path, summary: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Exact-grounding saved-checkpoint redetection",
        "",
        f"- Problems processed: {summary['processed_problem_count']}",
        f"- Detection successes: {summary['detection_success_count']}",
        f"- Detection failures: {summary['detection_failure_count']}",
        f"- Grounding warnings: {summary['grounding_warning_count']}",
        f"- Truncated request attempts: {summary['truncated_attempt_count']}",
        f"- Candidates: {summary['candidate_count']}",
        f"- Problems with verified errors: {summary['problems_with_verified_errors']}",
        "",
        "Only a checkpoint-grounded candidate that passes deterministic verification "
        "is counted as verified. Detector confidence is not verification.",
        "",
        "## Detection failure categories",
        "",
        "| Category | Count |",
        "|---|---:|",
    ]
    for category, count in summary["detection_failure_category_counts"].items():
        lines.append(f"| {category} | {count} |")
    lines.extend(
        [
        "",
        "## Verification statuses",
        "",
        "| Status | Count |",
        "|---|---:|",
        ]
    )
    for status, count in summary["verification_status_counts"].items():
        lines.append(f"| {status} | {count} |")
    lines.extend(
        [
            "",
            "## Diagnostic categories",
            "",
            "| Category | Count |",
            "|---|---:|",
        ]
    )
    for category, count in summary["diagnostic_category_counts"].items():
        lines.append(f"| {category} | {count} |")
    lines.extend(
        [
            "",
            "## Verification rates by detector error type",
            "",
            "| Error type | Candidates | Verified | Rate |",
            "|---|---:|---:|---:|",
        ]
    )
    for error_type, values in summary["verification_rates_by_error_type"].items():
        lines.append(
            f"| {error_type} | {values['candidate_count']} | "
            f"{values['verified_count']} | {values['verification_rate']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## Candidates",
            "",
            "| Problem | ID | Status | Type | Incorrect equation | Correction |",
            "|---|---|---|---|---|---|",
        ]
    )
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                (
                    compact(row["problem_id"], 55),
                    compact(row["candidate_error_id"], 10),
                    compact(row["verification_status"], 12),
                    compact(row["error_type"], 24),
                    compact(row["incorrect_equation"]),
                    compact(row["correct_equation"]),
                )
            )
            + " |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def refresh_outputs(output_dir: Path, records: list[dict[str, Any]]) -> None:
    rows = result_rows(records)
    summary = summarize(records)
    write_json_atomic(output_dir / "summary.json", summary)
    write_csv(output_dir / "candidate_results.csv", rows)
    write_detection_csv(output_dir / "detection_results.csv", detection_rows(records))
    write_report(output_dir / "report.md", summary, rows)


def main() -> None:
    args = parse_args()
    source_run = args.run_dir.resolve()
    source_results = source_run / "experiment_results.jsonl"
    if not source_results.is_file():
        raise FileNotFoundError(f"Missing source results: {source_results}")
    source_records = load_jsonl(source_results)

    generation = GenerationConfig(
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        stream=False,
    )
    client = LlamaCppClient(args.base_url, args.timeout)
    model_id = client.discover_model(args.model_id)
    signature = configuration_signature(
        args, source_run, model_id, generation
    )
    fingerprint = signature_hash(signature)
    default_output = (
        PROJECT_ROOT
        / "results"
        / "diagnostics"
        / f"redetection_{source_run.name}_{fingerprint}"
    )
    output_dir = (args.output_dir or default_output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = output_dir / "run_metadata.json"
    if metadata_path.exists():
        existing = json.loads(metadata_path.read_text(encoding="utf-8"))
        if existing.get("configuration_signature") != signature:
            raise RuntimeError(
                "Diagnostic output directory belongs to an incompatible configuration"
            )
    else:
        write_json_atomic(
            metadata_path,
            {
                "schema_version": 1,
                "created_at": utc_now(),
                "configuration_signature": signature,
                "configuration_fingerprint": fingerprint,
                "source_results": str(source_results),
            },
        )

    detailed_path = output_dir / "redetection_results.jsonl"
    saved_records = load_jsonl(detailed_path) if detailed_path.exists() else []
    completed_ids = {str(row.get("problem_id")) for row in saved_records}
    pending = [
        row for row in source_records if str(row.get("problem_id")) not in completed_ids
    ]
    started = perf_counter()
    for position, source in enumerate(pending, start=1):
        problem_id = str(source.get("problem_id") or "")
        checkpoint = source.get("checkpoint") or {}
        checkpoint_reasoning = str(checkpoint.get("checkpoint_reasoning") or "")
        record: dict[str, Any] = {
            "schema_version": 1,
            "problem_id": problem_id,
            "problem_text": source.get("problem_text"),
            "checkpoint_valid": checkpoint.get("checkpoint_valid"),
            "detection_prompt_version": ERROR_DETECTION_PROMPT_VERSION,
            "verification_version": VERIFICATION_VERSION,
            "processed_at": utc_now(),
        }
        print(f"[{position}/{len(pending)}] {problem_id}")
        if checkpoint.get("checkpoint_valid") is not True or not checkpoint_reasoning:
            record["detection"] = {
                "detection_succeeded": False,
                "detection_failure_category": "invalid_or_missing_saved_checkpoint",
                "detection_failure_reason": "Saved checkpoint is invalid or empty",
                "candidates": [],
            }
            record["verification"] = {
                "verification_version": VERIFICATION_VERSION,
                "outcomes": [],
                "verified_count": 0,
                "unverified_count": 0,
                "rejected_count": 0,
                "verification_skipped_reason": "Invalid or missing checkpoint",
            }
        else:
            try:
                detection = identify_error_candidates(
                    client,
                    str(source.get("problem_text") or ""),
                    checkpoint_reasoning,
                    model_id,
                    generation,
                    allow_auxiliary_fallback=not args.no_auxiliary_fallback,
                )
                record["detection"] = detection
                if detection.get("detection_succeeded") is True:
                    record["verification"] = verify_error_candidates(
                        list(detection.get("candidates") or []),
                        checkpoint_reasoning,
                    )
                else:
                    record["verification"] = {
                        "verification_version": VERIFICATION_VERSION,
                        "outcomes": [],
                        "verified_count": 0,
                        "unverified_count": 0,
                        "rejected_count": 0,
                        "verification_skipped_reason": detection.get(
                            "detection_failure_reason"
                        ),
                    }
            except InferenceError as exc:
                record["detection"] = {
                    "detection_succeeded": False,
                    "detection_failure_category": "api_failure",
                    "detection_failure_reason": str(exc),
                    "elapsed_seconds": exc.elapsed_seconds,
                    "candidates": [],
                }
                record["verification"] = {
                    "verification_version": VERIFICATION_VERSION,
                    "outcomes": [],
                    "verified_count": 0,
                    "unverified_count": 0,
                    "rejected_count": 0,
                    "verification_skipped_reason": str(exc),
                }
        append_jsonl(detailed_path, record)
        saved_records.append(record)
        refresh_outputs(output_dir, saved_records)

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata.update(
        {
            "updated_at": utc_now(),
            "completed_problem_count": len(saved_records),
            "elapsed_seconds_this_invocation": perf_counter() - started,
        }
    )
    write_json_atomic(metadata_path, metadata)
    refresh_outputs(output_dir, saved_records)
    print(f"Diagnostic results: {output_dir}")


if __name__ == "__main__":
    main()
