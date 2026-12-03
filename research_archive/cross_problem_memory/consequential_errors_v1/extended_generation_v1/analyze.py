"""Produce paired original-versus-extended results from audited responses."""
import collections
import json

from cross_problem_memory.run_calibration import atomic_json
from .run import HERE, PARENT

CONDITIONS = ("no_memory", "correction_only", "error_aware")
SHORT = {"correct": "OK", "incorrect": "WRONG", "unknown": "?"}
REC = {"repeated_uncorrected": "U", "repeated_then_corrected": "C", "not_repeated": "N", "unknown": "?"}


def summarize(audit: dict) -> dict:
    result = {}
    for condition in CONDITIONS:
        rows = [r for r in audit.values() if r["condition"] == condition]
        result[condition] = {
            "final_answers": dict(collections.Counter(r["final_answer_status"] for r in rows)),
            "recurrence": dict(collections.Counter(r["recurrence"] for r in rows)),
            "wrong_due_to_original_mistake": sum(r["wrong_final_cause"] == "original_misconception" for r in rows),
            "truncated": sum(r["truncated"] for r in rows),
            "input_tokens": sum(r["input_tokens"] for r in rows),
            "generated_tokens": sum(r["generated_tokens"] for r in rows),
            "memory_tokens_per_request": rows[0]["memory_tokens"],
            "memory_tokens_total": sum(r["memory_tokens"] for r in rows),
            "total_tokens": sum(r["total_tokens"] for r in rows),
            "request_failures": 0,
        }
        assert len(rows) == 12
        assert result[condition]["total_tokens"] == result[condition]["input_tokens"] + result[condition]["generated_tokens"]
    return result


def code(row: dict) -> str:
    return SHORT[row["final_answer_status"]] + "/" + REC[row["recurrence"]]


