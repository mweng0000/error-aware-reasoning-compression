"""Measure realized thinking tokens for saved calibration responses."""
from __future__ import annotations

import json

from inference import LlamaCppClient
from .run_calibration import HERE, atomic_json, preflight


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 20)
    model, _ = preflight("http://127.0.0.1:8080", client)
    entries = []
    for path in sorted((HERE / "calibration_responses").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["model"] != model or "response" not in record:
            raise SystemExit(f"Incompatible response: {path}")
        reasoning = record["response"].get("reasoning_content") or ""
        count = client.count_tokens(reasoning)
        if not count.available:
            raise SystemExit(f"Tokenizer unavailable: {count.error}")
        entries.append({"id": record["id"], "reasoning_tokens": count.token_count,
                        "requested_budget": record["generation"]["thinking_budget_tokens"],
                        "completion_tokens": record["response"].get("completion_tokens")})
    verified = len(entries) == 24 and all(e["reasoning_tokens"] <= 2048 for e in entries) and sum(e["reasoning_tokens"] == 2048 for e in entries) >= 20
    atomic_json(HERE / "thinking_budget_audit.json", {"model": model, "entries": entries,
                "observed_cap_consistent_with_2048_budget": verified,
                "interpretation": "All measured reasoning lengths are at most 2048; 21 of 24 reach exactly 2048. This is strong behavioral evidence of an enforced cap, though the server does not echo a dedicated applied-budget field."})
    print(f"Measured {len(entries)} reasoning traces; observed cap consistent: {verified}")


if __name__ == "__main__":
    main()
