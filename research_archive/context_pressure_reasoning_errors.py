"""Phase 6 controlled context-pressure dataset and deterministic summaries.

The authored JSONL contains mathematical facts and error evidence.  This module
materializes long checkpoints, verifies references/errors, and selects complete
dependency-closed facts under an exact model-token budget.  It never uses the
reference answer while ranking or constructing a continuation state.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import sympy as sp
from sympy.ntheory.modular import crt


DATASET_VERSION = "context_pressure_reasoning_errors_v4_final_preflight"
FACT_POLICY_VERSION = "dependency_closed_priority_greedy_v4_128_fit"
STATE_VERSION = "context_pressure_states_v4_shared_corrections"
CONDITIONS = ("no_compression", "standard_compression", "correction_only", "error_aware_compression")
COMPRESSED_CONDITIONS = CONDITIONS[1:]
DEFAULT_BUDGETS = (128, 256)
CATEGORIES = (
    "algebra_systems",
    "modular_number_theory",
    "combinatorics_probability",
    "sequences_recurrences",
    "rational_exponents_radicals",
)

# Model-facing checkpoints stop before late-stage arithmetic/verification facts.
# The full fact inventory remains in the offline audit.  This moves the partial
# state earlier without inventing or padding content.
CHECKPOINT_FACT_IDS: dict[str, tuple[str, ...]] = {
    "pressure_algebra_01": ("F1", "F2", "F3", "F4", "F5", "F6"),
    "pressure_algebra_02": ("F1", "F2", "F3", "F4", "F7"),
    "pressure_algebra_03": ("F1", "F2", "F3", "F4"),
    "pressure_algebra_04": ("F1", "F2", "F3", "F4"),
    "pressure_number_01": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_number_02": ("F1", "F2", "F3", "F4", "F5", "F6"),
    "pressure_number_03": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_number_04": ("F1", "F2", "F3", "F4", "F5", "F6"),
    "pressure_comb_01": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_comb_02": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_comb_03": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_comb_04": ("F1", "F2", "F3", "F4", "F5", "F6"),
    "pressure_sequence_01": ("F1", "F2", "F3", "F4"),
    "pressure_sequence_02": ("F1", "F2", "F3", "F4", "F5"),
    "pressure_sequence_03": ("F1", "F2", "F3", "F4"),
    "pressure_sequence_04": ("F1", "F2", "F3", "F4"),
    "pressure_expression_01": ("F1", "F2", "F3", "F4"),
    "pressure_expression_02": ("F1", "F2", "F3"),
    "pressure_expression_03": ("F1", "F2", "F3", "F4"),
    "pressure_expression_04": ("F1", "F2", "F3", "F4"),
}

# Concise, authored representations for the mandatory correction closures that
# exceeded 128 model tokens in v1.  These are complete facts, not truncations.
CONCISE_FACT_CONTENT: dict[str, dict[str, str]] = {
    "pressure_algebra_01": {"F1": "s1=12; s2=44; s3=48.", "F2": "p3=x^3+y^3+z^3.", "F4": "Use Newton's third identity with p1=s1.", "F5": "p2=s1^2-2*s2=56."},
    "pressure_algebra_02": {"F1": "P(t)=product(t-ri); P(-1) is nonzero.", "F2": "P'(a)/P(a)=sum 1/(a-ri).", "F3": "Convert the requested reciprocals at a=-1."},
    "pressure_algebra_03": {"F1": "s=x+y=7; x^2+y^2=29.", "F2": "xy=(s^2-29)/2=10.", "F3": "Use the cubic-sum identity."},
    "pressure_number_01": {"F1": "7x≡5(mod 26); gcd(7,26)=1.", "F2": "26=3*7+5;7=5+2;5=2*2+1.", "F3": "1=3*26-11*7."},
    "pressure_number_02": {"F1": "CRT applies to coprime moduli 7,8,9.", "F2": "Set n=3+8k; impose n≡4 (mod 9).", "F3": "Solve the reduced congruence for k modulo 9."},
    "pressure_number_03": {"F1": "Use CRT modulo 8 and 125.", "F3": "Euler exponent reduction applies because gcd(13,125)=1."},
    "pressure_sequence_03": {"F1": "S_n=sum_{k=1}^n k/2^k.", "F2": "Differentiate the finite geometric sum.", "F3": "Use the resulting finite weighted-sum identity."},
    "pressure_expression_04": {"F1": "Let y=log_2(x)>0, so x=2^y.", "F2": "Then x^(log_2 x)=2^(y^2).", "F3": "Since 16=2^4, y^2=4."},
}

CONCISE_NEXT_OBJECTIVE: dict[str, str] = {
    "pressure_algebra_01": "Evaluate and cross-check p3.",
    "pressure_algebra_02": "Evaluate and reduce the rational target.",
    "pressure_algebra_03": "Evaluate the identity and check symmetry.",
    "pressure_number_01": "Reduce x; verify.",
    "pressure_number_02": "Finish CRT and verify the least positive solution.",
    "pressure_number_03": "Finish modular multiplication and CRT.",
    "pressure_sequence_03": "Evaluate and reduce S_10.",
    "pressure_expression_04": "Recover x and check the original equation.",
}


def canonical_record(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def dataset_fingerprint(records: list[dict[str, Any]]) -> str:
    policy = canonical_record({
        "dataset_version": DATASET_VERSION, "state_version": STATE_VERSION,
        "fact_policy_version": FACT_POLICY_VERSION,
        "checkpoint_fact_ids": CHECKPOINT_FACT_IDS,
        "concise_fact_content": CONCISE_FACT_CONTENT,
        "concise_next_objective": CONCISE_NEXT_OBJECTIVE,
    })
    payload = policy + "\n" + "\n".join(canonical_record(row) for row in records) + "\n"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_dataset(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"Line {number} is not an object")
            rows.append(value)
    return rows


def construct_checkpoint(record: dict[str, Any]) -> str:
    """Render a detailed partial solution without consulting the reference answer."""
    allowed = set(CHECKPOINT_FACT_IDS.get(str(record["problem_id"]), ()))
    checkpoint_facts = [f for f in record["facts"] if not allowed or str(f["fact_id"]) in allowed]
    lines = [
        "Partial reasoning checkpoint (the problem is not yet solved):",
    ]
    for fact in checkpoint_facts:
        lines.append(f"[{fact['fact_id']}] {fact['content']}")
    lines.append("Rejected reasoning that has been checked independently:")
    for error in record["errors"]:
        lines.append(
            f"[{error['error_id']}] Rejected mistake: {error['mistake']} "
            f"This is false because {error['justification']} "
            f"Verified correction: {error['correction']} The correction is the fact "
            f"{error['correction_fact_id']} above, not a completed solution."
        )
    lines.append("Unresolved subgoals that still require substantive reasoning:")
    lines.extend(f"- {goal}" for goal in record["remaining_subgoals"])
    lines.append(
        "The target value has not been established. Continue only after checking domain restrictions, "
        "case completeness, and the dependencies of whichever facts remain available."
    )
    return "\n".join(lines)


def _sympy(value: Any) -> sp.Expr:
    k = sp.Symbol("k", integer=True)
    return sp.sympify(
        str(value),
        locals={"k": k, "sum": sp.summation, "floor": sp.floor, "binomial": sp.binomial, "factorial": sp.factorial},
    )


def verify_reference(record: dict[str, Any]) -> dict[str, Any]:
    """Independently derive the reference from problem parameters in the record."""
    check = record.get("reference_verification") or {}
    method = str(check.get("method") or "")
    try:
        if method == "sympy_expression":
            derived = sp.simplify(_sympy(check["expression"]))
        elif method == "modular_pow":
            derived = sp.Integer(pow(int(check["base"]), int(check["exponent"]), int(check["modulus"])))
        elif method == "modular_linear":
            modulus = int(check["modulus"])
            derived = sp.Integer((pow(int(check["coefficient"]), -1, modulus) * int(check["rhs"])) % modulus)
        elif method == "crt":
            result = crt([int(x) for x in check["moduli"]], [int(x) for x in check["residues"]], check=True)
            if result is None:
                return {"status": "invalid", "method": method, "reason": "no CRT solution"}
            derived = sp.Integer(result[0] % result[1])
        elif method == "recurrence":
            values = [_sympy(value) for value in check["initial_values"]]
            target = int(check["target_index"])
            coefficients = [_sympy(value) for value in check["coefficients"]]
            offset = _sympy(check.get("offset", 0))
            while len(values) < target:
                window = values[-len(coefficients):]
                values.append(sp.simplify(sum(c * v for c, v in zip(coefficients, reversed(window))) + offset))
            derived = values[target - 1]
        else:
            return {"status": "unsupported", "method": method, "reason": "unknown method"}
        expected = _sympy(record["reference_answer"])
        valid = sp.simplify(derived - expected) == 0
        return {
            "status": "verified" if valid else "rejected", "method": method,
            "derived_answer": str(derived), "expected_answer": str(expected),
            "reason": "independent derivation matches" if valid else "independent derivation differs",
        }
    except Exception as exc:
        return {"status": "invalid", "method": method, "reason": f"{type(exc).__name__}: {exc}"}


def verify_errors(record: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for error in record.get("errors", []):
        evidence = error.get("verification") or {}
        method = str(evidence.get("method") or "")
        try:
            if method == "false_vs_true_expression":
                bad = sp.simplify(_sympy(evidence["incorrect_lhs"]) - _sympy(evidence["incorrect_rhs"])) == 0
                good = sp.simplify(_sympy(evidence["correct_lhs"]) - _sympy(evidence["correct_rhs"])) == 0
            elif method == "false_vs_true_modular":
                modulus = int(evidence["modulus"])
                bad = int(evidence["incorrect_lhs"]) % modulus == int(evidence["incorrect_rhs"]) % modulus
                good = int(evidence["correct_lhs"]) % modulus == int(evidence["correct_rhs"]) % modulus
            else:
                results.append({"error_id": error.get("error_id"), "status": "unsupported", "method": method})
                continue
            results.append({
                "error_id": error["error_id"], "status": "verified" if not bad and good else "rejected",
                "method": method, "incorrect_claim_truth": bad, "correction_truth": good,
            })
        except Exception as exc:
            results.append({"error_id": error.get("error_id"), "status": "invalid", "method": method, "reason": type(exc).__name__})
    return results


def _count(counter: Callable[[str], Any], text: str) -> tuple[int | None, dict[str, Any]]:
    result = counter(text)
    available = bool(getattr(result, "available", False))
    value = getattr(result, "token_count", None)
    return (int(value) if available and value is not None else None), {
        "available": available, "method": getattr(result, "method", None),
        "error": getattr(result, "error", None), "elapsed_seconds": getattr(result, "elapsed_seconds", None),
    }


def _fact_line(
    problem_id: str, fact: dict[str, Any], condition: str,
    corrections: dict[str, dict[str, Any]],
) -> str:
    correction = corrections.get(str(fact["fact_id"]))
    if correction:
        # Mathematical content is identical in all compressed conditions.  The
        # treatment changes only whether correction history is explicitly named.
        prefix = "Verified correction " if condition in {"correction_only", "error_aware_compression"} else ""
        return f"{prefix}{fact['fact_id']}: {correction['correction']}"
    content = CONCISE_FACT_CONTENT.get(problem_id, {}).get(
        str(fact["fact_id"]), str(fact["content"])
    )
    return f"{fact['fact_id']}: {content}"


def _dependency_closure(fact_id: str, by_id: dict[str, dict[str, Any]]) -> set[str]:
    pending = [fact_id]
    closure: set[str] = set()
    while pending:
        current = pending.pop()
        if current in closure:
            continue
        closure.add(current)
        pending.extend(str(dep) for dep in by_id[current].get("dependencies", []))
    return closure


def contains_exact_error_claim(text: str, claim: str) -> bool:
    """Match a complete false claim, not a prefix inside a corrected formula.

    For example, ``...-3xy`` must not match ``...-3xy(x+y)``.  The explicit
    rejected-error line ends at the claim and therefore still matches.
    """
    start = 0
    while True:
        index = text.find(claim, start)
        if index < 0:
            return False
        end = index + len(claim)
        following = text[end:end + 1]
        if not following or following.isspace() or following in ".,;:!?)]}":
            return True
        start = index + 1


def construct_summary(
    record: dict[str, Any], condition: str, budget: int, token_counter: Callable[[str], Any]
) -> dict[str, Any]:
    """Greedily select complete dependency-closed facts after reserving treatment text."""
    if condition not in COMPRESSED_CONDITIONS:
        raise ValueError(f"Not a compressed condition: {condition}")
    problem_id = str(record["problem_id"])
    available = set(CHECKPOINT_FACT_IDS.get(problem_id, ()))
    by_id = {
        str(f["fact_id"]): f for f in record["facts"]
        if not available or str(f["fact_id"]) in available
    }
    correction_by_id = {str(error["correction_fact_id"]): error for error in record["errors"]}
    correction_ids = set(correction_by_id)
    ranked = sorted(by_id, key=lambda fid: (-int(by_id[fid]["priority"]), fid))
    selected: set[str] = set()
    omitted_by_budget: list[str] = []

    def render(ids: set[str]) -> str:
        ordered = [fid for fid in ranked if fid in ids]
        lines = ["Progress:"]
        lines.extend(
            _fact_line(problem_id, by_id[fid], condition, correction_by_id)
            for fid in ordered
        )
        if condition == "error_aware_compression":
            for error in record["errors"]:
                lines.append(f"Rejected {error['error_id']}: {error['mistake']}")
        lines.append("Next: " + CONCISE_NEXT_OBJECTIVE.get(problem_id, str(record["next_objective"])))
        return "\n".join(lines)

    # Corrections are necessary valid facts in every treatment; dependencies are mandatory too.
    mandatory: set[str] = set()
    for fact_id in correction_ids:
        mandatory.update(_dependency_closure(fact_id, by_id))
    selected.update(mandatory)
    mandatory_text = render(selected)
    mandatory_count, mandatory_measurement = _count(token_counter, mandatory_text)
    if mandatory_count is None or mandatory_count > budget:
        retained = [fid for fid in ranked if fid in selected]
        omitted = [fid for fid in ranked if fid not in selected]
        return {
            "condition": condition, "summary_text": mandatory_text, "summary_valid": False,
            "validation_violations": ["mandatory_treatment_information_exceeds_budget" if mandatory_count is not None else "tokenization_unavailable"],
            "summary_token_count": mandatory_count, "summary_token_budget": budget,
            "retained_fact_ids": retained, "omitted_fact_ids": omitted,
            "retained_valid_fact_count": len(retained), "omitted_valid_fact_count": len(omitted),
            "retained_valid_fact_proportion": len(retained) / len(by_id) if by_id else None,
            "retained_error_information_token_cost": None,
            "dependency_violations": [], "omitted_by_budget_attempts": [],
            "measurement": mandatory_measurement,
        }
    for fact_id in ranked:
        if fact_id in selected:
            continue
        candidate = selected | _dependency_closure(fact_id, by_id)
        count, _ = _count(token_counter, render(candidate))
        if count is not None and count <= budget:
            selected = candidate
        else:
            omitted_by_budget.append(fact_id)
    text = render(selected)
    count, measurement = _count(token_counter, text)
    retained = [fid for fid in ranked if fid in selected]
    omitted = [fid for fid in ranked if fid not in selected]
    dependency_violations = [
        f"{fid}->{dep}" for fid in retained for dep in by_id[fid].get("dependencies", []) if dep not in selected
    ]
    contains_errors = [contains_exact_error_claim(text, error["mistake"]) for error in record["errors"]]
    corrections_present = [error["correction"] in text or error["correction_fact_id"] in selected for error in record["errors"]]
    violations: list[str] = []
    if count is None:
        violations.append("tokenization_unavailable")
    elif count > budget:
        violations.append("summary_budget_exceeded")
    if dependency_violations:
        violations.append("dependency_closure_broken")
    if not all(corrections_present):
        violations.append("verified_correction_missing")
    if condition == "error_aware_compression" and not all(contains_errors):
        violations.append("rejected_error_missing")
    if condition != "error_aware_compression" and any(contains_errors):
        violations.append("rejected_error_policy_violation")
    error_text = "\n".join(
        f"Rejected {e['error_id']}: {e['mistake']}" for e in record["errors"]
    ) if condition == "error_aware_compression" else ""
    error_cost, _ = _count(token_counter, error_text) if error_text else (0, {})
    return {
        "condition": condition, "construction_version": STATE_VERSION,
        "fact_selection_policy_version": FACT_POLICY_VERSION,
        "summary_text": text, "summary_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "summary_token_budget": budget, "summary_token_count": count,
        "summary_valid": not violations, "validation_violations": violations,
        "retained_fact_ids": retained, "omitted_fact_ids": omitted,
        "retained_valid_fact_count": len(retained), "omitted_valid_fact_count": len(omitted),
        "retained_valid_fact_proportion": len(retained) / len(by_id) if by_id else None,
        "retained_error_information_token_cost": error_cost,
        "dependency_violations": dependency_violations, "omitted_by_budget_attempts": omitted_by_budget,
        "measurement": measurement, "reference_answer_used_in_selection": False,
        "performance_used_in_selection": False, "artificial_padding_used": False, "text_truncated": False,
        "available_checkpoint_fact_ids": ranked,
    }


def build_all_states(
    record: dict[str, Any], budgets: list[int] | tuple[int, ...], token_counter: Callable[[str], Any]
) -> dict[str, Any]:
    cache: dict[str, Any] = {}

    def measured(text: str) -> Any:
        if text not in cache:
            cache[text] = token_counter(text)
        return cache[text]

    checkpoint = construct_checkpoint(record)
    checkpoint_count, checkpoint_measurement = _count(measured, checkpoint)
    summaries: dict[str, dict[str, Any]] = {}
    for budget in budgets:
        artifacts = {
            condition: construct_summary(record, condition, budget, measured)
            for condition in COMPRESSED_CONDITIONS
        }
        correction_facts = set(artifacts["correction_only"]["retained_fact_ids"])
        error_facts = set(artifacts["error_aware_compression"]["retained_fact_ids"])
        displaced = sorted(correction_facts - error_facts)
        artifacts["error_aware_compression"]["valid_facts_displaced_vs_correction_only"] = displaced
        artifacts["error_aware_compression"]["valid_fact_displacement_count"] = len(displaced)
        artifacts["correction_only"]["valid_facts_displaced_vs_error_aware"] = sorted(error_facts - correction_facts)
        summaries[str(budget)] = artifacts
    return {
        "problem_id": record["problem_id"], "checkpoint": checkpoint,
        "checkpoint_token_count": checkpoint_count, "checkpoint_measurement": checkpoint_measurement,
        "summaries": summaries,
    }


def error_outcomes(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "candidate_error_id": error["error_id"], "source_excerpt": error["mistake"],
        "relevant_reasoning_excerpt": error["mistake"], "incorrect_equation": error["mistake"],
        "claimed_incorrect_step": error["mistake"], "correct_equation": error["correction"],
        "proposed_correction": error["correction"], "validated_correction": error["correction"],
        "error_type": error["error_category"], "error_type_code": error["error_category"],
        "verification_status": "verified", "verification_method": error["verification"]["method"],
        "verification_reason": error["justification"],
        "verification_details": {"synthetic": True, "phase": 6, "dataset_version": DATASET_VERSION},
    } for error in record["errors"]]


def validate_dataset(
    records: list[dict[str, Any]], token_counter: Callable[[str], Any] | None = None,
    budgets: tuple[int, ...] = DEFAULT_BUDGETS,
) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    categories: Counter[str] = Counter()
    ids: set[str] = set()
    rows: list[dict[str, Any]] = []
    required = {"problem_id", "problem", "reference_answer", "reference_verification", "category", "difficulty", "facts", "errors", "remaining_subgoals", "next_objective", "complete_solution"}
    for record in records:
        pid = str(record.get("problem_id") or "<missing>")
        missing = required - set(record)
        if missing:
            failures.append({"problem_id": pid, "reason": "missing_fields:" + ",".join(sorted(missing))})
            continue
        if pid in ids:
            failures.append({"problem_id": pid, "reason": "duplicate_problem_id"})
        ids.add(pid)
        categories[str(record["category"])] += 1
        facts = {str(f["fact_id"]): f for f in record["facts"]}
        available = set(CHECKPOINT_FACT_IDS.get(pid, ()))
        if available and not available.issubset(facts):
            failures.append({"problem_id": pid, "reason": "checkpoint_fact_id_unknown"})
        for fact in record["facts"]:
            for dep in fact.get("dependencies", []):
                if dep not in facts:
                    failures.append({"problem_id": pid, "reason": f"unknown_dependency:{fact['fact_id']}->{dep}"})
                if available and fact["fact_id"] in available and dep not in available:
                    failures.append({"problem_id": pid, "reason": f"checkpoint_dependency_unavailable:{fact['fact_id']}->{dep}"})
        reference = verify_reference(record)
        if reference["status"] != "verified":
            failures.append({"problem_id": pid, "reason": "reference_not_independently_verified"})
        errors = verify_errors(record)
        if not errors or any(row["status"] != "verified" for row in errors):
            failures.append({"problem_id": pid, "reason": "contextual_error_not_verified"})
        checkpoint = construct_checkpoint(record)
        for error in record["errors"]:
            if error["mistake"] not in checkpoint or error["correction"] not in checkpoint:
                failures.append({"problem_id": pid, "reason": f"error_not_exactly_grounded:{error['error_id']}"})
            if error["correction_fact_id"] not in facts:
                failures.append({"problem_id": pid, "reason": f"unknown_correction_fact:{error['error_id']}"})
            elif available and error["correction_fact_id"] not in available:
                failures.append({"problem_id": pid, "reason": f"correction_not_available_at_checkpoint:{error['error_id']}"})
        if "\\boxed" in checkpoint or "final answer" in checkpoint.lower():
            failures.append({"problem_id": pid, "reason": "checkpoint_answer_marker_leakage"})
        if len(record["remaining_subgoals"]) < 3:
            failures.append({"problem_id": pid, "reason": "insufficient_remaining_reasoning"})
        measured = None
        if token_counter is not None:
            states = build_all_states(record, budgets, token_counter)
            measured = states
            count = states["checkpoint_token_count"]
            if count is None:
                failures.append({"problem_id": pid, "reason": "checkpoint_tokenization_unavailable"})
            elif not 512 <= count <= 1024:
                warnings.append({"problem_id": pid, "reason": f"checkpoint_tokens_outside_design_target_512_1024:{count}"})
            for budget in budgets:
                artifacts = states["summaries"][str(budget)]
                for condition, artifact in artifacts.items():
                    if not artifact["summary_valid"]:
                        failures.append({"problem_id": pid, "reason": f"invalid_summary:{budget}:{condition}"})
                if not any(artifact["omitted_valid_fact_count"] > 0 for artifact in artifacts.values()):
                    warnings.append({"problem_id": pid, "reason": f"no_budget_pressure:{budget}"})
        late_fact_ids = sorted(set(facts) - available) if available else []
        rows.append({
            "problem_id": pid,
            "reference_verification": reference,
            "error_verifications": errors,
            "model_facing_checkpoint_fact_ids": sorted(available),
            "offline_late_stage_fact_ids": late_fact_ids,
            "remaining_subgoal_count": len(record["remaining_subgoals"]),
            "remaining_reasoning_review": (
                "late_stage_facts_withheld_and_multiple_subgoals_remain"
                if late_fact_ids and len(record["remaining_subgoals"]) >= 3
                else "review_required"
            ),
            "measured_states": measured,
        })
    if len(records) != 20:
        failures.append({"problem_id": "<dataset>", "reason": f"expected_20_records_got_{len(records)}"})
    for category in CATEGORIES:
        if categories[category] != 4:
            failures.append({"problem_id": "<dataset>", "reason": f"category_{category}_count_{categories[category]}"})
    return {
        "dataset_version": DATASET_VERSION, "state_version": STATE_VERSION,
        "fact_policy_version": FACT_POLICY_VERSION, "dataset_fingerprint": dataset_fingerprint(records),
        "record_count": len(records), "category_distribution": dict(sorted(categories.items())),
        "valid": not failures, "failures": failures, "warnings": warnings, "records": rows,
        "checkpoint_token_design_target": [512, 1024],
        "checkpoint_target_is_nonbinding": True,
        "offline_validation_only": token_counter is None,
    }
