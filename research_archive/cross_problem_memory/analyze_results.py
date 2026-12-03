"""Aggregate transfer metrics using independently reviewed recurrence labels."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from statistics import mean

from .run_calibration import HERE, atomic_json

LABELS = {"repeated", "repeated_then_corrected", "not_repeated", "unknown"}
CONDITIONS = ("no_memory", "correction_only", "error_aware")


def main() -> None:
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "evaluation_responses").glob("*.json"))]
    protocol = json.loads((HERE / "evaluation_protocol.json").read_text(encoding="utf-8"))
    audit = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))
    labels = audit["labels"]
    if len(records) != protocol["planned_requests"] or set(labels) != {r["key"] for r in records}:
        raise SystemExit("Responses and independent recurrence audit do not cover the same trials")
    if any(entry["classification"] not in LABELS or not entry.get("evidence") for entry in labels.values()):
        raise SystemExit("Every recurrence classification requires a permitted label and evidence")
    groups = defaultdict(list)
    for row in records:
        groups[(row["family"], row["id"], row["condition"])].append(row)
    table = []
    for (family, problem, condition), trials in sorted(groups.items()):
        assert len(trials) == 2 and {r["seed"] for r in trials} == {42, 43}
        correctness = Counter(r.get("answer_evaluation", {}).get("correctness", "unknown") for r in trials)
        recurrence = Counter(labels[r["key"]]["classification"] for r in trials)
        responses = [r.get("response", {}) for r in trials]
        def avg(field):
            values = [v[field] for v in responses if isinstance(v.get(field), int)]
            return mean(values) if values else None
        table.append({"family": family, "problem_id": problem, "condition": condition,
                      "correct": correctness["correct"], "incorrect": correctness["incorrect"],
                      "unknown_answer": correctness["unknown"],
                      "repeated": recurrence["repeated"], "repeated_then_corrected": recurrence["repeated_then_corrected"],
                      "not_repeated": recurrence["not_repeated"], "unknown_recurrence": recurrence["unknown"],
                      "request_failures": sum("request_failure" in r for r in trials),
                      "truncated": sum(bool(v.get("truncated")) for v in responses),
                      "mean_input_tokens": avg("prompt_tokens"), "mean_generated_tokens": avg("completion_tokens"),
                      "mean_total_tokens": avg("total_tokens"), "memory_tokens": trials[0]["memory_tokens"]})
    totals = []
    for family in protocol["families"]:
        for condition in CONDITIONS:
            subset = [x for x in table if x["family"] == family and x["condition"] == condition]
            totals.append({"family": family, "condition": condition, "problems": len(subset), "seeds_per_problem": 2,
                           **{field: sum(x[field] for x in subset) for field in
                              ("correct", "incorrect", "unknown_answer", "repeated", "repeated_then_corrected",
                               "not_repeated", "unknown_recurrence", "request_failures", "truncated")},
                           "mean_input_tokens": mean(x["mean_input_tokens"] for x in subset),
                           "mean_generated_tokens": mean(x["mean_generated_tokens"] for x in subset),
                           "mean_total_tokens": mean(x["mean_total_tokens"] for x in subset),
                           "memory_tokens": subset[0]["memory_tokens"]})
    result = {"protocol": protocol, "per_problem": table, "family_condition_totals": totals,
              "interpretation_unit": "problem; two seeds are repeated measurements, not independent problems",
              "audit_method": audit.get("method")}
    atomic_json(HERE / "results.json", result)
    lines = ["# Transfer pilot results", "", "Two selected families, three frozen evaluation problems per family, three conditions, and seeds 42 and 43. Recurrence was manually audited in `recurrence_audit.json`; counts below are over six requests per family and condition, with **three independent problems**.", "",
             "| Family | Condition | Correct | Incorrect | Unknown answer | Repeated | Repeated then corrected | No repeat | Unknown recurrence | Mean input | Mean generated | Mean total | Memory | Truncated | Failures |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for x in totals:
        lines.append("| " + " | ".join(str(round(x[k], 1) if isinstance(x[k], float) else x[k]) for k in
            ("family", "condition", "correct", "incorrect", "unknown_answer", "repeated", "repeated_then_corrected", "not_repeated", "unknown_recurrence", "mean_input_tokens", "mean_generated_tokens", "mean_total_tokens", "memory_tokens", "truncated", "request_failures")) + " |")
    lines.extend(["", "## Each evaluation problem", "",
                  "The following entries aggregate the two seeds for each problem. Complete trial-level reasoning is in `evaluation_responses/`.", "",
                  "| Family | Problem | Condition | Correct / 2 | Recurrence labels | Input | Generated | Total |",
                  "|---|---|---|---:|---|---:|---:|---:|"])
    for x in table:
        labels_text = f"repeat {x['repeated']}, corrected {x['repeated_then_corrected']}, absent {x['not_repeated']}, unknown {x['unknown_recurrence']}"
        lines.append(f"| {x['family']} | {x['problem_id']} | {x['condition']} | {x['correct']} | {labels_text} | {x['mean_input_tokens']:.1f} | {x['mean_generated_tokens']:.1f} | {x['mean_total_tokens']:.1f} |")
    by_fc = {(x["family"], x["condition"]): x for x in totals}
    speed_c = by_fc[("relative_speed", "correction_only")]
    speed_e = by_fc[("relative_speed", "error_aware")]
    mod_c = by_fc[("modular_power", "correction_only")]
    mod_e = by_fc[("modular_power", "error_aware")]
    recur = lambda x: x["repeated"] + x["repeated_then_corrected"]
    lines.extend(["", "## Interpretation", "",
                  f"Counting both forms of repetition, error-aware memory shows {recur(speed_e)}/6 recurrence observations on relative-speed questions versus {recur(speed_c)}/6 with correction-only memory. In modular arithmetic, error-aware has {recur(mod_e)}/5 classifiable observations versus {recur(mod_c)}/6 with correction-only memory; its sixth response is incomplete.", "",
                  f"There is no final-answer accuracy improvement: every classifiable answer is correct. Error-aware memory adds about {speed_e['mean_total_tokens']-speed_c['mean_total_tokens']:.0f} total tokens per relative-speed request and {mod_e['mean_total_tokens']-mod_c['mean_total_tokens']:.0f} per modular request compared with correction-only memory. The modular source error concerns the *least* period; reduction modulo 16 remains valid, limiting the accuracy test.", "",
                  "The recurrence counts suggest a possible reduction on these selected cases, but three independent problems per family cannot establish a general effect. The coordinate-placement label includes transient wrong assertions later corrected; excluding those would change the result. Repeated seeds are not independent problems, and no significance claim is made.", ""])
    (HERE / "results_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("Wrote results.json and results_report.md")


if __name__ == "__main__":
    main()
