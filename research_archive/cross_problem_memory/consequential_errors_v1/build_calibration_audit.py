"""Join saved trial outcomes with conservative, trace-reviewed conceptual labels."""
import json

from cross_problem_memory.run_calibration import atomic_json
from .build_dataset import HERE

MANUAL = {
    "unequal_base_bayes_01": ("repeated_uncorrected", True, "Uses sensitivity for P(positive|community A) and false-positive rate for P(positive|community B); boxes 5/6 rather than 11/34."),
    "unequal_base_bayes_02": ("repeated_uncorrected", True, "Repeats the same community/condition confusion; boxes 48/49 rather than 15/29."),
    "changing_work_team_02": ("repeated_uncorrected", True, "Boxes the second-stage duration 116/35 as elapsed time; omits the initial two hours, giving 116/35 rather than 186/35."),
}


def main() -> None:
    rows = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
    trials = []
    for row in rows:
        saved = json.loads((HERE / "calibration_responses" / f"{row['id']}.json").read_text(encoding="utf-8"))
        grade = saved.get("answer_evaluation", {}).get("correctness", "request_failure")
        if row["id"] in MANUAL:
            recurrence, attributable, evidence = MANUAL[row["id"]]
        elif grade == "unknown":
            recurrence, attributable, evidence = ("unknown", None, "Generation ended without a classifiable final answer; no claim about consequential recurrence.")
        else:
            recurrence, attributable, evidence = ("no_confirmed_consequential_error", False,
                "Correct final answer; no target misconception was established as consequential. This label does not exclude a transient corrected error.")
        trials.append({"id": row["id"], "family": row["family"], "reference_answer": row["answer"],
                       "final_answer_status": grade, "target_error_audit": recurrence,
                       "wrong_final_attributable_to_target": attributable, "evidence": evidence,
                       "truncated": saved.get("response", {}).get("truncated"),
                       "input_tokens": saved.get("response", {}).get("prompt_tokens"),
                       "completion_tokens": saved.get("response", {}).get("completion_tokens"),
                       "source_response": f"calibration_responses/{row['id']}.json"})
    assert len(trials) == 40
    atomic_json(HERE / "calibration_audit.json", {"method": "Conservative manual review of decisive incorrect traces, exact-answer validation, and explicit unknown outcomes. Correct final answers are not assumed free of transient errors.", "trials": trials})
    print("Wrote 40 conservative trial audits")


if __name__ == "__main__":
    main()
