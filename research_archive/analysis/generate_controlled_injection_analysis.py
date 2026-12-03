"""Offline analysis of the isolated controlled error-history injection run."""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def condition_metrics(rows: list[dict]) -> dict:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["condition"]].append(row)
    metrics = {}
    for condition, trials in sorted(grouped.items()):
        counts = Counter(r["correctness"] for r in trials)
        evaluable = counts["correct"] + counts["incorrect"]
        prompt = [r["prompt_tokens"] for r in trials if isinstance(r.get("prompt_tokens"), (int, float))]
        completion = [r["completion_tokens"] for r in trials if isinstance(r.get("completion_tokens"), (int, float))]
        metrics[condition] = {"trials": len(trials), "correct": counts["correct"],
            "incorrect": counts["incorrect"], "unknown": counts["unknown"],
            "truncated": sum(bool(r.get("truncated")) for r in trials),
            "failed": sum(r.get("status") == "api_failure" for r in trials),
            "end_to_end_confirmed_accuracy": counts["correct"] / len(trials),
            "accuracy_among_evaluable": counts["correct"] / evaluable if evaluable else None,
            "mean_prompt_tokens": mean(prompt) if prompt else None,
            "mean_continuation_tokens": mean(completion) if completion else None,
            "total_prompt_tokens": sum(prompt), "total_continuation_tokens": sum(completion)}
    return metrics


