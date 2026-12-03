"""Run the frozen transfer study after audited calibration and memory approval."""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from cross_problem_memory.run_calibration import atomic_json, preflight
from cross_problem_memory.run_evaluation import CONDITIONS, SEEDS, memory_for, prompt_for, run_trial
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent


def plan() -> tuple[list[dict], str, list[str], dict, list[tuple]]:
    manifest = json.loads((HERE / "dataset_manifest.json").read_text(encoding="utf-8"))
    dataset_path = HERE / "evaluation.json"
    fingerprint = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if fingerprint != manifest["evaluation.json_sha256"]:
        raise SystemExit("Evaluation dataset differs from frozen manifest. No inference sent.")
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if len(dataset) != 60 or any(r["split"] != "evaluation" for r in dataset):
        raise SystemExit("Invalid evaluation dataset. No inference sent.")
    audits = json.loads((HERE / "misconception_records.json").read_text(encoding="utf-8"))
    memories = json.loads((HERE / "memories.json").read_text(encoding="utf-8"))["families"]
    selected = audits["selected_families"]
    if not selected or len(selected) > 4 or set(selected) != set(memories):
        raise SystemExit("Memory definitions disagree with calibration selections. No inference sent.")
    calibration = {r["id"]: r for r in json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))}
    for family in selected:
        evidence = audits["families"][family]
        recurring = evidence["recurring_ids"]
        consequential = evidence["consequential_ids"]
        if (len(set(recurring)) < 2 or not set(consequential).intersection(recurring)
                or any(calibration.get(i, {}).get("family") != family for i in recurring)
                or any(not (HERE / "calibration_responses" / f"{i}.json").exists() for i in recurring)):
            raise SystemExit(f"Unqualified family {family}. No inference sent.")
        if not memories[family]["error_aware"].startswith(memories[family]["correction_only"]):
            raise SystemExit(f"Memory information mismatch for {family}. No inference sent.")
    trials = [(r, condition, seed) for r in dataset if r["family"] in selected
              for condition in CONDITIONS for seed in SEEDS]
    if len(trials) != len(selected) * 6 * 3 * 2 or len(trials) > 144:
        raise SystemExit("Unexpected evaluation request count. No inference sent.")
    return dataset, fingerprint, selected, memories, trials


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    _, fingerprint, selected, memories, trials = plan()
    model, pre = preflight(args.base_url, LlamaCppClient(args.base_url, args.timeout))
    if args.workers < 1 or args.workers > min(2, pre["slots"]):
        raise SystemExit("Worker count exceeds server slots. No inference sent.")
    client = LlamaCppClient(args.base_url, args.timeout)
    counts = {}
    for family in selected:
        counts[family] = {}
        for condition in CONDITIONS:
            memory = "" if condition == "no_memory" else memories[family][condition]
            count = client.count_tokens(memory)
            if not count.available or count.token_count is None or count.token_count > 256:
                raise SystemExit(f"Memory token count invalid for {family}/{condition}. No inference sent.")
            counts[family][condition] = count.token_count
    out = HERE / "evaluation_responses"
    out.mkdir(exist_ok=True)
    pending = []
    for row, condition, seed in trials:
        memory = "" if condition == "no_memory" else memories[row["family"]][condition]
        key = f"{row['id']}__{condition}__seed_{seed}"
        path = out / f"{key}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if (saved.get("model") != model or saved.get("dataset_fingerprint") != fingerprint
                    or saved.get("memory") != memory or saved.get("prompt") != prompt_for(row["question"], memory)
                    or saved.get("seed") != seed):
                raise SystemExit(f"Incompatible cache {path}. No inference sent.")
            continue
        pending.append((row, condition, seed, memory, counts[row["family"]][condition]))
    atomic_json(HERE / "evaluation_protocol.json", {"model": model, "dataset_sha256": fingerprint,
                "selected_families": selected, "problems_per_family": 6, "conditions": CONDITIONS,
                "seeds": SEEDS, "planned_requests": len(trials), "memory_token_counts": counts,
                "independent_unit": "evaluation problem"})
    print(f"Loaded {model}; pending={len(pending)} of {len(trials)}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_trial, row, condition, seed, memory, count,
                               model, args.base_url, args.timeout, fingerprint): row["id"]
                   for row, condition, seed, memory, count in pending}
        for future in as_completed(futures):
            key, result = future.result()
            atomic_json(out / f"{key}.json", result)
            print(f"{key}: {result.get('answer_evaluation', {}).get('correctness', 'request_failure')}", flush=True)


if __name__ == "__main__":
    main()
