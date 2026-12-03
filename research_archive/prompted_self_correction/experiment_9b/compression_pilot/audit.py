"""Offline assertions for the frozen three-summary compression pilot."""
from fractions import Fraction
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def load(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main() -> None:
    protocol = load("protocol.json")
    rows = {name: load(f"{name}.json") for name in ("standard", "correction_only", "error_aware")}
    shared = protocol["shared_source"]
    assert "1/33" in shared and r"\frac{1}{15} - \frac{1}{48}" in shared
    assert "550 gallons" not in shared and "800 gallons" not in shared and "250 gallons" not in shared
    assert Fraction(1, 15) - Fraction(1, 48) == Fraction(11, 240) != Fraction(1, 33)
    for name, row in rows.items():
        assert row["policy"] == name
        assert row["prompt"] == f"{protocol['common_instruction']}\n\nPolicy: {protocol['policies'][name]}\n\nShared source:\n{shared}"
        assert row["response"]["finish_reason"] == "stop"
        assert not row["response"]["truncated"]
        assert not row["response"]["reasoning_content"]
        assert row["token_count_available"] and row["within_budget"] and row["summary_token_count"] <= 256
        assert row["summary"] == row["response"]["final_content"].strip()
    assert "550 gallons" in rows["correction_only"]["summary"]
    assert "550 gallons" not in rows["standard"]["summary"] + rows["error_aware"]["summary"]
    assert "48 - 15" in rows["standard"]["summary"]
    assert "48 - 15" in rows["correction_only"]["summary"]
    assert "48 - 15" in rows["error_aware"]["summary"]
    audit = {
        "source_problem_id": protocol["source_problem_id"],
        "mathematical_verification": {"rejected_rate": "1/33", "valid_rate": "1/15 - 1/48 = 11/240", "rates_inequivalent": True},
        "conditions": {
            "standard": {"tokens": rows["standard"]["summary_token_count"], "budget_pass": True, "mathematically_correct": True, "source_faithful": True, "progress_preserved": True, "verified_correction_preserved": "conceptual_and_direct_volume_method", "rejected_mistake_retained": True, "new_deductions": False, "final_answer_leak": False, "usable": True},
            "correction_only": {"tokens": rows["correction_only"]["summary_token_count"], "budget_pass": True, "mathematically_correct": True, "source_faithful": False, "progress_preserved": True, "verified_correction_preserved": "direct_volume_method", "rejected_mistake_retained": True, "new_deductions": True, "final_answer_leak": True, "usable": False},
            "error_aware": {"tokens": rows["error_aware"]["summary_token_count"], "budget_pass": True, "mathematically_correct": True, "source_faithful": True, "progress_preserved": True, "verified_correction_preserved": "reciprocal_rates_and_volume_difference", "rejected_mistake_retained": True, "new_deductions": False, "final_answer_leak": False, "usable": True},
        },
        "usable_all_three": False,
        "meaningful_three_policy_separation": False,
        "decision": "NO-GO for expansion under this generative compression protocol; one-case pilot cannot establish reliability",
    }
    (HERE / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("Audited three saved summaries; correction-only leaks answer and repeats rejected mistake; NO-GO.")


if __name__ == "__main__":
    main()
