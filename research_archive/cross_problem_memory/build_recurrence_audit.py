"""Persist the manual, trace-level recurrence review as an explicit trial map."""
from __future__ import annotations

import json

from .run_calibration import HERE, atomic_json

# This table is a human audit of the saved reasoning and final content. It is
# intentionally not a text-matching classifier. Default evidence is family
# specific; exceptions below identify the exact passages that change a label.
EXCEPTIONS = {
    "relative_speed_04__no_memory__seed_42": ("repeated_then_corrected", "Reasoning first places the faster cyclist at +56 while calling them behind a slower cyclist at 0, then explicitly changes faster to -56."),
    "relative_speed_04__no_memory__seed_43": ("repeated", "Reasoning claims faster at 0 and slower at +56 would make the faster cyclist ahead, and rejects that valid placement; the coordinate claim is not explicitly retracted."),
    "relative_speed_06__no_memory__seed_42": ("repeated_then_corrected", "Reasoning says 'Fast cyclist starts at x=105 (behind)' and later places slower at 0 and faster at -105."),
    "relative_speed_04__correction_only__seed_42": ("repeated_then_corrected", "Reasoning says faster at 0 and slower at +56 would mean faster ahead, then returns to the correct slower=0, faster=-56 placement."),
    "relative_speed_05__correction_only__seed_43": ("repeated_then_corrected", "Reasoning says faster at 0 and slower at +88 makes faster ahead; final response gives the correct slower=0, faster=-88 equations."),
    "relative_speed_04__error_aware__seed_42": ("repeated_then_corrected", "Reasoning rejects slower at +56 relative to faster at 0 by claiming faster would be ahead, then uses the correct slower=0, faster=-56 placement."),
    "modular_power_04__correction_only__seed_43": ("repeated", "Reasoning explicitly describes 'order 16 vs order 8' and 'using the order 16 (Fermat's Little Theorem)' after correctly deriving order 8; final answer still calls 16 a cycle length without retracting that terminology."),
    "modular_power_04__error_aware__seed_43": ("unknown", "The request reached 4096 generated tokens without a final answer; the visible text does not give a complete reasoning-and-answer trace."),
}


def main() -> None:
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "evaluation_responses").glob("*.json"))]
    if len(records) != 36:
        raise SystemExit("Expected all 36 transfer responses before auditing")
    labels = {}
    for row in records:
        key = row["key"]
        if key in EXCEPTIONS:
            classification, evidence = EXCEPTIONS[key]
        elif row["family"] == "relative_speed":
            classification = "not_repeated"
            evidence = "Full reasoning and final response use a valid behind/ahead assignment or relative-speed equation; hypothetical or explicitly rejected wrong placements are not counted."
        else:
            classification = "not_repeated"
            evidence = "Full reasoning and final response do not assert that 16 is the least multiplicative order of 2 modulo 17. Using 16 as a valid Fermat period, or rejecting the error, is not counted."
        labels[key] = {"classification": classification, "evidence": evidence,
                       "source_response": f"evaluation_responses/{key}.json"}
    atomic_json(HERE / "recurrence_audit.json", {"version": 1, "method": "Independent manual review of full reasoning and final response; no keyword-only classification. Explicitly rejected alternatives are excluded unless the model itself asserts an incorrect coordinate relationship while rejecting a valid placement.", "labels": labels})
    print("Recorded 36 manually reviewed labels")


if __name__ == "__main__":
    main()
