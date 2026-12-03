"""Export full observed reasoning and final text for representative trials."""
import json

from .build_dataset import HERE

EXAMPLES = [
    ("Successful transfer with correction-only memory", "unequal_base_bayes_05__correction_only__seed_43"),
    ("Repeated mistake subsequently corrected", "unequal_base_bayes_09__error_aware__seed_43"),
    ("Explicit rejection without recurrence", "unequal_base_bayes_10__error_aware__seed_42"),
    ("Repeated mistake left uncorrected and wrong final answer", "unequal_base_bayes_10__error_aware__seed_43"),
    ("New double-weighting mistake with unresolved final answer", "unequal_base_bayes_06__error_aware__seed_42"),
]


def main() -> None:
    audit = json.loads((HERE / "recurrence_audit.json").read_text(encoding="utf-8"))["trials"]
    lines = ["# Representative complete observed transfer traces", "", "Each section contains the full saved `reasoning_content` and `final_content` for that request. A truncated response ends where generation stopped; it does not establish what the model would have concluded with more tokens.", ""]
    for title, key in EXAMPLES:
        saved = json.loads((HERE / "evaluation_responses" / f"{key}.json").read_text(encoding="utf-8"))
        reviewed = audit[key]
        response = saved["response"]
        lines += [f"## {title}", "", f"Trial: `{key}`. Reference: `{reviewed['reference_answer']}`. Audited final: `{reviewed['final_answer_status']}`. Recurrence: `{reviewed['recurrence']}`. Truncated: `{reviewed['truncated']}`.", "", "### Full reasoning content", "", "```text", response.get("reasoning_content") or "", "```", "", "### Full final content", "", "```text", response.get("final_content") or "", "```", ""]
    (HERE / "representative_traces.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported {len(EXAMPLES)} complete observed traces")


if __name__ == "__main__":
    main()
