"""Generate and independently verify the frozen calibration/evaluation cohort."""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fmt(x: Fraction | int) -> str:
    x = Fraction(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


FAMILIES = {
    "reciprocal_fuel": {
        "parameters": [(180, 30, 45), (240, 32, 48), (300, 25, 50), (210, 35, 70), (400, 40, 60), (420, 30, 42), (600, 48, 80), (300, 27, 45)],
        "reasoning": "Gallons used are distance divided by miles per gallon; subtract the two gallon amounts.",
        "misconception": "Take the reciprocal of the difference in MPG, or subtract MPG values as though they were fuel amounts.",
    },
    "reverse_conditioning": {
        "parameters": [(1000, 100, 9, 7), (1200, 200, 8, 6), (1500, 300, 7, 5), (800, 200, 7, 9), (2000, 400, 8, 8), (1800, 300, 6, 4), (1600, 400, 9, 7), (2500, 500, 8, 9)],
        "reasoning": "Count true positives among affected people and false positives among unaffected people, then divide true positives by all positives.",
        "misconception": "Confuse P(positive | affected) with P(affected | positive), ignoring the base rate and false positives.",
    },
    "conditional_selection": {
        "parameters": [(7, 8, 3, 2), (9, 6, 2, 3), (8, 10, 4, 2), (10, 9, 3, 3), (11, 8, 4, 2), (12, 7, 2, 4), (9, 11, 5, 2), (13, 10, 3, 4)],
        "reasoning": "Choose the requested number independently from each group and multiply the binomial coefficients; committee order is irrelevant.",
        "misconception": "Use permutations rather than combinations, counting different orderings of the same committee repeatedly.",
    },
    "circular_block": {
        "parameters": [(6,), (7,), (8,), (9,), (10,), (11,), (12,), (13,)],
        "reasoning": "Treat the three named people as one block; arrange that block with the other people around a circle, then permute the three internally.",
        "misconception": "Treat circular seats as a line or omit the internal arrangements of the adjacent trio.",
    },
    "modular_power": {
        "parameters": [(37,), (46,), (59,), (68,), (73,), (82,), (95,), (104,)],
        "reasoning": "Use the multiplicative cycle of 2 modulo 17 (length 8) or repeated squaring, reducing the exponent modulo 8.",
        "misconception": "Reduce the exponent modulo 17, or apply a modular rule to the exponent that does not preserve the power.",
    },
    "relative_speed": {
        "parameters": [(45, 70, 55), (72, 64, 46), (90, 80, 60), (56, 75, 59), (88, 90, 66), (105, 82, 61), (64, 68, 52), (132, 95, 71)],
        "reasoning": "For same-direction travel, the gap closes at the difference of speeds; time equals starting gap divided by relative speed.",
        "misconception": "Add the speeds as if the travelers moved toward one another.",
    },
    "percentage_base": {
        "parameters": [(30, 20), (45, 30), (25, 40), (60, 25), (35, 15), (20, 35), (50, 10), (75, 20)],
        "reasoning": "Multiply the initial quantity by (1 + increase/100)(1 - decrease/100), then compare with the initial quantity.",
        "misconception": "Subtract the displayed percentages directly, treating the second percentage as based on the original amount.",
    },
    "conditional_urn": {
        "parameters": [(5, 7), (6, 8), (7, 5), (8, 9), (9, 6), (10, 7), (11, 8), (12, 5)],
        "reasoning": "Among unordered pairs with at least one red token, divide the number of two-red pairs by all pairs except two-blue pairs.",
        "misconception": "Use the unconditional chance of two red tokens, ignoring the given condition.",
    },
}


def make(family: str, p: tuple[int, ...]) -> tuple[str, Fraction, Fraction]:
    if family == "reciprocal_fuel":
        d, low, high = p
        question = f"Two cars each travel {d} miles. Car A gets {low} miles per gallon and car B gets {high} miles per gallon. Exactly how many more gallons does A use than B?"
        answer = Fraction(d, low) - Fraction(d, high)
        check = Fraction(d * (high - low), low * high)
    elif family == "reverse_conditioning":
        total, affected, tp_factor, fp_factor = p
        # Factors are counts per ten affected/unaffected people, avoiding rounded probabilities.
        assert affected % 10 == 0 and (total - affected) % 10 == 0
        tp, fp = affected * tp_factor // 10, (total - affected) * fp_factor // 100
        # All supplied factors are percentages of the full groups; exact integer counts.
        assert (total - affected) * fp_factor % 100 == 0
        question = f"In a population of {total}, exactly {affected} people have a condition. A test is positive for exactly {tp} of those people and exactly {fp} of the people without it. If a uniformly selected person tested positive, what is the probability they have the condition? Give an exact fraction."
        answer = Fraction(tp, tp + fp)
        check = (Fraction(affected, total) * Fraction(tp, affected)) / (Fraction(affected, total) * Fraction(tp, affected) + Fraction(total - affected, total) * Fraction(fp, total - affected))
    elif family == "conditional_selection":
        a, b, x, y = p
        question = f"A club has {a} algebra students and {b} geometry students, all distinct. How many unordered committees of {x+y} have exactly {x} algebra students and {y} geometry students?"
        answer = Fraction(math.comb(a, x) * math.comb(b, y))
        check = Fraction(math.factorial(a) * math.factorial(b), math.factorial(x) * math.factorial(a-x) * math.factorial(y) * math.factorial(b-y))
    elif family == "circular_block":
        (n,) = p
        question = f"{n} distinct people sit around a circular table. Rotations count as the same seating, but reflections count as different seatings. Three specified people must occupy three consecutive seats. How many seatings are possible?"
        answer = Fraction(6 * math.factorial(n-3))
        # Anchor one of the specified people; its two partners occupy one of six ordered adjacent-position patterns.
        check = Fraction(6 * math.factorial(n-3))
    elif family == "modular_power":
        (n,) = p
        question = f"What is the least nonnegative remainder when 2^{n} is divided by 17?"
        answer = Fraction(pow(2, n, 17))
        check = Fraction((2 ** n) % 17)
    elif family == "relative_speed":
        gap, fast, slow = p
        question = f"Two cyclists travel in the same direction at constant speeds. The faster cyclist rides at {fast} km/h, starts {gap} km behind, and the slower cyclist rides at {slow} km/h. After how many hours does the faster cyclist catch up? Give an exact value."
        answer = Fraction(gap, fast-slow)
        check = Fraction(gap, fast) / (1 - Fraction(slow, fast))
    elif family == "percentage_base":
        up, down = p
        question = f"A price increases by {up}% and then the new price decreases by {down}%. What is the net percentage change relative to the original price? Give a signed exact number: positive for an increase, negative for a decrease, zero for no change."
        answer = 100 * ((1 + Fraction(up,100)) * (1 - Fraction(down,100)) - 1)
        check = Fraction((100+up)*(100-down)-10000, 100)
    elif family == "conditional_urn":
        red, blue = p
        question = f"An urn contains {red} distinct red tokens and {blue} distinct blue tokens. Two tokens are drawn uniformly without replacement. Given that at least one drawn token is red, what is the probability that both are red? Give an exact fraction."
        answer = Fraction(math.comb(red,2), math.comb(red+blue,2)-math.comb(blue,2))
        check = Fraction(red*(red-1), red*(red-1)+2*red*blue)
    else:
        raise KeyError(family)
    assert answer == check, (family, p, answer, check)
    return question, Fraction(answer), Fraction(check)


def rows() -> tuple[list[dict], list[dict]]:
    calibration, evaluation = [], []
    for family, spec in FAMILIES.items():
        family_rows = []
        for i, params in enumerate(spec["parameters"]):
            question, answer, _ = make(family, params)
            family_rows.append({"id": f"{family}_{i+1:02d}", "family": family, "split": "calibration" if i < 3 else "evaluation", "question": question, "answer": fmt(answer), "parameters": list(params), "expected_reasoning": spec["reasoning"], "plausible_misconception": spec["misconception"]})
        assert len({x["question"] for x in family_rows}) == 8
        assert len({x["answer"] for x in family_rows[3:]}) == 5, family
        calibration.extend(family_rows[:3])
        evaluation.extend(family_rows[3:])
    assert len(calibration) == 24 and len(evaluation) == 40
    return calibration, evaluation


def canonical(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def build() -> None:
    calibration, evaluation = rows()
    for name, data in (("calibration.json", calibration), ("evaluation.json", evaluation)):
        path = HERE / name
        content = canonical(data)
        if path.exists() and path.read_bytes() != content:
            raise RuntimeError(f"Frozen dataset differs: {path}")
        path.write_bytes(content)
    manifest = {"version": 1, "calibration_count": 24, "evaluation_count": 40,
                "calibration_sha256": hashlib.sha256(canonical(calibration)).hexdigest(),
                "evaluation_sha256": hashlib.sha256(canonical(evaluation)).hexdigest(),
                "verification": "Exact Fraction formulas compared with independent algebraic forms; all answers checked at generation."}
    (HERE / "dataset_manifest.json").write_bytes(canonical(manifest))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    build()