def paired_effects(rows: list[dict], budget: int) -> dict:
    by_problem = defaultdict(dict)
    for row in rows:
        by_problem[row["problem_id"]][(row["condition"], row["seed"])] = row
    needed = [f"injected_standard_{budget}", f"injected_error_aware_{budget}",
              f"original_standard_{budget}", f"original_error_aware_{budget}",
              "original_uncompressed", "injected_uncompressed"]
    effects = []
    for pid, trial_map in sorted(by_problem.items()):
        seeds = sorted({seed for _, seed in trial_map})
        if any((condition, seed) not in trial_map for condition in needed for seed in seeds):
            continue
        score = {condition: mean(trial_map[(condition, seed)]["correctness"] == "correct" for seed in seeds)
                 for condition in needed}
        injected = score[needed[1]] - score[needed[0]]
        original = score[needed[3]] - score[needed[2]]
        effects.append({"problem_id": pid, "injected_policy_difference": injected,
                        "original_policy_difference": original,
                        "interaction": injected - original,
                        "uncompressed_injection_difference": score["injected_uncompressed"] - score["original_uncompressed"]})
    if not effects:
        return {"problems": 0}
    rng = random.Random(73117)
    def interval(field: str) -> list[float]:
        values = [row[field] for row in effects]
        draws = sorted(mean(rng.choice(values) for _ in values) for _ in range(5000))
        return [draws[124], draws[4874]]
    primary = [r["injected_policy_difference"] for r in effects]
    return {"problems": len(effects), "primary_mean_problem_difference": mean(primary),
            "primary_wins": sum(x > 0 for x in primary),
            "primary_losses": sum(x < 0 for x in primary),
            "primary_ties": sum(x == 0 for x in primary),
            "primary_exploratory_bootstrap_95": interval("injected_policy_difference"),
            "interaction_mean": mean(r["interaction"] for r in effects),
            "interaction_exploratory_bootstrap_95": interval("interaction"),
            "uncompressed_injection_mean": mean(r["uncompressed_injection_difference"] for r in effects),
            "problem_effects": effects}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    protocol = load(run_dir / "protocol.json")
    offline = load(run_dir / "offline_validation.json")
    development = load(run_dir / "development_results.json")
    evaluation = load(run_dir / "evaluation_results.json")
    if not protocol or not offline:
        raise RuntimeError("Missing frozen protocol or offline audit")
    budget = protocol["primary_budget"]
    metrics = {"run_fingerprint": protocol["run_fingerprint"], "primary_budget": budget,
               "offline_ready": offline["offline_ready"],
               "source_models": offline["source_models"], "error_types": offline["error_types"],
               "mean_original_checkpoint_tokens": offline["mean_original_tokens"],
               "mean_injected_checkpoint_tokens": offline["mean_injected_tokens"],
               "development_separation_128": offline["development_separation_128"],
               "development_separation_256": offline["development_separation_256"],
               "development_progress_displacement_cases": offline["development_progress_displacement_cases"],
               "development": None, "evaluation": None}
    manifest = load(run_dir / "cohort_manifest.json")
    if manifest:
        summary_metrics = {}
        for cohort, items in manifest["cohorts"].items():
            grouped = defaultdict(list)
            for item in items:
                artifact = load(Path(item["artifact"]))
                if not artifact:
                    continue
                for condition, summary in artifact["summaries"].items():
                    full_tokens = artifact["injected_tokens" if condition.startswith("injected") else "original_tokens"]
                    grouped[condition].append((summary["tokens"], summary["tokens"] / full_tokens,
                                               summary["progress_retention_proxy"],
                                               artifact["injection"]["correction"] in artifact["states"][condition]))
            summary_metrics[cohort] = {condition: {"problems": len(values),
                "mean_summary_tokens": mean(row[0] for row in values),
                "mean_compression_ratio": mean(row[1] for row in values),
                "mean_non_error_source_relevance_proxy": mean(row[2] for row in values),
                "source_correction_retained": sum(row[3] for row in values)}
                for condition, values in sorted(grouped.items())}
        metrics["summary_characteristics"] = summary_metrics
    if development:
        elapsed = [r["elapsed_seconds"] for r in development["trials"] if isinstance(r.get("elapsed_seconds"), (int, float))]
        metrics["development"] = {"decision": development.get("decision"),
            "completed_trials": development["completed_trials"], "expected_trials": development["expected_trials"],
            "baseline_confirmed_accuracy": development.get("baseline_confirmed_accuracy"),
            "mean_request_seconds": mean(elapsed) if elapsed else None,
            "condition_metrics": condition_metrics(development["trials"])}
    if evaluation:
        metrics["evaluation"] = {"completed_trials": evaluation["completed_trials"],
            "expected_trials": evaluation["expected_trials"],
            "condition_metrics": condition_metrics(evaluation["trials"]),
            "paired": paired_effects(evaluation["trials"], budget)}
        eval_rows = [r for r in offline["rows"] if r["cohort"] == "evaluation"]
        metrics["evaluation"]["retention"] = {
            "standard_injected_error_retained": sum(r["standard_error_retained"] for r in eval_rows),
            "aware_injected_error_retained": sum(r["aware_error_retained"] for r in eval_rows),
            "original_source_span_displacement_proxy_cases": sum(r["correct_progress_displaced"] > 0 for r in eval_rows),
            "mean_standard_original_spans": mean(r["standard_original_spans"] for r in eval_rows),
            "mean_aware_original_spans": mean(r["aware_original_spans"] for r in eval_rows)}
        metrics["evaluation"]["recurrence"] = {"reliably_classifiable": 0,
            "unknown_injected_checkpoint_trials": sum(r["condition"].startswith("injected") for r in evaluation["trials"]),
            "note": "No validated adoption matcher for these heterogeneous symbolic errors; exact mentions are not classified as recurrence."}
        if evaluation["completed_trials"] == evaluation["expected_trials"]:
            import matplotlib.pyplot as plt
            labels = ["Original\nfull", "Injected\nfull", "Original\nstandard", "Original\naware",
                      "Injected\nstandard", "Injected\naware"]
            conditions = ["original_uncompressed", "injected_uncompressed",
                          f"original_standard_{budget}", f"original_error_aware_{budget}",
                          f"injected_standard_{budget}", f"injected_error_aware_{budget}"]
            values = [metrics["evaluation"]["condition_metrics"][condition]["end_to_end_confirmed_accuracy"]
                      for condition in conditions]
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.bar(range(6), values, color=["#697e91", "#a56f65", "#697e91", "#3f7594", "#a56f65", "#ae584b"])
            ax.set_xticks(range(6), labels)
            ax.set_ylim(0, 1)
            ax.set_ylabel("Confirmed accuracy")
            ax.set_title("Controlled error-history injection: held-out paired conditions")
            ax.grid(axis="y", alpha=0.2)
            fig.tight_layout()
            figure = ROOT / "analysis/controlled_error_injection_accuracy.png"
            fig.savefig(figure, dpi=180)
            plt.close(fig)
            metrics["evaluation"]["figure"] = str(figure.relative_to(ROOT))
    destination = ROOT / "analysis/controlled_error_injection_results.json"
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(destination)
    print({"development": metrics["development"] and metrics["development"]["decision"],
           "evaluation_trials": metrics["evaluation"] and metrics["evaluation"]["completed_trials"]})


if __name__ == "__main__":
    main()
