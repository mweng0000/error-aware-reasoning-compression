"""Generate additional difficult complete solutions with Qwen3.5-2B if needed."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from config import GenerationConfig
from dataset import read_cached_dataset
from inference import LlamaCppClient
from natural_error_retention.common import SERVER, atomic_json, load_records, require_model, sha256_file

DATASET = ROOT / "data/math500.jsonl"
CASES = HERE / "phase1/eligible_cases.json"
INVENTORY = HERE / "phase1/complete_trace_inventory.json"
OUT = HERE / "additional_2b_traces"
MODEL_FRAGMENT = "qwen3.5-2b-q4_k_m.gguf"


def cohort() -> list[dict]:
    used = {row["problem_id"] for row in load_records(CASES)}
    used.update(row["problem_id"] for row in load_records(INVENTORY))
    rows = [row for row in read_cached_dataset(DATASET) if int(row["level"]) in (4, 5) and str(row["unique_id"]) not in used]
    buckets: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for row in rows:
        buckets[(int(row["level"]), str(row["subject"]))].append(row)
    for values in buckets.values():
        values.sort(key=lambda row: hashlib.sha256(("natural-error-retention-v1:" + str(row["unique_id"])).encode()).hexdigest())
    selected = []
    keys = sorted(buckets)
    while len(selected) < min(40, len(rows)):
        progressed = False
        for key in keys:
            if buckets[key]:
                selected.append(buckets[key].pop(0)); progressed = True
                if len(selected) == 40:
                    break
        if not progressed:
            break
    return [{"problem_id": str(r["unique_id"]), "problem": r["problem"], "level": int(r["level"]), "subject": r["subject"]} for r in selected]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not 0 <= args.limit <= 40:
        raise SystemExit("--limit must be between 0 and 40")
    client = LlamaCppClient(SERVER, 900)
    model = require_model(client, MODEL_FRAGMENT)
    rows = cohort()
    atomic_json(OUT / "cohort.json", {"selection": "balanced round-robin over level and subject after stable hash ordering", "records": rows})
    sent = 0
    for index, row in enumerate(rows):
        path = OUT / "responses" / f"{index:02d}.json"
        if path.exists():
            continue
        if sent >= args.limit:
            break
        prompt = "Solve the following mathematical problem step by step. Show your calculations and reasoning. Place your final answer in \\boxed{}.\n\n" + row["problem"]
        response = client.chat([{"role": "user", "content": prompt}], model, GenerationConfig(temperature=0.6, max_tokens=8192, seed=9300 + index))
        atomic_json(path, {"problem": row, "model": model, "seed": 9300 + index, "temperature": 0.6, "max_tokens": 8192, "prompt": prompt, "response": response.as_dict()})
        sent += 1
        print(index, row["problem_id"], "completed", flush=True)
    atomic_json(OUT / "protocol.json", {"model": model, "model_fragment": MODEL_FRAGMENT, "dataset_sha256": sha256_file(DATASET), "temperature": 0.6, "max_tokens": 8192, "new_requests_this_invocation": sent})


if __name__ == "__main__":
    main()
