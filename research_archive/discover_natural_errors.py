"""Discover strict numeric errors across saved checkpoint collections.

The command is fully offline. It performs no inference and never uses a dataset
solution or reference answer for discovery or correction.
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
from controlled_natural_compression import (
    NUMERIC_DISCOVERY_VERSION,
    discover_checkpoint_numeric_errors,
)
from error_detection import VERIFICATION_VERSION


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, action="append", default=[])
    parser.add_argument("--checkpoint-catalog", type=Path, action="append", default=[])
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "results" / "diagnostics" / "natural_error_discovery",
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser.parse_args()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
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


def artifact_payload(path: Path) -> dict[str, Any]:
    envelope = load_json(path)
    payload = envelope.get("payload") if isinstance(envelope, dict) else None
    if not isinstance(payload, dict):
        raise RuntimeError(f"Checkpoint artifact has no payload: {path}")
    return payload


def source_run_records(run: Path) -> list[dict[str, Any]]:
    results_path = run / "experiment_results.jsonl"
    output: list[dict[str, Any]] = []
    for row in load_jsonl(results_path):
        checkpoint = row.get("checkpoint") or {}
        output.append(
            {
                "problem_id": str(row.get("problem_id") or ""),
                "problem_text": str(row.get("problem_text") or ""),
                "model_identifier": str(row.get("model_identifier") or checkpoint.get("model_identifier") or ""),
                "checkpoint": checkpoint,
                "checkpoint_artifact": str((row.get("artifact_paths") or {}).get("checkpoint") or ""),
                "source_kind": "stage2_run",
                "source_container": str(run.resolve()),
            }
        )
    return output


def catalog_records(catalog: Path) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for row in load_jsonl(catalog):
        checkpoint_path_text = str(row.get("checkpoint_artifact") or "")
        checkpoint_path = Path(checkpoint_path_text) if checkpoint_path_text else None
        checkpoint = row.get("checkpoint")
        if not isinstance(checkpoint, dict) and checkpoint_path is not None and checkpoint_path.is_file():
            checkpoint = artifact_payload(checkpoint_path)
        output.append(
            {
                "problem_id": str(row.get("problem_id") or ""),
                "problem_text": str(row.get("problem_text") or ""),
                "model_identifier": str(row.get("model_identifier") or ""),
                "checkpoint": checkpoint if isinstance(checkpoint, dict) else {},
                "checkpoint_artifact": str(checkpoint_path.resolve()) if checkpoint_path is not None else "",
                "source_kind": str(row.get("source_kind") or "checkpoint_catalog"),
                "source_container": str(catalog.resolve()),
            }
        )
    return output


def usable_checkpoint(row: dict[str, Any]) -> bool:
    checkpoint = row.get("checkpoint") or {}
    return bool(
        row.get("problem_id")
        and row.get("problem_text")
        and checkpoint.get("stage_status") == "completed"
        and checkpoint.get("checkpoint_valid") is True
        and str(checkpoint.get("checkpoint_reasoning") or "").strip()
    )


def main() -> None:
    args = parse_args()
    if not args.source_run and not args.checkpoint_catalog:
        raise ValueError("Supply at least one --source-run or --checkpoint-catalog")
    source_runs = [path.resolve() for path in args.source_run]
    catalogs = [path.resolve() for path in args.checkpoint_catalog]
    raw_records: list[dict[str, Any]] = []
    for run in source_runs:
        raw_records.extend(source_run_records(run))
    for catalog in catalogs:
        raw_records.extend(catalog_records(catalog))

    selected: dict[str, dict[str, Any]] = {}
    duplicate_count = 0
    invalid_count = 0
    conflicts: list[dict[str, Any]] = []
    for row in raw_records:
        problem_id = str(row.get("problem_id") or "")
        if not usable_checkpoint(row):
            invalid_count += 1
            continue
        reasoning = str(row["checkpoint"]["checkpoint_reasoning"])
        row["checkpoint_sha256"] = hashlib.sha256(reasoning.encode("utf-8")).hexdigest()
        if problem_id in selected:
            duplicate_count += 1
            if selected[problem_id]["checkpoint_sha256"] != row["checkpoint_sha256"]:
                conflicts.append(
                    {
                        "problem_id": problem_id,
                        "selected_checkpoint": selected[problem_id]["checkpoint_artifact"],
                        "alternate_checkpoint": row["checkpoint_artifact"],
                        "reason": "multiple_different_valid_checkpoints; first input retained",
                    }
                )
            continue
        selected[problem_id] = row

    eligible: list[dict[str, Any]] = []
    unsupported: list[dict[str, Any]] = []
    problem_sources: dict[str, dict[str, Any]] = {}
    for problem_id, record in selected.items():
        reasoning = str(record["checkpoint"]["checkpoint_reasoning"])
        report = discover_checkpoint_numeric_errors(problem_id, reasoning)
        problem_sources[problem_id] = {
            "problem_id": problem_id,
            "problem_text": record["problem_text"],
            "model_identifier": record["model_identifier"],
            "source_checkpoint": record["checkpoint_artifact"],
            "checkpoint_sha256": record["checkpoint_sha256"],
            "source_kind": record["source_kind"],
            "source_container": record["source_container"],
        }
        eligible.extend({**item, **problem_sources[problem_id]} for item in report["eligible_errors"])
        unsupported.extend(
            {"problem_id": problem_id, **item}
            for item in report["unsupported_or_ambiguous"]
        )

    unique_problems = sorted({row["problem_id"] for row in eligible})
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    source_label = "combined" if len(source_runs) + len(catalogs) > 1 else (
        catalogs[0].parent.name if catalogs else source_runs[0].name
    )
    output_dir = args.output_dir.resolve() if args.output_dir else (
        args.output_root.resolve() / f"{source_label}_{NUMERIC_DISCOVERY_VERSION}_{stamp}"
    )
    output_dir.mkdir(parents=True, exist_ok=False)

    dispositions = Counter(str(row.get("disposition") or "ambiguous") for row in unsupported)
    reasons = Counter(str(row.get("reason") or "unknown") for row in unsupported)
    unsupported_categories = Counter(str(row.get("category") or "uncategorized") for row in unsupported)
    error_categories = Counter(str(row.get("error_category") or "uncategorized") for row in eligible)
    manifest = {
        "schema_version": 2,
        "methodology": "offline_checkpoint_grounded_numeric_discovery",
        "discovery_version": NUMERIC_DISCOVERY_VERSION,
        "verification_version": VERIFICATION_VERSION,
        "source_runs": [str(path) for path in source_runs],
        "checkpoint_catalogs": [str(path) for path in catalogs],
        "reference_answers_used_for_discovery_or_correction": False,
        "llm_inference_used": False,
        "total_problem_records_seen": len(raw_records),
        "unique_problem_count_seen": len({str(row.get('problem_id') or '') for row in raw_records if row.get('problem_id')}),
        "checkpoint_record_count_scanned": len(selected),
        "usable_unique_checkpoint_count": len(selected),
        "invalid_checkpoint_record_count": invalid_count,
        "duplicate_checkpoint_record_count": duplicate_count,
        "unique_eligible_problem_count": len(unique_problems),
        "eligible_error_count": len(eligible),
        "eligible_problem_ids": unique_problems,
        "problem_sources": problem_sources,
        "eligible_errors": eligible,
    }
    summary = {
        "discovery_version": NUMERIC_DISCOVERY_VERSION,
        "verification_version": VERIFICATION_VERSION,
        "total_problem_records_seen": len(raw_records),
        "unique_problem_count_seen": len({str(row.get('problem_id') or '') for row in raw_records if row.get('problem_id')}),
        "checkpoint_record_count_scanned": len(selected),
        "usable_unique_checkpoint_count": len(selected),
        "invalid_checkpoint_record_count": invalid_count,
        "duplicate_checkpoint_record_count": duplicate_count,
        "conflicting_duplicate_count": len(conflicts),
        "verified_reasoning_error_count": len(eligible),
        "unique_eligible_problem_count": len(unique_problems),
        "self_corrected_error_count": sum(bool(row.get("self_corrected_later")) for row in eligible),
        "unresolved_error_count": sum(not bool(row.get("self_corrected_later")) for row in eligible),
        "rejected_candidate_count": dispositions.get("rejected", 0),
        "ambiguous_candidate_count": dispositions.get("ambiguous", 0),
        "candidate_disposition_counts": dict(sorted(dispositions.items())),
        "verified_error_category_counts": dict(sorted(error_categories.items())),
        "unsupported_category_counts": dict(sorted(unsupported_categories.items())),
        "unsupported_reason_counts": dict(sorted(reasons.items())),
    }
    write_json(output_dir / "controlled_natural_manifest.json", manifest)
    write_json(output_dir / "summary.json", summary)
    write_jsonl(output_dir / "eligible_errors.jsonl", eligible)
    write_jsonl(output_dir / "rejected_and_ambiguous.jsonl", unsupported)
    write_json(output_dir / "conflicting_checkpoints.json", conflicts)

    with (output_dir / "eligible_errors.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        fields = [
            "problem_id", "candidate_error_id", "error_category", "incorrect_equation",
            "validated_correction", "verification_method", "self_corrected_later", "source_checkpoint",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(eligible)
    with (output_dir / "candidate_dispositions.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        fields = ["problem_id", "disposition", "category", "reason", "expression", "source_excerpt"]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(unsupported)
    print(f"Offline natural-error discovery written to: {output_dir}")


if __name__ == "__main__":
    main()