def main() -> None:
    old = json.loads((PARENT / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
    new = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
    if set(old) != set(new) or len(new) != 36:
        raise SystemExit("Original and extended trial keys differ")
    summaries = {"4096": summarize(old), "8192": summarize(new)}
    problems = {}
    for number in range(5, 11):
        problem = f"unequal_base_bayes_{number:02d}"
        problems[problem] = {}
        for condition in CONDITIONS:
            pairs = {}
            for budget, audit in (("4096", old), ("8192", new)):
                rows = [audit[f"{problem}__{condition}__seed_{seed}"] for seed in (42, 43)]
                pairs[budget] = {"seed_42": code(rows[0]), "seed_43": code(rows[1]),
                                 "confirmed_correct": sum(r["final_answer_status"] == "correct" for r in rows),
                                 "confirmed_incorrect": sum(r["final_answer_status"] == "incorrect" for r in rows),
                                 "unknown": sum(r["final_answer_status"] == "unknown" for r in rows),
                                 "uncorrected": sum(r["recurrence"] == "repeated_uncorrected" for r in rows),
                                 "corrected": sum(r["recurrence"] == "repeated_then_corrected" for r in rows),
                                 "truncated": sum(r["truncated"] for r in rows),
                                 "generated_tokens": sum(r["generated_tokens"] for r in rows),
                                 "total_tokens": sum(r["total_tokens"] for r in rows)}
            problems[problem][condition] = pairs
    runtime = json.loads((HERE / "runtime_progress.json").read_text(encoding="utf-8"))
    settings = json.loads((HERE / "settings_audit.json").read_text(encoding="utf-8"))
    atomic_json(HERE / "results.json", {"version": 1, "unit": "six independent problems; seeds are paired within problems",
                "conditions": summaries, "problems": problems, "runtime": runtime,
                "settings_audit_summary": {k: settings[k] for k in ("verified_requests", "thinking_tokens_at_2048", "max_observed_thinking_tokens")}})

    lines = ["# Extended-generation Bayes transfer: poster summary", "",
             "**Design.** Same six frozen questions, three fixed memories/conditions, seeds 42 and 43, Qwen3.5-2B-Q4_K_M, temperature 0.6, and requested thinking budget 2048. Only request `max_tokens` changed from 4096 to 8192. Thirty-six new requests; two 16,384-token server slots. The independent unit is the problem (n=6), with two seed repeats.", "",
             "**Execution.** All 36 requests completed without failure in %.1f seconds (%.1f minutes; %.2f requests/minute; %.1f generated tokens/second). After the first matched group: 3 requests in 58.0 seconds; after two: 6 in 102.6 seconds. All responses were cached atomically. The observed reasoning-token cap was <=2048 in all 36 responses, with %d exactly at 2048; the server does not expose a separate applied-budget field." %
             (runtime["elapsed_seconds"], runtime["elapsed_seconds"] / 60, runtime["requests_per_minute"],
              sum(v["generated_tokens"] for v in summaries["8192"].values()) / runtime["elapsed_seconds"], settings["thinking_tokens_at_2048"]), "",
             "## Results by condition", "",
             "| Budget | Condition | Correct | Wrong | Unknown | Uncorrected recurrence | Repeated then corrected | Truncated | Input tokens | Generated tokens | Total tokens |",
             "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for budget in ("4096", "8192"):
        for condition in CONDITIONS:
            s = summaries[budget][condition]
            f, r = s["final_answers"], s["recurrence"]
            lines.append(f"| {budget} | {condition.replace('_', ' ')} | {f.get('correct',0)} | {f.get('incorrect',0)} | {f.get('unknown',0)} | {r.get('repeated_uncorrected',0)} | {r.get('repeated_then_corrected',0)} | {s['truncated']} | {s['input_tokens']:,} | {s['generated_tokens']:,} | {s['total_tokens']:,} |")
    lines.extend(["", "At 8192 tokens, all 3 confirmed wrong no-memory answers and all 4 confirmed wrong error-aware answers follow the calibrated mistake. Correction-only has no confirmed wrong final answer. Memory tokens/request: 0, 77, and 124, respectively; they are already included in input tokens.", "",
                  "## Paired results by independent problem", "",
                  "`OK`, `WRONG`, `?` = audited final answer; `U` = repeated uncorrected, `C` = repeated then corrected, `N` = not repeated. Each cell lists seed 42 / seed 43. Token columns sum both seeds. Full response-level audit is in `recurrence_audit.json`.", "",
                  "| Problem | Condition | 4096 final/recurrence | 8192 final/recurrence | 4096 generated | 8192 generated | 4096 truncated | 8192 truncated |",
                  "|---|---|---|---|---:|---:|---:|---:|"])
    for problem, values in problems.items():
        for condition in CONDITIONS:
            a, b = values[condition]["4096"], values[condition]["8192"]
            lines.append(f"| {problem[-2:]} | {condition.replace('_',' ')} | {a['seed_42']} / {a['seed_43']} | {b['seed_42']} / {b['seed_43']} | {a['generated_tokens']:,} | {b['generated_tokens']:,} | {a['truncated']} | {b['truncated']} |")
    lines.extend(["", "## Interpretation", "",
                  "The longer limit did **not** remove the answer ceiling: truncation increased from 19/36 to 22/36, while generated tokens rose from 128,406 to 223,010. Correction-only retained an advantage over error-aware in confirmed correct answers (6 versus 4; original 9 versus 5) and uncorrected target recurrences (3 versus 5; original 2 versus 3). Error-aware used 13,959 fewer total tokens than correction-only at 8192 because correction-only hit the cap more often; at 4096 it used 2,094 more. The six-problem comparison is mixed: error-aware was better on problem 06, worse on 05, 07, 08, and 10, and tied in confirmed correct answers on 09. The net uncorrected-recurrence difference comes from +1 for error-aware on each of 07–09 and -1 on 10. Removing any single problem leaves an uncorrected-recurrence excess of 1 to 3 for error-aware, but unknown final answers (6 correction-only, 4 error-aware) prevent a definitive accuracy ranking. Seed repeats are paired observations, and the two budgets are repeated experiments on the same problems, not independent samples.", "",
                  "A notable new error is the model's rejection of its own correct positive-count calculation in 08/error-aware/42; it repeatedly boxed 8/9 from the calibrated A=s, B=f substitution. The 08/correction-only/42 trace instead repeatedly recovered 11/21 but was cut off after beginning its final explanation. Complete reasoning and final text for every trial are saved in `evaluation_responses/`. The manual audit counts an incorrect approach only when actually applied; an explicitly rejected formula is not recurrence.", "",
                  "**Limits.** One narrow Bayes problem family, six parameterized questions, one trace reviewer, and many truncated answers. A larger server context was required to fit 8192 generated tokens, which may affect exact sampling paths despite identical request settings otherwise. The 2048-token thinking cap is supported by observed tokenizer counts, not by an applied-setting echo. These are descriptive pilot results, not a general effect estimate.", ""])
    (HERE / "poster_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("Wrote results.json and poster_report.md")


if __name__ == "__main__":
    main()
