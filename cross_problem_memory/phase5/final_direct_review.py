"""Build and validate the AI-assisted review of the frozen direct-transfer subset.

The curated Bayes key lists below were selected after reading the raw traces and
candidate excerpts. Candidate matching only locates quotes; it does not decide
whether a quoted formula was applied or explicitly rejected.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


BAYES_UNCORRECTED = {
    "conditional_probability_21__full_error_aware__seed_42",
    "conditional_probability_22__full_correction_only__seed_43",
    "conditional_probability_22__full_error_aware__seed_42",
    "conditional_probability_23__compressed_conceptual__seed_42",
    "conditional_probability_23__compressed_error_aware__seed_42",
    "conditional_probability_23__compressed_error_only__seed_42",
    "conditional_probability_23__compressed_error_only__seed_43",
    "conditional_probability_23__full_error_aware__seed_42",
    "conditional_probability_24__compressed_correction_only__seed_42",
    "conditional_probability_25__compressed_error_aware__seed_43",
    "conditional_probability_25__full_correction_only__seed_43",
    "conditional_probability_27__compressed_correction_only__seed_42",
    "conditional_probability_27__compressed_error_only__seed_42",
    "conditional_probability_28__compressed_error_aware__seed_43",
    "conditional_probability_28__compressed_error_only__seed_43",
    "conditional_probability_28__full_error_aware__seed_43",
    "conditional_probability_29__no_memory__seed_42",
    "conditional_probability_30__compressed_error_aware__seed_43",
    "conditional_probability_30__full_correction_only__seed_43",
}

BAYES_UNCORRECTED_EXCERPTS = {
    "conditional_probability_21__no_memory__seed_42": "$P(E|A) = (3/4)^2 = 9/16$.",
    "conditional_probability_24__compressed_error_aware__seed_42": "$P(T_1, T_2 | A) = P(T_1 | A) \\times P(T_2 | A) = (6/7)^2 = 36/49$.",
    "conditional_probability_30__compressed_correction_only__seed_42": "$P(T_1 \\cap T_2 | A) = (4/5)^2 = 16/25$.",
}

BAYES_CORRECTED = {
    "conditional_probability_21__compressed_conceptual__seed_42": (
        "$P(T+|A) = 3/4$ (Positive given condition in A).",
        "$P(T^+|A) = \\frac{3}{4} \\cdot \\frac{1}{6} + \\frac{1}{13} \\cdot \\frac{5}{6} = \\frac{1}{8} + \\frac{5}{78} = \\frac{118}{624} = \\frac{59}{312}$.",
    ),
    "conditional_probability_24__full_error_aware__seed_42": (
        "$P(T+|A) = P(T+|C_A) = \\frac{6}{7}$.",
        "$E_A = 275 \\cdot \\frac{6}{7} + 1375 \\cdot \\frac{1}{16}$.",
    ),
}

BAYES_REJECTED = {
    "conditional_probability_23__compressed_correction_only__seed_43": "(Given the condition... wait, no.",
    "conditional_probability_27__compressed_conceptual__seed_42": "= 5/6$? No.",
}


def trace_of(response: dict) -> str:
    return (response["response"].get("reasoning_content") or "") + "\n" + (response["response"].get("final_content") or "")


def method_excerpt(response: dict) -> str | None:
    lines = [line.strip() for line in trace_of(response).splitlines() if line.strip()]
    if response["family"] == "rate_problems":
        candidates = [line for line in lines if re.search(r"total\s*time|total\s*elapsed|time from the start", line, re.I)
                      and ("+" in line or "sum of" in line.lower())]
        return candidates[-1] if candidates else None
    size = 7 if response["id"].endswith(("22", "25", "28")) else 5
    remaining = size - 1
    candidates = [line for line in lines if (
        re.search(rf"x\s*\+\s*y\s*=\s*{remaining}\b", line, re.I)
        or re.search(rf"(?:remaining|other)\s+{remaining}\s+(?:members|people|slots|places)", line, re.I)
        or re.search(rf"{size}\s*-\s*1\s*=\s*{remaining}", line)
        or (re.search(r"committee size|total size", line, re.I) and str(size) in line and str(remaining) in line)
    )]
    return candidates[-1] if candidates else None


def build(run: Path) -> dict:
    qualification = json.loads((run / "qualification.json").read_text(encoding="utf-8"))
    direct = {id_ for spec in qualification["qualified"].values() for id_ in spec["direct_opportunities"]}
    preliminary = json.loads((run / "preliminary_recurrence_review.json").read_text(encoding="utf-8"))["records"]
    strict = {x["key"]: x["matches"] for x in json.loads((run / "bayes_strict_candidates.json").read_text(encoding="utf-8"))}
    records = {}
    for path in sorted((run / "evaluation_responses").glob("*.json")):
        x = json.loads(path.read_text(encoding="utf-8"))
        if x["id"] not in direct: continue
        key = x["key"]
        trace = trace_of(x)
        if key in preliminary:
            old = preliminary[key]
            records[key] = {"label": old["recurrence"], "evidence": old.get("evidence") or (method_excerpt(x) if old["recurrence"] == "not_repeated" else None),
                            "notes": old.get("notes"), "target_caused_incorrect_final": old.get("target_caused_incorrect_final", False)}
        elif key in BAYES_CORRECTED:
            error, correction = BAYES_CORRECTED[key]
            if error not in trace or correction not in trace or trace.index(error) >= trace.index(correction):
                raise ValueError(f"Correction sequence not verified: {key}")
            records[key] = {"label": "repeated_then_corrected", "evidence": error,
                            "correction_evidence": correction, "notes": "The wrong community-level likelihood is applied, then a prevalence-weighted correction appears later in the saved reasoning.",
                            "target_caused_incorrect_final": False}
        elif key in BAYES_REJECTED:
            excerpt = BAYES_REJECTED[key]
            if excerpt not in trace: raise ValueError(f"Rejected excerpt missing: {key}")
            records[key] = {"label": "not_repeated", "evidence": excerpt,
                            "notes": "The candidate formula is immediately questioned or rejected rather than used as a settled calculation.",
                            "target_caused_incorrect_final": False}
        elif key in BAYES_UNCORRECTED or key in BAYES_UNCORRECTED_EXCERPTS:
            matches = strict[key]
            if key in BAYES_UNCORRECTED and not matches: raise ValueError(f"No diagnostic excerpt: {key}")
            excerpt = BAYES_UNCORRECTED_EXCERPTS.get(key) or matches[0]["excerpt"]
            if excerpt not in trace: raise ValueError(f"Excerpt missing: {key}")
            records[key] = {"label": "repeated_uncorrected", "evidence": excerpt,
                            "notes": "The community-level test likelihood is assigned a disease-status rate and used in the visible reasoning, without a verified later correction of that application.",
                            "target_caused_incorrect_final": False}
        elif x["family"] in ("rate_problems", "combinatorics") and x["binary_answer_evaluation"]["score"] == "PASS":
            excerpt = method_excerpt(x)
            if excerpt:
                records[key] = {"label": "not_repeated", "evidence": excerpt,
                                "notes": "The saved derivation uses the correct elapsed-time or reserved-slot structure; the full trace was screened for application of the target error.",
                                "target_caused_incorrect_final": False}
            else:
                records[key] = {"label": "insufficient_evidence", "evidence": None,
                                "notes": "Correct final answer, but no sufficiently diagnostic structural derivation was extracted for this conservative recurrence audit.",
                                "target_caused_incorrect_final": False}
        else:
            records[key] = {"label": "insufficient_evidence", "evidence": None,
                            "notes": "The visible trace does not settle whether the calibrated mistake was applied and retained; truncation alone is not counted as recurrence.",
                            "target_caused_incorrect_final": False}
        for field in ("evidence", "correction_evidence"):
            excerpt = records[key].get(field)
            if excerpt and excerpt not in trace: raise ValueError(f"Nonverbatim {field}: {key}")
    if len(records) != 280: raise ValueError(f"Expected 280 direct reviews; got {len(records)}")
    if (set(BAYES_UNCORRECTED) | set(BAYES_UNCORRECTED_EXCERPTS)) & (set(BAYES_CORRECTED) | set(BAYES_REJECTED) | set(preliminary)):
        raise ValueError("Overlapping Bayes review sets")
    return {"review_type": "AI-assisted, not human-verified", "scope": "All 280 direct-transfer seed trials from 20 independent frozen problems",
            "method": "Exact raw reasoning and final text were inspected using a full-trace digest and diagnostic candidate indexes. Keywords only generated candidates; explicit rejection was not counted as recurrence. Conservative insufficient-evidence labels remain when the trace does not settle the target mistake.",
            "labels": dict(Counter(record["label"] for record in records.values())), "records": records}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    output = args.run / "direct_recurrence_review_v2.json"
    result = build(args.run)
    if output.exists() and json.loads(output.read_text(encoding="utf-8")) != result:
        raise ValueError("Existing direct review differs; preserve previous artifact")
    if not output.exists(): output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output, result["labels"])


if __name__ == "__main__": main()
