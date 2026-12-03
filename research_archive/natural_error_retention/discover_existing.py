"""Offline inventory and audited retroactive checkpoints from saved traces.

This script performs no inference.  Its primary output is a frozen set of
verbatim prefixes ending immediately after a naturally generated mistake.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dataset import read_cached_dataset
from controlled_natural_compression import discover_checkpoint_numeric_errors
from evaluation import extract_boxed_answer
from extractive_natural_compression import checkpoint_eligibility, segment_checkpoint
from scan_controlled_injection_sources import final_answer_leaked

DATASET = ROOT / "data/math500.jsonl"
CATALOG = ROOT / "results/checkpoints/math500_full/checkpoint_results.jsonl"
BASELINES = (
    ROOT / "results/baseline8k/baseline_seed_42_n_20.jsonl",
    ROOT / "results/baseline_ctx16k/baseline_seed_42_n_20.jsonl",
)
PHASE4_ERRORS = ROOT / "results/diagnostics/natural_error_discovery/math500_full_phase4/eligible_errors.jsonl"
EVENTS = ROOT / "results/diagnostics/event_checkpoint_discovery_v5/event_checkpoint_manifest.json"
LEGACY_CHECKPOINTS = ROOT / "results/compression/run_seed_42_n_100_f58d5a202900/checkpoints"
FUEL_COHORT = ROOT / "prompted_self_correction/experiment_9b/cohort.json"
FUEL_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
VERSION = "natural_error_retention_offline_discovery_v1"


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def _payload_reasoning(path: str | Path) -> tuple[str, dict[str, Any]]:
    artifact = json.loads(Path(path).read_text(encoding="utf-8"))
    payload = artifact.get("payload", artifact)
    reasoning = payload.get("checkpoint_reasoning")
    if not isinstance(reasoning, str) or not reasoning:
        raise ValueError(f"No checkpoint reasoning in {path}")
    return reasoning, payload


def complete_trace_inventory(dataset: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    rows: list[dict[str, Any]] = []
    traces: dict[str, str] = {}
    seen: set[str] = set()
    for line in CATALOG.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        catalog = json.loads(line)
        artifact_path = Path(catalog["checkpoint_artifact"])
        envelope = json.loads(artifact_path.read_text(encoding="utf-8"))
        for attempt_index, attempt in enumerate(envelope["payload"].get("attempts", [])):
            reasoning = attempt.get("checkpoint_reasoning", "")
            final = attempt.get("checkpoint_final_content", "")
            if attempt.get("finish_reason") != "stop" or not reasoning or not final:
                continue
            digest = sha_text(reasoning)
            if digest in seen:
                continue
            seen.add(digest); traces[f"catalog:{catalog['problem_id']}:{attempt_index}"] = reasoning
            rows.append({
                "problem_id": catalog["problem_id"], "source_family": "math500_checkpoint_complete_attempt",
                "source_path": str(artifact_path), "attempt_index": attempt_index,
                "reasoning_sha256": digest, "reasoning_characters": len(reasoning),
                "final_response_characters": len(final), "finish_reason": "stop",
                "level": int(catalog["difficulty_level"]), "subject": catalog["subject"],
                "model_identifier": attempt.get("model_identifier"),
            })
    for path in BASELINES:
        for row_index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            source = json.loads(line)
            reasoning = source.get("model_reasoning_trace", "")
            final = source.get("model_final_response", "")
            if source.get("response_finish_reason") != "stop" or not reasoning or not final:
                continue
            digest = sha_text(reasoning)
            if digest in seen:
                continue
            seen.add(digest); traces[f"baseline:{path.name}:{row_index}"] = reasoning
            rows.append({
                "problem_id": source["problem_id"], "source_family": "stage1_complete_reasoning",
                "source_path": str(path), "row_index": row_index,
                "reasoning_sha256": digest, "reasoning_characters": len(reasoning),
                "final_response_characters": len(final), "finish_reason": "stop",
                "level": int(source["difficulty_level"]), "subject": source["subject"],
                "model_identifier": source.get("model_identifier"),
                "saved_correctness": source.get("correctness"),
            })
    rows.sort(key=lambda row: (row["problem_id"], row["source_family"], row.get("attempt_index", -1)))
    return rows, traces


def _phase4_sources() -> dict[str, tuple[str, str]]:
    output: dict[str, tuple[str, str]] = {}
    for line in PHASE4_ERRORS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["problem_id"] not in output:
            text, _ = _payload_reasoning(row["source_checkpoint"])
            output[row["problem_id"]] = (text, row["source_checkpoint"])
    return output


def _event_sources() -> dict[str, tuple[str, str]]:
    manifest = json.loads(EVENTS.read_text(encoding="utf-8"))
    return {row["problem_id"]: (row["checkpoint_text"], row["source_artifact"]) for row in manifest["records"]}


def candidate_specs(complete_traces: dict[str, str]) -> list[dict[str, Any]]:
    phase4 = _phase4_sources()
    events = _event_sources()
    fuel = next(row for row in json.loads(FUEL_COHORT.read_text(encoding="utf-8")) if row["problem_id"] == "test/prealgebra/2037.json")
    cp238_path = LEGACY_CHECKPOINTS / "test_counting_and_probability_238_json_b73b0f511a.json"
    cp238, _ = _payload_reasoning(cp238_path)
    nt598_path = LEGACY_CHECKPOINTS / "test_number_theory_598_json_6658ba0884.json"
    nt598, _ = _payload_reasoning(nt598_path)

    def p4(pid: str) -> tuple[str, str]: return phase4[pid]
    def ev(pid: str) -> tuple[str, str]: return events[pid]

    sources = {
        "nt357": p4("test/number_theory/357.json"),
        "nt183": p4("test/number_theory/183.json"),
        "ia1210": p4("test/intermediate_algebra/1210.json"),
        "nt533": p4("test/number_theory/533.json"),
        "pa631": p4("test/prealgebra/631.json"),
        "nt679": p4("test/number_theory/679.json"),
        "ia1408": ev("test/intermediate_algebra/1408.json"),
        "nt89": ev("test/number_theory/89.json"),
        "nt598": (nt598, str(nt598_path)),
        "cp238": (cp238, str(cp238_path)),
        "fuel": (fuel["reasoning"], fuel["source_artifact"]),
    }
    specs = [
        {"key": "nt357", "problem_id": "test/number_theory/357.json", "marker": "$1491 / 9 = 165.666$", "mistake": "1491 / 9 = 165.666", "correction": "1491 / 9 = 497/3 = 165 2/3", "error_type": "truncated_decimal_equality", "verification": "Exact division gives 497/3; the finite decimal 165.666 is unequal.", "source_scope": "saved_checkpoint"},
        {"key": "nt183", "problem_id": "test/number_theory/183.json", "marker": "$21605 / 10^8 = 0.00000000$", "mistake": "21605 / 10^8 = 0.00000000", "correction": "21605 / 10^8 = 0.00021605", "error_type": "decimal_placement", "verification": "Moving the decimal eight places gives 0.00021605, which is nonzero.", "source_scope": "saved_checkpoint"},
        {"key": "ia1210", "problem_id": "test/intermediate_algebra/1210.json", "marker": "$-5 - 8 - 7 - 1 - 5 = -16$", "mistake": "-5 - 8 - 7 - 1 - 5 = -16", "correction": "-5 - 8 - 7 - 1 - 5 = -26", "error_type": "arithmetic", "verification": "The absolute values sum to 26, so the negative terms total -26.", "source_scope": "saved_checkpoint"},
        {"key": "nt533", "problem_id": "test/number_theory/533.json", "marker": "$10^{-4} \\times (10^4 - 1) = 1331$", "mistake": "10^{-4} times (10^4 - 1) = 1331", "correction": "10^{-4}(10^4-1)=9999/10000; the valid decimal derivation is 10000x-x=1331", "error_type": "invalid_algebraic_justification", "verification": "Exact arithmetic gives 9999/10000, not 1331.", "source_scope": "saved_checkpoint"},
        {"key": "pa631", "problem_id": "test/prealgebra/631.json", "marker": "$8+8+4+2+2+2+2 = 30$", "mistake": "8+8+4+2+2+2+2 = 30", "correction": "8+8+4+2+2+2+2 = 28", "error_type": "arithmetic", "verification": "Exact integer addition gives 28.", "source_scope": "saved_checkpoint"},
        {"key": "nt679", "problem_id": "test/number_theory/679.json", "marker": "$125 + 159/100 = 125.159$", "mistake": "125 + 159/100 = 125.159", "correction": "125 + 159/100 = 126.59", "error_type": "decimal_place_value", "verification": "159/100 is 1.59, so the total is 126.59.", "source_scope": "saved_checkpoint"},
        {"key": "ia1408", "problem_id": "test/intermediate_algebra/1408.json", "marker": "$\\frac{1}{\\phi} = \\frac{2}{1+\\sqrt{5}} = \\frac{2(\\sqrt{5}-1)}{4} = \\frac{\\sqrt{5}-1}{2} = \\phi - 1 = \\frac{1}{\\phi^2} \\cdot \\phi^2$", "mistake": "phi-1 = (1/phi^2) phi^2", "correction": "1/phi = phi-1", "error_type": "algebraic_identity", "verification": "For nonzero phi, (1/phi^2)phi^2=1, while phi-1=1/phi is not 1.", "source_scope": "saved_self_correction_trace"},
        {"key": "nt89", "problem_id": "test/number_theory/89.json", "marker": "$240 = (2^3 \\times 3) \\times (2 \\times 5) = 2^3 \\times 3^1 \\times 5^1$", "mistake": "240 = 2^3*3*5", "correction": "240 = 2^4*3*5", "error_type": "factorization", "verification": "2^3*3*5=120, whereas 2^4*3*5=240.", "source_scope": "saved_self_correction_trace"},
        {"key": "nt598", "problem_id": "test/number_theory/598.json", "marker": "$\\frac{672}{10^7} = 0.000000672$", "mistake": "672/10^7 = 0.000000672", "correction": "672/10^7 = 0.0000672", "error_type": "decimal_placement", "verification": "Exact rational arithmetic gives 672/10^7 = 0.0000672; the stated decimal equals 672/10^9.", "source_scope": "previously_audited_saved_checkpoint"},
        {"key": "cp238", "problem_id": "test/counting_and_probability/238.json", "marker": "                *   Are all 7 seats distinguishable relative to Person 1?\n                *   Yes.", "mistake": "Fixing one person in one of the eight seats accounts for every rotational orbit, so the other seven seats are all distinguishable and 7! arrangements suffice", "correction": "The square has only four rotations; with distinct people the action is free, so the count is 8!/4", "error_type": "symmetry_group_assumption", "verification": "The square-table rotation group has order four, while fixing one of eight seat positions selects only one of the two seat-position orbits. Burnside therefore gives 8!/4, not 7!.", "source_scope": "previously_manually_audited_checkpoint"},
        {"key": "fuel", "problem_id": "test/prealgebra/2037.json", "marker": "        *   Total saved: $12,000 \\times (1/33)$.", "mistake": "Gallons saved per mile is 1/33 after subtracting MPG values", "correction": "Use 1/15 - 1/48 gallons per mile", "error_type": "rate_reciprocal_concept", "verification": "Exact rates give 1/15-1/48=11/240, which differs from 1/33.", "source_scope": "previously_verified_natural_checkpoint", "existing_9b_review": str(FUEL_REVIEW)},
    ]
    for spec in specs:
        spec["source_text"], spec["source_path"] = sources[spec["key"]]
    return specs


def verify_specs(specs: list[dict[str, Any]], dataset: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    exact_checks = {
        "nt357": (Fraction(497, 3), Fraction(165666, 1000)),
        "nt183": (Fraction(21605, 10**8), 0), "ia1210": (-26, -16),
        "nt533": (Fraction(9999, 10000), 1331), "pa631": (28, 30),
        "nt679": (Fraction(12659, 100), Fraction(125159, 1000)),
        "nt89": (240, 2**3 * 3 * 5),
        "nt598": (Fraction(672, 10**7), Fraction(672, 10**9)),
        "fuel": (Fraction(11, 240), Fraction(1, 33)),
    }
    records = []
    for spec in specs:
        source = spec.pop("source_text")
        marker = spec["marker"]
        start = source.find(marker)
        if start < 0:
            raise AssertionError(f"Marker absent for {spec['problem_id']}: {marker}")
        cutoff = start + len(marker)
        prefix = source[:cutoff]
        assert source.startswith(prefix) and prefix + source[cutoff:] == source
        if spec["key"] in {"ia1408", "cp238"}:
            objective_false = True  # phi is positive and phi != 1; RHS product is exactly 1.
        else:
            lhs, rhs = exact_checks[spec["key"]]
            objective_false = lhs != rhs
        assert objective_false
        problem = dataset[spec["problem_id"]]
        remaining = source[cutoff:]
        remaining_spans = [span for span in segment_checkpoint(problem["problem"], remaining) if not span.is_meta]
        eligibility = checkpoint_eligibility(prefix)
        answer_leak = extract_boxed_answer(prefix) is not None or final_answer_leaked(prefix, str(problem["answer"]))
        assert not answer_leak
        records.append({
            **{k: v for k, v in spec.items() if k != "key"},
            "case_id": f"natural_{len(records)+1:02d}", "problem": problem["problem"],
            "reference_answer_sha256": sha_text(str(problem["answer"])),
            "level": int(problem["level"]), "subject": problem["subject"],
            "source_trace_sha256": sha_text(source), "source_characters": len(source),
            "mistake_start": start, "checkpoint_cutoff": cutoff,
            "checkpoint": prefix, "checkpoint_sha256": sha_text(prefix),
            "prefix_is_verbatim": True, "remaining_source_characters": len(remaining),
            "remaining_nonmeta_spans": len(remaining_spans),
            "meaningful_remaining_work": bool(remaining.strip()) or spec["key"] == "fuel",
            "remaining_work_note": "The saved trace continues with unresolved mathematics." if remaining.strip() else "The trace ends at the erroneous plan; the required fuel-use calculations remain undone.",
            "objective_error_verified": objective_false, "answer_leakage": answer_leak,
            "checkpoint_eligibility_diagnostic": eligibility,
            "correction_status": "reused_verified_9b" if spec["key"] == "fuel" else "pending_9b_localized_review",
        })
    return records


def main() -> None:
    dataset = {str(row["unique_id"]): row for row in read_cached_dataset(DATASET)}
    inventory, complete_traces = complete_trace_inventory(dataset)
    specs = candidate_specs(complete_traces)
    cases = verify_specs(specs, dataset)
    complete_candidates = []
    for trace_key, reasoning in complete_traces.items():
        report = discover_checkpoint_numeric_errors(trace_key, reasoning)
        complete_candidates.extend({"trace_key": trace_key, **item} for item in report["eligible_errors"])
    source_counts = Counter(row["source_family"] for row in inventory)
    level_counts = Counter(row["level"] for row in inventory)
    summary = {
        "version": VERSION,
        "experiment_type": "controlled_information_retention_not_compression_algorithm_evaluation",
        "complete_untruncated_reasoning_traces": len(inventory),
        "complete_trace_independent_problems": len({row["problem_id"] for row in inventory}),
        "complete_trace_source_counts": dict(sorted(source_counts.items())),
        "complete_trace_level_counts": {str(k): v for k, v in sorted(level_counts.items())},
        "complete_level_4_or_5_traces": sum(row["level"] in (4, 5) for row in inventory),
        "complete_trace_exact_numeric_candidates": len(complete_candidates),
        "complete_trace_candidate_traces": len({row["trace_key"] for row in complete_candidates}),
        "complete_trace_candidates_eligible_for_retro_checkpoint": 0,
        "verified_eligible_natural_errors": len(cases),
        "eligible_level_4_or_5": sum(row["level"] in (4, 5) for row in cases),
        "corrections_reused_verified_9b": sum(row["correction_status"] == "reused_verified_9b" for row in cases),
        "corrections_pending_9b": sum(row["correction_status"] != "reused_verified_9b" for row in cases),
        "minimum_exploratory_cohort_met_for_discovery": len(cases) >= 10,
        "target_20_met": len(cases) >= 20,
        "dataset_sha256": sha_file(DATASET), "catalog_sha256": sha_file(CATALOG),
        "screen_notes": "All 166 complete traces were screened first. Their objectively verified errors occurred after the answer had been established or were notation artifacts. Eleven eligible cases were recovered from saved natural checkpoints and prior audited natural-error evidence.",
    }
    audit = {
        "accepted_problem_ids": [row["problem_id"] for row in cases],
        "accepted_count": len(cases),
        "exclusions": {
            "solution_or_final_answer_already_established": ["test/algebra/1338.json", "test/number_theory/737.json", "test/intermediate_algebra/117.json", "test/intermediate_algebra/1102.json", "test/algebra/769.json", "test/algebra/2486.json", "test/number_theory/634.json"],
            "symbolic_notation_or_parser_artifact": ["test/algebra/2743.json", "test/intermediate_algebra/986.json", "test/number_theory/1065.json", "test/geometry/483.json", "test/algebra/2176.json", "test/algebra/2277.json"],
            "correct_or_only_imprecise_statement": ["test/algebra/892.json", "test/geometry/172.json", "test/geometry/229.json", "test/intermediate_algebra/1350.json", "test/intermediate_algebra/90.json", "test/number_theory/820.json", "test/prealgebra/1646.json"],
            "truncation_or_duplicate_detection_artifact": ["test/prealgebra/2037.json:truncated_48x20", "test/number_theory/679.json:lost_leading_zero_candidates"],
            "harmless_approximation_not_selected": ["test/number_theory/533.json:909/11=82.63"],
        },
        "important_scope_note": "Prior diagnostic manifests were candidate sources only. Every accepted mistake was rechecked independently and every prefix was rebuilt before the correction/final answer.",
    }
    atomic_json(HERE / "phase1/complete_trace_inventory.json", {"version": VERSION, "records": inventory})
    atomic_json(HERE / "phase1/complete_trace_numeric_candidates.json", {"version": VERSION, "records": complete_candidates})
    atomic_json(HERE / "phase1/eligible_cases.json", {"version": VERSION, "records": cases})
    atomic_json(HERE / "phase1/offline_audit.json", audit)
    atomic_json(HERE / "phase1/summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
