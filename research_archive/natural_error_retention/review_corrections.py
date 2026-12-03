"""Request localized Qwen3.5-9B corrections for frozen erroneous prefixes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from config import GenerationConfig
from dataset import read_cached_dataset
from inference import LlamaCppClient
from natural_error_retention.common import SERVER, atomic_json, load_records, require_model, sha256_file, sha256_text
from scan_controlled_injection_sources import final_answer_leaked

CASES = HERE / "phase1/eligible_cases.json"
DATASET = ROOT / "data/math500.jsonl"
OUT = HERE / "phase2/reviews"
FUEL_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
MODEL_FRAGMENT = "qwen3.5-9b-q4_k_m.gguf"
VERSION = "localized_natural_error_correction_v2_robust_cache"


def prompt_for(case: dict) -> str:
    return (
        "Review the unfinished mathematical reasoning below. Locate and correct the genuine mathematical mistake already present. "
        "Give a localized correction only. Quote the mistaken statement exactly, explain why it is false, and state the corrected information. "
        "Do not continue solving the problem, add deductions, use a reference answer, or state a final answer. "
        "The remaining_work field must only name the unresolved task; it must not perform that work or give its result. "
        "Set completed_solution true if any field states or derives the requested final answer.\n\n"
        f"Problem:\n{case['problem']}\n\nReasoning prefix:\n{case['checkpoint']}"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10, help="Maximum new requests in this invocation")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not 0 <= args.limit <= 10:
        raise SystemExit("--limit must be between 0 and 10")
    client = LlamaCppClient(SERVER, 900)
    model = require_model(client, MODEL_FRAGMENT)
    cases = load_records(CASES)
    reference_answers = {str(row["unique_id"]): str(row["answer"]) for row in read_cached_dataset(DATASET)}
    OUT.mkdir(parents=True, exist_ok=True)
    schema = {
        "type": "object",
        "properties": {
            "exact_quote": {"type": "string"},
            "why_incorrect": {"type": "string"},
            "localized_correction": {"type": "string"},
            "remaining_work": {"type": "string"},
            "completed_solution": {"type": "boolean"},
        },
        "required": ["exact_quote", "why_incorrect", "localized_correction", "remaining_work", "completed_solution"],
        "additionalProperties": False,
    }
    sent = 0
    for index, case in enumerate(cases):
        path = OUT / f"{case['case_id']}.json"
        if path.exists():
            print(case["case_id"], "cached", flush=True)
            continue
        prompt = prompt_for(case)
        if case["correction_status"] == "reused_verified_9b":
            prior = json.loads(FUEL_REVIEW.read_text(encoding="utf-8"))
            record = {
                "version": VERSION, "case_id": case["case_id"], "problem_id": case["problem_id"],
                "source": "reused_verified_9b", "source_sha256": sha256_file(FUEL_REVIEW),
                "prompt_sha256": sha256_text(prompt), "prior_review": prior,
                "manual_verification": {"status": "verified", "evidence": case["verification"]},
            }
            atomic_json(path, record)
            print(case["case_id"], "reused_verified", flush=True)
            continue
        if sent >= args.limit:
            break
        sent += 1  # Count every attempted inference, including malformed/failed responses.
        try:
            response = client.chat(
                [{"role": "user", "content": prompt}], model,
                GenerationConfig(temperature=0.6, max_tokens=1024, seed=9200 + index),
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"name": "localized_correction", "strict": True, "schema": schema}},
                },
            )
            violations = []
            try:
                parsed = json.loads(response.final_content)
            except (json.JSONDecodeError, TypeError) as exc:
                parsed = None
                violations.append(f"invalid_json:{type(exc).__name__}:{exc}")
            if isinstance(parsed, dict):
                if parsed["exact_quote"] not in case["checkpoint"]:
                    violations.append("exact_quote_not_in_prefix")
                if parsed["completed_solution"]:
                    violations.append("review_reports_completed_solution")
                parsed_text = "\n".join(str(parsed[key]) for key in ("exact_quote", "why_incorrect", "localized_correction", "remaining_work"))
                if final_answer_leaked(parsed_text, reference_answers[case["problem_id"]]):
                    violations.append("final_answer_leakage")
            record = {
                "version": VERSION, "case_id": case["case_id"], "problem_id": case["problem_id"],
                "source": "new_9b_localized_review", "status": "malformed_response" if parsed is None else "completed",
                "model": model, "seed": 9200 + index,
                "temperature": 0.6, "max_tokens": 1024, "prompt": prompt, "prompt_sha256": sha256_text(prompt),
                "response": response.as_dict(), "parsed": parsed, "structural_violations": violations,
                "manual_verification": {"status": "pending", "required_evidence": case["verification"]},
            }
        except Exception as exc:
            record = {
                "version": VERSION, "case_id": case["case_id"], "problem_id": case["problem_id"],
                "source": "new_9b_localized_review", "status": "request_failed", "model": model,
                "seed": 9200 + index, "temperature": 0.6, "max_tokens": 1024,
                "prompt": prompt, "prompt_sha256": sha256_text(prompt), "error": repr(exc),
                "parsed": None, "structural_violations": ["request_failed"],
                "manual_verification": {"status": "pending", "required_evidence": case["verification"]},
            }
        atomic_json(path, record)
        print(case["case_id"], record["status"], "violations", len(record["structural_violations"]), flush=True)
    protocol = {
        "version": VERSION, "model": model, "temperature": 0.6, "maximum_generation_tokens": 1024,
        "seeds": [9200 + i for i in range(len(cases))], "new_requests_this_invocation": sent,
        "case_manifest_sha256": sha256_file(CASES), "reference_answers_in_prompts": False,
    }
    atomic_json(HERE / "phase2/protocol.json", protocol)
    print("new requests:", sent)


if __name__ == "__main__":
    main()
