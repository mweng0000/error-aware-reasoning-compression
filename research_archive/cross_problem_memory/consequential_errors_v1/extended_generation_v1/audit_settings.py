"""Verify loaded model, frozen request settings, token accounting, and observed thinking budget."""
import hashlib
import json

from cross_problem_memory.run_calibration import atomic_json, preflight
from cross_problem_memory.run_evaluation import prompt_for
from inference import LlamaCppClient
from .run import HERE, PARENT, MAX_TOKENS


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 30)
    model, pre = preflight(client.base_url, client)
    refs = {r["id"]: r for r in json.loads((PARENT / "evaluation.json").read_text(encoding="utf-8"))}
    memories = json.loads((PARENT / "memories.json").read_text(encoding="utf-8"))["families"]
    fingerprint = hashlib.sha256((PARENT / "evaluation.json").read_bytes()).hexdigest()
    entries = []
    for path in sorted((HERE / "evaluation_responses").glob("*.json")):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if "request_failure" in saved:
            raise SystemExit(f"Request failure: {path}")
        memory = "" if saved["condition"] == "no_memory" else memories[saved["family"]][saved["condition"]]
        expected_prompt = prompt_for(refs[saved["id"]]["question"], memory)
        generation = saved["generation"]
        response = saved["response"]
        if (saved["model"] != model or response["model_id"] != model or
                saved["dataset_fingerprint"] != fingerprint or saved["memory"] != memory or
                saved["prompt"] != expected_prompt or generation["temperature"] != 0.6 or
                generation["max_tokens"] != MAX_TOKENS or generation["seed"] not in (42, 43) or
                generation["thinking_budget_tokens"] != 2048 or generation["stream"] or
                response["total_tokens"] != response["prompt_tokens"] + response["completion_tokens"]):
            raise SystemExit(f"Frozen request or token accounting mismatch: {path}")
        counted = client.count_tokens(response.get("reasoning_content") or "")
        if not counted.available or counted.token_count is None:
            raise SystemExit(f"Tokenizer unavailable: {path}")
        entries.append({"key": saved["key"], "reasoning_tokens": counted.token_count,
                        "completion_tokens": response["completion_tokens"],
                        "truncated": response["truncated"]})
    if len(entries) != 36 or any(x["reasoning_tokens"] > 2048 for x in entries):
        raise SystemExit("Incomplete cohort or observed thinking budget exceeded")
    at_cap = sum(x["reasoning_tokens"] == 2048 for x in entries)
    atomic_json(HERE / "settings_audit.json", {"model": model, "server_preflight": pre,
                "verified_requests": len(entries), "thinking_tokens_at_2048": at_cap,
                "max_observed_thinking_tokens": max(x["reasoning_tokens"] for x in entries),
                "interpretation": "Behavioral evidence of requested cap; server does not echo an applied-budget field.",
                "entries": entries})
    print(f"Verified {len(entries)} responses; {at_cap} at 2048 thinking tokens; all <= 2048")


if __name__ == "__main__":
    main()
