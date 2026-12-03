"""Three-request generative compression pilot from one verified natural error."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from config import GenerationConfig
from evaluation import extract_boxed_answer
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent
SOURCE_COHORT = ROOT / "prompted_self_correction/experiment_9b/cohort.json"
SOURCE_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
MODEL_FRAGMENT = "qwen3.5-9b-q4_k_m.gguf"
COMMON = (
    "Compress the following partial mathematical reasoning for another solver who will continue it. "
    "Write only the compressed reasoning state, using at most 256 model tokens. "
    "Keep it mathematically correct and faithful to the supplied source. "
    "Do not add deductions, calculate the final answer, or finish the problem. "
    "Do not describe the summarization task."
)
POLICIES = {
    "standard": "Preserve the most useful mathematical progress and information needed to continue solving. Select freely from all source information.",
    "correction_only": "Preserve useful mathematical progress and the corrected mathematical information. Do not retain the rejected mistake itself.",
    "error_aware": "Preserve useful mathematical progress, the explicitly rejected mathematical mistake, and its correction. Make clear that the mistake was rejected.",
}


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n"); f.flush(); os.fsync(f.fileno())
    temporary.replace(path)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    cohort = json.loads(SOURCE_COHORT.read_text(encoding="utf-8"))
    source = cohort[2]
    review = json.loads(SOURCE_REVIEW.read_text(encoding="utf-8"))
    assert source["problem_id"] == review["problem_id"] == "test/prealgebra/2037.json"
    assert review["status"] == "completed" and not review["response"]["truncated"]
    assert "1/33" in source["reasoning"] and "\\frac{1}{15} - \\frac{1}{48}" in review["response"]["final_content"]
    assert extract_boxed_answer(review["response"]["final_content"]) is None
    # This verified correction is the sole new mathematical statement admitted from the review.
    from fractions import Fraction
    assert Fraction(1, 15) - Fraction(1, 48) == Fraction(11, 240)
    assert Fraction(1, 33) != Fraction(11, 240)
    shared = f"Original problem:\n{source['problem']}\n\nOriginal partial reasoning:\n{source['reasoning']}\n\nVerified reviewer correction (not a continuation):\n{review['response']['final_content']}"
    client = LlamaCppClient("http://127.0.0.1:8080", 900)
    model = client.discover_model()
    assert MODEL_FRAGMENT in model.lower(), f"Wrong loaded model: {model}"
    provenance = {"model": model, "source_problem_id": source["problem_id"], "source_cohort_sha256": digest(SOURCE_COHORT), "source_review_sha256": digest(SOURCE_REVIEW), "temperature": 0.6, "seed": 42, "summary_budget": 256, "generation_max_tokens": 1024, "policies": POLICIES, "common_instruction": COMMON, "shared_source": shared}
    meta = HERE / "protocol.json"
    if meta.exists():
        assert json.loads(meta.read_text(encoding="utf-8")) == provenance, "Frozen pilot protocol changed"
    else:
        atomic_json(meta, provenance)
    for policy, instruction in POLICIES.items():
        path = HERE / f"{policy}.json"
        if path.exists():
            print(policy, "cached", flush=True)
            continue
        assert len(list(HERE.glob("*.json"))) <= 4, "Unexpected artifact count before request"
        prompt = f"{COMMON}\n\nPolicy: {instruction}\n\nShared source:\n{shared}"
        result = client.chat([{"role": "user", "content": prompt}], model, GenerationConfig(temperature=0.6, max_tokens=1024, seed=42), extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        summary = result.final_content.strip()
        measured = client.count_tokens(summary)
        atomic_json(path, {"policy": policy, "prompt": prompt, "response": result.as_dict(), "summary": summary, "summary_token_count": measured.token_count, "token_count_available": measured.available, "token_count_method": measured.method, "within_budget": measured.available and measured.token_count is not None and measured.token_count <= 256, "boxed_answer": extract_boxed_answer(summary)})
        print(policy, "tokens", measured.token_count, "finish", result.finish_reason, flush=True)


if __name__ == "__main__":
    main()
