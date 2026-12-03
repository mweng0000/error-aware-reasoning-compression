"""Offline, problem-paired final analysis of the frozen Phase 5 evaluation."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from .preliminary_results import summarize as validate_frozen_responses
from .workflow import CONDITIONS, SEEDS


COMPARISONS = (
    ("Compression: correction-only", "compressed_correction_only", "full_correction_only"),
    ("Compression: error-aware", "compressed_error_aware", "full_error_aware"),
    ("Added error: compressed", "compressed_error_aware", "compressed_correction_only"),
    ("Added error: full", "full_error_aware", "full_correction_only"),
    ("Error-only vs none", "compressed_error_only", "no_memory"),
    ("Conceptual vs none", "compressed_conceptual", "no_memory"),
    ("Conceptual vs error-only", "compressed_conceptual", "compressed_error_only"),
    ("Explicit correction vs conceptual", "compressed_correction_only", "compressed_conceptual"),
    ("Explicit correction vs error-only", "compressed_correction_only", "compressed_error_only"),
)
FAMILIES = ("conditional_probability", "rate_problems", "combinatorics")
GROUPS = {"All three families": FAMILIES,
          "Rate + combinatorics sensitivity": ("rate_problems", "combinatorics"),
          "Rate only": ("rate_problems",), "Combinatorics only": ("combinatorics",)}
REVIEW_LABELS = ("not_repeated", "repeated_then_corrected", "repeated_uncorrected", "insufficient_evidence")
BOOTSTRAP_DRAWS = 20000
BOOTSTRAP_SEED = 20261201


def read(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def trace(x: dict) -> str:
    return (x["response"].get("reasoning_content") or "") + "\n" + (x["response"].get("final_content") or "")


def percentile(sorted_values: list[float], p: float) -> float:
    index = (len(sorted_values) - 1) * p
    left = int(index)
    fraction = index - left
    return sorted_values[left] * (1 - fraction) + sorted_values[min(left + 1, len(sorted_values) - 1)] * fraction


def paired_stats(problem_rows: dict, families: tuple[str, ...], a: str, b: str) -> dict:
    by_family = {}
    all_diffs = []
    for family in families:
        diffs = []
        for (f, _id), conditions in sorted(problem_rows.items()):
            if f != family: continue
            aa = sum(conditions[(a, seed)] for seed in SEEDS) / len(SEEDS)
            bb = sum(conditions[(b, seed)] for seed in SEEDS) / len(SEEDS)
            diffs.append(aa - bb)
        if len(diffs) != 10: raise ValueError(f"Expected 10 independent problems: {family}")
        by_family[family] = diffs
        all_diffs.extend(diffs)
    rng = random.Random(BOOTSTRAP_SEED + int(hashlib.sha256((a+b+str(families)).encode()).hexdigest()[:8], 16))
    boot = []
    for _ in range(BOOTSTRAP_DRAWS):
        sampled = [rng.choice(by_family[family]) for family in families for _ in range(10)]
        boot.append(sum(sampled) / len(sampled))
    boot.sort()
    better = sum(d > 0 for d in all_diffs)
    worse = sum(d < 0 for d in all_diffs)
    ties = sum(d == 0 for d in all_diffs)
    n_nonzero = better + worse
    sign_p = min(1.0, 2 * sum(math.comb(n_nonzero, k) for k in range(min(better, worse) + 1)) / (2 ** n_nonzero)) if n_nonzero else 1.0
    return {"problems": len(all_diffs), "difference": sum(all_diffs) / len(all_diffs),
            "ci_low": percentile(boot, .025), "ci_high": percentile(boot, .975),
            "a_better": better, "b_better": worse, "tie": ties, "sign_test_p_two_sided": sign_p,
            "problem_differences": {family: by_family[family] for family in families}}


def build(run: Path) -> tuple[dict, str]:
    validate_frozen_responses(run)  # Checks all 420 cached requests against the approved protocol.
    approved = read(run / "approved_memories.json")
    qualification = read(run / "qualification.json")
    review = read(run / "direct_recurrence_review_v2.json")
    direct = {id_ for spec in qualification["qualified"].values() for id_ in spec["direct_opportunities"]}
    responses = {x["key"]: x for path in (run / "evaluation_responses").glob("*.json") for x in [read(path)]}
    if len(responses) != 420 or len(direct) != 20: raise ValueError("Incomplete frozen evaluation")
    direct_keys = {key for key, x in responses.items() if x["id"] in direct}
    if direct_keys != set(review["records"]) or len(direct_keys) != 280:
        raise ValueError("Direct review must cover exactly 280 matching responses")
    for key, item in review["records"].items():
        if item["label"] not in REVIEW_LABELS: raise ValueError(f"Invalid review label: {key}")
        for field in ("evidence", "correction_evidence"):
            if item.get(field) and item[field] not in trace(responses[key]): raise ValueError(f"Nonverbatim quote: {key}")
        if item["label"].startswith("repeated") and not item.get("evidence"): raise ValueError(f"Unsupported recurrence: {key}")
    counts = defaultdict(Counter)
    recurrence = defaultdict(Counter)
    status = defaultdict(Counter)
    problem_rows = defaultdict(dict)
    for x in responses.values():
        family, condition, seed = x["family"], x["condition"], x["seed"]
        score = x["binary_answer_evaluation"]["score"]
        passed = score == "PASS"
        problem_rows[(family, x["id"])][(condition, seed)] = passed
        c = counts[(family, condition)]
        c[score] += 1
        c[x["binary_answer_evaluation"].get("failure_category") or "no_failure"] += 1
        c["truncated"] += bool(x["response"].get("truncated"))
        c["request_failure"] += bool(x.get("request_failure"))
        for field in ("prompt_tokens", "completion_tokens", "total_tokens", "elapsed_seconds"):
            c[field] += x["response"].get(field) or 0
        status[(family, bool(x["response"].get("truncated")))][score] += 1
        if x["key"] in direct_keys:
            recurrence[(family, condition)][review["records"][x["key"]]["label"]] += 1
    if any(len(values) != 14 for values in problem_rows.values()):
        raise ValueError("Matched seed/condition responses missing")
    pairs = {group: {name: paired_stats(problem_rows, families, a, b) for name, a, b in COMPARISONS}
             for group, families in GROUPS.items()}
    summary = {"scope": "Frozen Phase 5, Qwen3.5-2B Q4_K_M, 420 cached responses",
               "review_sha256": hashlib.sha256((run / "direct_recurrence_review_v2.json").read_bytes()).hexdigest(),
               "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_seed": BOOTSTRAP_SEED,
               "paired": pairs,
               "problem_level_passes": {id_: {condition: sum(values[(condition,seed)] for seed in SEEDS)
                                              for condition in CONDITIONS}
                                        for (family,id_), values in sorted(problem_rows.items())},
               "by_family_condition": {f"{family}/{condition}": dict(counts[(family, condition)]) for family in FAMILIES for condition in CONDITIONS},
               "recurrence": {f"{family}/{condition}": dict(recurrence[(family, condition)]) for family in FAMILIES for condition in CONDITIONS},
               "truncation_accuracy": {f"{family}/{truncated}": dict(status[(family, truncated)]) for family in FAMILIES for truncated in (False, True)}}
    report = render(summary, approved, review)
    return summary, report


def pct(numerator: int | float, denominator: int | float) -> str:
    return f"{100 * numerator / denominator:.1f}%" if denominator else "n/a"


def signed_pp(x: float) -> str:
    return f"{100 * x:+.1f}"


def render(summary: dict, approved: dict, review: dict) -> str:
    counts = summary["by_family_condition"]
    recurrence = summary["recurrence"]
    lines = ["# Phase 5 final research analysis", "",
             "**Scope.** Thirty frozen evaluation problems in three selected families, seven memory conditions, two matched seeds, and 420 cached Qwen3.5-2B Q4_K_M requests. No new inference was used. Accuracy is binary PASS/FAIL; a FAIL from truncation is not automatically a mathematical mistake.", "",
             "**Review.** An AI-assisted trace review labels all 280 trials on the 20 directly analogous problems. This is not human verification. Every confirmed recurrence and self-correction is linked to an exact raw reasoning excerpt in `direct_recurrence_review_v2.json`. Explicitly rejecting a wrong approach is not recurrence. Insufficient evidence remains a separate outcome.", "",
             "## Accuracy and truncation", "",
             "Each family-condition row has 20 seed trials from 10 independent problems.", "",
             "| Family | Condition | PASS | FAIL | PASS rate | Truncated | Wrong final | Truncated without correct final | Parse failure |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for family in FAMILIES:
        for condition in CONDITIONS:
            c = counts[f"{family}/{condition}"]
            lines.append(f"| {family} | {condition} | {c.get('PASS',0)} | {c.get('FAIL',0)} | {pct(c.get('PASS',0),20)} | {c.get('truncated',0)} | {c.get('incorrect_mathematical_answer',0)} | {c.get('truncated_without_correct_final_answer',0)} | {c.get('extraction_or_parsing_failure',0)} |")
    lines += ["", "### Aggregate and floor-effect sensitivity", "",
              "The rate-plus-combinatorics cohort removes conditional probability's 0/140 floor. It retains 20 independent problems, with two matched seeds each.", "",
              "| Condition | All families PASS/60 | Rate + combinatorics PASS/40 | Rate PASS/20 | Combinatorics PASS/20 |",
              "|---|---:|---:|---:|---:|"]
    for condition in CONDITIONS:
        values = [counts[f"{family}/{condition}"].get("PASS",0) for family in FAMILIES]
        lines.append(f"| {condition} | {sum(values)}/60 ({pct(sum(values),60)}) | {sum(values[1:])}/40 ({pct(sum(values[1:]),40)}) | {values[1]}/20 | {values[2]}/20 |")
    lines += ["", "## Directly analogous conceptual-error recurrence", "",
              "Counts are seed trials. The direct subset has 10 conditional-probability, 4 rate, and 6 combinatorics problems. Unknowns are not included in either the recurrence or nonrecurrence count; observed recurrence counts are lower bounds.", "",
              "| Family | Condition | Direct trials | No recurrence | Repeated then corrected | Repeated uncorrected | Insufficient evidence |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for family in FAMILIES:
        for condition in CONDITIONS:
            c = recurrence[f"{family}/{condition}"]
            trials = 20 if family == "conditional_probability" else 8 if family == "rate_problems" else 12
            lines.append(f"| {family} | {condition} | {trials} | {c.get('not_repeated',0)} | {c.get('repeated_then_corrected',0)} | {c.get('repeated_uncorrected',0)} | {c.get('insufficient_evidence',0)} |")
    totals = Counter(item["label"] for item in review["records"].values())
    lines += ["", f"Across 280 reviewed trials: {totals['not_repeated']} no recurrence, {totals['repeated_then_corrected']} repeated then corrected, {totals['repeated_uncorrected']} uncorrected recurrence, and {totals['insufficient_evidence']} insufficient evidence. The large unresolved share prevents a reliable treatment-effect estimate for recurrence.", "",
              "### Representative verbatim trace evidence", "",
              "- **Bayes, uncorrected:** `conditional_probability_23__full_correction_only__seed_42` applies `Expected Positives from A:** $1600 \\times \\frac{5}{6}` to all A residents. The verified count must include both disease states: `320(5/6)+1280(1/15)=352`.",
              "- **Bayes, corrected:** `conditional_probability_21__compressed_conceptual__seed_42` first says `$P(T+|A) = 3/4$ (Positive given condition in A).`, then computes `$P(T^+|A) = \\frac{3}{4} \\cdot \\frac{1}{6} + \\frac{1}{13} \\cdot \\frac{5}{6} = \\frac{1}{8} + \\frac{5}{78} = \\frac{118}{624} = \\frac{59}{312}$.`",
              "- **Rate, uncorrected:** `rate_problems_24__compressed_conceptual__seed_42` concludes `The total time from the start until the job is complete is $231/65$ hours.` That is phase two only; total elapsed time is `3+231/65=426/65` hours.",
              "- **Explicit rejection, not recurrence:** `conditional_probability_23__compressed_correction_only__seed_43` writes `(Given the condition... wait, no.` and changes to disease-conditioned reasoning. The rejected candidate is not counted as applied error.", ""]
    lines += ["## Paired accuracy comparisons", "",
              "For each independent problem, the outcome is its mean PASS score over the two matched seeds. Differences below are A minus B in percentage points. The 95% percentile bootstrap resamples problems within family (20,000 draws; seed 20261201), keeping both seeds and all conditions together. The exact two-sided sign test counts problems favoring A or B and ignores ties. These are exploratory unadjusted analyses.", ""]
    for group in ("All three families", "Rate + combinatorics sensitivity", "Rate only", "Combinatorics only"):
        lines += [f"### {group}", "", "| A minus B | Difference (pp) | 95% bootstrap CI (pp) | Problems A/B/tied | Sign-test p |",
                  "|---|---:|---:|---:|---:|"]
        selected = COMPARISONS if group in ("All three families", "Rate + combinatorics sensitivity") else COMPARISONS[:3]
        for name, _, _ in selected:
            s = summary["paired"][group][name]
            lines.append(f"| {name} | {signed_pp(s['difference'])} | [{signed_pp(s['ci_low'])}, {signed_pp(s['ci_high'])}] | {s['a_better']}/{s['b_better']}/{s['tie']} | {s['sign_test_p_two_sided']:.4f} |")
        lines.append("")
    lines += ["### Independent problem-level primary comparisons", "",
              "Each entry is the number of PASS outcomes across the two matched seeds (0, 1, or 2). Deltas are compressed minus full for each policy and compressed error-aware minus compressed correction-only, in PASS outcomes per problem.", "",
              "| Family | Problem | Full correction | Compressed correction | Compression delta | Full error-aware | Compressed error-aware | Compression delta | Added-error delta (compressed) |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for family in FAMILIES:
        for number in range(21,31):
            id_ = f"{family}_{number:02d}"
            p = summary["problem_level_passes"][id_]
            fc, cc = p["full_correction_only"], p["compressed_correction_only"]
            fe, ce = p["full_error_aware"], p["compressed_error_aware"]
            lines.append(f"| {family} | {id_} | {fc} | {cc} | {cc-fc:+d} | {fe} | {ce} | {ce-fe:+d} | {ce-cc:+d} |")
    lines += ["", "### Feedback specificity", "",
              "The four compressed feedback levels provide progressively more corrective information; outcomes below retain the frozen treatment texts. Level 1 identifies the previous error, Level 2 gives conceptual guidance, and Level 3 supplies an explicit correct method. This ordering describes information content, not an assumed monotonic performance effect.", "",
              "| Level | Condition | All families PASS/60 | Rate + combinatorics PASS/40 |",
              "|---|---|---:|---:|"]
    for level, condition in ((0,"no_memory"),(1,"compressed_error_only"),(2,"compressed_conceptual"),(3,"compressed_correction_only")):
        values = [counts[f"{family}/{condition}"].get("PASS",0) for family in FAMILIES]
        lines.append(f"| {level} | {condition} | {sum(values)}/60 | {sum(values[1:])}/40 |")
    lines.append("")
    lines += ["## Prompt, generation, and inference cost", "",
              "Actual server-reported counts. Generated tokens include reasoning and final output; their separate counts were unavailable. Seconds are summed per-request inference durations, so overlapping worker time is counted twice.", "",
              "| Family | Condition | Prompt tokens | Generated tokens | Total tokens | Mean generated/request | Summed seconds | Mean seconds/request |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for family in FAMILIES:
        for condition in CONDITIONS:
            c = counts[f"{family}/{condition}"]
            lines.append(f"| {family} | {condition} | {int(c.get('prompt_tokens',0))} | {int(c.get('completion_tokens',0))} | {int(c.get('total_tokens',0))} | {c.get('completion_tokens',0)/20:.1f} | {c.get('elapsed_seconds',0):.1f} | {c.get('elapsed_seconds',0)/20:.1f} |")
    lines += ["", "### Memory compression", "", "Actual evaluation-tokenizer lengths. The full memory is the corresponding source; compressed texts are manually curated derivatives, without padding.", "",
              "| Family | Policy | Full tokens | Compressed tokens | Tokens saved | Reduction |",
              "|---|---|---:|---:|---:|---:|"]
    for family in FAMILIES:
        tokens = approved["family_memories"][family]["token_counts"]
        for policy in ("correction_only", "error_aware"):
            full, compressed = tokens["full_"+policy], tokens["compressed_"+policy]
            lines.append(f"| {family} | {policy} | {full} | {compressed} | {full-compressed} | {pct(full-compressed,full)} |")
    lines += ["", "## Truncation and final-answer accuracy", "",
              "Truncation is a length-limit status, not proof of mathematical error. A truncated response may still contain a correct final answer. The association is descriptive because output length, condition, problem difficulty, and accuracy are jointly affected by model behavior.", "",
              "| Family | Truncated? | PASS | FAIL | PASS rate |",
              "|---|---|---:|---:|---:|"]
    for family in FAMILIES:
        for truncated in (False, True):
            c = summary["truncation_accuracy"][f"{family}/{truncated}"]
            total = c.get("PASS",0)+c.get("FAIL",0)
            lines.append(f"| {family} | {'yes' if truncated else 'no'} | {c.get('PASS',0)} | {c.get('FAIL',0)} | {pct(c.get('PASS',0),total)} |")
    non = Counter(); trunc = Counter()
    for family in FAMILIES:
        non.update(summary["truncation_accuracy"][f"{family}/False"])
        trunc.update(summary["truncation_accuracy"][f"{family}/True"])
    lines.append(f"| **All families** | **no** | **{non['PASS']}** | **{non['FAIL']}** | **{pct(non['PASS'],non['PASS']+non['FAIL'])}** |")
    lines.append(f"| **All families** | **yes** | **{trunc['PASS']}** | **{trunc['FAIL']}** | **{pct(trunc['PASS'],trunc['PASS']+trunc['FAIL'])}** |")
    lines += ["", "## Interpretation and limitations", "",
              "The compressed correction-only condition has more PASS trials than compressed error-aware in the frozen pilot. The paired problem-level interval and sign test above determine how much this descriptive difference supports; no confirmatory claim or family-general causal effect follows from this selected sample. Full error-aware performs differently from full correction-only, while compression changes both information quantity and prompt length. Feedback specificity contrasts are likewise exploratory.", "",
              "Conditional probability has zero PASS outcomes in all seven conditions. Its repeated lengthy reasoning and frequent truncation create a floor effect, so the rate-plus-combinatorics analysis is essential but was defined after observing this floor and must be labeled sensitivity analysis. There are only 30 independent problems overall and 20 in that sensitivity cohort. Two seeds are repeat trials of each problem, not 60 or 40 independent problems. The three mathematical families were selected using calibration evidence and do not represent mathematics broadly.", "",
              "Compression was manually curated from calibration traces, not learned. Full and compressed policies differ in length and sometimes in presentation; matched correction-only and error-aware memories share a correct-information base, but actual memory lengths are unequal. The model sometimes spends tokens discussing or questioning the full memory itself. No direct KV-cache or GPU-memory measurement was made. Inference timings can vary with server load and two-worker scheduling.", "",
              "The requested 2,048-token thinking budget was sent, but actual enforcement was not verified by the server. Reasoning and final-answer token counts were not separately exposed. Recurrence review is AI-assisted, lacks human confirmation, and retains 155 insufficient-evidence cases. Truncated reasoning can hide a later correction; absent an explicit wrong application, it was not counted as recurrence. The frozen 4,096-token generation limit was not changed during this analysis. Bootstrap intervals and sign-test p-values are exploratory, unadjusted for multiple comparisons, and conditional on these particular problems and memories.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    summary, report = build(args.run)
    for name, content in (("final_analysis_metrics_v2.json", json.dumps(summary,indent=2)+"\n"),
                          ("final_phase5_report_v2.md", report)):
        path = args.run / name
        if path.exists() and path.read_text(encoding="utf-8") != content: raise ValueError(f"Existing artifact differs: {path}")
        if not path.exists(): path.write_text(content,encoding="utf-8")
        print(path)


if __name__ == "__main__": main()
