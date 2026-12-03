"""Small controlled-error fixtures for the Stage 2 mechanism study.

These records are deliberately separate from MATH-500.  They provide partial
reasoning checkpoints with explicit, locally checkable arithmetic failures.
The declared candidates are still passed through the normal deterministic
verifier; they are not automatically labeled verified.
"""

from __future__ import annotations

from typing import Any


CONTROLLED_ERROR_SET_VERSION = "controlled_arithmetic_errors_v1"


def controlled_error_problems() -> list[dict[str, Any]]:
    fixtures = [
        (
            "linear_subtraction",
            "Solve for x: 3x + 5 = 26.",
            "7",
            "Subtract 5 from both sides. I calculated 26-5=20, so 3x=20. "
            "Correction: 26-5=21, so the established equation is 3x=21. "
            "Next divide both sides by 3.",
            "26-5=20",
            "26-5=21",
        ),
        (
            "product_then_add",
            "Compute 8 times 7, then add 3.",
            "59",
            "First compute the product. I wrote 8*7=54. Correction: 8*7=56. "
            "The remaining step is to add 3 to the corrected product.",
            "8*7=54",
            "8*7=56",
        ),
        (
            "three_number_average",
            "Find the arithmetic mean of 12, 15, and 18.",
            "15",
            "Add the three values before dividing by 3. I wrote 12+15+18=44. "
            "Correction: 12+15+18=45. Next divide the corrected sum by 3.",
            "12+15+18=44",
            "12+15+18=45",
        ),
        (
            "square_minus_product",
            "Evaluate 6^2 - 4*5.",
            "16",
            "Evaluate the square and product separately. I wrote 6^2=32. "
            "Correction: 6^2=36. Next compute 4*5 and subtract it from 36.",
            "6^2=32",
            "6^2=36",
        ),
        (
            "quarter_then_add",
            "Compute 25 percent of 80, then add 7.",
            "27",
            "Twenty-five percent is one quarter. I wrote 80/4=18. "
            "Correction: 80/4=20. Next add 7 to the corrected value.",
            "80/4=18",
            "80/4=20",
        ),
    ]
    records: list[dict[str, Any]] = []
    for name, problem, answer, checkpoint, bad_step, correction in fixtures:
        records.append(
            {
                "unique_id": f"controlled_{name}",
                "problem": problem,
                "solution": "Withheld from model prompts; used only for fixture metadata.",
                "answer": answer,
                "subject": "controlled_arithmetic",
                "level": "controlled",
                "controlled_checkpoint": checkpoint,
                "controlled_candidates": [
                    {
                        "candidate_error_id": "E1",
                        "source_excerpt": bad_step,
                        "incorrect_equation": bad_step,
                        "correct_equation": correction,
                        "relevant_reasoning_excerpt": bad_step,
                        "claimed_incorrect_step": bad_step,
                        "proposed_correction": correction,
                        "explanation": "The checkpoint states a false arithmetic equality.",
                        "error_type": "Arithmetic error",
                    }
                ],
            }
        )
    return records
