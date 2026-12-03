"""Offline regrading and summary revalidation for a saved natural-error case study.

This command performs no inference and never modifies the source case-study directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT
from evaluation import EVALUATION_VERSION, EvaluationResult, evaluate_answer
from summary_validation import SUMMARY_VALIDATION_VERSION, validate_information_policy


OFFLINE_REPORT_VERSION = "natural_error_offline_regrade_v1"
SUMMARY_FILES = {
    "standard_compression": ("standard_compression.json", "standard"),
    "error_aware_compression": ("error_aware_compression.json", "error_aware"),
    "correction_only": ("correction_only.json", "correction_only"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dir", type=Path, required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "results" / "diagnostics",
    )
    return parser.parse_args()


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing saved artifact: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in {path}: {exc}") from exc


def load_payload(path: Path, expected_fingerprint: str) -> dict[str, Any]:
    envelope = load_json(path)
    if not isinstance(envelope, dict):
        raise RuntimeError(f"Artifact is not a JSON object: {path}")
    if envelope.get("case_study_fingerprint") != expected_fingerprint:
        raise RuntimeError(f"Artifact fingerprint does not match the case study: {path}")
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise RuntimeError(f"Artifact has no object payload: {path}")
    return payload


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def source_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def corrected_outcome_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(str(row["corrected_evaluation"].get("correctness", "unknown")) for row in rows)
    return {name: counts.get(name, 0) for name in ("correct", "incorrect", "unknown")}


def evaluate_saved_continuation(
    continuation: dict[str, Any], reference_answer: str
) -> dict[str, Any]:
    """Mirror Stage 2 reporting without importing or running its controller."""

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


def main() -> None:
    args = parse_args()
    case_dir = args.case_dir.resolve()
    results_path = case_dir / "case_study_results.json"
    saved = load_json(results_path)
    if not isinstance(saved, dict):
        raise RuntimeError("case_study_results.json must contain one JSON object")
    fingerprint = str(saved.get("case_study_fingerprint") or "")
    if not fingerprint:
        raise RuntimeError("Saved case study has no fingerprint")
    verified_error = saved.get("verified_error")
    if not isinstance(verified_error, dict) or verified_error.get("verification_status") != "verified":
        raise RuntimeError("Saved case study has no deterministically verified error")
    reference_answer = str(saved.get("reference_answer") or "")
    if not reference_answer:
        raise RuntimeError("Saved case study has no reference answer for offline grading")

    report_identity = {
        "report_version": OFFLINE_REPORT_VERSION,
        "source_case_fingerprint": fingerprint,
        "evaluation_version": EVALUATION_VERSION,
        "summary_validation_version": SUMMARY_VALIDATION_VERSION,
    }
    identity_text = json.dumps(report_identity, sort_keys=True, separators=(",", ":"))
    report_fingerprint = hashlib.sha256(identity_text.encode("utf-8")).hexdigest()
    output_dir = args.output_root.resolve() / (
        f"{case_dir.name}_offline_regrade_{report_fingerprint[:12]}"
    )
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(
            f"Corrected report already exists and was not overwritten: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    summary_results: dict[str, dict[str, Any]] = {}
    for condition, (filename, mode) in SUMMARY_FILES.items():
        artifact_path = case_dir / "summaries" / filename
        payload = load_payload(artifact_path, fingerprint)
        summary_text = str(payload.get("summary_text") or "")
        validation = validate_information_policy(
            summary_text, mode, [verified_error]  # type: ignore[arg-type]
        )
        summary_results[condition] = {
            "source_artifact": str(artifact_path),
            "source_sha256": source_hash(artifact_path),
            "summary_text": summary_text,
            "summary_token_count": payload.get("summary_token_count"),
            "summary_token_budget": payload.get("requested_summary_token_budget"),
            "original_summary_valid": payload.get("summary_valid"),
            "original_policy_status": payload.get("information_policy_status"),
            "corrected_summary_valid": validation["valid"],
            "corrected_policy_status": validation["status"],
            "corrected_validation": validation,
        }

    corrected_rows: list[dict[str, Any]] = []
    trials = saved.get("trials")
    if not isinstance(trials, list):
        raise RuntimeError("Saved case study has no trial list")
    for original in trials:
        if not isinstance(original, dict):
            raise RuntimeError("Saved trial is not a JSON object")
        condition = str(original.get("condition") or "")
        artifact_text = str(original.get("continuation_artifact") or "")
        artifact_path = Path(artifact_text)
        if not artifact_path.is_absolute():
            artifact_path = case_dir / artifact_path
        continuation = load_payload(artifact_path, fingerprint)
        corrected_evaluation = evaluate_saved_continuation(
            continuation, reference_answer
        )
        summary_valid = (
            True
            if condition == "no_compression"
            else summary_results.get(condition, {}).get("corrected_summary_valid") is True
        )
        corrected_rows.append(
            {
                "trial_index": original.get("trial_index"),
                "seed": original.get("seed"),
                "condition": condition,
                "source_continuation_artifact": str(artifact_path),
                "source_continuation_sha256": source_hash(artifact_path),
                "original_evaluation": original.get("evaluation"),
                "corrected_evaluation": corrected_evaluation,
                "corrected_summary_valid": summary_valid,
                "eligible_for_corrected_comparison": summary_valid,
                "generated_output_changed": False,
            }
        )

    condition_metrics: dict[str, Any] = {}
    for condition in ("no_compression", *SUMMARY_FILES.keys()):
        condition_rows = [row for row in corrected_rows if row["condition"] == condition]
        eligible_rows = [
            row for row in condition_rows if row["eligible_for_corrected_comparison"]
        ]
        condition_metrics[condition] = {
            "all_saved_trials": len(condition_rows),
            "all_saved_trial_correctness": corrected_outcome_counts(condition_rows),
            "eligible_trials": len(eligible_rows),
            "eligible_trial_correctness": corrected_outcome_counts(eligible_rows),
            "summary_valid": (
                None
                if condition == "no_compression"
                else summary_results[condition]["corrected_summary_valid"]
            ),
        }

    report = {
        "schema_version": 1,
        **report_identity,
        "report_fingerprint": report_fingerprint,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_case_directory": str(case_dir),
        "source_case_results": str(results_path),
        "source_case_results_sha256": source_hash(results_path),
        "source_artifacts_modified": False,
        "inference_performed": False,
        "reference_answer": reference_answer,
        "reference_answer_changed": False,
        "verified_error": verified_error,
        "summary_revalidation": summary_results,
        "condition_metrics": condition_metrics,
        "corrected_trials": corrected_rows,
    }
    write_json(output_dir / "corrected_report.json", report)
    write_json(output_dir / "summary_validation.json", summary_results)
    write_jsonl(output_dir / "corrected_trial_results.jsonl", corrected_rows)

    csv_rows = []
    for row in corrected_rows:
        original_evaluation = row.get("original_evaluation") or {}
        corrected_evaluation = row["corrected_evaluation"]
        csv_rows.append(
            {
                "trial_index": row["trial_index"],
                "seed": row["seed"],
                "condition": row["condition"],
                "original_correctness": original_evaluation.get("correctness"),
                "corrected_correctness": corrected_evaluation.get("correctness"),
                "corrected_extracted_answer": corrected_evaluation.get("extracted_answer"),
                "corrected_evaluation_method": corrected_evaluation.get("evaluation_method"),
                "corrected_summary_valid": row["corrected_summary_valid"],
                "eligible_for_corrected_comparison": row["eligible_for_corrected_comparison"],
            }
        )
    with (output_dir / "corrected_trial_results.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)

    markdown = [
        "# Offline Natural-Error Case-Study Regrade",
        "",
        f"- Source case: `{case_dir}`",
        f"- Evaluation version: `{EVALUATION_VERSION}`",
        f"- Summary validation version: `{SUMMARY_VALIDATION_VERSION}`",
        "- No inference was performed and no source artifact was modified.",
        "",
        "## Corrected condition counts",
        "",
        "| Condition | Saved | Eligible | Correct | Incorrect | Unknown | Summary valid |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for condition, metrics in condition_metrics.items():
        counts = metrics["eligible_trial_correctness"]
        markdown.append(
            f"| {condition} | {metrics['all_saved_trials']} | {metrics['eligible_trials']} "
            f"| {counts['correct']} | {counts['incorrect']} | {counts['unknown']} "
            f"| {metrics['summary_valid']} |"
        )
    markdown.extend(
        [
            "",
            "Trials whose compressed summary fails the corrected policy remain in the raw "
            "regraded counts but are excluded from the eligible comparison. Generated text "
            "is never repaired or replaced.",
            "",
        ]
    )
    (output_dir / "corrected_report.md").write_text(
        "\n".join(markdown), encoding="utf-8"
    )
    print(f"Offline corrected report written to: {output_dir}")


if __name__ == "__main__":
    main()
