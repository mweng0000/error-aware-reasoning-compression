"""Save both six-state budget illustrations from a prior natural 2B checkpoint."""

from pathlib import Path

from controlled_error_injection import inject_rejected_product
from dataset import read_cached_dataset
from extractive_natural_compression import construct_extractive_summary, fingerprint
from run_natural_reasoning_compression import BudgetedClient, artifact_key, load_json, write_json


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "results/compression/extractive_natural_final/development/run_dff8655fc388"
DESTINATION = ROOT / "results/compression/controlled_error_injection/illustrative_example.json"
PID = "test/algebra/509.json"


def main() -> None:
    source = load_json(SOURCE / "checkpoints" / f"{artifact_key(PID)}.json")
    assert source and isinstance(source.get("payload"), dict)
    checkpoint = source["payload"]["checkpoint_reasoning"]
    problem = next(x["problem"] for x in read_cached_dataset(ROOT / "data/math500.jsonl")
                   if x["unique_id"] == PID)
    injection = inject_rejected_product(checkpoint)
    assert injection["valid"], injection
    client = BudgetedClient("http://127.0.0.1:8080", 30, 0)
    model = client.discover_model(source["payload"].get("model_identifier"))
    states = {"uncompressed_original": checkpoint,
              "uncompressed_injected": injection["injected_checkpoint"]}
    summaries = {}
    for budget in (128, 256):
        for variant, text in (("original", checkpoint), ("injected", injection["injected_checkpoint"])):
            for policy in ("standard", "error_aware"):
                result = construct_extractive_summary(client, problem, text, policy, budget)
                assert result["valid"]
                states[f"{variant}_{policy}_{budget}"] = result["summary_text"]
                summaries[f"{variant}_{policy}_{budget}"] = {
                    "tokens": result["summary_token_count"],
                    "selected_span_ids": result["selected_span_ids"],
                    "error_spans_retained": result["error_spans_retained"],
                }
    write_json(DESTINATION, {"problem_id": PID, "checkpoint_model": model,
                             "source_artifact": str(SOURCE),
                             "source_sha256": fingerprint(checkpoint),
                             "injection": injection, "states": states,
                             "summaries": summaries,
                             "illustrative_only": True})
    print(DESTINATION)


if __name__ == "__main__":
    main()
