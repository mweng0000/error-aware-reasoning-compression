"""Offline audits for the ranked Phase 1 revision and Phase 2 discovery."""
from __future__ import annotations

from collections import Counter
import csv
from fractions import Fraction
import json
import os
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
RANKED = HERE / "phase1_ranked"
PHASE2 = HERE / "phase2"


def atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def audit_ranked() -> dict[str, Any]:
    statements = json.loads((RANKED / "statements.json").read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in statements}
    results: dict[str, Any] = {}
    for policy in ("standard", "correction_only", "error_aware"):
        record = json.loads((RANKED / f"{policy}.json").read_text(encoding="utf-8"))
        packed = record["packed"]
        selected = packed["selected_ids"]
        rebuilt = "\n".join(row["text"] for row in statements if row["id"] in selected)
        required_context = all(item in selected for item in ("S01", "S02", "S03", "S05", "S06", "S07", "S08"))
        correction = all(item in selected for item in ("S11", "S12", "S13"))
        explicit_error = all(item in selected for item in ("S09", "S10"))
        rejected_value = "1/33" in packed["summary"]
        if policy == "standard":
            policy_valid = required_context
        elif policy == "correction_only":
            policy_valid = required_context and correction and not rejected_value
        else:
            policy_valid = required_context and correction and explicit_error
        results[policy] = {
            "ranking_is_exact_permutation": not record["ranking_violations"] and set(record["ranking"]) == set(by_id),
            "ranking_positions": {sid: record["ranking"].index(sid) + 1 for sid in record["ranking"]},
            "selected_ids": selected,
            "summary_token_count": packed["summary_token_count"],
            "budget_compliant": packed["summary_token_count"] <= 256,
            "chronological": selected == sorted(selected, key=lambda sid: by_id[sid]["order"]),
            "source_exact": packed["summary"] == rebuilt,
            "sufficient_continuation_context": required_context,
            "verified_correction_retained": correction,
            "explicit_rejected_error_retained": explicit_error,
            "rejected_numeric_value_retained": rejected_value,
            "policy_valid": policy_valid,
        }
    summaries = [json.loads((RANKED / f"{p}.json").read_text(encoding="utf-8"))["packed"]["summary"] for p in results]
    audit = {
        "exact_verification": {
            "incorrect_value": "1/33",
            "correct_expression": "1/15 - 1/48",
            "correct_value": str(Fraction(1, 15) - Fraction(1, 48)),
            "objectively_different": Fraction(1, 33) != Fraction(1, 15) - Fraction(1, 48),
        },
        "policies": results,
        "all_summaries_identical": len(set(summaries)) == 1,
        "meaningful_treatment_separation": len(set(summaries)) > 1,
        "requests": 3,
        "conclusion": "Structural packing passed, but correction-only contrastively retained the rejected numeric value and error-aware placed the explicit error group too late to fit; the revision has no treatment separation.",
    }
    atomic_json(RANKED / "audit.json", audit)
    return audit


REJECTION_REASONS = {
    3: "The main criticism is unfinished work, while the quoted probability parameterization is correct; two additional candidates explicitly say no correction is needed.",
    12: "The alleged quote is absent from the checkpoint and the proposed binomial notation is nonsensical; the checkpoint's exponent argument is correct.",
    19: "'All Republicans OR All Democrats' is standard shorthand for an all-one-party five-person committee and the next line already writes choose 5 from 8 Republicans.",
    28: "The quoted parity observation is correct; the reviewer criticizes only that the unfinished checkpoint has not yet applied it.",
    31: "The checkpoint's implication follows validly from 6 < sqrt(45) and 6 > 4; the proposed change only makes the transitive step more explicit.",
}

MALFORMED_REASONS = {
    4: "Malformed response alleged extra roots at x=1 and x=-1; direct substitution gives Q(1)=-1 and Q(-1)=1, so the allegation is false.",
    5: "Malformed escape sequence occurred while restating a correct Euclidean distance; no mathematical error was established.",
    6: "Malformed response debated a conditional geometric observation and ultimately supplied no exact, verified error in the checkpoint.",
    14: "Malformed response explicitly rechecked every displayed step and found it correct; the checkpoint is merely unfinished.",
    18: "Malformed response confirms that <1/2,1/3,-1> and its scaling <3,2,-6> are valid direction vectors.",
}


