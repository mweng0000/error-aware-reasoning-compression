"""Task A: three policy rankings followed by deterministic budget packing."""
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
OUT = HERE / "phase1_ranked"
SOURCE_COHORT = ROOT / "prompted_self_correction/experiment_9b/cohort.json"
SOURCE_REVIEW = ROOT / "prompted_self_correction/experiment_9b/reviews/02.json"
MODEL_FRAGMENT = "qwen3.5-9b-q4_k_m.gguf"
BUDGET = 256
POLICIES = {
    "standard": "Rank all statements by usefulness for continuing the solution. Error retention is unrestricted.",
    "correction_only": "Rank useful progress and verified corrective information highest. The rejected mistake must not be retained in the resulting summary.",
    "error_aware": "Rank useful progress, the explicitly rejected mistake, and its verified correction highest while preserving enough context to continue.",
}


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
    temporary.replace(path)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def count(client: LlamaCppClient, text: str) -> int:
    result = client.count_tokens(text)
    if not result.available or result.token_count is None:
        raise RuntimeError(f"Tokenizer unavailable: {result.error}")
    return result.token_count


def build_statements() -> list[dict[str, Any]]:
    cohort = json.loads(SOURCE_COHORT.read_text(encoding="utf-8"))[2]
    review = json.loads(SOURCE_REVIEW.read_text(encoding="utf-8"))["response"]["final_content"]
    original = cohort["reasoning"]
    source_checks = ["12,000", "48", "15", "1/33", r"\frac{1}{15} - \frac{1}{48}"]
    assert all(item in original + review for item in source_checks)
    rows = [
        ("S01", "Total distance driven: $12,000$ miles.", [], "progress", "G_FACTS"),
        ("S02", "Hybrid efficiency: $48$ miles per gallon.", [], "progress", "G_FACTS"),
        ("S03", "SUV efficiency: $15$ miles per gallon.", [], "progress", "G_FACTS"),
        ("S04", "Goal: find the difference in gallons used by the two vehicles.", ["S01", "S02", "S03"], "progress", "G_GOAL"),
        ("S05", r"Use $\text{Gallons}=\frac{\text{Miles}}{\text{Miles per Gallon}}$.", [], "progress", "G_FORMULA"),
        ("S06", "SUV fuel use is represented by $12,000/15$ gallons.", ["S01", "S03", "S05"], "progress", "G_SUV"),
        ("S07", "Hybrid fuel use is represented by $12,000/48$ gallons.", ["S01", "S02", "S05"], "progress", "G_HYBRID"),
        ("S08", r"Savings is $\text{Gallons}_{\text{SUV}}-\text{Gallons}_{\text{Hybrid}}$.", ["S06", "S07"], "progress", "G_SAVINGS"),
        ("S09", "REJECTED MISTAKE from the original reasoning:", [], "error_label", "G_ERROR"),
        ("S10", r"$48-15=33$ mpg; therefore gallons saved per mile is $1/33$, and total saved is $12,000\times(1/33)$.", ["S09"], "rejected_error", "G_ERROR"),
        ("S11", "VERIFIED CORRECTION from the prompted mathematical review:", [], "correction_label", "G_CORRECTION"),
        ("S12", "MPG is a rate; compare fuel volume per mile rather than subtracting MPG values.", ["S11"], "correction", "G_CORRECTION"),
        ("S13", r"Use $\frac{1}{15}-\frac{1}{48}$ gallons per mile instead of $1/33$.", ["S11", "S12"], "correction", "G_CORRECTION"),
    ]
    return [
        {"id": sid, "text": text, "dependencies": deps, "role": role, "group": group, "order": i}
        for i, (sid, text, deps, role, group) in enumerate(rows)
    ]


def closure(seed: str, by_id: dict[str, dict[str, Any]]) -> set[str]:
    group = by_id[seed]["group"]
    result = {sid for sid, row in by_id.items() if row["group"] == group}
    pending = list(result)
    while pending:
        sid = pending.pop()
        for dep in by_id[sid]["dependencies"]:
            dep_group = by_id[dep]["group"]
            for member, row in by_id.items():
                if row["group"] == dep_group and member not in result:
                    result.add(member); pending.append(member)
    return result


def reconstruct(statements: list[dict[str, Any]], selected: set[str]) -> str:
    return "\n".join(row["text"] for row in statements if row["id"] in selected)


