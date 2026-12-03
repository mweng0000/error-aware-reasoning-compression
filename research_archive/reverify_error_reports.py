"""Offline deterministic re-verification for saved Stage 2 candidates.

This script can read candidates from the source run or a saved redetection directory.
It performs no inference and never modifies either source directory.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from error_detection import (
    VERIFICATION_VERSION,
    categorize_verification_outcome,
    verify_error_candidates,
)


PROJECT_ROOT = Path(__file__).resolve().parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-dir",
        type=Path,
        required=True,
        help="Existing Stage 2 run containing experiment_results.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Optional new diagnostic directory; the source run is never modified",
    )
    parser.add_argument(
        "--redetection-dir",
        type=Path,
        default=None,
        help=(
            "Optional saved redetection directory containing redetection_results.jsonl. "
            "Candidates are joined to checkpoints from --run-dir without inference."
        ),
    )
    return parser.parse_args()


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


def unique_output_dir(base: Path) -> Path:
    if not base.exists():
        return base
    counter = 2
    while True:
        candidate = base.with_name(f"{base.name}_{counter}")
        if not candidate.exists():
            return candidate
        counter += 1


def write_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def old_outcome_map(error_report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    verification = error_report.get("verification") or {}
    return {
        str(row.get("candidate_error_id")): row
        for row in verification.get("outcomes") or []
        if isinstance(row, dict)
    }


def diagnostic_row(
    problem_id: str,
    candidate: dict[str, Any],
    old: dict[str, Any] | None,
    new: dict[str, Any],
) -> dict[str, Any]:
    return {
        "problem_id": problem_id,
        "candidate_error_id": candidate.get("candidate_error_id"),
        "error_type": candidate.get("error_type"),
        "old_status": (old or {}).get("verification_status"),
        "old_reason": (old or {}).get("verification_reason"),
        "new_status": new.get("verification_status"),
        "new_method": new.get("verification_method"),
        "new_reason": new.get("verification_reason"),
        "validated_correction": new.get("validated_correction"),
        "correction_source": new.get("correction_source"),
        "proposed_correction_valid": new.get("proposed_correction_valid"),
        "diagnostic_category": categorize_verification_outcome(new),
        "status_changed": (old or {}).get("verification_status")
        != new.get("verification_status"),
        "claimed_incorrect_step": candidate.get("incorrect_equation")
        or candidate.get("claimed_incorrect_step"),
        "proposed_correction": candidate.get("correct_equation")
        or candidate.get("proposed_correction"),
        "relevant_reasoning_excerpt": candidate.get("source_excerpt")
        or candidate.get("relevant_reasoning_excerpt"),
        "verification_details": new.get("verification_details"),
    }


def count_by(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    return dict(sorted(Counter(str(row.get(key) or "missing") for row in rows).items()))


def rates_by_error_type(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for error_type in sorted({str(row.get("error_type") or "missing") for row in rows}):
        subset = [row for row in rows if str(row.get("error_type") or "missing") == error_type]
        verified = sum(row.get("new_status") == "verified" for row in subset)
        result[error_type] = {
            "candidate_count": len(subset),
            "verified_count": verified,
            "verification_rate": verified / len(subset) if subset else None,
            "status_counts": count_by(subset, "new_status"),
            "diagnostic_category_counts": count_by(subset, "diagnostic_category"),
        }
    return result


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "problem_id",
        "candidate_error_id",
        "error_type",
        "old_status",
        "new_status",
        "new_method",
        "diagnostic_category",
        "status_changed",
        "old_reason",
        "new_reason",
        "claimed_incorrect_step",
        "proposed_correction",
        "validated_correction",
        "correction_source",
        "proposed_correction_valid",
        "relevant_reasoning_excerpt",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def compact(value: Any, limit: int = 120) -> str:
    text = " ".join(str(value or "").split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def write_markdown(
    path: Path,
    run_dir: Path,
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
) -> None:
    lines = [
        "# Offline natural-error re-verification",
        "",
        f"- Source run: `{run_dir}`",
        f"- Candidate source: `{summary['candidate_source']}`",
        f"- Verification version: `{VERIFICATION_VERSION}`",
        f"- Problem records: {summary['problem_records']}",
        f"- Detection failures: {summary['detection_failures']}",
        f"- Candidate errors: {summary['candidate_count']}",
        f"- Newly verified: {summary['newly_verified_count']}",
        f"- Deterministically derived corrections: "
        f"{summary['deterministically_derived_correction_count']}",
        "",
        "The source artifacts were read only. A candidate is never verified from the "
        "detector's opinion alone; verification requires checkpoint-grounded mathematics.",
        "",
        "## Status counts",
        "",
        "| Status | Count |",
        "|---|---:|",
    ]
    for status, count in summary["new_status_counts"].items():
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
    for error_type, values in summary["rates_by_error_type"].items():
        lines.append(
            f"| {error_type} | {values['candidate_count']} | "
            f"{values['verified_count']} | {values['verification_rate']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## Verification and rejection reasons",
            "",
            "| Reason | Count |",
            "|---|---:|",
        ]
    )
    for reason, count in summary["verification_reason_counts"].items():
        lines.append(f"| {compact(reason, 180)} | {count} |")
    lines.extend(
        [
            "",
            "## Candidates",
            "",
            "| Problem | ID | Type | Old | New | Category | Validated correction | Claimed step |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                (
                    compact(row["problem_id"], 55),
                    compact(row["candidate_error_id"], 10),
                    compact(row["error_type"], 25),
                    compact(row["old_status"], 12),
                    compact(row["new_status"], 12),
                    compact(row["diagnostic_category"], 30),
                    compact(row["validated_correction"]),
                    compact(row["claimed_incorrect_step"]),
                )
            )
            + " |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    run_dir = args.run_dir.resolve()
    results_path = run_dir / "experiment_results.jsonl"
    if not results_path.is_file():
        raise FileNotFoundError(f"Missing Stage 2 results file: {results_path}")

    experiment_records = load_jsonl(results_path)
    checkpoints = {
        str(record.get("problem_id") or ""): str(
            (record.get("checkpoint") or {}).get("checkpoint_reasoning") or ""
        )
        for record in experiment_records
    }
    redetection_path: Path | None = None
    if args.redetection_dir is not None:
        redetection_path = args.redetection_dir.resolve() / "redetection_results.jsonl"
        if not redetection_path.is_file():
            raise FileNotFoundError(
                f"Missing saved redetection results file: {redetection_path}"
            )
        records = load_jsonl(redetection_path)
    else:
        records = experiment_records
    rows: list[dict[str, Any]] = []
    detection_failures = 0
    for record in records:
        problem_id = str(record.get("problem_id") or "")
        if redetection_path is not None:
            if problem_id not in checkpoints:
                raise RuntimeError(
                    f"Saved redetection problem has no source checkpoint: {problem_id}"
                )
            checkpoint_reasoning = checkpoints.get(problem_id, "")
            error_report = record.get("detection") or {}
            previous = old_outcome_map(
                {"verification": record.get("verification") or {}}
            )
        else:
            checkpoint = record.get("checkpoint") or {}
            checkpoint_reasoning = str(
                checkpoint.get("checkpoint_reasoning") or ""
            )
            error_report = record.get("error_report") or {}
            previous = old_outcome_map(error_report)
        if error_report.get("detection_succeeded") is not True:
            detection_failures += 1
        candidates = [
            row for row in error_report.get("candidates") or [] if isinstance(row, dict)
        ]
        verification = verify_error_candidates(candidates, checkpoint_reasoning)
        for candidate, outcome in zip(candidates, verification["outcomes"]):
            candidate_id = str(candidate.get("candidate_error_id") or "")
            rows.append(
                diagnostic_row(
                    problem_id,
                    candidate,
                    previous.get(candidate_id),
                    outcome,
                )
            )

    summary = {
        "schema_version": 1,
        "source_run": str(run_dir),
        "source_results": str(results_path),
        "candidate_source": str(redetection_path or results_path),
        "verification_version": VERIFICATION_VERSION,
        "problem_records": len(records),
        "detection_failures": detection_failures,
        "candidate_count": len(rows),
        "old_status_counts": count_by(rows, "old_status"),
        "new_status_counts": count_by(rows, "new_status"),
        "diagnostic_category_counts": count_by(rows, "diagnostic_category"),
        "error_type_counts": count_by(rows, "error_type"),
        "verification_method_counts": count_by(rows, "new_method"),
        "verification_reason_counts": count_by(rows, "new_reason"),
        "rates_by_error_type": rates_by_error_type(rows),
        "status_changes": sum(bool(row["status_changed"]) for row in rows),
        "newly_verified_count": sum(
            row.get("new_status") == "verified"
            and row.get("old_status") != "verified"
            for row in rows
        ),
        "deterministically_derived_correction_count": sum(
            row.get("correction_source")
            == "deterministically_derived_from_checkpoint"
            for row in rows
        ),
        "deterministically_derived_pairs": [
            {
                "problem_id": row.get("problem_id"),
                "candidate_error_id": row.get("candidate_error_id"),
                "claimed_incorrect_step": row.get("claimed_incorrect_step"),
                "validated_correction": row.get("validated_correction"),
                "verification_method": row.get("new_method"),
            }
            for row in rows
            if row.get("correction_source")
            == "deterministically_derived_from_checkpoint"
        ],
        "manual_audit_incorporated_as_verification": False,
        "source_artifacts_modified": False,
    }

    default_output = (
        PROJECT_ROOT
        / "results"
        / "diagnostics"
        / (
            f"reverification_{args.redetection_dir.resolve().name}_{VERIFICATION_VERSION}"
            if args.redetection_dir is not None
            else f"reverification_{run_dir.name}_{VERIFICATION_VERSION}"
        )
    )
    output_dir = unique_output_dir((args.output_dir or default_output).resolve())
    output_dir.mkdir(parents=True, exist_ok=False)
    write_json(output_dir / "summary.json", summary)
    write_json(output_dir / "candidate_results.json", rows)
    write_json(
        output_dir / "newly_verified_pairs.json",
        [
            row
            for row in rows
            if row.get("new_status") == "verified"
            and row.get("old_status") != "verified"
        ],
    )
    write_csv(output_dir / "candidate_results.csv", rows)
    write_markdown(output_dir / "report.md", run_dir, summary, rows)
    print(f"Offline diagnostic written to: {output_dir}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
