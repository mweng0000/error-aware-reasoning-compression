"""Run the frozen preliminary five-condition continuation plan (not run by builder)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from compression import continue_from_state
from config import GenerationConfig
from dataset import read_cached_dataset
from evaluation import evaluate_answer
from inference import LlamaCppClient
from natural_error_retention.common import SERVER, atomic_json, require_model, sha256_file

STATES = HERE / "exploratory_development_v1" / "controlled_states.json"
OUT = HERE / "exploratory_development_v1" / "continuations"
DATASET = ROOT / "data" / "math500.jsonl"
CONDITIONS = ("problem_only", "original_uncompressed_erroneous", "original_uncompressed_corrected", "compressed_correction_only", "compressed_error_aware")
SEEDS = (42, 43, 44)


def problem_only(client, problem: str, model: str, generation: GenerationConfig) -> dict:
    prompt = "Solve the following mathematical problem step by step. Show your calculations and reasoning. Place your final answer in \\boxed{}.\n\n" + problem
    response = client.chat([{"role": "user", "content": prompt}], model, generation)
    return {"artifact_type": "problem_only", "prompt": prompt, "reasoning_content": response.reasoning_content, "final_content": response.final_content, "prompt_tokens": response.prompt_tokens, "completion_tokens": response.completion_tokens, "total_tokens": response.total_tokens, "elapsed_seconds": response.elapsed_seconds, "finish_reason": response.finish_reason, "truncated": response.truncated, "model_identifier": response.model_id, "raw_api_response": response.raw_response}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=105, help="Maximum new requests (frozen plan has 105)")
    args = parser.parse_args()
    if not 0 <= args.limit <= 105:
        raise SystemExit("--limit must be between 0 and 105")
    frozen = json.loads(STATES.read_text(encoding="utf-8"))
    records = frozen["records"]
    if len(records) != 7:
        raise RuntimeError("Frozen preliminary state count changed")
    client = LlamaCppClient(SERVER, 900)
    model = require_model(client, "qwen3.5-4b-q4_k_m.gguf")
    protocol = {"version": "natural_error_retention_preliminary_continuations_v1", "preliminary": True, "model": model, "temperature": 0.6, "max_tokens": 8192, "thinking_budget_tokens": 2048, "seeds": list(SEEDS), "conditions": list(CONDITIONS), "states_sha256": sha256_file(STATES), "planned_requests": 105, "independent_unit": "problem"}
    protocol_path = OUT / "protocol.json"
    if protocol_path.exists() and json.loads(protocol_path.read_text(encoding="utf-8")) != protocol:
        raise RuntimeError("Frozen protocol changed")
    atomic_json(protocol_path, protocol)
    answers = {str(row["unique_id"]): str(row["answer"]) for row in read_cached_dataset(DATASET)}
    sent = 0
    for row in records:
        for condition in CONDITIONS:
            for seed in SEEDS:
                path = OUT / "responses" / row["case_id"] / f"{condition}_seed_{seed}.json"
                if path.exists():
                    continue
                if sent >= args.limit:
                    print("new requests:", sent); return
                generation = GenerationConfig(temperature=0.6, max_tokens=8192, seed=seed, thinking_budget_tokens=2048)
                continuation = problem_only(client, row["problem"], model, generation) if condition == "problem_only" else continue_from_state(client, row["problem"], row["states"][condition], model, generation)
                evaluation = evaluate_answer(continuation["final_content"] or "", answers[row["problem_id"]], truncated=continuation["truncated"]).as_dict()
                atomic_json(path, {"case_id": row["case_id"], "problem_id": row["problem_id"], "condition": condition, "seed": seed, "continuation": continuation, "evaluation": evaluation})
                sent += 1
                print(row["case_id"], condition, seed, evaluation["correctness"], flush=True)
    print("new requests:", sent)


if __name__ == "__main__":
    main()
