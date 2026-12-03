"""Run at most 24 independent baseline requests on the frozen cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config import GenerationConfig  # noqa: E402
from evaluation import evaluate_answer  # noqa: E402
from inference import InferenceError, LlamaCppClient  # noqa: E402

HERE = Path(__file__).resolve().parent
PROMPT = "Solve this mathematics problem. Show complete reasoning and put only the final answer in \\boxed{{}}.\n\nProblem:\n{question}"
MODEL_FRAGMENT = "Qwen3.5-2B"


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def preflight(base_url: str, client: LlamaCppClient) -> tuple[str, dict]:
    model = client.discover_model()
    if MODEL_FRAGMENT.casefold() not in model.casefold():
        raise SystemExit(f"Required {MODEL_FRAGMENT}; loaded {model!r}. No inference sent.")
    response = requests.get(base_url.rstrip("/") + "/props", timeout=10)
    response.raise_for_status()
    props = response.json()
    if props.get("model_alias") != model:
        raise SystemExit("/props model and /v1/models disagree. No inference sent.")
    slots = int(props.get("total_slots", 1))
    settings = props.get("default_generation_settings", {}).get("params", {})
    caps = props.get("chat_template_caps", {})
    return model, {"model": model, "slots": slots, "context_tokens": props.get("default_generation_settings", {}).get("n_ctx"),
                   "reasoning_format": settings.get("reasoning_format"), "chat_template_supports_reasoning_effort": caps.get("supports_reasoning_effort"),
                   "thinking_budget_2048_verified": False,
                   "thinking_budget_note": "The server does not expose evidence that thinking_budget_tokens is enforced; the requested value is logged, but no 2048-token cap is claimed."}


def run_one(row: dict, model: str, base_url: str, timeout: float, fingerprint: str) -> tuple[str, dict]:
    client = LlamaCppClient(base_url, timeout)
    generation = GenerationConfig(temperature=0.6, max_tokens=4096, seed=42, thinking_budget_tokens=2048)
    prompt = PROMPT.format(question=row["question"])
    try:
        result = client.chat([{"role": "user", "content": prompt}], model, generation,
                             extra_body={"chat_template_kwargs": {"enable_thinking": True}})
        # Some server builds return the thinking section in content, others in reasoning_content.
        visible = (result.reasoning_content or "") + "\n" + result.final_content
        grade = evaluate_answer(result.final_content, row["answer"], result.truncated).as_dict()
        if grade["correctness"] == "unknown" and "\\boxed{" in visible:
            grade = evaluate_answer(visible, row["answer"], result.truncated).as_dict()
        record = {"id": row["id"], "family": row["family"], "dataset_fingerprint": fingerprint,
                  "model": model, "generation": generation.as_dict(), "prompt": prompt,
                  "extra_body": {"chat_template_kwargs": {"enable_thinking": True}},
                  "response": result.as_dict(), "answer_evaluation": grade,
                  "complete_reasoning_evidence": bool((result.reasoning_content or "").strip() or ("<think>" in result.final_content and "</think>" in result.final_content)),
                  "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    except InferenceError as exc:
        record = {"id": row["id"], "family": row["family"], "dataset_fingerprint": fingerprint,
                  "model": model, "generation": generation.as_dict(), "prompt": prompt,
                  "request_failure": str(exc), "elapsed_seconds": exc.elapsed_seconds,
                  "raw_error": exc.raw_response, "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    return row["id"], record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    dataset_path = HERE / "calibration.json"
    manifest = json.loads((HERE / "dataset_manifest.json").read_text(encoding="utf-8"))
    fingerprint = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    if fingerprint != manifest["calibration_sha256"]:
        raise SystemExit("Calibration dataset differs from frozen manifest. No inference sent.")
    rows = json.loads(dataset_path.read_text(encoding="utf-8"))
    if len(rows) != 24 or len({r["id"] for r in rows}) != 24 or any(r["split"] != "calibration" for r in rows):
        raise SystemExit("Invalid calibration dataset. No inference sent.")
    client = LlamaCppClient(args.base_url, args.timeout)
    model, pre = preflight(args.base_url, client)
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
            expected_generation = GenerationConfig(temperature=0.6, max_tokens=4096, seed=42, thinking_budget_tokens=2048).as_dict()
            if (saved.get("dataset_fingerprint") != fingerprint or saved.get("model") != model
                    or saved.get("generation") != expected_generation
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
