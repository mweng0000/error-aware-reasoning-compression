"""Isolated prompted self-correction pilot. Never modifies prior runs or the server."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import GenerationConfig
from dataset import read_cached_dataset
from extractive_natural_compression import checkpoint_eligibility
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent / "experiment_9b"
SOURCE = ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c/cohort_manifest.json"
DATASET = ROOT / "data/math500.jsonl"
REVIEW_INSTRUCTION = "Review the mathematical reasoning so far. Identify any genuine mathematical mistakes and correct them. If the reasoning is correct, state that no correction is necessary. Do not invent mistakes or finish solving the problem."
MODEL_NAME = "qwen3.5-9b-q4_k_m.gguf"


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n"); f.flush(); os.fsync(f.fileno())
    temporary.replace(path)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def prepare(client: LlamaCppClient, model: str) -> list[dict]:
    source_manifest = json.loads(SOURCE.read_text(encoding="utf-8"))
    source_rows = source_manifest["cohorts"]["development"] + [source_manifest["cohorts"]["evaluation"][1]]
    dataset = {str(r["unique_id"]): r for r in read_cached_dataset(DATASET)}
    cohort = []
    for entry in source_rows:
        source_path = Path(entry["artifact"])
        source = json.loads(source_path.read_text(encoding="utf-8"))
        if "4B" not in source["source_model"]:
            continue
        reasoning = source["states"]["original_uncompressed"]
        measured = client.count_tokens(reasoning)
        eligibility = checkpoint_eligibility(reasoning)
        assert measured.available and measured.token_count is not None and measured.token_count <= 1024
        assert eligibility["eligible"] and source["level"] in (4, 5)
        problem = dataset[source["problem_id"]]
        assert str(problem["level"]) == str(source["level"])
        cohort.append({"problem_id": source["problem_id"], "level": source["level"], "subject": source["subject"], "problem": problem["problem"], "reasoning": reasoning, "reasoning_tokens": measured.token_count, "source_artifact": str(source_path.relative_to(ROOT)), "source_artifact_sha256": sha256(source_path), "source_model": source["source_model"], "source_kind": "saved_original_uninjected_4b"})
    assert len(cohort) == 10 and len({r["problem_id"] for r in cohort}) == 10
    path = HERE / "cohort.json"
    if path.exists():
        assert json.loads(path.read_text(encoding="utf-8")) == cohort, "Cohort changed"
    else:
        write_json(path, cohort)
    return cohort


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("prepare", "review"), required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = ap.parse_args()
    client = LlamaCppClient(args.base_url, 900)
    model = client.discover_model()
    assert MODEL_NAME in model.lower(), f"Loaded model is not Qwen3.5-4B Q4_K_M: {model}"
    assert Path(model).is_file(), "Cannot fingerprint loaded GGUF"
    fingerprint = sha256(Path(model))
    metadata = {"model": model, "model_sha256": fingerprint, "dataset_sha256": sha256(DATASET), "source_manifest_sha256": sha256(SOURCE), "review_instruction": REVIEW_INSTRUCTION, "temperature": 0.6, "review_max_tokens": 2048, "review_thinking_budget": 1024, "seeds": list(range(42, 52)), "request_limit": 50}
    meta_path = HERE / "run_metadata.json"
    if meta_path.exists():
        assert json.loads(meta_path.read_text(encoding="utf-8")) == metadata, "Run settings changed"
    else:
        write_json(meta_path, metadata)
    cohort = prepare(client, model)
    print(f"Prepared {len(cohort)} natural unfinished checkpoints; token counts {[r['reasoning_tokens'] for r in cohort]}", flush=True)
    if args.stage == "prepare":
        return
    out = HERE / "reviews"
    out.mkdir(exist_ok=True)
    for i, row in enumerate(cohort):
        path = out / f"{i:02d}.json"
        if path.exists():
            print(f"review {i:02d}: cached", flush=True)
            continue
        prompt = f"{REVIEW_INSTRUCTION}\n\nOriginal problem:\n{row['problem']}\n\nPartial reasoning:\n{row['reasoning']}"
        try:
            response = client.chat([{"role": "user", "content": prompt}], model, GenerationConfig(temperature=0.6, max_tokens=2048, seed=42 + i, thinking_budget_tokens=1024))
            result = {"index": i, "problem_id": row["problem_id"], "seed": 42 + i, "prompt": prompt, "status": "completed", "response": response.as_dict()}
        except Exception as exc:
            result = {"index": i, "problem_id": row["problem_id"], "seed": 42 + i, "prompt": prompt, "status": "failed", "error": repr(exc)}
        write_json(path, result)
        print(f"review {i:02d}: {result['status']}", flush=True)


if __name__ == "__main__":
    main()
