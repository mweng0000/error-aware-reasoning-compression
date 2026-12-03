"""Run the frozen 40-question consequential-error calibration cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from config import GenerationConfig
from cross_problem_memory.run_calibration import PROMPT, atomic_json, preflight, run_one
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent
GENERATION = GenerationConfig(temperature=0.6, max_tokens=4096, seed=42, thinking_budget_tokens=2048)


def frozen_rows() -> tuple[list[dict], str]:
    path = HERE / "calibration.json"
    manifest = json.loads((HERE / "dataset_manifest.json").read_text(encoding="utf-8"))
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    if fingerprint != manifest["calibration.json_sha256"]:
        raise SystemExit("Calibration dataset differs from frozen manifest. No inference sent.")
    rows = json.loads(path.read_text(encoding="utf-8"))
    if (len(rows) != 40 or len({r["id"] for r in rows}) != 40
            or any(r["split"] != "calibration" for r in rows)):
        raise SystemExit("Invalid calibration dataset. No inference sent.")
    return rows, fingerprint


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    rows, fingerprint = frozen_rows()
    model, pre = preflight(args.base_url, LlamaCppClient(args.base_url, args.timeout))
    if args.workers < 1 or args.workers > min(2, pre["slots"]):
        raise SystemExit(f"Workers must be 1..{min(2, pre['slots'])}. No inference sent.")
    out = HERE / "calibration_responses"
    out.mkdir(exist_ok=True)
    atomic_json(HERE / "calibration_preflight.json", pre)
    pending = []
    for row in rows:
        path = out / f"{row['id']}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if (saved.get("dataset_fingerprint") != fingerprint or saved.get("model") != model
                    or saved.get("generation") != GENERATION.as_dict()
                    or saved.get("prompt") != PROMPT.format(question=row["question"])):
                raise SystemExit(f"Incompatible cache {path}. No new inference sent.")
            continue
        pending.append(row)
    print(f"Loaded {model}; slots={pre['slots']}; pending={len(pending)}; workers={args.workers}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, row, model, args.base_url, args.timeout, fingerprint): row for row in pending}
        for future in as_completed(futures):
            ident, record = future.result()
            atomic_json(out / f"{ident}.json", record)
            print(f"{ident}: {record.get('answer_evaluation', {}).get('correctness', 'request_failure')} "
                  f"reasoning={record.get('complete_reasoning_evidence', False)}", flush=True)


if __name__ == "__main__":
    main()
