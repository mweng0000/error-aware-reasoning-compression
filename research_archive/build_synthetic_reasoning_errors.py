"""Validate and freeze the controlled synthetic reasoning-error dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from config import PROJECT_ROOT
from synthetic_reasoning_errors import CONDITIONS, canonical_record, load_dataset, validate_dataset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT_ROOT / "data" / "synthetic_reasoning_errors.jsonl")
    parser.add_argument("--audit", type=Path, default=PROJECT_ROOT / "data" / "synthetic_reasoning_errors_audit.md")
    parser.add_argument("--metadata", type=Path, default=PROJECT_ROOT / "data" / "synthetic_reasoning_errors_metadata.json")
    parser.add_argument("--freeze", action="store_true", help="Rewrite the authored JSONL in deterministic canonical form after validation")
    parser.add_argument("--validate", action="store_true", help="Fail unless every frozen record passes offline validation")
    return parser.parse_args()


def render_audit(records: list[dict], report: dict) -> str:
    lines = [
        "# Controlled synthetic reasoning-error dataset audit", "",
        f"Dataset version: `{report['dataset_version']}`  ",
        f"Dataset fingerprint: `{report['dataset_fingerprint']}`  ",
        f"Records: **{report['record_count']}**  ",
        f"Validation: **{'PASS' if report['valid'] else 'FAIL'}**", "",
        f"Category distribution: `{json.dumps(report['category_distribution'], sort_keys=True)}`  ",
        f"Difficulty distribution: `{json.dumps(report['difficulty_distribution'], sort_keys=True)}`  ",
        f"Error-structure distribution: `{json.dumps(report['error_structure_distribution'], sort_keys=True)}`", "",
        "The checkpoints and errors below are artificially constructed. Reference answers are audit/evaluation data and are never inserted into continuation prompts.", "",
    ]
    by_id = {row["problem_id"]: row for row in report["records"]}
    for index, record in enumerate(records, 1):
        row = by_id[record["problem_id"]]
        lines.extend([
            f"## {index}. {record['problem_id']}", "",
            f"- Category: `{record['category']}`; difficulty: `{record['difficulty']}`; structure: `{record['error_structure']}`",
            f"- Problem: {record['problem']}",
            f"- Reference answer: `{record['reference_answer']}`",
            f"- Injected mistake: `{record['injected_mistake']}`",
            f"- Verified correction: `{record['verified_correction']}`",
            f"- Verification: `{row['verification']['status']}` via `{row['verification']['method']}`",
            "- Remaining reasoning:",
            *[f"  {step_no}. {step}" for step_no, step in enumerate(record["remaining_reasoning_steps"], 1)],
            "", "### Four reasoning states", "",
        ])
        for condition in CONDITIONS:
            lines.extend([f"**{condition}**", "", "```text", row["states"][condition], "```", ""])
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    args = parse_args()
    records = load_dataset(args.dataset.resolve())
    report = validate_dataset(records)
    if args.freeze and report["valid"]:
        temporary = args.dataset.with_suffix(args.dataset.suffix + ".tmp")
        temporary.write_text(
            "\n".join(canonical_record(record) for record in records) + "\n",
            encoding="utf-8",
        )
        temporary.replace(args.dataset)
    metadata = {key: value for key, value in report.items() if key != "records"}
    metadata["dataset_frozen"] = bool(args.freeze and report["valid"])
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    args.metadata.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.audit.write_text(render_audit(records, report), encoding="utf-8")
    print(json.dumps(metadata, indent=2))
    if args.validate and not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
