"""Run fixed-memory transfer comparisons on three frozen problems per selected family."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .run_calibration import HERE, PROMPT, atomic_json, preflight, run_one

ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from config import GenerationConfig  # noqa: E402
from evaluation import evaluate_answer  # noqa: E402
from inference import InferenceError, LlamaCppClient  # noqa: E402

CONDITIONS = ("no_memory", "correction_only", "error_aware")
SEEDS = (42, 43)


def memory_for(spec: dict, condition: str) -> str:
    if condition == "no_memory":
        return ""
    core = spec["correction_only"]
    return core if condition == "correction_only" else core + "\n" + spec["rejected_error"]


def prompt_for(question: str, memory: str) -> str:
    if not memory:
        return PROMPT.format(question=question)
    # The instruction and question text are identical across conditions.
    return PROMPT.format(question=question) + "\n\nMemory from a previous related problem:\n" + memory


def run_trial(row: dict, condition: str, seed: int, memory: str, memory_tokens: int,
              model: str, base_url: str, timeout: float, fingerprint: str) -> tuple[str, dict]:
    client = LlamaCppClient(base_url, timeout)
    generation = GenerationConfig(temperature=0.6, max_tokens=4096, seed=seed, thinking_budget_tokens=2048)
    prompt = prompt_for(row["question"], memory)
    key = f"{row['id']}__{condition}__seed_{seed}"
    try:
        response = client.chat([{"role": "user", "content": prompt}], model, generation,
                               extra_body={"chat_template_kwargs": {"enable_thinking": True}})
        visible = (response.reasoning_content or "") + "\n" + response.final_content
        grade = evaluate_answer(response.final_content, row["answer"], response.truncated).as_dict()
        if grade["correctness"] == "unknown" and "\\boxed{" in visible:
            grade = evaluate_answer(visible, row["answer"], response.truncated).as_dict()
        result = {"key": key, "id": row["id"], "family": row["family"], "condition": condition,
                  "seed": seed, "model": model, "dataset_fingerprint": fingerprint,
                  "memory_fingerprint": hashlib.sha256(memory.encode("utf-8")).hexdigest(),
                  "memory": memory, "memory_tokens": memory_tokens, "generation": generation.as_dict(),
                  "prompt": prompt, "response": response.as_dict(), "answer_evaluation": grade}
    except InferenceError as exc:
        result = {"key": key, "id": row["id"], "family": row["family"], "condition": condition,
                  "seed": seed, "model": model, "dataset_fingerprint": fingerprint,
                  "memory_fingerprint": hashlib.sha256(memory.encode("utf-8")).hexdigest(),
                  "memory": memory, "memory_tokens": memory_tokens, "generation": generation.as_dict(),
                  "prompt": prompt, "request_failure": str(exc), "raw_error": exc.raw_response}
    return key, result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()
    manifest = json.loads((HERE / "dataset_manifest.json").read_text(encoding="utf-8"))
    dataset_path = HERE / "evaluation.json"
    fingerprint = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if fingerprint != manifest["evaluation_sha256"]:
        raise SystemExit("Evaluation dataset is not frozen. No inference sent.")
    audit = json.loads((HERE / "misconception_records.json").read_text(encoding="utf-8"))
    specs = json.loads((HERE / "memories.json").read_text(encoding="utf-8"))["families"]
    selected = audit["selected_families"]
    if not selected or len(selected) > 3 or set(selected) != set(specs):
        raise SystemExit("Memory selection and verified misconception records disagree. No inference sent.")
    calibration = {x["id"]: x for x in json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))}
    responses = HERE / "calibration_responses"
    for record in audit["records"]:
        family = record["family"]
        if family not in selected or len(record["evidence"]) < 2 or len({x["id"] for x in record["evidence"]}) < 2:
            raise SystemExit("Selected family lacks two distinct audited mistakes. No inference sent.")
        for evidence in record["evidence"]:
            source = calibration.get(evidence["id"])
            if source is None or source["family"] != family or not (responses / f"{evidence['id']}.json").exists():
                raise SystemExit("Mistake evidence is outside completed calibration. No inference sent.")
    client = LlamaCppClient(args.base_url, args.timeout)
    model, pre = preflight(args.base_url, client)
    if args.workers < 1 or args.workers > min(2, pre["slots"]):
        raise SystemExit("Worker count exceeds server slots. No inference sent.")
    counts = {}
    for family in selected:
        counts[family] = {}
        for condition in CONDITIONS:
            memory = memory_for(specs[family], condition)
            counted = client.count_tokens(memory)
            if not counted.available or counted.token_count is None:
                raise SystemExit(f"Exact memory tokenization unavailable: {counted.error}. No inference sent.")
            if counted.token_count > 256:
                raise SystemExit(f"{family} {condition} exceeds 256 memory tokens. No inference sent.")
            counts[family][condition] = counted.token_count
        assert memory_for(specs[family], "error_aware").startswith(memory_for(specs[family], "correction_only"))
    atomic_json(HERE / "memory_token_counts.json", {"model": model, "counts": counts, "method": "/tokenize with add_special=false"})
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    trials = [(r, condition, seed) for family in selected for r in [x for x in dataset if x["family"] == family][:3]
              for condition in CONDITIONS for seed in SEEDS]
    if len(trials) > 54:
        raise SystemExit("Evaluation request cap exceeded. No inference sent.")
    out = HERE / "evaluation_responses"
    out.mkdir(exist_ok=True)
    pending = []
    for row, condition, seed in trials:
        key = f"{row['id']}__{condition}__seed_{seed}"
        path = out / f"{key}.json"
        memory = memory_for(specs[row["family"]], condition)
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            expected_generation = GenerationConfig(temperature=0.6, max_tokens=4096, seed=seed, thinking_budget_tokens=2048).as_dict()
            if (saved.get("dataset_fingerprint") != fingerprint or saved.get("model") != model
                    or saved.get("memory_fingerprint") != hashlib.sha256(memory.encode("utf-8")).hexdigest()
                    or saved.get("generation") != expected_generation
                    or saved.get("prompt") != prompt_for(row["question"], memory)):
                raise SystemExit(f"Incompatible cache {path}. No new inference sent.")
            continue
        pending.append((row, condition, seed, memory, counts[row["family"]][condition]))
    atomic_json(HERE / "evaluation_protocol.json", {"model": model, "preflight": pre,
                "dataset_sha256": fingerprint, "families": selected, "problems_per_family": 3,
                "conditions": list(CONDITIONS), "seeds": list(SEEDS), "planned_requests": len(trials),
                "memory_token_counts": counts, "independent_unit": "evaluation problem"})
    print(f"Loaded {model}; pending={len(pending)} of {len(trials)}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_trial, row, condition, seed, memory, count,
                               model, args.base_url, args.timeout, fingerprint): (row, condition, seed)
                   for row, condition, seed, memory, count in pending}
        for future in as_completed(futures):
            key, result = future.result()
            atomic_json(out / f"{key}.json", result)
            print(f"{key}: {result.get('answer_evaluation', {}).get('correctness', 'request_failure')}", flush=True)


if __name__ == "__main__":
    main()
