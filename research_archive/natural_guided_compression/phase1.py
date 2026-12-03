"""Phase 1: Qwen3.5-9B selects IDs; Python reconstructs verbatim summaries."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import GenerationConfig
from evaluation import extract_boxed_answer
from inference import LlamaCppClient

HERE = Path(__file__).resolve().parent
SOURCE_COHORT = ROOT / "prompted_self_correction/experiment_9b/cohort.json"
SOURCE_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
MODEL_FRAGMENT = "qwen3.5-9b-q4_k_m.gguf"
BUDGET = 256
POLICIES = {
    "standard": (
        "Select the most useful mathematical information for continuing the solution. "
        "Error retention is unrestricted."
    ),
    "correction_only": (
        "Select useful mathematical information and the verified correction. "
        "Exclude S09, the rejected mistake."
    ),
    "error_aware": (
        "Select useful mathematical information, S09 (the explicitly rejected mistake), "
        "and S10 (its verified correction)."
    ),
}


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_source() -> tuple[dict[str, Any], dict[str, Any]]:
    cohort = json.loads(SOURCE_COHORT.read_text(encoding="utf-8"))
    source = cohort[2]
    review = json.loads(SOURCE_REVIEW.read_text(encoding="utf-8"))
    assert source["problem_id"] == review["problem_id"] == "test/prealgebra/2037.json"
    original = source["reasoning"]
    correction = review["response"]["final_content"]
    assert "Gallons saved per mile: $1/33$ gallons." in original
    assert r"$\frac{1}{15} - \frac{1}{48}$" in correction
    assert extract_boxed_answer(original + correction) is None
    return source, review


def build_statements(source: dict[str, Any], review: dict[str, Any]) -> list[dict[str, Any]]:
    original = source["reasoning"]
    review_text = review["response"]["final_content"]
    statements = [
        ("S01", "Total distance driven: $12,000$ miles.", [], "progress"),
        ("S02", "Efficiency of Hybrid car: $48$ miles per gallon (mpg).", [], "progress"),
        ("S03", "Efficiency of SUV: $15$ miles per gallon (mpg).", [], "progress"),
        ("S04", "Goal: Find the difference in gallons used between the two vehicles.", ["S01", "S02", "S03"], "progress"),
        ("S05", r"Formula: $\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$", [], "progress"),
        ("S06", "Calculate the gallons used by the SUV: $12,000 / 15$.", ["S01", "S03", "S05"], "progress"),
        ("S07", "Calculate the gallons used by the Hybrid: $12,000 / 48$.", ["S01", "S02", "S05"], "progress"),
        ("S08", r"Calculate the difference (savings): $\text{Savings} = \text{Gallons}_{\text{SUV}} - \text{Gallons}_{\text{Hybrid}}$.", ["S06", "S07"], "progress"),
        (
            "S09",
            "REJECTED MISTAKE (verbatim from the original reasoning):\n"
            "Efficiency difference: $48 - 15 = 33$ mpg.\n"
            "Gallons saved per mile: $1/33$ gallons.\n"
            r"Total saved: $12,000 \times (1/33)$." + "\n"
            "The verified review identifies this alternative method as mathematically incorrect.",
            [],
            "rejected_error",
        ),
        (
            "S10",
            "VERIFIED CORRECTION (verbatim mathematical content from the review): "
            "Fuel efficiency is a rate, so fuel volume per mile must be compared. "
            r"Use $\frac{1}{15} - \frac{1}{48}$ rather than subtracting MPG values directly.",
            ["S01", "S02", "S03"],
            "correction",
        ),
    ]
    required_original = [
        "Total distance driven: $12,000$ miles.",
        "Efficiency of Hybrid car: $48$ miles per gallon (mpg).",
        "Efficiency of SUV: $15$ miles per gallon (mpg).",
        "Goal: Find the difference in gallons used between the two vehicles.",
        r"$\text{Gallons} = \frac{\text{Miles}}{\text{Miles per Gallon}}$",
        "$12,000 / 15$",
        "$12,000 / 48$",
        r"$\text{Savings} = \text{Gallons}_{\text{SUV}} - \text{Gallons}_{\text{Hybrid}}$",
        "Efficiency difference: $48 - 15 = 33$ mpg.",
        "Gallons saved per mile: $1/33$ gallons.",
        r"Total saved: $12,000 \times (1/33)$.",
    ]
    assert all(item in original for item in required_original)
    assert "mathematically incorrect" in review_text
    assert r"\frac{1}{15} - \frac{1}{48}" in review_text
    return [
        {"id": sid, "text": text, "dependencies": deps, "role": role, "order": i}
        for i, (sid, text, deps, role) in enumerate(statements)
    ]


def count(client: LlamaCppClient, text: str) -> int:
    result = client.count_tokens(text)
    if not result.available or result.token_count is None:
        raise RuntimeError(f"Tokenizer unavailable: {result.error}")
    return result.token_count


def reconstruct(statements: list[dict[str, Any]], selected: list[str]) -> str:
    wanted = set(selected)
    return "\n\n".join(row["text"] for row in statements if row["id"] in wanted)


def validate_selection(
    policy: str, selected: Any, statements: list[dict[str, Any]], client: LlamaCppClient
) -> tuple[list[str] | None, list[str], str | None, int | None]:
    violations: list[str] = []
    valid_ids = {row["id"] for row in statements}
    if not isinstance(selected, list) or not all(isinstance(item, str) for item in selected):
        return None, ["selected_ids_not_string_list"], None, None
    if len(selected) != len(set(selected)):
        violations.append("duplicate_ids")
    unknown = sorted(set(selected) - valid_ids)
    if unknown:
        violations.append(f"invalid_ids:{','.join(unknown)}")
    if violations:
        return None, violations, None, None
    chosen = set(selected)
    by_id = {row["id"]: row for row in statements}
    for sid in selected:
        missing = set(by_id[sid]["dependencies"]) - chosen
        if missing:
            violations.append(f"missing_dependencies:{sid}:{','.join(sorted(missing))}")
    if policy == "correction_only":
        if "S09" in chosen:
            violations.append("correction_only_retained_rejected_mistake")
        if "S10" not in chosen:
            violations.append("correction_only_omitted_verified_correction")
    if policy == "error_aware":
        if "S09" not in chosen:
            violations.append("error_aware_omitted_rejected_mistake")
        if "S10" not in chosen:
            violations.append("error_aware_omitted_verified_correction")
    if not ({"S06", "S07", "S08"} <= chosen):
        violations.append("insufficient_continuation_progress")
    summary = reconstruct(statements, selected)
    tokens = count(client, summary) if summary else 0
    if tokens > BUDGET:
        violations.append(f"over_budget:{tokens}")
    if extract_boxed_answer(summary) is not None or "550" in summary:
        violations.append("final_answer_leakage")
    return selected, violations, summary, tokens


def selector_prompt(policy: str, statements: list[dict[str, Any]], retry: str | None = None) -> str:
    rows = [
        {
            "id": row["id"],
            "token_cost": row["token_cost"],
            "dependencies": row["dependencies"],
            "role": row["role"],
            "text": row["text"],
        }
        for row in statements
    ]
    prompt = (
        "Select statement IDs for a mathematical reasoning summary. Return JSON only as "
        '{"selected_ids":["S01",...]}. Do not write or rewrite summary text. '
        "The reconstructed summary must stay within 256 model tokens; token costs are supplied, "
        "but separators can add tokens, so leave a small margin. Include every dependency of a "
        "selected statement. Preserve enough context and correct progress to continue solving, "
        "without completing the problem or adding deductions.\n\n"
        f"Policy: {POLICIES[policy]}\n\n"
        "All policies receive these identical source statements:\n"
        + json.dumps(rows, ensure_ascii=False, indent=2)
    )
    if retry:
        prompt += f"\n\nThe previous selection was invalid: {retry}. Return a corrected JSON selection."
    return prompt


def main() -> None:
    source, review = load_source()
    client = LlamaCppClient("http://127.0.0.1:8080", 900)
    model = client.discover_model()
    if MODEL_FRAGMENT not in model.lower():
        raise SystemExit(f"Loaded server model is not Qwen3.5-9B Q4_K_M: {model}")
    statements = build_statements(source, review)
    for row in statements:
        row["token_cost"] = count(client, row["text"])
    shared_path = HERE / "phase1" / "statements.json"
    if shared_path.exists():
        assert json.loads(shared_path.read_text(encoding="utf-8")) == statements
    else:
        atomic_json(shared_path, statements)
    protocol = {
        "model": model,
        "model_sha256": sha256(Path(model)),
        "source_cohort_sha256": sha256(SOURCE_COHORT),
        "source_review_sha256": sha256(SOURCE_REVIEW),
        "temperature": 0.6,
        "seed": 42,
        "summary_budget": BUDGET,
        "maximum_selector_requests": 6,
        "policies": POLICIES,
    }
    protocol_path = HERE / "phase1" / "protocol.json"
    if protocol_path.exists():
        assert json.loads(protocol_path.read_text(encoding="utf-8")) == protocol
    else:
        atomic_json(protocol_path, protocol)
    requests_used = 0
    all_valid = True
    for policy in POLICIES:
        final_path = HERE / "phase1" / f"{policy}.json"
        if final_path.exists():
            print(policy, "cached")
            continue
        retry_reason: str | None = None
        accepted: dict[str, Any] | None = None
        attempts: list[dict[str, Any]] = []
        for attempt in range(2):
            requests_used += 1
            if requests_used > 6:
                raise RuntimeError("Phase 1 inference limit exceeded")
            prompt = selector_prompt(policy, statements, retry_reason)
            response = client.chat(
                [{"role": "user", "content": prompt}],
                model,
                GenerationConfig(temperature=0.6, max_tokens=256, seed=42),
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "statement_selection",
                            "strict": True,
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "selected_ids": {
                                        "type": "array",
                                        "items": {"type": "string", "enum": [r["id"] for r in statements]},
                                    }
                                },
                                "required": ["selected_ids"],
                                "additionalProperties": False,
                            },
                        },
                    },
                },
            )
            parse_error = None
            try:
                parsed = json.loads(response.final_content)
                selected_raw = parsed.get("selected_ids") if isinstance(parsed, dict) else None
            except json.JSONDecodeError as exc:
                selected_raw = None
                parse_error = str(exc)
            selected, violations, summary, token_count = validate_selection(
                policy, selected_raw, statements, client
            )
            if parse_error:
                violations.insert(0, f"invalid_json:{parse_error}")
            attempt_row = {
                "attempt": attempt,
                "prompt": prompt,
                "response": response.as_dict(),
                "parsed_selected_ids": selected,
                "violations": violations,
                "reconstructed_summary": summary,
                "summary_token_count": token_count,
            }
            attempts.append(attempt_row)
            if not violations:
                accepted = attempt_row
                break
            retry_reason = "; ".join(violations)
        record = {
            "policy": policy,
            "valid": accepted is not None,
            "accepted_attempt": accepted["attempt"] if accepted else None,
            "selected_ids": accepted["parsed_selected_ids"] if accepted else None,
            "summary": accepted["reconstructed_summary"] if accepted else None,
            "summary_token_count": accepted["summary_token_count"] if accepted else None,
            "attempts": attempts,
        }
        atomic_json(final_path, record)
        all_valid &= record["valid"]
        print(policy, "valid" if record["valid"] else "invalid", record["selected_ids"], record["summary_token_count"])
    print("Phase 1 requests used this invocation:", requests_used)
    print("Mechanical readiness:", "PASS" if all_valid else "FAIL")


if __name__ == "__main__":
    main()
