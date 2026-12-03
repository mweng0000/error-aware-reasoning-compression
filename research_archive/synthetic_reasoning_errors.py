"""Frozen controlled-synthetic reasoning-error dataset support.

The JSONL artifact is human-authored and contains no model-generated text.  This
module validates its mathematical evidence and constructs the four experimental
states deterministically.  It is intentionally separate from natural-error code.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import sympy as sp
from sympy.ntheory.modular import crt


SYNTHETIC_DATASET_VERSION = "synthetic_reasoning_errors_v2_grounded_references"
SYNTHETIC_STATE_VERSION = "controlled_synthetic_states_v2_grounded_checkpoints"
CATEGORIES = (
    "arithmetic_calculations",
    "algebraic_manipulation",
    "fractions_rational_expressions",
    "exponents_radicals",
    "modular_arithmetic",
    "sequences_series",
)
CONDITIONS = (
    "no_compression",
    "standard_compression",
    "correction_only",
    "error_aware_compression",
)


def canonical_record(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def dataset_fingerprint(records: list[dict[str, Any]]) -> str:
    payload = "\n".join(canonical_record(record) for record in records) + "\n"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_dataset(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"Line {line_number} is not a JSON object")
            records.append(value)
    return records


def _sympy_truth(left: str, right: str) -> bool:
    return sp.simplify(sp.sympify(left) - sp.sympify(right)) == 0


def verify_reference_answer(record: dict[str, Any]) -> dict[str, Any]:
    check = record.get("reference_verification") or {}
    method = str(check.get("method") or "sympy_exact_expression")
    expected = sp.sympify(str(record["reference_answer"]))
    try:
        if method == "sympy_exact_expression":
            derived = sp.sympify(str(check["expression"]))
        elif method in {"sympy_solve_single", "sympy_solve_then_expression"}:
            symbol = sp.Symbol(str(check["symbol"]), real=True)
            locals_map = {str(check["symbol"]): symbol}
            left = sp.sympify(str(check["lhs"]), locals=locals_map)
            right = sp.sympify(str(check["rhs"]), locals=locals_map)
            solutions = sp.solve(sp.Eq(left, right), symbol)
            if len(solutions) != 1:
                return {"status": "invalid", "method": method, "reason": "equation_did_not_have_one_supported_solution"}
            derived = solutions[0]
            if method == "sympy_solve_then_expression":
                derived = sp.sympify(str(check["result_expression"]), locals=locals_map).subs(symbol, derived)
        elif method == "sympy_solve_system_then_expression":
            symbol_names = [str(value) for value in check["symbols"]]
            symbols = [sp.Symbol(name, real=True) for name in symbol_names]
            locals_map = dict(zip(symbol_names, symbols))
            equations = [
                sp.Eq(
                    sp.sympify(str(equation["lhs"]), locals=locals_map),
                    sp.sympify(str(equation["rhs"]), locals=locals_map),
                )
                for equation in check["equations"]
            ]
            solutions = sp.solve(equations, symbols, dict=True)
            if len(solutions) != 1:
                return {"status": "invalid", "method": method, "reason": "system_did_not_have_one_supported_solution"}
            derived = sp.sympify(str(check["result_expression"]), locals=locals_map).subs(solutions[0])
        elif method == "modular_pow":
            derived = sp.Integer(pow(int(check["base"]), int(check["exponent"]), int(check["modulus"])))
        elif method == "modular_linear_inverse":
            modulus = int(check["modulus"])
            derived = sp.Integer((pow(int(check["coefficient"]), -1, modulus) * int(check["rhs"])) % modulus)
        elif method == "chinese_remainder":
            result = crt(
                [int(value) for value in check["moduli"]],
                [int(value) for value in check["residues"]],
                check=True,
            )
            if result is None:
                return {"status": "invalid", "method": method, "reason": "crt_had_no_solution"}
            derived = sp.Integer(result[0] % result[1])
        elif method == "affine_recurrence":
            value = sp.sympify(str(check["initial_value"]))
            for _ in range(1, int(check["target_index"])):
                value = sp.sympify(str(check["multiplier"])) * value + sp.sympify(str(check["offset"]))
            derived = sp.simplify(value)
        else:
            return {"status": "unsupported", "method": method, "reason": "unknown_reference_verification_method"}
    except Exception as exc:
        return {"status": "invalid", "method": method, "reason": f"reference_verification_exception:{type(exc).__name__}"}
    valid = sp.simplify(derived - expected) == 0
    return {
        "status": "verified" if valid else "rejected",
        "method": method,
        "derived_answer": str(derived),
        "expected_answer": str(expected),
        "reason": "independent derivation matches reference answer" if valid else "derived answer differs from reference answer",
    }


def verify_record_error(record: dict[str, Any]) -> dict[str, Any]:
    evidence = record.get("verification") or {}
    method = str(evidence.get("method") or "")
    try:
        if method == "sympy_exact_equality":
            bad_true = _sympy_truth(str(evidence["lhs"]), str(evidence["incorrect_rhs"]))
            correction_true = _sympy_truth(str(evidence["lhs"]), str(evidence["correct_rhs"]))
        elif method == "integer_mod_equality":
            modulus = int(evidence["modulus"])
            lhs = int(evidence["lhs"])
            bad_true = lhs % modulus == int(evidence["incorrect_rhs"]) % modulus
            correction_true = lhs % modulus == int(evidence["correct_rhs"]) % modulus
        else:
            return {"status": "unsupported", "method": method, "reason": "unknown_verification_method"}
    except Exception as exc:
        return {"status": "invalid", "method": method, "reason": f"verification_exception:{type(exc).__name__}"}
    return {
        "status": "verified" if not bad_true and correction_true else "rejected",
        "method": method,
        "incorrect_claim_truth": bad_true,
        "correction_truth": correction_true,
        "reason": "incorrect claim is false and correction is exact" if not bad_true and correction_true else "truth requirements failed",
    }


def build_states(record: dict[str, Any]) -> dict[str, str]:
    progress = "\n".join(f"- {item}" for item in record["established_valid_progress"])
    base = (
        "Established correct progress:\n"
        f"{progress}\n"
        f"- Current verified fact: {record['verified_correction']}\n"
        f"Next objective: {record['next_objective']}"
    )
    correction_only = (
        f"{base}\nCorrection status: the current verified fact repairs an earlier calculation; "
        "continue from the corrected fact."
    )
    error_aware = (
        f"{correction_only}\nRejected error: {record['injected_mistake']} "
        "This rejected step is false and must not be reused."
    )
    return {
        "no_compression": str(record["synthetic_checkpoint"]),
        "standard_compression": base,
        "correction_only": correction_only,
        "error_aware_compression": error_aware,
    }


def synthetic_verification_outcome(record: dict[str, Any]) -> dict[str, Any]:
    evidence = record["verification"]
    matcher_equation = f"{evidence['lhs']} = {evidence['incorrect_rhs']}"
    return {
        "candidate_error_id": f"{record['problem_id']}_E1",
        "source_excerpt": record["injected_mistake"],
        "relevant_reasoning_excerpt": record["injected_mistake"],
        "incorrect_equation": record["injected_mistake"],
        "claimed_incorrect_step": matcher_equation,
        "correct_equation": record["verified_correction"],
        "proposed_correction": record["verified_correction"],
        "validated_correction": record["verified_correction"],
        "error_type": record["error_category"],
        "error_type_code": record["error_category"],
        "verification_status": "verified",
        "verification_method": evidence["method"],
        "verification_reason": "Frozen synthetic evidence independently checked during dataset validation.",
        "verification_details": {"synthetic": True, "dataset_version": SYNTHETIC_DATASET_VERSION},
    }


def validate_dataset(
    records: list[dict[str, Any]],
    token_counter: Callable[[str], Any] | None = None,
    token_budget: int = 256,
) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    ids: set[str] = set()
    categories = Counter()
    difficulties = Counter()
    structures = Counter()
    rows: list[dict[str, Any]] = []
    required = {
        "problem_id", "problem", "reference_answer", "category", "difficulty",
        "synthetic_checkpoint", "established_valid_progress", "injected_mistake",
        "verified_correction", "remaining_reasoning_steps", "next_objective",
        "error_category", "error_structure", "verification", "reference_verification",
    }
    for record in records:
        problem_id = str(record.get("problem_id") or "<missing>")
        missing = sorted(required - set(record))
        if missing:
            failures.append({"problem_id": problem_id, "reason": f"missing_fields:{','.join(missing)}"})
            continue
        if problem_id in ids:
            failures.append({"problem_id": problem_id, "reason": "duplicate_problem_id"})
        ids.add(problem_id)
        categories[str(record["category"])] += 1
        difficulties[str(record["difficulty"])] += 1
        structures[str(record["error_structure"])] += 1
        verification = verify_record_error(record)
        if verification["status"] != "verified":
            failures.append({"problem_id": problem_id, "reason": f"error_not_verified:{verification['reason']}"})
        reference_result = verify_reference_answer(record)
        if reference_result["status"] != "verified":
            failures.append({"problem_id": problem_id, "reason": "reference_answer_check_failed"})
        if len(record["remaining_reasoning_steps"]) < 2:
            failures.append({"problem_id": problem_id, "reason": "fewer_than_two_remaining_steps"})
        if bool(record.get("correction_directly_reveals_final_answer")):
            failures.append({"problem_id": problem_id, "reason": "correction_reveals_final_answer"})
        correction_tail = str(record["verified_correction"]).rsplit("=", 1)[-1]
        normalized_tail = "".join(correction_tail.replace("(mod", " ").split()).strip(".$")
        normalized_answer = "".join(str(record["reference_answer"]).split()).strip(".$")
        if normalized_tail == normalized_answer:
            failures.append({"problem_id": problem_id, "reason": "correction_rhs_matches_reference_answer"})
        checkpoint = str(record["synthetic_checkpoint"])
        if str(record["injected_mistake"]) not in checkpoint or str(record["verified_correction"]) not in checkpoint:
            failures.append({"problem_id": problem_id, "reason": "checkpoint_missing_error_or_correction"})
        if "\\boxed" in checkpoint or "final answer" in checkpoint.lower():
            failures.append({"problem_id": problem_id, "reason": "checkpoint_contains_final_answer_marker"})
        states = build_states(record)
        if record["injected_mistake"] in states["standard_compression"] or record["injected_mistake"] in states["correction_only"]:
            failures.append({"problem_id": problem_id, "reason": "rejected_error_leaked_outside_error_aware"})
        if record["injected_mistake"] not in states["error_aware_compression"]:
            failures.append({"problem_id": problem_id, "reason": "error_aware_missing_rejected_error"})
        if record["verified_correction"] not in states["standard_compression"]:
            failures.append({"problem_id": problem_id, "reason": "standard_missing_corrected_fact"})
        token_counts: dict[str, int | None] = {condition: None for condition in CONDITIONS}
        if token_counter is not None:
            for condition in CONDITIONS[1:]:
                result = token_counter(states[condition])
                count = getattr(result, "token_count", None)
                available = bool(getattr(result, "available", False))
                token_counts[condition] = int(count) if available and count is not None else None
                if token_counts[condition] is None:
                    failures.append({"problem_id": problem_id, "reason": f"tokenization_unavailable:{condition}"})
                elif token_counts[condition] > token_budget:
                    failures.append({"problem_id": problem_id, "reason": f"summary_budget_exceeded:{condition}"})
        rows.append({"problem_id": problem_id, "verification": verification, "reference_verification": reference_result, "states": states, "token_counts": token_counts})
    if len(records) != 30:
        failures.append({"problem_id": "<dataset>", "reason": f"expected_30_records_got_{len(records)}"})
    for category in CATEGORIES:
        if categories[category] != 5:
            failures.append({"problem_id": "<dataset>", "reason": f"category_{category}_count_{categories[category]}"})
    return {
        "dataset_version": SYNTHETIC_DATASET_VERSION,
        "state_version": SYNTHETIC_STATE_VERSION,
        "dataset_fingerprint": dataset_fingerprint(records),
        "record_count": len(records),
        "category_distribution": dict(sorted(categories.items())),
        "difficulty_distribution": dict(sorted(difficulties.items())),
        "error_structure_distribution": dict(sorted(structures.items())),
        "valid": not failures,
        "failures": failures,
        "records": rows,
    }