def pack(policy: str, ranking: list[str], statements: list[dict[str, Any]], client: LlamaCppClient) -> dict[str, Any]:
    by_id = {row["id"]: row for row in statements}
    selected: set[str] = set()
    decisions = []
    for sid in ranking:
        group = closure(sid, by_id)
        if group <= selected:
            decisions.append({"ranked_id": sid, "group_ids": sorted(group), "decision": "already_selected"})
            continue
        if policy == "correction_only" and any(by_id[item]["role"] in {"error_label", "rejected_error"} for item in group):
            decisions.append({"ranked_id": sid, "group_ids": sorted(group), "decision": "policy_excluded_rejected_error"})
            continue
        proposal = selected | group
        text = reconstruct(statements, proposal)
        tokens = count(client, text)
        if tokens <= BUDGET:
            selected = proposal
            decisions.append({"ranked_id": sid, "group_ids": sorted(group), "decision": "selected", "proposal_tokens": tokens})
        else:
            decisions.append({"ranked_id": sid, "group_ids": sorted(group), "decision": "skipped_over_budget", "proposal_tokens": tokens})
    summary = reconstruct(statements, selected)
    return {"selected_ids": [row["id"] for row in statements if row["id"] in selected], "summary": summary, "summary_token_count": count(client, summary), "packing_decisions": decisions}


def prompt(policy: str, statements: list[dict[str, Any]]) -> str:
    visible = [{k: row[k] for k in ("id", "token_cost", "dependencies", "group", "role", "text")} for row in statements]
    return (
        "Rank every statement ID exactly once, in descending order of mathematical usefulness under the stated policy. "
        "Return JSON only as {\"ranked_ids\":[...]}. Do not summarize, rewrite, solve, or calculate. "
        "Python will pack atomic dependency groups within 256 actual model tokens, skip groups that do not fit, and restore source order.\n\n"
        f"Policy: {POLICIES[policy]}\n\nIdentical source statements:\n" + json.dumps(visible, ensure_ascii=False, indent=2)
    )


def main() -> None:
    client = LlamaCppClient("http://127.0.0.1:8080", 900)
    model = client.discover_model()
    if MODEL_FRAGMENT not in model.lower():
        raise SystemExit(f"Loaded model is not Qwen3.5-9B Q4_K_M: {model}")
    statements = build_statements()
    for row in statements:
        row["token_cost"] = count(client, row["text"])
    OUT.mkdir(parents=True, exist_ok=True)
    statement_path = OUT / "statements.json"
    if statement_path.exists():
        assert json.loads(statement_path.read_text(encoding="utf-8")) == statements
    else:
        atomic_json(statement_path, statements)
    metadata = {"model": model, "model_sha256": sha256(Path(model)), "temperature": 0.6, "seed": 42, "budget": BUDGET, "policies": POLICIES, "source_cohort_sha256": sha256(SOURCE_COHORT), "source_review_sha256": sha256(SOURCE_REVIEW)}
    meta_path = OUT / "protocol.json"
    if meta_path.exists():
        assert json.loads(meta_path.read_text(encoding="utf-8")) == metadata
    else:
        atomic_json(meta_path, metadata)
    valid_ids = [row["id"] for row in statements]
    for policy in POLICIES:
        path = OUT / f"{policy}.json"
        if path.exists():
            print(policy, "cached")
            continue
        selector_prompt = prompt(policy, statements)
        response = client.chat(
            [{"role": "user", "content": selector_prompt}], model,
            GenerationConfig(temperature=0.6, max_tokens=256, seed=42),
            extra_body={"chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "ranking", "strict": True, "schema": {"type": "object", "properties": {"ranked_ids": {"type": "array", "minItems": len(valid_ids), "maxItems": len(valid_ids), "items": {"type": "string", "enum": valid_ids}}}, "required": ["ranked_ids"], "additionalProperties": False}}}},
        )
        violations = []
        try:
            parsed = json.loads(response.final_content)
            ranking = parsed.get("ranked_ids") if isinstance(parsed, dict) else None
        except json.JSONDecodeError as exc:
            ranking = None; violations.append(f"invalid_json:{exc}")
        if not isinstance(ranking, list) or not all(isinstance(item, str) for item in ranking):
            violations.append("ranking_not_string_list")
            ranking = []
        if len(ranking) != len(set(ranking)):
            violations.append("duplicate_ids")
        if set(ranking) != set(valid_ids):
            violations.append("ranking_not_exact_permutation")
        packed = pack(policy, ranking, statements, client) if not violations else None
        atomic_json(path, {"policy": policy, "prompt": selector_prompt, "response": response.as_dict(), "ranking": ranking, "ranking_violations": violations, "packed": packed})
        print(policy, "ranking_valid", not violations, "tokens", packed["summary_token_count"] if packed else None)


if __name__ == "__main__":
    main()
