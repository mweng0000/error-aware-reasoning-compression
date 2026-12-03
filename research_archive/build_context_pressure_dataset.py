"""Validate, freeze, audit, or tokenizer-preflight the Phase 6 dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT
from context_pressure_reasoning_errors import (
    CHECKPOINT_FACT_IDS, CONDITIONS, DATASET_VERSION, DEFAULT_BUDGETS, FACT_POLICY_VERSION,
    canonical_record, construct_checkpoint, load_dataset, validate_dataset,
)
from inference import LlamaCppClient


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors.jsonl")
    parser.add_argument("--metadata", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors_metadata.json")
    parser.add_argument("--audit", type=Path, default=PROJECT_ROOT / "data" / "context_pressure_reasoning_errors_audit.md")
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--preflight", action="store_true", help="Use only llama.cpp /tokenize; never generate a completion")
    parser.add_argument("--summary-budgets", type=int, nargs="+", default=list(DEFAULT_BUDGETS))
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--model-id", default=None, help="Require this exact server-reported model ID during preflight")
    parser.add_argument("--preflight-metadata-output", type=Path, default=None)
    parser.add_argument("--preflight-audit-output", type=Path, default=None)
    return parser.parse_args()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def render_audit(records: list[dict[str, Any]], report: dict[str, Any]) -> str:
    by_id = {row["problem_id"]: row for row in report["records"]}
    lines = [
        "# Phase 6 context-pressure dataset audit", "",
        f"Dataset version: `{DATASET_VERSION}`  ",
        f"Fact-selection policy: `{FACT_POLICY_VERSION}`  ",
        f"Fingerprint: `{report['dataset_fingerprint']}`  ",
        f"Validation: **{'PASS' if report['valid'] else 'FAIL'}**  ",
        f"Records: **{report['record_count']}**  ",
        f"Categories: `{json.dumps(report['category_distribution'], sort_keys=True)}`", "",
        "These are artificially constructed checkpoints. Reference answers and complete solutions are offline audit/evaluation fields and are never supplied to the continuation model.", "",
        "Selection policy", "----------------", "",
        "Priority and dependency metadata remain offline. Model-facing checkpoints render each available fact once, without priority labels or repeated dependency descriptions. Facts are ranked by descending authored priority, then stable fact ID. Correction facts and their dependency closure are mandatory in every compressed condition. Treatment text is reserved inside the same budget, after which complete dependency bundles are greedily admitted. Equations are never truncated and no padding is added. Rankings were authored before inference and do not use reference answers or observed performance.", "",
        "The 512-1024 checkpoint range is a design target, not a validity threshold. Lack of fact omission at 256 tokens is reported rather than manufactured with padding.", "",
    ]
    for index, record in enumerate(records, 1):
        row = by_id[record["problem_id"]]
        lines.extend([
            f"## {index}. {record['problem_id']}", "",
            f"- Category: `{record['category']}`; difficulty: `{record['difficulty']}`",
            f"- Problem: {record['problem']}",
            f"- Independently verified reference: `{record['reference_answer']}` via `{row['reference_verification']['method']}` (`{row['reference_verification']['status']}`)",
            "- Complete solution: " + " ".join(record["complete_solution"]),
            "- Remaining work: " + " ".join(record["remaining_subgoals"]),
            f"- Remaining-reasoning review: `{row['remaining_reasoning_review']}`; offline late-stage facts withheld: `{row['offline_late_stage_fact_ids']}`", "",
            "### Fact inventory", "",
        ])
        lines.append(f"- Model-facing checkpoint facts: `{list(CHECKPOINT_FACT_IDS.get(record['problem_id'], ()))}`")
        lines.append("- Other facts are offline late-stage solution evidence and are not supplied to the model.")
        for fact in sorted(record["facts"], key=lambda value: (-int(value["priority"]), value["fact_id"])):
            lines.append(f"- `{fact['fact_id']}` priority {fact['priority']}; type `{fact['information_type']}`; dependencies `{fact.get('dependencies', [])}`: {fact['content']}")
        lines.extend(["", "### Rejected errors", ""])
        for error, verification in zip(record["errors"], row["error_verifications"]):
            lines.extend([
                f"- `{error['error_id']}` mistake: `{error['mistake']}`",
                f"  Correction: `{error['correction']}`",
                f"  Justification: {error['justification']}",
                f"  Verification: `{verification['status']}` via `{verification['method']}`",
            ])
        lines.extend(["", "### Original synthetic checkpoint", "", "```text", construct_checkpoint(record), "```", ""])
        states = row.get("measured_states")
        if states:
            lines.append(f"Measured checkpoint length: **{states['checkpoint_token_count']} model tokens**")
            lines.append("")
            for budget, conditions in states["summaries"].items():
                lines.extend([f"### Constructed summaries — {budget}-token budget", ""])
                for condition in CONDITIONS[1:]:
                    artifact = conditions[condition]
                    lines.extend([
                        f"**{condition}** — {artifact['summary_token_count']} tokens; valid={artifact['summary_valid']}; retained={artifact['retained_fact_ids']}; omitted={artifact['omitted_fact_ids']}; error cost={artifact['retained_error_information_token_cost']}; displaced versus correction-only={artifact.get('valid_facts_displaced_vs_correction_only', [])}",
                        "", "```text", artifact["summary_text"], "```", "",
                    ])
    if report["failures"]:
        lines.extend(["# Validation failures", "", "```json", json.dumps(report["failures"], indent=2), "```", ""])
    if report.get("warnings"):
        lines.extend(["# Design warnings", "", "These are disclosed limitations, not validation bypasses.", "", "```json", json.dumps(report["warnings"], indent=2), "```", ""])
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    args = parse_args()
    budgets = tuple(sorted(set(args.summary_budgets)))
    if budgets != DEFAULT_BUDGETS:
        raise ValueError(f"Phase 6 freezing/preflight requires budgets {DEFAULT_BUDGETS}")
    records = load_dataset(args.dataset.resolve())
    client = LlamaCppClient(args.base_url, args.timeout) if args.preflight else None
    loaded_model_id = client.discover_model(args.model_id) if client else None
    report = validate_dataset(records, client.count_tokens if client else None, budgets)
    if args.freeze and report["valid"]:
        temporary = args.dataset.with_suffix(args.dataset.suffix + ".tmp")
        temporary.write_text("\n".join(canonical_record(row) for row in records) + "\n", encoding="utf-8")
        temporary.replace(args.dataset)
    metadata = {key: value for key, value in report.items() if key != "records"}
    metadata.update({
        "dataset_frozen": bool(args.freeze and report["valid"]),
        "tokenizer_preflight_completed": bool(args.preflight and report["valid"]),
        "summary_budgets": list(budgets),
        "model_id": loaded_model_id,
        "tokenizer_identity_source": "llama_cpp_v1_models_and_tokenize" if client else None,
    })
    # Offline freeze and tokenizer preflight have separate metadata so preflight cannot silently bless an unfrozen dataset.
    metadata_path = args.metadata if not args.preflight else (
        args.preflight_metadata_output
        or args.metadata.with_name(args.metadata.stem + "_preflight.json")
    )
    audit_path = args.audit if not args.preflight else (
        args.preflight_audit_output
        or args.audit.with_name(args.audit.stem + "_preflight.md")
    )
    _write_json(metadata_path, metadata)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(render_audit(records, report), encoding="utf-8")
    print(json.dumps(metadata, indent=2))
    if args.validate and not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
