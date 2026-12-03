"""Offline correction-recovery audit, separate from the original Phase 2 audit."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from natural_error_retention.common import atomic_json, load_records, sha256_file

CASES = HERE / "phase1/eligible_cases.json"
PHASE2_AUDIT = HERE / "phase2_audit_v1/audit.json"
OUT = HERE / "phase2_recovery_audit_v1"


RECOVERY = {
    "natural_01": {
        "eligible": True, "provenance": "independently_constructed",
        "correction": "The exact quotient is 1491/9 = 497/3 = 165 2/3, not the terminating decimal 165.666.",
        "evidence": "9*165 + 6 = 1491, so 1491/9=165+2/3=497/3. Determining gcd(63,1491) remains.",
        "remaining_work": "Continue the Euclidean algorithm to determine the gcd.",
    },
    "natural_02": {
        "eligible": True, "provenance": "extracted_from_model_review",
        "correction": "21605/10^8 = 0.00021605.",
        "evidence": "Moving the decimal point eight places is exact. The review's subsequent digit sum and final answer are discarded.",
        "remaining_work": "Identify and sum the digits in the corrected terminating decimal.",
    },
    "natural_03": {
        "eligible": True, "provenance": "extracted_from_model_review",
        "correction": "The negative terms sum to -5-8-7-1-5 = -26.",
        "evidence": "5+8+7+1+5=26. The later evaluation of f(-1), system solution, and final remainder are discarded.",
        "remaining_work": "Finish f(-1), derive the two remainder coefficients, and state the remainder.",
    },
    "natural_04": {
        "eligible": True, "provenance": "model_generated",
        "correction": "For x=0.overline{1331}, multiplying by 10000 and subtracting x gives 9999x=1331, hence x=1331/9999.",
        "evidence": "The subtraction is exact and replaces the false 10^-4(10^4-1)=1331 justification.",
        "remaining_work": "Reduce 1331/9999 and compute the requested numerator-plus-denominator sum.",
    },
    "natural_05": {
        "eligible": False, "provenance": "independently_constructed",
        "correction": "The displayed arithmetic sum 8+8+4+2+2+2+2 equals 28, not 30.",
        "evidence": "This local arithmetic correction is true, but it leaves the checkpoint's piece-area model totaling 28 despite the given square area 16. Repairing that model requires replacing multiple area assumptions; the model review also supplies area 2, the reference value.",
        "remaining_work": "Not eligible: the isolated correction leaves materially false mathematical context.",
    },
    "natural_06": {
        "eligible": False, "provenance": "extracted_from_model_review",
        "correction": "125 + 159/100 = 126.59.",
        "evidence": "The arithmetic is valid, but the cents component .59 directly supplies the requested number of cents remaining after conversion to bills.",
        "remaining_work": "No meaningful reasoning remains without restating the final 59-cent value.",
    },
    "natural_07": {
        "eligible": True, "provenance": "independently_constructed",
        "correction": "Since (1/phi^2)phi^2=1, it is not equal to phi-1. The valid identity is 1/phi = phi-1.",
        "evidence": "For phi=(1+sqrt(5))/2, phi^2=phi+1, so phi(phi-1)=1 and therefore phi-1=1/phi.",
        "remaining_work": "Use the recurrence for z^n+z^-n to reach exponent 85.",
    },
    "natural_08": {
        "eligible": True, "provenance": "model_generated",
        "correction": "The prime factorization is 240=2^4*3*5 because (2^3*3)(2*5)=2^(3+1)*3*5.",
        "evidence": "2^4*3*5=240, whereas the checkpoint's 2^3*3*5 equals 120.",
        "remaining_work": "Determine the least multiplier that makes every prime exponent divisible by three.",
    },
    "natural_09": {
        "eligible": False, "provenance": "independently_constructed",
        "correction": "672/10^7 = 0.0000672.",
        "evidence": "The equality is exact, but 0.0000672 is itself the problem's requested final decimal. The model review corrected a different earlier step.",
        "remaining_work": "None after a valid localized correction.",
    },
    "natural_10": {
        "eligible": True, "provenance": "independently_constructed",
        "correction": "Fixing Person 1 in one chosen seat is insufficient: the square's four rotations split the eight seats into two seat-position orbits. Both relative seat types must be counted, or labeled seatings must be quotiented by the four rotations.",
        "evidence": "The rotation group is C4. With distinct people its action on seatings is free, but a selected seat represents only one of two seat orbits; this invalidates the review's 7! correction without stating the numerical answer.",
        "remaining_work": "Carry out the orbit count and evaluate it.",
    },
    "natural_11": {
        "eligible": True, "provenance": "model_generated",
        "correction": "Gallons saved per mile must use 1/15 - 1/48, rather than 1/(48-15).",
        "evidence": "1/15-1/48=11/240, while 1/33 is different.",
        "remaining_work": "Multiply the per-mile saving by 12000 and evaluate.",
    },
}


def recovered_records() -> list[dict]:
    cases = load_records(CASES)
    original = json.loads(PHASE2_AUDIT.read_text(encoding="utf-8"))
    original_by_id = {row["case_id"]: row for row in original["records"]}
    if set(RECOVERY) != {row["case_id"] for row in cases} or len(cases) != 11:
        raise RuntimeError("Recovery decisions do not match the frozen cohort")
    records = []
    for case in cases:
        item = RECOVERY[case["case_id"]]
        originally_accepted = original_by_id[case["case_id"]]["accepted"]
        records.append({
            "case_id": case["case_id"], "problem_id": case["problem_id"],
            "original_phase2_model_review_accepted": originally_accepted,
            "eligible_after_offline_recovery": item["eligible"],
            "newly_recovered": item["eligible"] and not originally_accepted,
            "correction_provenance": item["provenance"],
            "localized_correction": item["correction"],
            "mathematical_verification": item["evidence"],
            "meaningful_remaining_work": item["remaining_work"],
            "checkpoint_unchanged": True,
            "artificial_error_introduced": False,
        })
    return records


def make_report(records: list[dict]) -> str:
    eligible = [r for r in records if r["eligible_after_offline_recovery"]]
    new = [r for r in records if r["newly_recovered"]]
    lines = [
        "# Offline correction-recovery audit", "",
        "This audit is separate from the original Phase 2 model-review audit. The original success rate remains **3/11**. Recovery measures whether a defensible localized correction can be isolated or independently constructed for controlled human-authored states.", "",
        f"**Eligible after recovery: {len(eligible)}/11. Newly recovered: {len(new)}. Controlled-state readiness: NO-GO.** Two additional independent natural-error checkpoints are required to reach ten.", "",
        "No inference, tokenizer call, model switch, controlled-state construction, or continuation evaluation occurred.", "",
        "| Case | Original review | Recovery | Provenance | Localized correction / decision |", "| --- | --- | --- | --- | --- |",
    ]
    for row in records:
        original = "accepted" if row["original_phase2_model_review_accepted"] else "rejected"
        recovered = "eligible" if row["eligible_after_offline_recovery"] else "rejected"
        lines.append(f"| {row['case_id']} | {original} | {recovered} | {row['correction_provenance']} | {row['localized_correction']} |")
    lines += ["", "## Rejected after recovery", ""]
    for row in records:
        if not row["eligible_after_offline_recovery"]:
            lines.append(f"- **{row['case_id']}**: {row['mathematical_verification']}")
    lines += ["", "## Readiness", "", "Eight cases are eligible. Controlled states were not constructed because the predeclared threshold is ten. Two additional independently verified natural-error checkpoints with non-answer-revealing corrections are needed.", ""]
    return "\n".join(lines)


def main() -> None:
    records = recovered_records()
    original_count = sum(row["original_phase2_model_review_accepted"] for row in records)
    eligible_count = sum(row["eligible_after_offline_recovery"] for row in records)
    summary = {
        "version": "natural_error_retention_correction_recovery_v1",
        "frozen_cases": len(records), "original_phase2_model_review_successes": original_count,
        "original_phase2_success_rate": f"{original_count}/11",
        "newly_recovered_cases": sum(row["newly_recovered"] for row in records),
        "eligible_after_recovery": eligible_count,
        "eligible_case_ids": [row["case_id"] for row in records if row["eligible_after_offline_recovery"]],
        "readiness_threshold": 10, "additional_cases_needed": max(0, 10-eligible_count),
        "controlled_state_construction": "NO-GO", "controlled_states_created": False,
        "inference_requests": 0, "tokenizer_requests": 0, "model_switches": 0,
        "phase2_audit_sha256": sha256_file(PHASE2_AUDIT),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    atomic_json(OUT / "recovery_audit.json", {"summary": summary, "records": records})
    (OUT / "REPORT.md").write_text(make_report(records), encoding="utf-8")
    with (OUT / "recovery_audit.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader(); writer.writerows(records)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
