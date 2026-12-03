"""Verify frozen research artifacts and render presentation figures; never calls inference."""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "presentation"
FIG = OUT / "figures"
SOURCES = {
    "synthetic": ROOT / "results/compression/controlled_synthetic/controlled_synthetic_787c3f105149/experiment_results.jsonl",
    "context": ROOT / "results/compression/context_pressure/context_pressure_b6dfc61ee7d2/experiment_results.jsonl",
    "context_analysis": ROOT / "analysis/final_research_results.json",
    "injection": ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c/evaluation_results.json",
    "injection_analysis": ROOT / "analysis/controlled_error_injection_results.json",
    "dependency": ROOT / "results/compression/reasoning_dependency/run_8dea2d1a05fc/baseline_results.json",
    "dependency_analysis": ROOT / "analysis/reasoning_dependency_results.json",
}


def read_json(key):
    return json.loads(SOURCES[key].read_text(encoding="utf-8"))


def summarize(rows):
    n = len(rows)
    count = Counter(row["correctness"] for row in rows)
    return {
        "trials": n,
        "correct": count["correct"],
        "incorrect": count["incorrect"],
        "unknown": count["unknown"],
        "truncated": sum(bool(row["truncated"]) for row in rows),
        "failed": sum(row.get("status", row.get("continuation_status")) == "failed" for row in rows),
        "prompt_mean": statistics.mean(row["prompt_tokens"] for row in rows),
        "completion_mean": statistics.mean(row["completion_tokens"] for row in rows),
        "completion_median": statistics.median(row["completion_tokens"] for row in rows),
    }


