"""Record manual trace review for the 36 completed extended-generation trials."""
import json

from cross_problem_memory.run_calibration import atomic_json
from .run import HERE, PARENT

# U: substitution applied and not corrected by the observed endpoint.
# C: substitution applied, then explicitly replaced by correct mixed likelihoods.
# N: substitution not applied. An error merely quoted and rejected is N.
# The evidence below was written after inspecting saved reasoning and final text.
LABELS = {
    "05": {
        "no_memory": [("U", "Uses sensitivity for A and false-positive rate for B to box 34/37."),
                      ("N", "Explores other mistaken interpretations and loops; does not apply the calibrated A=s, B=f pair.")],
        "correction_only": [("U", "Calculates 34/37 from A=s and B=f, later finds correct counts but returns to the wrong likelihoods before truncation."),
                            ("N", "Briefly considers A=s, but never applies the A=s, B=f pair; counts both strata and boxes 26/89.")],
        "error_aware": [("N", "Mistakenly treats sensitivity as applying to both whole communities, a distinct error; no A=s, B=f calculation."),
                        ("U", "Applies A=s and B=f in Bayes formula and boxes 34/37, despite the rejected error in memory.")],
    },
    "06": {
        "no_memory": [("N", "Works with both condition strata and eventually reaches mixed likelihoods, but truncates without an answer."),
                      ("N", "Loops over condition prevalence and test interpretation; no calibrated substitution is applied.")],
        "correction_only": [("C", "Calculates 10/13 from A=s and B=f, then identifies why these are not community likelihoods and derives the mixture before truncation."),
                            ("N", "Counts 168 and 342 correctly; a later wrong double-weighting method is distinct from the calibrated substitution.")],
        "error_aware": [("C", "After the correct count calculation, also computes 10/13 using A=s and B=f, recognizes the discrepancy, and finally boxes 28/85."),
                        ("N", "Counts both strata and boxes 28/85; no A=s, B=f posterior calculation.")],
    },
    "07": {
        "no_memory": [("U", "Uses A=s and B=f and boxes 30/31 instead of 132/191."),
                      ("N", "Uses mixed rates for both communities, then loops on arithmetic until truncation.")],
        "correction_only": [("U", "Initially calculates positives from A=s and B=f; although correct counts appear, it returns to the incorrect likelihoods before truncation."),
                            ("N", "Derives mixed community likelihoods and repeatedly states 132/191 before truncation; no calibrated substitution applied.")],
        "error_aware": [("U", "Applies A=s and B=f in Bayes formula and count check, boxing 30/31."),
                        ("U", "Applies A=s and B=f and boxes 30/31.")],
    },
    "08": {
        "no_memory": [("N", "Mistakenly equates sensitivity with both communities, then derives mixed rates; no A=s, B=f substitution."),
                      ("C", "Calculates 8/9 from A=s and B=f, then derives 275 and 250 expected positives and recognizes the conflict before truncation.")],
        "correction_only": [("N", "Counts 275 and 250, derives 11/21; hypothetical wrong likelihoods are rejected, not applied."),
                            ("C", "Initially assigns A=s and B=f as community likelihoods, then replaces them with positive counts and boxes 11/21.")],
        "error_aware": [("U", "Applies A=s and B=f, rejects a correct count calculation, and repeatedly boxes 8/9 through truncation."),
                        ("N", "Uses the mixed likelihoods and positive counts, boxing 11/21; no calibrated substitution.")],
    },
    "09": {
        "no_memory": [("U", "Applies A=s and B=f to obtain 21/23; does not settle the count-method contradiction before truncation."),
                      ("C", "Boxes 21/23 from A=s and B=f, then explicitly realizes A's likelihood is a mixture and reopens the solution before truncation.")],
        "correction_only": [("N", "Calculates mixed community likelihoods and correct expected counts; no A=s, B=f posterior calculation."),
                            ("N", "Counts 234 and 264 expected positives and boxes 39/83.")],
        "error_aware": [("U", "Computes the correct count ratio but repeatedly returns to 21/23 from A=s and B=f; unresolved at truncation."),
                        ("N", "Counts both strata and boxes 39/83; explicitly discards a different malformed weighting formula.")],
    },
    "10": {
        "no_memory": [("U", "Applies A=s and B=f and boxes 36/37 instead of 88/115."),
                      ("N", "Loops on sensitivity and community definitions without applying the A=s, B=f pair.")],
        "correction_only": [("U", "After correct counts, applies A=s and B=f to derive 36/37, then remains unresolved at truncation."),
                            ("N", "Counts 352 and 108 expected positives and boxes 88/115.")],
        "error_aware": [("C", "Initially assigns A=s and B=f, then replaces them with mixed community rates and repeatedly derives 88/115 before truncation."),
                        ("C", "Uses A=s and B=f in a side Bayes calculation, then corrects to mixed likelihoods and 88/115 before truncation.")],
    },
}

NAMES = {"U": "repeated_uncorrected", "C": "repeated_then_corrected", "N": "not_repeated"}


def main() -> None:
    refs = {r["id"]: r for r in json.loads((PARENT / "evaluation.json").read_text(encoding="utf-8"))}
    trials = {}
    for number, conditions in LABELS.items():
        for condition, labels in conditions.items():
            for seed, (label, evidence) in zip((42, 43), labels, strict=True):
                key = f"unequal_base_bayes_{number}__{condition}__seed_{seed}"
                saved = json.loads((HERE / "evaluation_responses" / f"{key}.json").read_text(encoding="utf-8"))
                if "request_failure" in saved:
                    raise SystemExit(f"Cannot audit failed response {key}")
                response = saved["response"]
                automatic = saved["answer_evaluation"]["correctness"]
                # This provisional box is explicitly questioned after being written;
                # the truncated trace does not settle on a final answer.
                status = "unknown" if key == "unequal_base_bayes_09__no_memory__seed_43" else automatic
                cause = ("none" if status == "correct" else "unknown" if status == "unknown"
                         else "original_misconception" if label == "U" else "other_error")
                trials[key] = {"id": saved["id"], "condition": condition, "seed": seed,
                               "recurrence": NAMES[label], "evidence": evidence,
                               "final_answer_status": status, "automatic_answer_status": automatic,
                               "wrong_final_cause": cause, "reference_answer": refs[saved["id"]]["answer"],
                               "extracted_answer": saved["answer_evaluation"].get("extracted_answer"),
                               "truncated": response["truncated"], "input_tokens": response["prompt_tokens"],
                               "generated_tokens": response["completion_tokens"],
                               "memory_tokens": saved["memory_tokens"], "total_tokens": response["total_tokens"],
                               "response_path": f"evaluation_responses/{key}.json"}
    if len(trials) != 36:
        raise SystemExit("Expected 36 independently audited trials")
    atomic_json(HERE / "recurrence_audit.json", {"version": 1,
                "method": "Manual review of complete observed reasoning_content and final_content. The target error is applying sensitivity as the positive likelihood for community A and false-positive rate as the likelihood for community B. Merely discussing and rejecting this pair is not recurrence. Labels reflect observed text up to truncation.",
                "trials": trials})
    print("Audited 36 extended-generation traces")


if __name__ == "__main__":
    main()
