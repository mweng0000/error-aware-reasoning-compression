"""Check realized transfer thinking lengths with the loaded model tokenizer."""
import json

from cross_problem_memory.run_calibration import atomic_json, preflight
from inference import LlamaCppClient
from .build_dataset import HERE


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 20)
    model, pre = preflight("http://127.0.0.1:8080", client)
    entries = []
    for path in sorted((HERE / "evaluation_responses").glob("*.json")):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["response"]["model_id"] != model:
            raise SystemExit(f"Actual response model differs: {path}")
        counted = client.count_tokens(saved["response"].get("reasoning_content") or "")
        if not counted.available:
            raise SystemExit(f"Tokenizer unavailable for {path}: {counted.error}")
        entries.append({"key": saved["key"], "reasoning_tokens": counted.token_count,
                        "requested_budget": saved["generation"]["thinking_budget_tokens"],
                        "completion_tokens": saved["response"]["completion_tokens"]})
    if len(entries) != 36 or any(x["reasoning_tokens"] > 2048 for x in entries):
        raise SystemExit("Observed reasoning exceeds requested budget or cohort incomplete")
    at_cap = sum(x["reasoning_tokens"] == 2048 for x in entries)
    atomic_json(HERE / "transfer_thinking_budget_audit.json", {"model": model, "server_preflight": pre,
                "entries": entries, "at_cap_count": at_cap,
                "interpretation": "Behavioral cap check; the server does not echo an applied thinking-budget parameter."})
    print(f"Checked {len(entries)} transfer traces; {at_cap} at 2048; all at or below cap")


if __name__ == "__main__":
    main()
