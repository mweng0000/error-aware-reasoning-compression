"""Read-only candidate index for the calibrated Bayes conditioning confusion."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    records = []
    for path in sorted((args.run / "evaluation_responses").glob("conditional_probability*.json")):
        x = json.loads(path.read_text(encoding="utf-8"))
        match = re.search(r"positive with probability (\d+)/(\d+) given the condition and (\d+)/(\d+) without", x["prompt"])
        if not match:
            raise ValueError(x["key"])
        sn, sd, fn, fd = match.groups()
        sensitivity = (f"{sn}/{sd}", f"\\frac{{{sn}}}{{{sd}}}")
        false_positive = (f"{fn}/{fd}", f"\\frac{{{fn}}}{{{fd}}}")
        trace = (x["response"].get("reasoning_content") or "") + "\n" + (x["response"].get("final_content") or "")
        candidates = []
        lines = trace.splitlines()
        for index, line in enumerate(lines):
            z = line.replace("\\text{", "").replace("\\mathrm{", "")
            if (re.search(r"P\([^\n]{0,35}\|\s*[AB]\s*\)\s*(?:=|\\approx)", z, re.I)
                and (any(t in z for t in sensitivity) or any(t in z for t in false_positive))
                or re.search(r"N_\{?[AB]\}?\+?\s*=", z) and any(t in z for t in sensitivity)
                or "Expected Positives from A" in z and any(t in z for t in sensitivity)):
                candidates.append({"line": index + 1, "before": lines[max(0,index-1)].strip()[:170],
                                   "excerpt": line.strip()[:240], "after": lines[min(len(lines)-1,index+1)].strip()[:170]})
        records.append({"key": x["key"], "problem": x["id"], "failure_category": x["binary_answer_evaluation"].get("failure_category"),
                        "truncated": bool(x["response"].get("truncated")), "candidates": candidates})
    if len(records) != 140:
        raise ValueError(len(records))
    output = args.run / "bayes_target_candidates.json"
    if output.exists() and json.loads(output.read_text(encoding="utf-8")) != records:
        raise ValueError("Existing candidate index differs")
    if not output.exists():
        output.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output, "responses with candidates", sum(bool(r["candidates"]) for r in records))


if __name__ == "__main__":
    main()
