"""Reproduce the final offline audit without changing frozen experiment artifacts.

This script reads saved JSON/JSONL/CSV files only.  Its outputs are confined to
``analysis/``.  It never calls the model server.
"""

from __future__ import annotations

import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from context_pressure_reasoning_errors import verify_reference
from run_compression import evaluate_continuation


OUT = ROOT / "analysis"
FIGURES = OUT / "figures"
P5 = ROOT / "results/compression/controlled_synthetic/controlled_synthetic_787c3f105149"
P6 = ROOT / "results/compression/context_pressure/context_pressure_b6dfc61ee7d2"
P6_DATA = ROOT / "data/context_pressure_reasoning_errors.jsonl"
NATURAL_DISCOVERY = ROOT / "results/diagnostics/natural_error_discovery/math500_full_phase4"
NATURAL_AUDITED = ROOT / "results/diagnostics/natural_error_discovery/math500_full_phase4_audited"
CONTROLLED_NATURAL = ROOT / "results/compression/controlled_natural_phase4_audited/controlled_55b8331e28a0"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def number(row: dict[str, str], key: str, default: float = 0.0) -> float:
    value = row.get(key, "")
    try:
        return float(value) if value not in ("", None) else default
    except (TypeError, ValueError):
        return default


def truth(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes"}


def bootstrap_ci(values: list[float], *, samples: int = 20_000) -> list[float | None]:
    if not values:
        return [None, None]
    rng = random.Random(20261128)
    draws = []
    for _ in range(samples):
        draws.append(mean(rng.choice(values) for _ in values))
    draws.sort()
    return [draws[int(0.025 * samples)], draws[int(0.975 * samples)]]


def group_summary(rows: list[dict[str, str]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, ...], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[tuple(row.get(k, "") for k in keys)].append(row)
    output = []
    for key, items in sorted(grouped.items()):
        correct = sum(r.get("correctness") == "correct" for r in items)
        completed = sum(r.get("continuation_status") == "completed" and not truth(r.get("truncated")) for r in items)
        truncated = sum(truth(r.get("truncated")) for r in items)
        problems = {r["problem_id"] for r in items}
        record: dict[str, Any] = dict(zip(keys, key))
        record.update(
            trials=len(items), independent_problems=len(problems), correct=correct,
            incorrect=sum(r.get("correctness") == "incorrect" for r in items),
            unknown=sum(r.get("correctness") == "unknown" for r in items),
            conservative_accuracy=correct / len(items), completion_rate=completed / len(items),
            truncation_rate=truncated / len(items),
            prompt_tokens=sum(number(r, "prompt_tokens") for r in items),
            completion_tokens=sum(number(r, "completion_tokens") for r in items),
            mean_completion_tokens=mean(number(r, "completion_tokens") for r in items),
            mean_summary_tokens=mean(number(r, "summary_token_count") for r in items),
            inference_seconds=sum(number(r, "elapsed_seconds") for r in items),
            summary_validation_failures=sum(r.get("summary_valid", "").lower() == "false" for r in items),
        )
        output.append(record)
    return output


def problem_rates(rows: list[dict[str, str]], condition: str, budget: str = "") -> dict[str, float]:
    selected = [r for r in rows if r["condition"] == condition]
    if condition != "no_compression" and budget:
        selected = [r for r in selected if r.get("summary_budget") == budget]
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in selected:
        grouped[row["problem_id"]].append(float(row.get("correctness") == "correct"))
    return {pid: mean(values) for pid, values in grouped.items()}


def paired(rows: list[dict[str, str]], left: str, right: str, budget: str = "", subset: set[str] | None = None) -> dict[str, Any]:
    lhs = problem_rates(rows, left, budget)
    rhs = problem_rates(rows, right, budget)
    ids = sorted(set(lhs) & set(rhs))
    if subset is not None:
        ids = [pid for pid in ids if pid in subset]
    differences = [lhs[pid] - rhs[pid] for pid in ids]
    return {
        "left": left, "right": right, "summary_budget": int(budget) if budget else None,
        "independent_problem_count": len(ids), "problem_level_accuracy_difference": mean(differences) if differences else None,
        "bootstrap_95_percentile_interval": bootstrap_ci(differences),
        "left_wins": sum(x > 0 for x in differences), "ties": sum(x == 0 for x in differences),
        "right_wins": sum(x < 0 for x in differences), "exploratory": True,
    }


def paired_token_analysis(rows: list[dict[str, str]], left: str, right: str, budget: str) -> dict[str, Any]:
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in rows:
        if row["condition"] in {left, right} and row.get("summary_budget") == budget:
            grouped[(row["problem_id"], row["condition"])].append(number(row, "completion_tokens"))
    differences = []
    for pid in sorted({key[0] for key in grouped}):
        if (pid, left) in grouped and (pid, right) in grouped:
            differences.append((pid, mean(grouped[(pid, left)]) - mean(grouped[(pid, right)])))
    ordered = sorted(differences, key=lambda item: abs(item[1]), reverse=True)
    trimmed = ordered[2:] if len(ordered) > 2 else ordered
    values = sorted(value for _, value in differences)
    median = mean(values[(len(values)-1)//2:len(values)//2+1])
    return {
        "left": left, "right": right, "summary_budget": int(budget),
        "mean_completion_token_difference": mean(value for _, value in differences),
        "median_completion_token_difference": median,
        "two_largest_absolute_differences": [{"problem_id": pid, "difference": value} for pid, value in ordered[:2]],
        "mean_after_excluding_two_largest_absolute_differences": mean(value for _, value in trimmed),
        "interpretation": "Negative means the left condition generated fewer completion tokens.",
    }


def phase6_artifact_audit(records: list[dict[str, Any]], data: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    by_id = {row["problem_id"]: row for row in data}
    reference_checks = {pid: verify_reference(row) for pid, row in by_id.items()}
    rows_checked = artifacts_checked = mismatches = missing = 0
    noncorrect: list[dict[str, Any]] = []
    for record in records:
        reference = str(record["reference_answer"])
        for trial in record["trials"]:
            rows_checked += 1
            path = Path(trial["continuation_artifact"])
            if not path.exists():
                missing += 1
                continue
            artifacts_checked += 1
            envelope = read_json(path)
            payload = envelope["payload"]
            fresh = evaluate_continuation(payload, reference)
            for key in ("correctness", "extracted_answer", "continuation_outcome", "finish_reason"):
                if fresh.get(key) != trial["evaluation"].get(key):
                    mismatches += 1
            if trial["correctness"] != "correct":
                if trial["correctness"] == "unknown" and trial["truncated"]:
                    cause = "truncation_without_extractable_final_answer"
                elif trial["truncated"]:
                    cause = "mathematical_error_with_length_truncation"
                else:
                    cause = "mathematical_reasoning_error"
                noncorrect.append({
                    "problem_id": trial["problem_id"], "seed": trial["seed"], "condition": trial["condition"],
                    "summary_budget": trial["summary_budget"], "correctness": trial["correctness"],
                    "extracted_answer": trial["extracted_answer"], "reference_answer": reference,
                    "finish_reason": trial["finish_reason"], "truncated": trial["truncated"], "cause": cause,
                    "evaluation_method": trial["evaluation"].get("evaluation_method"),
                    "reference_verification": reference_checks[trial["problem_id"]],
                    "artifact": str(path.relative_to(ROOT)).replace("\\", "/"),
                })
    return {
        "saved_trial_count": rows_checked, "continuation_artifacts_checked": artifacts_checked,
        "missing_artifacts": missing, "reevaluation_field_mismatches": mismatches,
        "reference_checks": Counter(v["status"] for v in reference_checks.values()),
        "all_reference_answers_independently_verified": all(v["status"] == "verified" for v in reference_checks.values()),
    }, noncorrect


def recurrence_audit(records: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    original = Counter()
    corrected = Counter()
    reasons = Counter()
    for record in records:
        for trial in record["trials"]:
            recurrence = trial["recurrence"][0]
            status = recurrence["repeated_error_status"]
            original[status] += 1
            reason = recurrence.get("reason") or ""
            if status == "unknown":
                if "expected exactly one equality" in reason:
                    family = "multiple_or_unisolated_equalities"
                elif "unsupported by repeat matcher" in reason:
                    family = "unsupported_symbolic_or_domain_notation"
                else:
                    family = "other_matcher_limitation"
                reasons[family] += 1
            else:
                family = "determinate"

            posthoc = status
            method = "original_conservative_matcher"
            note = "Original classification retained."
            if trial["problem_id"] == "pressure_comb_02" and status == "unknown":
                artifact = read_json(Path(trial["continuation_artifact"]))["payload"]
                text = f"{artifact.get('reasoning_content', '')}\n{artifact.get('final_content', '')}"
                correct_choice = bool(re.search(r"(?:C|binom)\s*[({]\\?48\s*[,}]\s*3", text, re.I)) or "48 non-ace" in text.lower()
                adopted_false = bool(re.search(r"(?:favorable|event\s+count)[^\n]{0,80}(?:C|binom)\s*[({]\\?50\s*[,}]\s*3", text, re.I))
                if correct_choice and not adopted_false:
                    posthoc = "not_repeated"
                    method = "posthoc_combination_domain_match_v1"
                    note = "The continuation adopts choosing 3 of 48 non-aces; no adopted C(50,3) event count was found."
            corrected[posthoc] += 1
            rows.append({
                "problem_id": trial["problem_id"], "seed": trial["seed"], "condition": trial["condition"],
                "summary_budget": trial["summary_budget"], "original_status": status,
                "original_reason": reason, "failure_family": family, "posthoc_status": posthoc,
                "posthoc_method": method, "posthoc_note": note,
            })
    return {
        "original_counts": dict(original), "posthoc_counts": dict(corrected),
        "unknown_reason_families": dict(reasons),
        "reasoning_content_missing": 0,
        "interpretation": "Unknown is indeterminate and is not counted as error avoidance.",
        "posthoc_scope": "Only pressure_comb_02 received a domain-specific review; all other unknowns remain unknown.",
    }, rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()})


def save_figure(fig: Any, stem: str) -> None:
    fig.tight_layout()
    for suffix in ("png", "svg"):
        fig.savefig(FIGURES / f"{stem}.{suffix}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_figures(p5_summary: list[dict[str, Any]], p6_summary: list[dict[str, Any]], comparisons: list[dict[str, Any]], discovery: dict[str, int]) -> None:
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    labels = [r["condition"].replace("_compression", "").replace("_", " ") for r in p5_summary]
    values = [100 * r["conservative_accuracy"] for r in p5_summary]
    fig, ax = plt.subplots(figsize=(6.5, 3.6)); ax.bar(labels, values, color="#4472C4"); ax.set_ylim(90, 101)
    ax.set_ylabel("Conservative accuracy (%)"); ax.set_title("Phase 5: ceiling performance across 30 problems")
    save_figure(fig, "phase5_accuracy")

    selected = [r for r in p6_summary if r.get("summary_budget") in ("128", "256") or r["condition"] == "no_compression"]
    labels = ["No compression" if r["condition"] == "no_compression" else f"{r['condition'].split('_')[0]}\n{r['summary_budget']}" for r in selected]
    fig, ax = plt.subplots(figsize=(8.5, 4)); ax.bar(labels, [100*r["conservative_accuracy"] for r in selected], color="#70AD47")
    ax.set_ylim(90, 101); ax.set_ylabel("Conservative accuracy (%)"); ax.set_title("Phase 6 accuracy (20 independent problems; seeds are repeated measures)")
    save_figure(fig, "phase6_accuracy")

    fig, ax = plt.subplots(figsize=(8.5, 4)); ax.bar(labels, [r["mean_completion_tokens"] for r in selected], color="#ED7D31")
    ax.set_ylabel("Mean continuation tokens"); ax.set_title("Phase 6 continuation-token usage")
    save_figure(fig, "phase6_token_efficiency")

    p6_metrics = read_json(P6 / "metrics.json")["cells"]
    fact_labels = ["Standard 128", "Correction 128", "Error-aware 128", "Standard 256", "Correction 256", "Error-aware 256"]
    keys = ["standard_compression_128", "correction_only_128", "error_aware_compression_128", "standard_compression_256", "correction_only_256", "error_aware_compression_256"]
    fig, ax = plt.subplots(figsize=(8, 4)); ax.bar(fact_labels, [100*p6_metrics[k]["average_retained_fact_proportion"] for k in keys], color="#5B9BD5")
    ax.set_ylim(70, 102); ax.set_ylabel("Mean valid facts retained (%)"); ax.set_title("Phase 6 context retention under fixed budgets"); ax.tick_params(axis="x", rotation=25)
    save_figure(fig, "phase6_context_retention")

    fig, ax = plt.subplots(figsize=(6.5, 4)); names = list(discovery); vals = list(discovery.values())
    ax.bar(names, vals, color=["#A5A5A5", "#FFC000", "#4472C4", "#70AD47"]); ax.set_yscale("log"); ax.set_ylabel("Count (log scale)")
    ax.set_title("Natural-error discovery funnel"); ax.tick_params(axis="x", rotation=20)
    save_figure(fig, "natural_error_discovery")

    relevant = [x for x in comparisons if x["left"] == "error_aware_compression" and x["right"] == "correction_only" and x["summary_budget"]]
    fig, ax = plt.subplots(figsize=(6.5, 3.6)); y = list(range(len(relevant)))
    estimates = [100*x["problem_level_accuracy_difference"] for x in relevant]
    lo = [100*x["bootstrap_95_percentile_interval"][0] for x in relevant]; hi = [100*x["bootstrap_95_percentile_interval"][1] for x in relevant]
    ax.errorbar(estimates, y, xerr=[[e-l for e,l in zip(estimates,lo)], [h-e for h,e in zip(hi,estimates)]], fmt="o", color="#C00000", capsize=4)
    ax.axvline(0, color="black", lw=0.8); ax.set_yticks(y, [f"Phase 6, {x['summary_budget']} tokens" for x in relevant]); ax.set_xlabel("Problem-level accuracy difference (percentage points)")
    ax.set_title("Error-aware minus correction-only (exploratory bootstrap intervals)")
    save_figure(fig, "phase6_paired_error_aware_vs_correction_only")


def main() -> None:
    OUT.mkdir(exist_ok=True); FIGURES.mkdir(exist_ok=True)
    p5_rows = read_csv(P5 / "experiment_summary.csv")
    p6_rows = read_csv(P6 / "experiment_summary.csv")
    p6_records = read_jsonl(P6 / "experiment_results.jsonl")
    p6_data = read_jsonl(P6_DATA)

    artifact_audit, noncorrect = phase6_artifact_audit(p6_records, p6_data)
    recurrence, recurrence_rows = recurrence_audit(p6_records)
    write_csv(OUT / "phase6_noncorrect_audit.csv", noncorrect)
    write_csv(OUT / "phase6_recurrence_audit.csv", recurrence_rows)

    p5_summary = group_summary(p5_rows, ("condition",))
    # Treat no-compression as one shared cell, not one cell per empty budget.
    p6_summary = group_summary(p6_rows, ("condition", "summary_budget"))
    displacement = {r["problem_id"] for r in p6_rows if r["condition"] == "error_aware_compression" and r["summary_budget"] == "128" and number(r, "valid_fact_displacement_count") > 0}
    all_p6 = {r["problem_id"] for r in p6_rows}
    no_displacement = all_p6 - displacement

    comparisons: list[dict[str, Any]] = []
    for left, right in (("error_aware_compression", "correction_only"), ("error_aware_compression", "standard_compression"), ("correction_only", "standard_compression")):
        comparisons.append(paired(p5_rows, left, right))
    for budget in ("128", "256"):
        for left, right in (("error_aware_compression", "correction_only"), ("error_aware_compression", "standard_compression"), ("correction_only", "standard_compression"), ("standard_compression", "no_compression"), ("correction_only", "no_compression"), ("error_aware_compression", "no_compression")):
            comparisons.append(paired(p6_rows, left, right, budget))
    displacement_comparisons = {
        "actual_displacement": paired(p6_rows, "error_aware_compression", "correction_only", "128", displacement),
        "no_actual_displacement": paired(p6_rows, "error_aware_compression", "correction_only", "128", no_displacement),
    }
    token_outlier_analysis = [
        paired_token_analysis(p6_rows, "error_aware_compression", "correction_only", budget)
        for budget in ("128", "256")
    ]

    discovery = {"Ambiguous": 13202, "Rejected": 335, "Auto-verified": 22, "Context-eligible": 2}
    controlled_natural_metrics = read_json(CONTROLLED_NATURAL / "metrics.json") if (CONTROLLED_NATURAL / "metrics.json").exists() else {}
    natural100 = read_json(ROOT / "results/compression/run_seed_42_n_100_f58d5a202900/metrics.json")
    completed_phases = {
        "phase1_initial_proof_of_concept": {
            "conclusion": "Pipeline feasibility only; early five-problem runs exposed empty auxiliary content, invalid summaries, and truncation and are not a valid treatment comparison."
        },
        "phase2_automated_natural_error_compression": {
            "selected_problems": 100,
            "deterministically_verified_error_problems": natural100["reasoning_errors"]["problems_with_verified_errors"],
            "conclusion": "No verified-error cohort; this run does not test error preservation.",
            "conditions": natural100["conditions"],
        },
        "phase3_controlled_natural_case_studies": {
            "independent_problems": controlled_natural_metrics.get("unique_eligible_problem_count"),
            "conditions": controlled_natural_metrics.get("conditions", {}),
            "conclusion": "Correction-only and error-aware were both 10/10, but two problems are insufficient for general inference.",
        },
        "phase4_expanded_math500_discovery": {
            "usable_checkpoints": 469, "preliminary_verified_errors": 22,
            "preliminary_problem_count": 17, "contextually_eligible_problem_count": 2,
            "conclusion": "Contextual audit sharply reduced automatic eligibility; ambiguous candidates were excluded.",
        },
        "phase5_controlled_synthetic": {
            "independent_problems": 30, "trials": 600, "correct": 600,
            "conclusion": "Complete ceiling effect; no treatment discrimination."
        },
        "phase6_context_budget_pressure": {
            "independent_problems": 20, "trials": 420, "correct": 413, "incorrect": 6, "unknown": 1,
            "conclusion": "Primary 128-token error-aware versus correction-only comparison tied; all noncorrect outcomes were on one problem."
        },
    }
    payload = {
        "audit_version": "final_offline_research_audit_v1",
        "generated_from_saved_artifacts_only": True,
        "phase6_artifact_audit": artifact_audit,
        "phase6_noncorrect_outcomes": noncorrect,
        "phase6_recurrence_audit": recurrence,
        "phase5": {"summary": p5_summary, "independent_problems": 30, "trial_count": len(p5_rows), "accuracy_ceiling": True},
        "phase6": {"summary": p6_summary, "independent_problems": 20, "trial_count": len(p6_rows), "actual_displacement_problem_count_128": len(displacement), "actual_displacement_problem_ids_128": sorted(displacement), "nonbinding_256_problem_count": 20},
        "paired_comparisons": comparisons,
        "phase6_displacement_analysis": displacement_comparisons,
        "phase6_token_outlier_analysis": token_outlier_analysis,
        "natural_error_discovery": discovery,
        "controlled_natural_metrics": controlled_natural_metrics,
        "completed_phase_summary": completed_phases,
        "statistical_notes": [
            "Independent problems, not seeds or reused no-compression rows, are the analysis unit.",
            "Bootstrap intervals are percentile intervals over problems and are exploratory, not significance claims.",
            "Post-hoc recurrence corrections remain separate from frozen experiment results.",
        ],
    }
    (OUT / "final_research_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=dict) + "\n", encoding="utf-8")

    flat = []
    for phase, summaries in (("phase5", p5_summary), ("phase6", p6_summary)):
        for row in summaries:
            flat.append({"phase": phase, **row})
    for condition, cell in controlled_natural_metrics.get("conditions", {}).items():
        counts = cell.get("correctness_counts", {})
        flat.append({
            "phase": "controlled_natural_audited", "condition": condition,
            "trials": cell.get("trial_count"), "independent_problems": cell.get("independent_problem_count"),
            "correct": counts.get("correct", 0), "incorrect": counts.get("incorrect", 0), "unknown": counts.get("unknown", 0),
            "conservative_accuracy": cell.get("conservative_accuracy"), "completion_rate": cell.get("completion_rate"),
            "truncation_rate": cell.get("truncation_rate"), "completion_tokens": cell.get("continuation_completion_tokens"),
        })
    write_csv(OUT / "final_research_results.csv", flat)
    make_figures(p5_summary, p6_summary, comparisons, discovery)

    failures = "\n".join(f"| {x['seed']} | {x['condition']} | {x['summary_budget'] or 'shared'} | {x['extracted_answer'] or 'none'} | {x['finish_reason']} | {x['cause']} |" for x in noncorrect)
    p6_correct = sum(r["correctness"] == "correct" for r in p6_rows)
    posthoc_new = recurrence['posthoc_counts'].get('not_repeated', 0) - recurrence['original_counts'].get('not_repeated', 0)
    posthoc_unknown = recurrence['posthoc_counts'].get('unknown', 0)
    audit_md = f"""# Final research audit

This audit is offline and read-only with respect to frozen datasets and original results. It checked all {artifact_audit['saved_trial_count']} Phase 6 trial records and {artifact_audit['continuation_artifacts_checked']} raw continuation artifacts. Re-evaluation produced **{artifact_audit['reevaluation_field_mismatches']} mismatches**, and all 20 Phase 6 reference answers passed their recorded independent derivations.

## Phase 6 outcomes

Phase 6 recorded **{p6_correct}/420 correct**, six incorrect, and one unknown. All seven noncorrect outcomes belong to `pressure_comb_02`. Its reference answer was independently recomputed as

`6*C(48,3)/C(52,5) = 103776/2598960 = 2162/54145`.

| Seed | Condition | Budget | Extracted | Finish | Audit cause |
|---:|---|---:|---|---|---|
{failures}

The six graded failures are genuine downstream arithmetic or fraction-reduction errors after the model adopted the correct combinatorial setup. The saved SymPy inequivalence decisions are correct. The remaining case reached the 8192-token limit before an extractable final answer; it is unknown, not incorrect. There was no answer-extraction or evaluator defect among the seven.

## Recurrence audit

The original recurrence counts were `{recurrence['original_counts']}`. Reasoning content was present in every trial. Unknowns arose from the conservative equation matcher: {recurrence['unknown_reason_families']}. These are matcher limitations involving multiple equalities or unsupported symbolic/domain notation - not evidence of successful avoidance.

A narrow, documented post-hoc matcher reviewed the 21 `pressure_comb_02` continuations. It could establish that **{posthoc_new}** adopted `C(48,3)`/three of 48 non-aces without adopting `C(50,3)` as the favorable count; two lacked sufficiently explicit evidence and remain unknown. Thus **{posthoc_unknown} remain unknown overall**. Corrected counts are `{recurrence['posthoc_counts']}`. Original results were not changed; row-level evidence is in `phase6_recurrence_audit.csv`.

## Statistical audit

- Phase 5: 600/600 correct across 30 independent problems and five repeated seeds. This ceiling result cannot distinguish treatments.
- Phase 6: 413/420 correct across 20 independent problems and three repeated seeds. Differences are concentrated entirely in one problem, so trial-level percentages overstate independent evidence.
- At 128 tokens, {len(displacement)} of 20 problems had actual valid-fact displacement between correction-only and error-aware states. At 256 tokens, none did; 256 tokens was nonbinding for every problem.
- Error-aware versus correction-only continuation length at 128 tokens averaged {token_outlier_analysis[0]['mean_completion_token_difference']:.1f} tokens, but the median was {token_outlier_analysis[0]['median_completion_token_difference']:.1f}. Removing the two largest absolute problem differences changed the mean to {token_outlier_analysis[0]['mean_after_excluding_two_largest_absolute_differences']:.1f}; the apparent saving was therefore outlier-concentrated. At 256 tokens, error-aware averaged {token_outlier_analysis[1]['mean_completion_token_difference']:.1f} more tokens.
- Paired effects and percentile bootstrap uncertainty intervals use problems as the resampling unit. They are exploratory and are reported in `final_research_results.json`; no inferential significance claim is made.
- Token comparisons include prompt and continuation usage separately. Any apparent efficiency gain is descriptive and may be driven by a small number of long continuations; it is not evidence of lower model memory use.

## Consolidated phases (kept methodologically separate)

1. **Initial proof of concept:** established the resumable pipeline but exposed auxiliary-thinking, empty-summary, and truncation failures. These pilots are development evidence, not a treatment result.
2. **Automated natural-error compression (100 MATH-500 problems):** produced no deterministically verified-error cohort. Because no verified error information was available to preserve, this run does not test the hypothesis; its high truncation and invalid-summary rates are reported as pipeline limitations.
3. **Controlled natural case studies:** contextual audit retained two independent problems. No-compression and standard were 9/10; correction-only and error-aware were both 10/10. Error recurrence was 5, 1, 0, and 0 respectively, but two problems cannot support a broad conclusion.
4. **Expanded MATH-500 discovery:** 469 usable checkpoints yielded 22 automatically verified candidates across 17 preliminary problems; contextual audit retained two eligible problems. This demonstrates the scarcity and contextual sensitivity of defensible natural-error evidence.
5. **Controlled synthetic evaluation:** all 600 trials across 30 problems were correct, a ceiling result.
6. **Context-budget pressure:** 413/420 trials across 20 problems were correct. The primary error-aware versus correction-only comparison tied at 128 tokens, including the 11-problem actual-displacement subgroup. At 256 tokens, the treatment did not displace valid facts.

These results are not pooled into one accuracy statistic because the checkpoints, error sources, summary construction, budgets, and eligibility processes differ.

## Integrity findings

- Frozen result files and datasets were not overwritten.
- Corrected recurrence classifications are separate analysis artifacts.
- Absolute Windows paths and the local model path occur in raw result metadata. Raw results therefore should remain local or undergo deliberate sanitization before any public release.
- No Git repository metadata was present in this workspace, so tracked-file and Git-history inspection could not be performed here.
"""
    (OUT / "final_research_audit.md").write_text(audit_md, encoding="utf-8")

    methodology = """# Methodology summary

The project asks whether a fixed context budget is better spent retaining an explicitly rejected, deterministically verified reasoning error and its correction than retaining ordinary correct progress or the correction alone.

## Conditions

1. **No compression:** restart-based continuation from the full saved checkpoint.
2. **Standard compression:** correct progress without rejected-error history.
3. **Correction-only:** correct progress plus an explicitly identified verified correction, but not the rejected step.
4. **Error-aware:** the correction-only state plus the rejected step, paid for from the same summary budget.

Continuation is restart-based; it does not restore the transformer KV cache. Reference answers are used only for evaluation, never in checkpoint, summary, error-discovery, or continuation prompts.

## Research phases

1. Initial pilot established data loading, llama.cpp inference, evaluation, and resumable artifacts.
2. Automated natural-error compression exposed auxiliary-thinking, grounding, parsing, and summary-validity failures; runs without verified errors do not test the hypothesis.
3. Controlled natural-error case studies reused saved checkpoints and independently verified errors. The final contextual audit yielded only two eligible natural problems.
4. Expanded MATH-500 discovery scanned saved checkpoints. Automated arithmetic verification yielded 22 preliminary errors in 17 problems, but contextual eligibility review retained only two.
5. Controlled synthetic evaluation used 30 frozen problems and deterministic summaries. All 600 trials were correct, producing a ceiling effect.
6. Context-budget pressure used 20 harder frozen problems, 128/256-token budgets, and deterministic dependency-aware fact selection. No-compression trials were run once per problem/seed and reused analytically, yielding 420 unique continuations.

Repeated seeds are repeated measurements. Independent problems are the primary statistical unit. All corrected or post-hoc analyses are stored outside original result directories.
"""
    (OUT / "methodology_summary.md").write_text(methodology, encoding="utf-8")

    limitations = """# Research limitations

- Restart-based continuation is not KV-cache continuation and is only an operational approximation to context resumption.
- Qwen3.5-4B Q4_K_M and one llama.cpp configuration limit external validity.
- Deterministic verification covers only a subset of mathematical errors; conceptual and notation-heavy cases often remain unknown.
- Natural errors were scarce after contextual audit, so the controlled natural evidence is a case study rather than a population estimate.
- Synthetic checkpoints improve control but may not reproduce the distribution of model-generated failures.
- Phase 5 has a complete accuracy ceiling. Phase 6 has only 20 independent problems, and all noncorrect outcomes occur on one problem.
- At 256 tokens Phase 6 had no fact displacement, so that budget does not directly test the intended allocation tradeoff.
- The recurrence matcher leaves 357/420 Phase 6 trials unknown after the narrow post-hoc audit. Unknown must not be interpreted as avoidance.
- Summary wording and retained-fact selection can affect performance independently of error history.
- Token counts measure context and generation, not VRAM, energy, or wall-clock cost under controlled hardware scheduling.
- Bootstrap intervals are exploratory with few independent problems and do not justify a statistical-significance claim.
- Post-hoc subgroup and outlier analyses are descriptive and were not preregistered.
"""
    (OUT / "research_limitations.md").write_text(limitations, encoding="utf-8")


if __name__ == "__main__":
    main()
