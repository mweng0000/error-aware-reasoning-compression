"""Render a frozen controlled-injection pair and all reasoning states."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c"
STATE = RUN / "states/test_algebra_1072_json_f61f187d88.json"
RANKING = RUN / "ranking_diagnosis_algebra_1072.json"
DESTINATION = ROOT / "analysis/controlled_error_injection_example.md"


def main() -> None:
    artifact = json.loads(STATE.read_text(encoding="utf-8"))
    ranking = json.loads(RANKING.read_text(encoding="utf-8"))
    injection = artifact["injection"]
    lines = ["# Frozen representative controlled injection", "",
             f"Problem ID: `{artifact['problem_id']}`. Source model: `{artifact['source_model']}`.",
             "The original and injected checkpoints below are complete. Removing the recorded insertion from the injected checkpoint restores the original byte for byte.",
             "", "## Injection verification", "",
             f"Original correction: `{injection['correction']}`. Rejected mistake: `{injection['rejected_mistake']}`.",
             "", "```json", json.dumps(injection["verification_evidence"], indent=2), "```", "",
             "## All frozen reasoning states", ""]
    for name, state in artifact["states"].items():
        lines.extend([f"### {name}", "", "```text", state, "```", ""])
    for policy, trace in ranking.items():
        lines.extend([f"## {policy.title()} ranking at 128 tokens", "",
                      "| Rank | Span | Relevance | Error score | Weighted | Closure | Proposal tokens | Selected |",
                      "| ---: | --- | ---: | ---: | ---: | --- | ---: | --- |"])
        for row in trace["ranking"]:
            lines.append("| {rank} | {span_id} | {relevance_score:.3f} | {error_score:.3f} | "
                         "{weighted_score:.3f} | {closure} | {proposal_tokens} | {accepted} |".format(
                             closure=", ".join(row["dependency_closure"]), **row))
        lines.append("")
    DESTINATION.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(DESTINATION)


if __name__ == "__main__":
    main()
