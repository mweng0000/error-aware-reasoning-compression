"""Measure actual thinking lengths using the loaded model tokenizer."""
import json

from cross_problem_memory.run_calibration import atomic_json, preflight
from inference import LlamaCppClient
from .run_calibration import HERE


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 20)
    model, pre = preflight("http://127.0.0.1:8080", client)
    entries = []
    for path in sorted((HERE / "calibration_responses").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["model"] != model or "response" not in record:
            raise SystemExit(f"Incompatible response: {path}")
        reasoning = record["response"].get("reasoning_content") or ""
        counted = client.count_tokens(reasoning)
        if not counted.available:
            raise SystemExit(f"Tokenizer unavailable: {counted.error}")
        entries.append({"id": record["id"], "reasoning_tokens": counted.token_count,
                        "completion_tokens": record["response"].get("completion_tokens"),
                        "finish_reason": record["response"].get("finish_reason")})
    at_cap = sum(e["reasoning_tokens"] == 2048 for e in entries)
    observed = len(entries) == 40 and all(e["reasoning_tokens"] <= 2048 for e in entries) and at_cap >= 2
    atomic_json(HERE / "thinking_budget_audit.json", {"model": model, "preflight": pre,
                "entries": entries, "at_cap_count": at_cap,
                "observed_cap_consistent_with_2048_budget": observed,
                "interpretation": "Behavioral enforcement evidence; server does not echo an applied thinking-budget setting."})
    print(f"Measured {len(entries)} traces; {at_cap} at 2048; cap consistent={observed}")


if __name__ == "__main__":
    main()
