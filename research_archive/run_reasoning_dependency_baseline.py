"""Run the problem-only diagnostic on the frozen controlled-injection evaluation cohort."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from config import GenerationConfig, PROJECT_ROOT
from dataset import read_cached_dataset
from evaluation import EVALUATION_VERSION, evaluate_answer
from extractive_natural_compression import fingerprint
from inference import InferenceError
from run_natural_reasoning_compression import (BudgetedClient, RequestLimitExceeded,
    artifact_key, cache_get, cache_put, load_json, write_json)


PARENT = PROJECT_ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c"
PROMPT_VERSION = "problem_only_concise_boxed_v1"
PROMPT_TEMPLATE = (
    "Prompt version: {version}\n"
    "Solve the mathematics problem carefully. Check the mathematics as needed, "
    "but reason concisely and do not repeatedly recount or recheck the same "
    "calculation. Once the answer is established, stop reasoning and provide "
    "the final response with the answer inside \\boxed{{}}.\n\n"
    "Problem:\n{problem}"
)


def problem_only_prompt(problem: str) -> str:
    return PROMPT_TEMPLATE.format(version=PROMPT_VERSION, problem=problem)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(args: argparse.Namespace) -> int:
    parent = args.parent_run.resolve()
    cohort_path = parent / "cohort_manifest.json"
    protocol_path = parent / "protocol.json"
    evaluation_path = parent / "evaluation_results.json"
    cohort = load_json(cohort_path)
    protocol = load_json(protocol_path)
    prior_evaluation = load_json(evaluation_path)
    if not cohort or not protocol or not prior_evaluation or prior_evaluation.get("completed_trials") != 360:
        raise RuntimeError("Frozen 30-problem, six-condition evaluation is required")
    items = cohort["cohorts"]["evaluation"]
    seeds = protocol["evaluation_seeds"]
    if len(items) != 30 or len({r["problem_id"] for r in items}) != 30 or seeds != [42, 43]:
        raise RuntimeError("The frozen evaluation cohort or seeds changed")
    if {r["problem_id"] for r in items} != {r["problem_id"] for r in prior_evaluation["trials"]}:
        raise RuntimeError("The prior outcome cohort does not match its frozen manifest")
    if protocol["evaluation_version"] != EVALUATION_VERSION:
        raise RuntimeError("The mathematical evaluator version changed")
    dataset_path = PROJECT_ROOT / "data/math500.jsonl"
    dataset = {r["unique_id"]: r for r in read_cached_dataset(dataset_path)}
    model_path = args.model_id.resolve()
    if not model_path.is_file():
        raise RuntimeError(f"Model file is unavailable: {model_path}")
    if file_sha256(model_path) != cohort["signature"]["model_sha256"]:
        raise RuntimeError("The loaded model file must match the frozen evaluation")
    generation_template = protocol["generation"]
    if generation_template != {"temperature": 0.6, "max_tokens": 8192, "thinking_budget_tokens": 2048}:
        raise RuntimeError("The frozen generation settings changed")
    signature = {"version": "reasoning_dependency_problem_only_v1",
                 "parent_fingerprint": protocol["run_fingerprint"],
                 "cohort_sha256": file_sha256(cohort_path),
                 "protocol_sha256": file_sha256(protocol_path),
                 "evaluation_sha256": file_sha256(evaluation_path),
                 "dataset_sha256": file_sha256(dataset_path),
                 "model_sha256": file_sha256(model_path),
                 "prompt_version": PROMPT_VERSION, "prompt_template_sha256": hashlib.sha256(PROMPT_TEMPLATE.encode()).hexdigest(),
                 "evaluator": EVALUATION_VERSION, "generation": generation_template, "seeds": seeds}
    run_dir = args.output_root / f"run_{fingerprint(signature)[:12]}"
    metadata_path = run_dir / "run_metadata.json"
    metadata = load_json(metadata_path)
    if metadata and metadata.get("signature") != signature:
        raise RuntimeError("Frozen baseline signature changed")
    if not metadata:
        write_json(metadata_path, {"signature": signature, "fingerprint": fingerprint(signature),
                                   "parent_run": str(parent), "model": str(model_path)})
    client = BudgetedClient(args.base_url, args.timeout, 60)
    model_id = client.discover_model(str(model_path))
    client.attach_request_ledger(run_dir / "request_ledger.json")
    trials = []
    try:
        for item in items:
            pid = item["problem_id"]
            problem = str(dataset[pid]["problem"])
            prompt = problem_only_prompt(problem)
            if any(token in PROMPT_TEMPLATE for token in ("checkpoint", "Prior reasoning", "prior state", "summary", "correction", "error history")):
                raise RuntimeError("Problem-only prompt contains reasoning-history language")
            for seed in seeds:
                generation = GenerationConfig(seed=seed, **generation_template)
                trial_signature = fingerprint({"run": fingerprint(signature), "problem_id": pid,
                    "problem_sha256": hashlib.sha256(problem.encode()).hexdigest(), "seed": seed,
                    "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    "model": model_id, "generation": generation.as_dict()})
                path = run_dir / "continuations" / f"{artifact_key(pid)}_seed_{seed}.json"
                continuation = cache_get(path, trial_signature)
                if continuation is None:
                    if path.exists():
                        raise RuntimeError(f"Incompatible cached baseline artifact: {path}")
                    try:
                        response = client.chat([{"role": "user", "content": prompt}], model_id, generation)
                        continuation = {"artifact_type": "problem_only_solution", "prompt_version": PROMPT_VERSION,
                            "prompt": prompt, "status": "completed", **response.as_dict()}
                    except InferenceError as exc:
                        continuation = {"artifact_type": "problem_only_solution", "prompt_version": PROMPT_VERSION,
                            "prompt": prompt, "status": "api_failure", "api_error": str(exc),
                            "final_content": "", "truncated": False, "elapsed_seconds": exc.elapsed_seconds,
                            "raw_api_response": exc.raw_response}
                    cache_put(path, trial_signature, continuation)
                evaluated = evaluate_answer(str(continuation.get("final_content", "")),
                                            str(dataset[pid]["answer"]), bool(continuation.get("truncated"))).as_dict()
                trials.append({"problem_id": pid, "seed": seed, "condition": "problem_only",
                    "status": continuation.get("status"), **evaluated,
                    "truncated": continuation.get("truncated"),
                    "prompt_tokens": continuation.get("prompt_tokens"),
                    "completion_tokens": continuation.get("completion_tokens"),
                    "elapsed_seconds": continuation.get("elapsed_seconds")})
    except RequestLimitExceeded:
        pass
    result = {"stage": "reasoning_dependency_baseline", "run_fingerprint": fingerprint(signature),
              "parent_fingerprint": protocol["run_fingerprint"], "expected_trials": 60,
              "completed_trials": len(trials),
              "chat_requests_cumulative": client.prior_chat_request_count + client.chat_request_count,
              "trials": trials}
    write_json(run_dir / "baseline_results.json", result)
    print({"run_dir": str(run_dir), "completed": len(trials), "expected": 60,
           "requests": result["chat_requests_cumulative"]})
    return 0 if len(trials) == 60 else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-run", type=Path, default=PARENT)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "results/compression/reasoning_dependency")
    parser.add_argument("--model-id", type=Path, default=Path(r"<LOCAL_USER>\models\Qwen3.5-2B-Q4_K_M.gguf"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600.0)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
