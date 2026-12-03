"""Task B: screen 40 saved natural checkpoints with Qwen3.5-9B."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import GenerationConfig
from dataset import read_cached_dataset
from evaluation import extract_boxed_answer
from extractive_natural_compression import checkpoint_eligibility
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent
OUT = HERE / "phase2"
PARENT = ROOT / "results/compression/controlled_error_injection/revised/run_bcb523aa393c"
MANIFEST = PARENT / "cohort_manifest.json"
EVALUATION = PARENT / "evaluation_results.json"
DEVELOPMENT = PARENT / "development_results.json"
DATASET = ROOT / "data/math500.jsonl"
FUEL_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
MODEL_FRAGMENT = "qwen3.5-9b-q4_k_m.gguf"
SCREEN_VERSION = "natural_guided_9b_screen_v1"


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
    temporary.replace(path)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_cohort(client: LlamaCppClient) -> list[dict[str, Any]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    dataset = {str(row["unique_id"]): row for row in read_cached_dataset(DATASET)}
    trials = json.loads(EVALUATION.read_text(encoding="utf-8"))["trials"] + json.loads(DEVELOPMENT.read_text(encoding="utf-8"))["trials"]
    outcome = defaultdict(list)
    for trial in trials:
        if trial["condition"] == "original_uncompressed":
            outcome[trial["problem_id"]].append(trial["correctness"])
    rows = []
    for cohort_name in ("development", "evaluation"):
        for entry in manifest["cohorts"][cohort_name]:
            artifact_path = Path(entry["artifact"])
            artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
            problem_id = artifact["problem_id"]
            source = artifact["states"]["original_uncompressed"]
            eligibility = checkpoint_eligibility(source)
            measured = client.count_tokens(source)
            assert eligibility["eligible"] and measured.available and measured.token_count is not None and measured.token_count <= 1024
            assert extract_boxed_answer(source) is None
            record = dataset[problem_id]
            assert int(record["level"]) in (4, 5)
            counts = Counter(outcome[problem_id])
            rows.append({
                "problem_id": problem_id,
                "level": int(record["level"]),
                "subject": record["subject"],
                "problem": record["problem"],
                "checkpoint": source,
                "checkpoint_tokens": measured.token_count,
                "source_model": artifact["source_model"],
                "source_artifact": str(artifact_path.relative_to(ROOT)),
                "source_artifact_sha256": sha256(artifact_path),
                "prior_original_continuation_outcomes": outcome[problem_id],
                "selection_priority": {
                    "incorrect_count": counts["incorrect"],
                    "unknown_count": counts["unknown"],
                    "level": int(record["level"]),
                },
            })
    assert len(rows) == 40 and len({row["problem_id"] for row in rows}) == 40
    rows.sort(key=lambda row: (-row["selection_priority"]["incorrect_count"], -row["selection_priority"]["unknown_count"], -row["level"], row["problem_id"]))
    assert any(row["problem_id"] == "test/prealgebra/2037.json" for row in rows)
    return rows


def screening_prompt(row: dict[str, Any]) -> str:
    return (
        "Audit the unfinished mathematical reasoning below. Identify only genuine mathematical errors already present in the quoted reasoning. "
        "Do not treat incompleteness, style, lack of detail, or a merely suboptimal approach as an error. Do not invent an error. "
        "For each genuine error, quote the erroneous statement exactly as it appears, explain why it is false, and give a valid correction. "
        "The exact_quote must be a contiguous substring of the partial reasoning. Do not solve the remaining problem or state its final answer. "
        "If the reasoning is correct so far, return no_genuine_error. If validity depends on missing context or cannot be established, return ambiguous. "
        "Report whether the checkpoint itself already establishes the final answer and briefly state what mathematical work remains.\n\n"
        f"Problem:\n{row['problem']}\n\nPartial reasoning:\n{row['checkpoint']}"
    )


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 900)
    model = client.discover_model()
    if MODEL_FRAGMENT not in model.lower():
        raise SystemExit(f"Loaded model is not Qwen3.5-9B Q4_K_M: {model}")
    cohort = prepare_cohort(client)
    OUT.mkdir(parents=True, exist_ok=True)
    cohort_path = OUT / "cohort.json"
    if cohort_path.exists():
        assert json.loads(cohort_path.read_text(encoding="utf-8")) == cohort
    else:
        atomic_json(cohort_path, cohort)
    protocol = {"version": SCREEN_VERSION, "model": model, "model_sha256": sha256(Path(model)), "temperature": 0.6, "seeds": [9000 + i for i in range(40)], "maximum_candidates": 40, "new_request_limit": 39, "selection": "all 40 frozen controlled-injection source checkpoints; prioritize incorrect, then unknown original continuations, then level; reuse cached verified fuel review", "source_manifest_sha256": sha256(MANIFEST), "dataset_sha256": sha256(DATASET)}
    protocol_path = OUT / "protocol.json"
    if protocol_path.exists():
        assert json.loads(protocol_path.read_text(encoding="utf-8")) == protocol
    else:
        atomic_json(protocol_path, protocol)
    reviews_dir = OUT / "reviews"
    reviews_dir.mkdir(exist_ok=True)
    schema = {"type": "object", "properties": {"checkpoint_has_final_answer": {"type": "boolean"}, "assessment": {"type": "string", "enum": ["genuine_error", "no_genuine_error", "ambiguous"]}, "errors": {"type": "array", "maxItems": 3, "items": {"type": "object", "properties": {"exact_quote": {"type": "string"}, "explanation": {"type": "string"}, "correction": {"type": "string"}}, "required": ["exact_quote", "explanation", "correction"], "additionalProperties": False}}, "remaining_work": {"type": "string"}}, "required": ["checkpoint_has_final_answer", "assessment", "errors", "remaining_work"], "additionalProperties": False}
    request_count = 0
    for index, row in enumerate(cohort):
        path = reviews_dir / f"{index:02d}.json"
        if path.exists():
            print(f"{index:02d} {row['problem_id']} cached", flush=True)
            continue
        if row["problem_id"] == "test/prealgebra/2037.json":
            cached = json.loads(FUEL_REVIEW.read_text(encoding="utf-8"))
            result = {"index": index, "problem_id": row["problem_id"], "source": "reused_verified_9b_review", "source_review_sha256": sha256(FUEL_REVIEW), "status": "completed", "prompt": cached["prompt"], "response": cached["response"], "parsed": {"checkpoint_has_final_answer": False, "assessment": "genuine_error", "errors": [{"exact_quote": "Gallons saved per mile: $1/33$ gallons.", "explanation": "MPG is a rate; subtracting MPG values and taking the reciprocal does not give the difference in fuel volume per mile.", "correction": r"Gallons saved per mile must use $\frac{1}{15}-\frac{1}{48}$ gallons."}], "remaining_work": "Evaluate the fuel-use difference without stating the answer in the correction."}, "structural_violations": []}
            atomic_json(path, result)
            print(f"{index:02d} {row['problem_id']} reused_verified", flush=True)
            continue
        request_count += 1
        if request_count > 39:
            raise RuntimeError("Natural-error discovery request limit exceeded")
        prompt = screening_prompt(row)
        try:
            response = client.chat(
                [{"role": "user", "content": prompt}], model,
                GenerationConfig(temperature=0.6, max_tokens=2048, seed=9000 + index),
                extra_body={"chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "natural_error_audit", "strict": True, "schema": schema}}},
            )
            violations = []
            try:
                parsed = json.loads(response.final_content)
            except json.JSONDecodeError as exc:
                parsed = None; violations.append(f"invalid_json:{exc}")
            if isinstance(parsed, dict):
                errors = parsed.get("errors", [])
                if parsed.get("assessment") == "genuine_error" and not errors:
                    violations.append("genuine_error_without_candidate")
                if parsed.get("assessment") != "genuine_error" and errors:
                    violations.append("candidate_with_nonerror_assessment")
                for candidate in errors:
                    quote = candidate.get("exact_quote", "")
                    if not quote or quote not in row["checkpoint"]:
                        violations.append("quote_not_exact_checkpoint_substring")
                    if extract_boxed_answer(candidate.get("correction", "")) is not None:
                        violations.append("correction_contains_boxed_answer")
            result = {"index": index, "problem_id": row["problem_id"], "source": "new_9b_screen", "status": "completed", "prompt": prompt, "response": response.as_dict(), "parsed": parsed, "structural_violations": violations}
        except Exception as exc:
            result = {"index": index, "problem_id": row["problem_id"], "source": "new_9b_screen", "status": "failed", "prompt": prompt, "error": repr(exc), "parsed": None, "structural_violations": ["request_failed"]}
        atomic_json(path, result)
        assessment = (result.get("parsed") or {}).get("assessment")
        print(f"{index:02d} {row['problem_id']} {result['status']} {assessment} violations={len(result['structural_violations'])}", flush=True)
    print("New screening requests used this invocation:", request_count)


if __name__ == "__main__":
    main()
