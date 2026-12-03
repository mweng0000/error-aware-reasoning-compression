"""Make a compact index for manual review; full source traces remain in cache."""
import json
import re

from .build_dataset import HERE


def main() -> None:
    lines = ["# Transfer review digest", "", "This index helps navigate the complete saved reasoning traces. It is not an automated classifier.", ""]
    for path in sorted((HERE / "evaluation_responses").glob("*.json")):
        trial = json.loads(path.read_text(encoding="utf-8"))
        response = trial.get("response", {})
        thinking = response.get("reasoning_content") or ""
        final = response.get("final_content") or ""
        lines += [f"## {trial['key']}", "", f"Grade: {trial.get('answer_evaluation',{}).get('correctness','request_failure')}; truncated: {response.get('truncated')}", "", "Likely decisive reasoning lines:", ""]
        matching = [line.strip() for line in (thinking + "\n" + final).splitlines()
                    if re.search(r"P\([^\n]{0,25}\|[ ]*[AB]\)|positive.{0,35}(?:A|B)|(?:A|B).{0,35}positive|mistake|wrong|re-?read|correct", line, re.I)]
        lines += ["- " + line[:350] for line in matching[:45]]
        lines += ["", "Final-content ending:", "", final[-1000:], ""]
    (HERE / "review_digest.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Indexed {len(list((HERE / 'evaluation_responses').glob('*.json')))} saved trials")


if __name__ == "__main__":
    main()
