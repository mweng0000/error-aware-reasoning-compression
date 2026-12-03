"""Create a compact read-only inspection index for direct Phase 5 traces."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


PATTERNS = {
    "conditional_probability": re.compile(r"P\([^\n]{0,30}\|[^\n]{0,12}[AB]|sensitivity|false.positive|community [AB]|disease status", re.I),
    "rate_problems": re.compile(r"total time|from the start|second.phase duration|phase 1 time|phase 2 time|first.phase time", re.I),
    "combinatorics": re.compile(r"x\s*\+\s*y|x.count|y.count|remaining (?:slots|places|members)|P.or.Q|special member|total committee", re.I),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    run = args.run
    q = json.loads((run / "qualification.json").read_text(encoding="utf-8"))
    direct = {problem for family in q["qualified"].values() for problem in family["direct_opportunities"]}
    records = []
    for path in sorted((run / "evaluation_responses").glob("*.json")):
        x = json.loads(path.read_text(encoding="utf-8"))
        if x["id"] not in direct:
            continue
        trace = (x["response"].get("reasoning_content") or "") + "\n" + (x["response"].get("final_content") or "")
        lines = [line.strip() for line in trace.splitlines() if line.strip()]
        hits = [line[:240] for line in lines if PATTERNS[x["family"]].search(line)]
        records.append({
            "key": x["key"], "family": x["family"], "score": x["binary_answer_evaluation"]["score"],
            "failure_category": x["binary_answer_evaluation"].get("failure_category"),
            "truncated": bool(x["response"].get("truncated")),
            "final_answer": x["binary_answer_evaluation"].get("final_answer"),
            "relevant_lines": hits[:5] + (["[middle omitted]"] if len(hits) > 10 else []) + hits[-5:],
            "tail": [line[:240] for line in lines[-3:]],
        })
    if len(records) != 280:
        raise ValueError(f"Expected 280 direct responses, found {len(records)}")
    output = run / "direct_trace_digest.json"
    if output.exists() and json.loads(output.read_text(encoding="utf-8")) != records:
        raise ValueError("Existing digest differs; preserve prior artifact")
    if not output.exists():
        output.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
