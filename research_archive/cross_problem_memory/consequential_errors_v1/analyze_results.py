"""Summarize audited transfer trials without changing experimental inputs."""
import collections
import json

from cross_problem_memory.run_calibration import atomic_json
from .build_dataset import HERE

CONDITIONS = ("no_memory", "correction_only", "error_aware")
SEEDS = (42, 43)


def main() -> None:
    audit = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
    assert len(audit) == 36
    for row in audit.values():
        assert row["total_tokens"] == row["input_tokens"] + row["generated_tokens"]
    summaries = {}
    for condition in CONDITIONS:
        rows = [r for r in audit.values() if r["condition"] == condition]
        assert len(rows) == 12
        summaries[condition] = {
            "recurrence": dict(collections.Counter(r["recurrence"] for r in rows)),
            "final_answers": dict(collections.Counter(r["final_answer_status"] for r in rows)),
            "wrong_final_causes": dict(collections.Counter(r["wrong_final_cause"] for r in rows if r["final_answer_status"] == "incorrect")),
            "truncated": sum(bool(r["truncated"]) for r in rows),
            "input_tokens": sum(r["input_tokens"] for r in rows),
            "generated_tokens": sum(r["generated_tokens"] for r in rows),
            "memory_tokens_per_request": rows[0]["memory_tokens"],
            "memory_tokens_total": sum(r["memory_tokens"] for r in rows),
            "total_tokens": sum(r["total_tokens"] for r in rows),
            "request_failures": 0,
        }
    problems = {}
    for number in range(5, 11):
        problem = f"unequal_base_bayes_{number:02d}"
        problems[problem] = {}
        for condition in CONDITIONS:
            pair = [audit[f"{problem}__{condition}__seed_{seed}"] for seed in SEEDS]
            problems[problem][condition] = {
                "seed_42": {k: pair[0][k] for k in ("recurrence", "final_answer_status", "wrong_final_cause", "truncated", "input_tokens", "generated_tokens", "total_tokens")},
                "seed_43": {k: pair[1][k] for k in ("recurrence", "final_answer_status", "wrong_final_cause", "truncated", "input_tokens", "generated_tokens", "total_tokens")},
                "uncorrected_recurrences": sum(r["recurrence"] == "repeated_uncorrected" for r in pair),
                "any_recurrences": sum(r["recurrence"].startswith("repeated_") for r in pair),
                "confirmed_correct": sum(r["final_answer_status"] == "correct" for r in pair),
                "confirmed_incorrect": sum(r["final_answer_status"] == "incorrect" for r in pair),
            }
    differences = {
        problem: {
            "error_aware_minus_correction_only_uncorrected": values["error_aware"]["uncorrected_recurrences"] - values["correction_only"]["uncorrected_recurrences"],
            "error_aware_minus_correction_only_any_recurrence": values["error_aware"]["any_recurrences"] - values["correction_only"]["any_recurrences"],
            "error_aware_minus_correction_only_confirmed_correct": values["error_aware"]["confirmed_correct"] - values["correction_only"]["confirmed_correct"],
        } for problem, values in problems.items()
    }
    atomic_json(HERE / "results.json", {"version": 1, "unit": "six independent evaluation problems; seeds are within-problem replicates",
                "conditions": summaries, "problems": problems, "paired_differences": differences})
    print(json.dumps(summaries, indent=2))
    print("Paired differences:", json.dumps(differences, indent=2))


if __name__ == "__main__":
    main()
