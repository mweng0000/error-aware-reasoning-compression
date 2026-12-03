"""Run matched frozen transfer groups with only max_tokens changed to 8192."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from config import GenerationConfig
from evaluation import evaluate_answer
from inference import InferenceError, LlamaCppClient
from cross_problem_memory.run_calibration import atomic_json, preflight
from cross_problem_memory.run_evaluation import CONDITIONS, SEEDS, prompt_for
from cross_problem_memory.consequential_errors_v1.run_evaluation import plan

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
MAX_TOKENS = 8192


def slot_contexts(base_url: str) -> list[int]:
    response = requests.get(base_url.rstrip("/") + "/slots", timeout=10)
    response.raise_for_status()
    slots = response.json()
    if not isinstance(slots, list) or not slots or any(not isinstance(s.get("n_ctx"), int) for s in slots):
        raise SystemExit("Cannot verify per-slot context. No inference sent.")
    return [s["n_ctx"] for s in slots]


def run_one(row: dict, condition: str, seed: int, memory: str, memory_tokens: int,
            model: str, base_url: str, timeout: float, fingerprint: str) -> tuple[str, dict]:
    client = LlamaCppClient(base_url, timeout)
    generation = GenerationConfig(temperature=0.6, max_tokens=MAX_TOKENS,
                                  seed=seed, thinking_budget_tokens=2048)
    prompt = prompt_for(row["question"], memory)
    key = f"{row['id']}__{condition}__seed_{seed}"
    common = {"key": key, "id": row["id"], "family": row["family"],
              "condition": condition, "seed": seed, "model": model,
              "dataset_fingerprint": fingerprint,
              "memory_fingerprint": hashlib.sha256(memory.encode("utf-8")).hexdigest(),
              "memory": memory, "memory_tokens": memory_tokens,
              "generation": generation.as_dict(), "prompt": prompt}
    try:
        response = client.chat([{"role": "user", "content": prompt}], model, generation,
                               extra_body={"chat_template_kwargs": {"enable_thinking": True}})
        visible = (response.reasoning_content or "") + "\n" + response.final_content
        grade = evaluate_answer(response.final_content, row["answer"], response.truncated).as_dict()
        if grade["correctness"] == "unknown" and "\\boxed{" in visible:
            grade = evaluate_answer(visible, row["answer"], response.truncated).as_dict()
        common.update(response=response.as_dict(), answer_evaluation=grade)
    except InferenceError as exc:
        common.update(request_failure=str(exc), raw_error=exc.raw_response)
    return key, common


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=1200)
    args = parser.parse_args()
    _, fingerprint, selected, memories, trials = plan()
    if selected != ["unequal_base_bayes"] or len(trials) != 36:
        raise SystemExit("Frozen Bayes 36-request plan changed. No inference sent.")
    client = LlamaCppClient(args.base_url, args.timeout)
    model, pre = preflight(args.base_url, client)
    contexts = slot_contexts(args.base_url)
    if args.workers < 1 or args.workers > min(2, len(contexts), pre["slots"]):
        raise SystemExit("Invalid worker/slot count. No inference sent.")
    counts = {}
    max_prompt_tokens = 0
    groups = []
    for problem_id in [f"unequal_base_bayes_{i:02d}" for i in range(5, 11)]:
        for seed in SEEDS:
            group = []
            for condition in CONDITIONS:
                row = next(r for r, c, s in trials if r["id"] == problem_id and c == condition and s == seed)
                memory = "" if condition == "no_memory" else memories[row["family"]][condition]
                prompt = prompt_for(row["question"], memory)
                prompt_count = client.count_tokens(prompt)
                memory_count = client.count_tokens(memory)
                if (not prompt_count.available or prompt_count.token_count is None or
                        not memory_count.available or memory_count.token_count is None or
                        memory_count.token_count > 256):
                    raise SystemExit("Exact prompt/memory tokenization unavailable. No inference sent.")
                max_prompt_tokens = max(max_prompt_tokens, prompt_count.token_count)
                counts[condition] = memory_count.token_count
                group.append((row, condition, seed, memory, memory_count.token_count))
            groups.append(group)
    # Reserve 64 tokens for chat-template framing beyond raw prompt tokenization.
    required_context = MAX_TOKENS + max_prompt_tokens + 64
    if any(capacity < required_context for capacity in contexts[:args.workers]):
        atomic_json(HERE / "preflight.json", {"model": model, "slot_contexts": contexts,
                    "max_prompt_tokens": max_prompt_tokens, "chat_template_margin": 64,
                    "required_context_per_slot": required_context,
                    "generation_max_tokens": MAX_TOKENS, "thinking_budget_tokens": 2048,
                    "status": "blocked_insufficient_slot_context", "inference_requests_sent": 0})
        raise SystemExit(f"Each used slot needs >= {required_context} tokens; found {contexts}. No inference sent.")
    out = HERE / "evaluation_responses"
    out.mkdir(parents=True, exist_ok=True)
    pending_groups = []
    cached = 0
    for group in groups:
        pending = []
        for row, condition, seed, memory, count in group:
            key = f"{row['id']}__{condition}__seed_{seed}"
            path = out / f"{key}.json"
            if path.exists():
                saved = json.loads(path.read_text(encoding="utf-8"))
                expected = GenerationConfig(temperature=0.6, max_tokens=MAX_TOKENS,
                                            seed=seed, thinking_budget_tokens=2048).as_dict()
                if (saved.get("model") != model or saved.get("dataset_fingerprint") != fingerprint
                        or saved.get("memory") != memory or saved.get("memory_tokens") != count
                        or saved.get("prompt") != prompt_for(row["question"], memory)
                        or saved.get("generation") != expected):
                    raise SystemExit(f"Incompatible cache {path}. No inference sent.")
                cached += 1
            else:
                pending.append((row, condition, seed, memory, count))
        pending_groups.append(pending)
    atomic_json(HERE / "preflight.json", {"model": model, "slot_contexts": contexts,
                "max_prompt_tokens": max_prompt_tokens, "chat_template_margin": 64,
                "required_context_per_slot": required_context, "generation_max_tokens": MAX_TOKENS,
                "thinking_budget_tokens": 2048, "status": "passed",
                "thinking_enforcement": "to be verified from observed reasoning tokens"})
    atomic_json(HERE / "protocol.json", {"model": model, "dataset_sha256": fingerprint,
                "original_evaluation_plan": str(PARENT / "evaluation_plan.json"),
                "conditions": list(CONDITIONS), "seeds": list(SEEDS), "problem_ids": [g[0][0]["id"] for g in groups[::2]],
                "planned_requests": 36, "cached_at_start": cached, "memory_token_counts": counts,
                "max_tokens": MAX_TOKENS, "temperature": 0.6, "thinking_budget_tokens": 2048,
                "workers": args.workers, "independent_unit": "problem"})
    print(f"Preflight passed: {model}; slots={contexts}; required={required_context}; pending={36-cached}", flush=True)
    started = time.perf_counter()
    completed = 0
    for index, pending in enumerate(pending_groups, 1):
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(run_one, *item, model, args.base_url, args.timeout, fingerprint) for item in pending]
            for future in as_completed(futures):
                key, result = future.result()
                atomic_json(out / f"{key}.json", result)
                completed += 1
                print(f"{key}: {result.get('answer_evaluation', {}).get('correctness', 'request_failure')}", flush=True)
        elapsed = time.perf_counter() - started
        if index in (1, 2, 12):
            generated = sum(json.loads(p.read_text(encoding="utf-8")).get("response", {}).get("completion_tokens", 0) or 0
                            for p in out.glob("*.json"))
            status = {"completed_groups": index, "new_requests": completed, "cached_at_start": cached,
                      "elapsed_seconds": elapsed, "requests_per_minute": completed * 60 / elapsed if elapsed else 0,
                      "cached_and_new_generated_tokens": generated}
            atomic_json(HERE / "runtime_progress.json", status)
            print(f"PROGRESS {json.dumps(status)}", flush=True)


if __name__ == "__main__":
    main()
