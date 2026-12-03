"""Replay source-span selection for the prior illustrative injected checkpoint."""

from pathlib import Path

from dataset import read_cached_dataset
from extractive_natural_compression import diagnose_extractive_ranking
from run_natural_reasoning_compression import BudgetedClient, load_json, write_json


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "results/compression/controlled_error_injection/illustrative_example.json"
DEST = ROOT / "results/compression/controlled_error_injection/ranking_diagnosis_v2.json"


def main() -> None:
    saved = load_json(SOURCE)
    assert saved
    problem = next(r["problem"] for r in read_cached_dataset(ROOT / "data/math500.jsonl")
                   if r["unique_id"] == saved["problem_id"])
    client = BudgetedClient("http://127.0.0.1:8080", 30, 0)
    client.discover_model(saved["checkpoint_model"])
    text = saved["states"]["uncompressed_injected"]
    diagnosis = {f"{policy}_{budget}": diagnose_extractive_ranking(client, problem, text, policy, budget)
                 for budget in (128, 256) for policy in ("standard", "error_aware")}
    diagnosis["old_selected_spans"] = {k: v["selected_span_ids"] for k, v in saved["summaries"].items()
                                       if k.startswith("injected_")}
    write_json(DEST, diagnosis)
    for budget in (128, 256):
        a = diagnosis[f"standard_{budget}"]
        b = diagnosis[f"error_aware_{budget}"]
        print(budget, "selected standard", a["selected_span_ids"], "aware", b["selected_span_ids"])
        for row in b["ranking"]:
            if row["error_score"]:
                standard = next(x for x in a["ranking"] if x["span_id"] == row["span_id"])
                print(" error span", row["span_id"], "standard rank", standard["rank"],
                      "aware rank", row["rank"], "closure", row["dependency_closure"],
                      "proposal tokens", standard["proposal_tokens"], row["proposal_tokens"])


if __name__ == "__main__":
    main()
