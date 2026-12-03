"""Persist independent manual review of all 36 full saved transfer traces."""
import json

from cross_problem_memory.run_calibration import atomic_json
from .build_dataset import HERE

# Labels refer to the calibration mistake exactly: using sensitivity as the
# community-A positive likelihood and false-positive rate as community-B's.
# Merely discussing or rejecting this substitution does not count.
# U = repeated and left uncorrected in the observed trace; C = repeated then
# corrected; N = not repeated; X = insufficient evidence.
LABELS = {
    "05": {
        "no_memory": [("U", "Applies 0.85 to A and 0.05 to B before an unfinished recalculation."),
                      ("N", "Uses both condition strata for each community; later arithmetic is inconsistent, but not the calibrated substitution.")],
        "correction_only": [("U", "Writes P(+|A)=0.85 and P(+|B)=0.05 and keeps returning to that equation before truncation."),
                            ("N", "Calculates 156 and 378 expected positives from both strata and boxes 26/89.")],
        "error_aware": [("N", "Applies sensitivity to all 1200 A residents and false-positive rate only to B's nondiseased residents, a related but distinct omission of strata."),
                        ("N", "Applies sensitivity to both entire communities, a related but distinct error; it also derives correct groupwise counts without settling an answer.")],
    },
    "06": {
        "no_memory": [("U", "Uses P(positive|A)=0.8 and P(positive|B)=0.08 in an unfinished Bayes calculation."),
                      ("U", "Applies 0.8 to A and 0.08 to B despite briefly considering the condition distinction.")],
        "correction_only": [("U", "Uses community likelihoods 0.8 and 0.08, even after computing correct expected counts in a side check."),
                            ("N", "Uses 168 and 342 expected positives and boxes 28/85.")],
        "error_aware": [("C", "Initially equates P(+|community A) with sensitivity, then computes both strata correctly. Later double-weights already population-weighted counts by the community prior; the truncated response revisits its boxed answer."),
                        ("U", "Uses sensitivity and false-positive rate as community likelihoods and boxes 10/13.")],
    },
    "07": {
        "no_memory": [("N", "Uses sensitivity for both whole communities, a distinct conflation; no sensitivity-A/false-positive-B substitution is applied."),
                      ("U", "Sets P(+|A)=0.75 and P(+|B)=0.10, then boxes 30/31.")],
        "correction_only": [("N", "Uses within-community prevalence to calculate likelihoods 0.165 and 0.295, then boxes 132/191."),
                            ("N", "Counts both positive strata in each community and boxes 132/191; a hypothetical multiplication is rejected, not applied.")],
        "error_aware": [("N", "Uses mixed community likelihoods 0.165 and 0.295; truncates after showing the correct fraction."),
                        ("N", "Counts 396 and 177 expected positives from both strata and boxes 132/191.")],
    },
    "08": {
        "no_memory": [("U", "Uses sensitivity as A's likelihood and false-positive rate as B's, boxing 8/9."),
                      ("N", "Tries other mistaken likelihoods, then computes mixed community likelihoods; no calibrated A=s, B=f calculation is applied.")],
        "correction_only": [("N", "Counts both strata, 275 A positives and 250 B positives; boxes 11/21."),
                            ("N", "Counts both strata, 275 A positives and 250 B positives; boxes 11/21.")],
        "error_aware": [("C", "Initially labels P(+|A)=0.8 and P(+|B)=0.05, then replaces that with positive counts 275 and 250 and boxes 11/21."),
                        ("N", "Uses mixed community likelihoods and boxes 11/21.")],
    },
    "09": {
        "no_memory": [("U", "Uses 0.7 and 0.1 as community likelihoods and keeps their 21/23 result despite a count-method discrepancy."),
                      ("N", "Computes prevalence-weighted positive likelihoods; no calibrated substitution is used before truncation.")],
        "correction_only": [("C", "Initially uses community likelihoods 0.7 and 0.1, notices a discrepancy, then counts both strata and boxes 39/83."),
                            ("N", "Computes groupwise positive counts, then explores a separate double-weighting error before truncation.")],
        "error_aware": [("U", "After correct counts, reverts to P(+|A)=0.7 and P(+|B)=0.1 and a 21/23 calculation before truncation."),
                        ("C", "Calls sensitivity and false-positive rate community likelihoods, then recognizes community is a mixture and calculates 0.13 and 0.22; boxes 39/83.")],
    },
    "10": {
        "no_memory": [("C", "Starts by multiplying community priors by sensitivity/false-positive rates, then switches to prevalence; later omits false positives and truncates."),
                      ("N", "Reasons from condition prevalence and test rates; no calibrated substitution is applied before truncation.")],
        "correction_only": [("N", "Rejects a different mixed-probability formula, then counts both strata and boxes 88/115."),
                            ("N", "Counts 352 and 108 expected positives and boxes 88/115.")],
        "error_aware": [("N", "Explicitly rejects multiplying whole communities by sensitivity, counts both strata, and boxes 88/115."),
                        ("U", "Even after discussing the rejected memory error, applies sensitivity to A and false-positive rate to B and boxes 36/37.")],
    },
}

NAME = {"U": "repeated_uncorrected", "C": "repeated_then_corrected", "N": "not_repeated", "X": "unknown"}


def main() -> None:
    refs = {r["id"]: r for r in json.loads((HERE / "evaluation.json").read_text(encoding="utf-8"))}
    trials = {}
    for number, conditions in LABELS.items():
        for condition, labels in conditions.items():
            for seed, (label, evidence) in zip((42, 43), labels, strict=True):
                key = f"unequal_base_bayes_{number}__{condition}__seed_{seed}"
                path = HERE / "evaluation_responses" / f"{key}.json"
                saved = json.loads(path.read_text(encoding="utf-8"))
                grade = saved["answer_evaluation"]["correctness"]
                # This response boxed 7/85, then explicitly questioned it and
                # was cut off during a new calculation. No settled final answer.
                audited_grade = "unknown" if key == "unequal_base_bayes_06__error_aware__seed_42" else grade
                if audited_grade == "correct":
                    cause = "none"
                elif audited_grade == "unknown":
                    cause = "unknown"
                elif label == "U":
                    cause = "original_misconception"
                else:
                    cause = "other_error"
                trials[key] = {"id": saved["id"], "condition": condition, "seed": seed,
                               "recurrence": NAME[label], "evidence": evidence,
                               "final_answer_status": audited_grade, "automatic_answer_status": grade,
                               "wrong_final_cause": cause, "reference_answer": refs[saved["id"]]["answer"],
                               "extracted_answer": saved["answer_evaluation"].get("extracted_answer"),
                               "truncated": saved["response"]["truncated"],
                               "input_tokens": saved["response"]["prompt_tokens"],
                               "generated_tokens": saved["response"]["completion_tokens"],
                               "memory_tokens": saved["memory_tokens"],
                               "total_tokens": saved["response"]["total_tokens"],
                               "response_path": f"evaluation_responses/{key}.json"}
    assert len(trials) == 36
    atomic_json(HERE / "recurrence_audit.json", {"version": 1, "method": "Manual review of the complete saved reasoning_content and final_content for each trial. The primary error is the specific calibrated substitution of sensitivity for community A and false-positive rate for community B. A distinct error or explicitly rejected alternative is not counted. Truncated traces are classified only up to their observed endpoint.",
            "trials": trials})
    print("Recorded 36 manually reviewed transfer trials")


if __name__ == "__main__":
    main()