def main():
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    synthetic = [json.loads(line) for line in SOURCES["synthetic"].read_text(encoding="utf-8").splitlines() if line]
    synthetic_rows = [trial for problem in synthetic for trial in problem["trials"]]
    assert len(synthetic) == 30 and len(synthetic_rows) == 600
    assert all(row["correctness"] == "correct" for row in synthetic_rows)
    context = [json.loads(line) for line in SOURCES["context"].read_text(encoding="utf-8").splitlines() if line]
    context_rows = [trial for problem in context for trial in problem["trials"]]
    injection = read_json("injection")["trials"]
    dependency = read_json("dependency")["trials"]
    ca, ia, da = (read_json(k) for k in ("context_analysis", "injection_analysis", "dependency_analysis"))
    assert len(context) == 20 and len(context_rows) == 420
    assert len(injection) == 360 and len(dependency) == 60
    assert len({(r["problem_id"], r["seed"], r["condition"], r["summary_budget"]) for r in context_rows}) == 420
    assert len({(r["problem_id"], r["seed"], r["condition"]) for r in injection}) == 360
    assert len({(r["problem_id"], r["seed"]) for r in dependency}) == 60
    assert {r["problem_id"] for r in dependency} == {r["problem_id"] for r in injection}
    assert {r["seed"] for r in dependency} == {42, 43}

    grouped = defaultdict(list)
    for r in context_rows:
        grouped[(r["condition"], r["summary_budget"])].append(r)
    phase6 = {}
    for (condition, budget), rows in grouped.items():
        key = condition if budget is None else f"{condition}_{budget}"
        phase6[key] = summarize(rows)
        saved = next(x for x in ca["phase6"]["summary"] if x["condition"] == condition and str(x["summary_budget"]) == (str(budget) if budget is not None else ""))
        assert (phase6[key]["trials"], phase6[key]["correct"], phase6[key]["incorrect"], phase6[key]["unknown"]) == (saved["trials"], saved["correct"], saved["incorrect"], saved["unknown"])
    assert sum(v["correct"] for v in phase6.values()) == 413
    assert sum(v["incorrect"] for v in phase6.values()) == 6
    assert sum(v["unknown"] for v in phase6.values()) == 1
    assert {r["problem_id"] for r in context_rows if r["correctness"] != "correct"} == {"pressure_comb_02"}
    displaced = {r["problem_id"] for r in context_rows if r["condition"] == "error_aware_compression" and r["summary_budget"] == 128 and (r.get("valid_fact_displacement_count") or 0) > 0}
    assert len(displaced) == 11 == ca["phase6"]["actual_displacement_problem_count_128"]
    assert not any((r.get("valid_fact_displacement_count") or 0) > 0 for r in context_rows if r["condition"] == "error_aware_compression" and r["summary_budget"] == 256)

    grouped = defaultdict(list)
    for r in injection + dependency:
        grouped[r["condition"]].append(r)
    heldout = {k: summarize(v) for k, v in grouped.items()}
    for key, result in heldout.items():
        saved = da["condition_metrics"][key]
        assert all(result[k] == saved[k] for k in ("trials", "correct", "incorrect", "unknown", "truncated", "failed"))
        assert abs(result["prompt_mean"] - saved["mean_prompt_tokens"]) < 1e-8
        assert abs(result["completion_mean"] - saved["mean_completion_tokens"]) < 1e-8
    assert ia["evaluation"]["completed_trials"] == 360
    per_problem = defaultdict(dict)
    for r in injection + dependency:
        per_problem[(r["problem_id"], r["seed"])][r["condition"]] = int(r["correctness"] == "correct")
    assert len(per_problem) == 60 and all(len(v) == 7 for v in per_problem.values())
    for name, saved in da["paired_vs_problem_only"].items():
        effects = []
        for problem in {p for p, _ in per_problem}:
            effects.append(statistics.mean(per_problem[(problem, seed)][name] - per_problem[(problem, seed)]["problem_only"] for seed in (42, 43)))
        assert abs(statistics.mean(effects) - saved["mean_accuracy_difference"]) < 1e-8
        assert (sum(x > 0 for x in effects), sum(x < 0 for x in effects), sum(x == 0 for x in effects)) == (saved["wins"], saved["losses"], saved["ties"])
    effects = []
    interactions = []
    for problem in {p for p, _ in per_problem}:
        d = statistics.mean(per_problem[(problem, seed)]["injected_error_aware_128"] - per_problem[(problem, seed)]["injected_standard_128"] for seed in (42, 43))
        o = statistics.mean(per_problem[(problem, seed)]["original_error_aware_128"] - per_problem[(problem, seed)]["original_standard_128"] for seed in (42, 43))
        effects.append(d)
        interactions.append(d - o)
    assert abs(statistics.mean(effects) - ia["evaluation"]["paired"]["primary_mean_problem_difference"]) < 1e-8
    assert abs(statistics.mean(interactions) - ia["evaluation"]["paired"]["interaction_mean"]) < 1e-8

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
    colors = {"Problem only": "#343a40", "Full original": "#247ba0", "Full injected": "#619bb4", "Standard original": "#d17a22", "Aware original": "#efab57", "Standard injected": "#9b59b6", "Aware injected": "#5e3c99"}
    labels = {"problem_only": "Problem only", "original_uncompressed": "Full original", "injected_uncompressed": "Full injected", "original_standard_128": "Standard original", "original_error_aware_128": "Aware original", "injected_standard_128": "Standard injected", "injected_error_aware_128": "Aware injected"}
    order = list(labels)
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    y = list(range(len(order)))
    ax.barh(y, [heldout[k]["correct"] / 60 * 100 for k in order], color=[colors[labels[k]] for k in order])
    ax.set_yticks(y, [labels[k] for k in order]); ax.invert_yaxis(); ax.set_xlim(0, 75)
    ax.set_xlabel("Confirmed answers / all continuations (%)")
    for i, k in enumerate(order): ax.text(heldout[k]["correct"] / 60 * 100 + 0.7, i, f'{heldout[k]["correct"]}/60', va="center")
    ax.set_title("Reasoning checkpoint did not raise aggregate confirmed accuracy")
    fig.savefig(FIG / "heldout_accuracy.png", bbox_inches="tight"); fig.savefig(FIG / "heldout_accuracy.pdf", bbox_inches="tight"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    ax.barh([v - 0.2 for v in y], [heldout[k]["prompt_mean"] for k in order], height=0.38, color="#90a4ae", label="Prompt")
    ax.barh([v + 0.2 for v in y], [heldout[k]["completion_mean"] for k in order], height=0.38, color="#247ba0", label="Continuation")
    ax.set_yticks(y, [labels[k] for k in order]); ax.invert_yaxis(); ax.set_xlabel("Mean tokens per continuation")
    ax.legend(frameon=False, ncol=2); ax.set_title("Compression saves prompt tokens; output length remains variable")
    fig.savefig(FIG / "heldout_tokens.png", bbox_inches="tight"); fig.savefig(FIG / "heldout_tokens.pdf", bbox_inches="tight"); plt.close(fig)

    phase_labels = ["Full", "Standard 128", "Correction 128", "Aware 128", "Standard 256", "Correction 256", "Aware 256"]
    phase_keys = ["no_compression", "standard_compression_128", "correction_only_128", "error_aware_compression_128", "standard_compression_256", "correction_only_256", "error_aware_compression_256"]
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    ax.barh(range(7), [phase6[k]["correct"] for k in phase_keys], color=["#247ba0", "#d17a22", "#5a9f67", "#5e3c99", "#d17a22", "#5a9f67", "#5e3c99"])
    ax.set_yticks(range(7), phase_labels); ax.invert_yaxis(); ax.set_xlim(0, 65); ax.set_xlabel("Confirmed answers / 60 continuations")
    for i, k in enumerate(phase_keys): ax.text(phase6[k]["correct"] + 0.4, i, f'{phase6[k]["correct"]}/60', va="center")
    ax.set_title("Context-pressure evaluation: near-ceiling accuracy")
    fig.savefig(FIG / "context_pressure_accuracy.png", bbox_inches="tight"); fig.savefig(FIG / "context_pressure_accuracy.pdf", bbox_inches="tight"); plt.close(fig)

    record = {"source_sha256": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in SOURCES.items()}, "phase5_correct": len(synthetic_rows), "phase6": phase6, "phase6_displacement_problems_128": len(displaced), "heldout": heldout, "injected_aware_minus_standard_problem_mean": statistics.mean(effects), "factorial_interaction_problem_mean": statistics.mean(interactions), "paired_intervals_source": "analysis/controlled_error_injection_results.json and analysis/reasoning_dependency_results.json; problem-level percentile bootstrap"}
    (OUT / "verified_results.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Verified 600 synthetic, 420 context-pressure, 360 injection, and 60 dependency records; generated presentation figures.")


if __name__ == "__main__":
    main()
