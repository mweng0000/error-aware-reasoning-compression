"""Validate manually authored shared-core states and enforce the 256-token cap."""
from __future__ import annotations

import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from evaluation import extract_boxed_answer
from inference import LlamaCppClient
from natural_error_retention.common import SERVER, atomic_json, load_records, require_model, sha256_file

CASES = HERE / "phase1/eligible_cases.json"
SPECS = HERE / "phase3/manual_state_specs.json"
OUT = HERE / "phase3/controlled_states.json"
MODEL_FRAGMENT = "qwen3.5-4b-q4_k_m.gguf"


def main() -> None:
    if not SPECS.exists():
        template = {
            "instructions": "Copy to manual_state_specs.json. Each shared_core must use only source-grounded progress and must be independently audited.",
            "records": [{"case_id": row["case_id"], "problem_id": row["problem_id"], "shared_core": "", "localized_correction": row["correction"], "rejected_mistake": row["mistake"], "manual_audit": {"correct": False, "faithful": False, "no_new_deductions": False, "no_final_answer": False}} for row in load_records(CASES)],
        }
        atomic_json(HERE / "phase3/manual_state_specs.template.json", template)
        raise SystemExit("Created manual_state_specs.template.json. Audit and copy it to manual_state_specs.json before building states.")
    client = LlamaCppClient(SERVER, 900)
    model = require_model(client, MODEL_FRAGMENT)
    cases = {row["case_id"]: row for row in load_records(CASES)}
    specs = load_records(SPECS)
    if set(cases) != {row["case_id"] for row in specs}:
        raise ValueError("Manual specs must cover every frozen case exactly once")
    output = []
    for spec in specs:
        case = cases[spec["case_id"]]
        audit = spec.get("manual_audit", {})
        if not all(audit.get(key) is True for key in ("correct", "faithful", "no_new_deductions", "no_final_answer")):
            raise ValueError(f"Incomplete manual audit for {spec['case_id']}")
        core = spec["shared_core"].strip()
        correction = spec["localized_correction"].strip()
        mistake = spec["rejected_mistake"].strip()
        if not core or not correction or not mistake:
            raise ValueError(f"Empty controlled-state component for {spec['case_id']}")
        correction_only = f"{core}\n\nCorrection: {correction}"
        error_aware = f"{core}\n\nRejected mistake: {mistake}\nCorrection: {correction}"
        states = {
            "problem_only": "",
            "original_uncompressed_erroneous": case["checkpoint"],
            "original_uncompressed_corrected": case["checkpoint"] + f"\n\nLocalized correction: {correction}",
            "compressed_correction_only": correction_only,
            "compressed_error_aware": error_aware,
        }
        token_counts = {}
        for condition, state in states.items():
            measured = client.count_tokens(state)
            if not measured.available or measured.token_count is None:
                raise RuntimeError(f"Tokenizer unavailable for {spec['case_id']} {condition}: {measured.error}")
            token_counts[condition] = measured.token_count
        if token_counts["compressed_correction_only"] > 256 or token_counts["compressed_error_aware"] > 256:
            raise ValueError(f"Compressed state exceeds 256 tokens for {spec['case_id']}: {token_counts}")
        if extract_boxed_answer(correction_only) or extract_boxed_answer(error_aware):
            raise ValueError(f"Boxed answer leakage in {spec['case_id']}")
        output.append({"case_id": spec["case_id"], "problem_id": case["problem_id"], "problem": case["problem"], "states": states, "token_counts": token_counts, "shared_core_identical": True, "manual_audit": audit})
    atomic_json(OUT, {"version": "controlled_shared_core_states_v1", "experiment_type": "controlled_information_retention", "model_tokenizer": model, "maximum_compressed_tokens": 256, "source_specs_sha256": sha256_file(SPECS), "records": output})


if __name__ == "__main__":
    main()
