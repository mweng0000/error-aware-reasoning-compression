"""Compare frozen reasoning-assisted conditions with a paired problem-only baseline."""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path
from statistics import mean, median


ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c"
BASELINE_ROOT = ROOT / "results/compression/reasoning_dependency"
CONDITIONS = ("problem_only", "original_uncompressed", "injected_uncompressed",
              "original_standard_128", "original_error_aware_128",
              "injected_standard_128", "injected_error_aware_128")
LABELS = ("Problem only", "Original full", "Injected full", "Original standard",
          "Original aware", "Injected standard", "Injected aware")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def interval(values: list[float], seed: int) -> list[float]:
    rng = random.Random(seed)
    draws = sorted(mean(rng.choice(values) for _ in values) for _ in range(5000))
    return [draws[124], draws[4874]]


def condition_metrics(rows: list[dict]) -> dict:
    counts = Counter(row["correctness"] for row in rows)
    evaluable = counts["correct"] + counts["incorrect"]
    prompt = [row["prompt_tokens"] for row in rows if isinstance(row.get("prompt_tokens"), (int, float))]
    completion = [row["completion_tokens"] for row in rows if isinstance(row.get("completion_tokens"), (int, float))]
    totals = [row["prompt_tokens"] + row["completion_tokens"] for row in rows
              if isinstance(row.get("prompt_tokens"), (int, float)) and
              isinstance(row.get("completion_tokens"), (int, float))]
    return {"trials": len(rows), "correct": counts["correct"], "incorrect": counts["incorrect"],
            "unknown": counts["unknown"], "truncated": sum(bool(r.get("truncated")) for r in rows),
            "failed": sum(r.get("status") == "api_failure" for r in rows),
            "confirmed_accuracy": counts["correct"] / len(rows),
            "accuracy_among_evaluable": counts["correct"] / evaluable if evaluable else None,
            "mean_prompt_tokens": mean(prompt) if prompt else None,
            "median_prompt_tokens": median(prompt) if prompt else None,
            "mean_completion_tokens": mean(completion) if completion else None,
            "median_completion_tokens": median(completion) if completion else None,
            "mean_total_tokens": mean(totals) if totals else None,
            "median_total_tokens": median(totals) if totals else None,
            "sum_prompt_tokens": sum(prompt), "sum_completion_tokens": sum(completion),
            "sum_total_tokens": sum(totals)}


def compare(rows: list[dict], condition: str, reference: str = "problem_only") -> dict:
    """Average seeds within each problem before computing effects or intervals."""
    by_key = {(r["problem_id"], r["condition"], r["seed"]): r for r in rows}
    problems = sorted({r["problem_id"] for r in rows})
    accuracy_diffs = []
    completion_diffs = []
    total_diffs = []
    consistent_help = []
    consistent_harm = []
    per_problem = []
    for pid in problems:
        baseline = [by_key[(pid, reference, seed)] for seed in (42, 43)]
        assisted = [by_key[(pid, condition, seed)] for seed in (42, 43)]
        a = mean(r["correctness"] == "correct" for r in assisted)
        b = mean(r["correctness"] == "correct" for r in baseline)
        difference = a - b
        accuracy_diffs.append(difference)
        b_tokens = [r.get("completion_tokens") for r in baseline]
        a_tokens = [r.get("completion_tokens") for r in assisted]
        token_difference = (mean(a_tokens) - mean(b_tokens)) if all(
            isinstance(x, (int, float)) for x in a_tokens + b_tokens) else None
        if token_difference is not None:
            completion_diffs.append(token_difference)
        b_total = [r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) if
                   isinstance(r.get("prompt_tokens"), (int, float)) and
                   isinstance(r.get("completion_tokens"), (int, float)) else None for r in baseline]
        a_total = [r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) if
                   isinstance(r.get("prompt_tokens"), (int, float)) and
                   isinstance(r.get("completion_tokens"), (int, float)) else None for r in assisted]
        if all(isinstance(x, (int, float)) for x in b_total + a_total):
            total_diffs.append(mean(a_total) - mean(b_total))
        if all(assisted[i]["correctness"] == "correct" and baseline[i]["correctness"] != "correct"
               for i in range(2)):
            consistent_help.append(pid)
        if all(assisted[i]["correctness"] != "correct" and baseline[i]["correctness"] == "correct"
               for i in range(2)):
            consistent_harm.append(pid)
        per_problem.append({"problem_id": pid, "assisted_confirmed": a, "baseline_confirmed": b,
                            "accuracy_difference": difference, "completion_token_difference": token_difference})
    return {"problems": len(problems), "mean_accuracy_difference": mean(accuracy_diffs),
            "accuracy_bootstrap_95": interval(accuracy_diffs, 73117),
            "wins": sum(x > 0 for x in accuracy_diffs), "losses": sum(x < 0 for x in accuracy_diffs),
            "ties": sum(x == 0 for x in accuracy_diffs),
            "mean_completion_token_difference": mean(completion_diffs) if completion_diffs else None,
            "completion_token_bootstrap_95": interval(completion_diffs, 91217) if completion_diffs else None,
            "mean_total_token_difference": mean(total_diffs) if total_diffs else None,
            "total_token_bootstrap_95": interval(total_diffs, 81217) if total_diffs else None,
            "completion_token_reductions": sum(x < 0 for x in completion_diffs),
            "completion_token_increases": sum(x > 0 for x in completion_diffs),
            "consistent_help_both_seeds": consistent_help,
            "consistent_harm_both_seeds": consistent_harm, "per_problem": per_problem}