def audit_discovery() -> dict[str, Any]:
    cohort = json.loads((PHASE2 / "cohort.json").read_text(encoding="utf-8"))
    reviews = [json.loads((PHASE2 / "reviews" / f"{i:02d}.json").read_text(encoding="utf-8")) for i in range(40)]
    assessments = Counter((row.get("parsed") or {}).get("assessment", "invalid_json") for row in reviews)
    accepted = [{
        "index": 39,
        "problem_id": cohort[39]["problem_id"],
        "error_quote": "Gallons saved per mile: $1/33$ gallons.",
        "correction": r"Gallons saved per mile must use $\frac{1}{15}-\frac{1}{48}$ gallons.",
        "verification": "Exact rational arithmetic: 1/15 - 1/48 = 11/240, whereas 1/33 is different.",
        "incorrect_value": str(Fraction(1, 33)),
        "correct_value": str(Fraction(1, 15) - Fraction(1, 48)),
        "checkpoint_unfinished": True,
        "final_answer_leakage": False,
        "source": "reused verified 9B prompted review",
    }]
    rejected = []
    for index, reason in REJECTION_REASONS.items():
        parsed = reviews[index]["parsed"]
        rejected.append({
            "index": index,
            "problem_id": cohort[index]["problem_id"],
            "kind": "structured_candidate",
            "candidate_count": len(parsed.get("errors", [])),
            "reason": reason,
        })
    for index, reason in MALFORMED_REASONS.items():
        rejected.append({
            "index": index,
            "problem_id": cohort[index]["problem_id"],
            "kind": "malformed_response_finding",
            "candidate_count": 0,
            "reason": reason,
        })
    result = {
        "screened_checkpoints": len(cohort),
        "independent_problems": len({row["problem_id"] for row in cohort}),
        "eligible_before_review": 40,
        "new_review_requests": 39,
        "reused_reviews": 1,
        "assessment_counts": dict(sorted(assessments.items())),
        "structured_candidates": sum(len((row.get("parsed") or {}).get("errors", [])) for row in reviews),
        "malformed_responses": len(MALFORMED_REASONS),
        "verified_natural_errors": accepted,
        "verified_error_count": len(accepted),
        "target": 10,
        "rejected_findings": rejected,
        "rejection_summary": {
            "incompleteness_or_expository_only": 4,
            "correct_mathematics": 5,
            "hallucinated_or_unsupported": 1,
            "malformed_json": 5,
        },
        "readiness": "NO-GO",
        "readiness_reason": "Only one of the targeted ten independent verified natural-error checkpoints is available; the minimum five-case continuation cohort is not met.",
    }
    atomic_json(PHASE2 / "audit.json", result)
    csv_path = PHASE2 / "audit.csv"
    temporary = csv_path.with_suffix(".csv.tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["index", "problem_id", "disposition", "reason"])
        writer.writeheader()
        writer.writerow({"index": 39, "problem_id": cohort[39]["problem_id"], "disposition": "accepted", "reason": accepted[0]["verification"]})
        for row in rejected:
            writer.writerow({"index": row["index"], "problem_id": row["problem_id"], "disposition": "rejected", "reason": row["reason"]})
        handle.flush(); os.fsync(handle.fileno())
    temporary.replace(csv_path)
    return result


if __name__ == "__main__":
    ranked = audit_ranked()
    discovery = audit_discovery()
    print(json.dumps({
        "phase1": {"tokens": {p: v["summary_token_count"] for p, v in ranked["policies"].items()}, "separation": ranked["meaningful_treatment_separation"]},
        "phase2": {"screened": discovery["screened_checkpoints"], "verified": discovery["verified_error_count"], "readiness": discovery["readiness"]},
    }, indent=2))
