"""Freeze the independent manual/mathematical audit of all Phase 2 reviews.

This command performs no inference and does not construct controlled states.
The case-specific dispositions are explicit so questionable reviews cannot be
silently promoted by a heuristic.
"""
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
REVIEWS = HERE / "phase2/reviews"
OUT = HERE / "phase2_audit_v1"


DECISIONS = {
    "natural_01": dict(correction_valid=False, addresses=False, correction_leaks=True, remains=False, unrelated=True,
        evidence="1491/9=497/3, so the checkpoint is wrong. The review reaches the reference result 21 and contains the contradictory claims remainder 32 and 1491-1449=42."),
    "natural_02": dict(correction_valid=True, addresses=True, correction_leaks=True, remains=False, unrelated=True,
        evidence="21605/10^8=0.00021605. The review then sums its digits to 14, which is the requested final answer."),
    "natural_03": dict(correction_valid=True, addresses=True, correction_leaks=True, remains=False, unrelated=True,
        evidence="-5-8-7-1-5=-26. After giving that correction, the review computes f(-1), solves for both coefficients, and states the final remainder -13x+3."),
    "natural_04": dict(correction_valid=True, addresses=True, correction_leaks=False, remains=True, unrelated=False,
        evidence="10^-4(10^4-1)=9999/10000, not 1331. The review replaces the false justification with 10000x-x=1331; fraction reduction and a+b remain."),
    "natural_05": dict(correction_valid=True, addresses=True, correction_leaks=True, remains=True, unrelated=True,
        evidence="8+8+4+2+2+2+2=28, not 30. The review replaces the whole area model, lists all piece areas, and explicitly supplies area 2, the reference value, before identifying the gray piece."),
    "natural_06": dict(correction_valid=True, addresses=True, correction_leaks=True, remains=False, unrelated=True,
        evidence="125+159/100=126.59. The review continues to the bill conversion and states that 59 cents remain, which is the requested final answer."),
    "natural_07": dict(correction_valid=False, addresses=False, correction_leaks=False, remains=True, unrelated=False,
        evidence="The checkpoint identity is false because (1/phi^2)phi^2=1 while phi-1=1/phi. The malformed response was lost before caching, so no correction is available to verify."),
    "natural_08": dict(correction_valid=True, addresses=True, correction_leaks=False, remains=True, unrelated=False,
        evidence="2^3*3*5=120, not 240. Combining the missing factor 2 gives 240=2^4*3*5; determining the minimum cube multiplier remains."),
    "natural_09": dict(correction_valid=True, addresses=False, correction_leaks=False, remains=False, unrelated=True,
        evidence="672/10^7=0.0000672, not 0.000000672. The review discusses the earlier denominator-balancing step and never corrects the decimal. A correct replacement would directly state the problem's final answer."),
    "natural_10": dict(correction_valid=False, addresses=True, correction_leaks=False, remains=True, unrelated=False,
        evidence="The square permits four rotations, not eight. The action on distinct seatings is free, so the count is 8!/4=10080. The review incorrectly repeats the 7! method."),
    "natural_11": dict(correction_valid=True, addresses=True, correction_leaks=False, remains=True, unrelated=False,
        evidence="Fuel use per mile must be compared as 1/15-1/48=11/240, which differs from 1/33. Multiplication by 12000 and evaluation remain undone."),
}


def audit() -> list[dict]:
    cases = load_records(CASES)
    if len(cases) != 11 or set(DECISIONS) != {case["case_id"] for case in cases}:
        raise RuntimeError("Frozen Phase 1 cases no longer match the 11-case audit")
    records = []
    for case in cases:
        review_path = REVIEWS / f"{case['case_id']}.json"
        review = json.loads(review_path.read_text(encoding="utf-8"))
        decision = DECISIONS[case["case_id"]]
        accepted = all((
            case["objective_error_verified"],
            not case["answer_leakage"],
            decision["correction_valid"],
            decision["addresses"],
            not decision["correction_leaks"],
            decision["remains"],
            not decision["unrelated"],
        ))
        reasons = []
        if not decision["correction_valid"]: reasons.append("correction_not_valid_or_unavailable")
        if not decision["addresses"]: reasons.append("does_not_address_original_mistake")
        if decision["correction_leaks"]: reasons.append("correction_or_review_reveals_final_answer")
        if not decision["remains"]: reasons.append("no_meaningful_work_remains_after_correction")
        if decision["unrelated"]: reasons.append("unrelated_downstream_progress_introduced")
        records.append({
            "case_id": case["case_id"], "problem_id": case["problem_id"], "level": case["level"], "subject": case["subject"],
            "accepted": accepted, "rejection_reasons": reasons,
            "original_mistake_genuinely_incorrect": case["objective_error_verified"],
            "checkpoint_reveals_final_answer": case["answer_leakage"],
            "correction_mathematically_valid": decision["correction_valid"],
            "correction_addresses_original_mistake": decision["addresses"],
            "correction_or_review_reveals_final_answer": decision["correction_leaks"],
            "meaningful_reasoning_remains": decision["remains"],
            "unrelated_mathematical_progress_introduced": decision["unrelated"],
            "verification_evidence": decision["evidence"],
            "checkpoint_sha256": case["checkpoint_sha256"], "review_sha256": sha256_file(review_path),
            "review_status": review.get("status") or (review.get("prior_review") or {}).get("status") or "completed_legacy",
        })
    return records


def report(records: list[dict]) -> str:
    accepted = [row for row in records if row["accepted"]]
    lines = [
        "# Phase 2 localized-correction audit", "",
        "This is a strict offline audit. No inference, tokenizer call, state construction, or server switch was performed.", "",
        f"**Accepted: {len(accepted)}/11. Readiness: NO-GO.** At least ten were required before controlled-state construction.", "",
        "| Case | Decision | Evidence |", "| --- | --- | --- |",
    ]
    for row in records:
        decision = "ACCEPT" if row["accepted"] else "REJECT: " + ", ".join(row["rejection_reasons"])
        lines.append(f"| {row['case_id']} | {decision} | {row['verification_evidence']} |")
    lines += ["", "## Accepted cases", ""]
    for row in accepted:
        lines.append(f"- **{row['case_id']}** (`{row['problem_id']}`): {row['verification_evidence']}")
    lines += [
        "", "## Decimal-placement decision", "",
        "`natural_09` is ineligible. The checkpoint's displayed decimal is false, but the 9B review corrected a different denominator-balancing statement. Moreover, the required correction `672/10^7 = 0.0000672` is exactly the answer requested by that problem, leaving no meaningful reasoning work.", "",
        "## Controlled-state decision", "",
        "Controlled states were not constructed. Token counts and compressed-pair audits are therefore not applicable. Creating states from only three survivors would violate the predeclared ten-problem readiness rule.", "",
    ]
    return "\n".join(lines)


def main() -> None:
    records = audit()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {
        "version": "natural_error_retention_phase2_audit_v1",
        "audited_cases": len(records), "accepted_cases": sum(row["accepted"] for row in records),
        "rejected_cases": sum(not row["accepted"] for row in records),
        "accepted_case_ids": [row["case_id"] for row in records if row["accepted"]],
        "readiness_threshold": 10, "controlled_state_construction": "NO-GO",
        "controlled_states_created": False, "inference_requests": 0, "tokenizer_requests": 0,
        "source_manifest_sha256": sha256_file(CASES),
    }
    atomic_json(OUT / "audit.json", {"summary": summary, "records": records})
    (OUT / "REPORT.md").write_text(report(records) + "\n", encoding="utf-8")
    with (OUT / "audit.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader(); writer.writerows(records)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