def validate_rows(rows: list[dict], expected_pids: set[str]) -> None:
    if len(rows) != 420:
        raise RuntimeError(f"Expected 420 paired rows, got {len(rows)}")
    keys = {(r["problem_id"], r["condition"], r["seed"]) for r in rows}
    expected = {(pid, condition, seed) for pid in expected_pids
                for condition in CONDITIONS for seed in (42, 43)}
    if keys != expected or len(keys) != len(rows):
        raise RuntimeError("Problem, condition, or seed mismatch in paired results")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-run", type=Path, default=PARENT)
    parser.add_argument("--baseline-run", type=Path)
    args = parser.parse_args()
    parent = args.parent_run.resolve()
    baseline_run = args.baseline_run
    if baseline_run is None:
        runs = list(BASELINE_ROOT.glob("run_*/baseline_results.json"))
        if len(runs) != 1:
            raise RuntimeError(f"Expected one problem-only baseline result, found {len(runs)}")
        baseline_run = runs[0].parent
    baseline = read(baseline_run / "baseline_results.json")
    evaluation = read(parent / "evaluation_results.json")
    metadata = read(baseline_run / "run_metadata.json")
    protocol = read(parent / "protocol.json")
    cohort = read(parent / "cohort_manifest.json")
    if baseline["completed_trials"] != 60 or evaluation["completed_trials"] != 360:
        raise RuntimeError("Complete baseline and six-condition evaluation are required")
    if baseline["parent_fingerprint"] != protocol["run_fingerprint"]:
        raise RuntimeError("Baseline was not tied to this frozen parent evaluation")
    pids = {item["problem_id"] for item in cohort["cohorts"]["evaluation"]}
    rows = baseline["trials"] + evaluation["trials"]
    validate_rows(rows, pids)
    metrics = {condition: condition_metrics([r for r in rows if r["condition"] == condition])
               for condition in CONDITIONS}
    comparisons = {condition: compare(rows, condition) for condition in CONDITIONS[1:]}
    compression_vs_full = {
        "original_standard_128_minus_original_uncompressed": compare(rows, "original_standard_128", "original_uncompressed"),
        "original_error_aware_128_minus_original_uncompressed": compare(rows, "original_error_aware_128", "original_uncompressed"),
        "injected_standard_128_minus_injected_uncompressed": compare(rows, "injected_standard_128", "injected_uncompressed"),
        "injected_error_aware_128_minus_injected_uncompressed": compare(rows, "injected_error_aware_128", "injected_uncompressed")}
    by_key = {(r["problem_id"], r["condition"], r["seed"]): r for r in rows}
    per_problem = []
    for pid in sorted(pids):
        row = {"problem_id": pid}
        for condition in CONDITIONS:
            records = [by_key[(pid, condition, seed)] for seed in (42, 43)]
            row[f"{condition}_confirmed_mean"] = mean(r["correctness"] == "correct" for r in records)
            for seed, record in zip((42, 43), records):
                row[f"{condition}_seed_{seed}_correctness"] = record["correctness"]
                row[f"{condition}_seed_{seed}_truncated"] = bool(record.get("truncated"))
                row[f"{condition}_seed_{seed}_completion_tokens"] = record.get("completion_tokens")
            if condition != "problem_only":
                row[f"{condition}_minus_problem_only"] = (row[f"{condition}_confirmed_mean"] -
                                                            row["problem_only_confirmed_mean"])
        per_problem.append(row)
    output = {"baseline_fingerprint": baseline["run_fingerprint"],
              "parent_fingerprint": protocol["run_fingerprint"],
              "model_sha256": metadata["signature"]["model_sha256"],
              "independent_problems": len(pids), "seeds": [42, 43],
              "condition_metrics": metrics, "paired_vs_problem_only": comparisons,
              "compression_vs_full": compression_vs_full,
              "per_problem": per_problem}
    json_path = ROOT / "analysis/reasoning_dependency_results.json"
    csv_path = ROOT / "analysis/reasoning_dependency_per_problem.csv"
    atomic_json(json_path, output)
    temporary_csv = csv_path.with_suffix(".csv.tmp")
    with temporary_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(per_problem[0]))
        writer.writeheader()
        writer.writerows(per_problem)
    temporary_csv.replace(csv_path)
    import matplotlib.pyplot as plt
    colors = ["#343f4a", "#697e91", "#a56f65", "#697e91", "#3f7594", "#a56f65", "#ae584b"]
    for field, ylabel, filename in (("confirmed_accuracy", "Confirmed accuracy", "reasoning_dependency_accuracy.png"),
                                   ("mean_completion_tokens", "Mean completion tokens", "reasoning_dependency_tokens.png")):
        fig, ax = plt.subplots(figsize=(10, 4.8))
        values = [metrics[condition][field] for condition in CONDITIONS]
        ax.bar(range(len(CONDITIONS)), values, color=colors)
        ax.set_xticks(range(len(CONDITIONS)), LABELS, rotation=23, ha="right")
        ax.set_ylabel(ylabel)
        ax.set_title("Frozen problem-only and reasoning-assisted conditions")
        if field == "confirmed_accuracy":
            ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=0.2)
        fig.tight_layout()
        fig.savefig(ROOT / "analysis" / filename, dpi=180)
        plt.close(fig)
    print({"json": str(json_path), "csv": str(csv_path), "problems": len(pids)})


if __name__ == "__main__":
    main()
