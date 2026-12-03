"""Offline audit of the frozen Phase 1 selector responses."""
from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path

from phase1 import POLICIES, reconstruct

HERE = Path(__file__).resolve().parent


def main() -> None:
    statements = json.loads((HERE / "phase1/statements.json").read_text(encoding="utf-8"))
    results = {}
    request_count = 0
    for policy in POLICIES:
        record = json.loads((HERE / "phase1" / f"{policy}.json").read_text(encoding="utf-8"))
        request_count += len(record["attempts"])
        last = record["attempts"][-1]
        selected = last["parsed_selected_ids"]
        assert selected is not None and len(selected) == len(set(selected))
        assert last["reconstructed_summary"] == reconstruct(statements, selected)
        assert last["response"]["finish_reason"] == "stop"
        assert not last["response"]["truncated"]
        summary = last["reconstructed_summary"]
        results[policy] = {
            "selected_ids": selected,
            "actual_summary_tokens": last["summary_token_count"],
            "mechanically_valid": record["valid"],
            "final_violations": last["violations"],
            "source_faithful_extractive_reconstruction": True,
            "contains_rejected_mistake": "1/33" in summary,
            "contains_verified_correction": r"\frac{1}{15} - \frac{1}{48}" in summary,
            "final_answer_leakage": "550" in summary,
            "summary": summary,
        }
    assert request_count == 5 <= 6
    assert Fraction(1, 15) - Fraction(1, 48) == Fraction(11, 240)
    assert Fraction(1, 33) != Fraction(11, 240)
    assert results["correction_only"]["mechanically_valid"]
    assert not results["correction_only"]["contains_rejected_mistake"]
    assert results["correction_only"]["contains_verified_correction"]
    assert results["error_aware"]["actual_summary_tokens"] == 314
    assert "over_budget:314" in results["error_aware"]["final_violations"]
    audit = {
        "phase": 1,
        "requests_used": request_count,
        "request_limit": 6,
        "mathematical_verification": {
            "rejected_rate": "1/33",
            "verified_rate": "1/15 - 1/48 = 11/240",
            "inequivalent": True,
        },
        "results": results,
        "readiness": "NO-GO",
        "reason": "Not all three policies produced valid summaries: standard omitted the required savings dependency and error-aware exceeded 256 tokens after its permitted retry.",
        "phase2_started": False,
    }
    (HERE / "phase1/audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("Phase 1 audited: 5 requests; correction-only passed; standard and error-aware failed; Phase 2 not started.")


if __name__ == "__main__":
    main()
