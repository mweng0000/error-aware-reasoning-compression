"""Conservative read-only list of apparent community/status substitutions."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    a = p.parse_args()
    results = []
    for path in sorted((a.run / "evaluation_responses").glob("conditional_probability*.json")):
        x = json.loads(path.read_text(encoding="utf-8"))
        m = re.search(r"positive with probability (\d+)/(\d+) given the condition and (\d+)/(\d+) without", x["prompt"])
        if not m: raise ValueError(x["key"])
        sn, sd, fn, fd = m.groups()
        s = rf"(?:{sn}/{sd}|\\frac\{{{sn}\}}\{{{sd}\}})"
        f = rf"(?:{fn}/{fd}|\\frac\{{{fn}\}}\{{{fd}\}})"
        a_direct = re.compile(rf"P\([^\n]{{0,35}}\|\s*A\s*\)\s*=\s*{s}(?!\s*(?:\\cdot|\\times|\*))", re.I)
        b_direct = re.compile(rf"P\([^\n]{{0,35}}\|\s*B\s*\)\s*=\s*{f}(?!\s*(?:\\cdot|\\times|\*))", re.I)
        trace = (x["response"].get("reasoning_content") or "") + "\n" + (x["response"].get("final_content") or "")
        lines = trace.splitlines()
        matches = []
        for i, line in enumerate(lines):
            if a_direct.search(line) or b_direct.search(line):
                matches.append({"line": i+1, "excerpt": line.strip()[:220], "after": lines[min(i+1,len(lines)-1)].strip()[:160]})
        results.append({"key": x["key"], "matches": matches})
    out = a.run / "bayes_strict_candidates.json"
    if out.exists() and json.loads(out.read_text(encoding="utf-8")) != results:
        raise ValueError("Existing candidate index differs")
    if not out.exists(): out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(out, sum(bool(x["matches"]) for x in results))


if __name__ == "__main__": main()
