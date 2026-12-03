"""Offline screen of saved natural checkpoints for the existing injection experiment."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from controlled_error_injection import _identity_candidates, _transformation_candidates, inject_rejected_error
from controlled_error_injection import MATH_BLOCK, _parse_math
from dataset import read_cached_dataset
from extractive_natural_compression import checkpoint_eligibility, segment_checkpoint
from run_natural_reasoning_compression import artifact_key, load_json, write_json


ROOT = Path(__file__).resolve().parent
DEST = ROOT / "results/compression/controlled_error_injection/source_screen_v6.json"


def derive_unfinished_prefix(source: str, answer: str) -> dict:
    """Choose an exact source prefix ending after a grounded correction and later math."""
    injection = inject_rejected_error(source, reference_answer=answer)
    if not injection["valid"]:
        return {"valid": False, "reason": injection["reason"]}
    spans = segment_checkpoint("", source)
    after = [s for s in spans if s.source_start > injection["injection_location"]
             and not s.is_meta and re.search(r"[=<>^]|\\frac|\\sqrt|\d", s.text)]
    if len(after) < 3:
        return {"valid": False, "reason": "insufficient_later_math"}
    end = after[2].source_end
    prefix = source[:end].rstrip()
    if len(prefix) < 600:
        return {"valid": False, "reason": "prefix_too_short"}
    if not checkpoint_eligibility(prefix)["eligible"]:
        return {"valid": False, "reason": "prefix_ineligible"}
    if final_answer_leaked(prefix, answer):
        return {"valid": False, "reason": "reference_answer_already_derived"}
    check = inject_rejected_error(prefix, reference_answer=answer)
    if not check["valid"]:
        return {"valid": False, "reason": "prefix_injection_failed"}
    if check["correction"] != injection["correction"]:
        return {"valid": False, "reason": "prefix_changed_correction"}
    return {"valid": True, "prefix": prefix, "injection": check,
            "source_prefix_chars": len(prefix), "source_chars": len(source)}


def final_answer_leaked(checkpoint: str, answer: str) -> bool:
    """Conservative offline answer screen; the answer never enters model context."""
    reference = _parse_math(answer)
    if reference is None:
        return False
    for block in MATH_BLOCK.finditer(checkpoint):
        equation = block.group(1)
        if equation.count("=") != 1:
            continue
        left, right = (part.strip() for part in equation.split("=", 1))
        if not re.fullmatch(r"[A-Za-z]", left):
            continue
        candidate = _parse_math(right)
        if candidate is None:
            continue
        try:
            if candidate.equals(reference) is True:
                return True
        except (TypeError, ValueError):
            pass
    return False


def source_paths() -> list[Path]:
    roots = [ROOT / "results/compression/controlled_error_injection/development/run_b9c2c0348703/checkpoints"]
    roots.extend(sorted((ROOT / "results/compression/extractive_natural_final/development").glob("run_*/checkpoints")))
    roots.extend(sorted((ROOT / "results/compression/natural_reasoning_final/development").glob("run_*/checkpoints")))
    roots.append(ROOT / "results/checkpoints/math500_full/checkpoints")
    return [file for folder in roots for file in sorted(folder.glob("*.json"))]


@lru_cache(maxsize=1)
def _filename_ids() -> dict[str, str]:
    return {f"{artifact_key(str(r['unique_id']))}.json": str(r["unique_id"])
            for r in read_cached_dataset(ROOT / "data/math500.jsonl")}


def source_record(path: Path) -> dict | None:
    envelope = load_json(path)
    if not envelope:
        return None
    payload = envelope.get("payload", envelope)
    if not isinstance(payload, dict):
        return None
    problem_id = envelope.get("problem_id") or payload.get("problem_id") or _filename_ids().get(path.name)
    reasoning = payload.get("checkpoint_reasoning")
    if not isinstance(reasoning, str) or not problem_id:
        return None
    return {"problem_id": str(problem_id), "checkpoint": reasoning, "payload": payload,
            "path": str(path), "model": str(payload.get("model_identifier", "")),
            "sha256": hashlib.sha256(reasoning.encode()).hexdigest()}


def screen() -> dict:
    dataset_path = ROOT / "data/math500.jsonl"
    dataset = {r["unique_id"]: r for r in read_cached_dataset(dataset_path)}
    by_id: dict[str, dict] = {}
    duplicates = 0
    for path in source_paths():
        item = source_record(path)
        if not item or item["problem_id"] not in dataset:
            continue
        pid = item["problem_id"]
        if pid in by_id:
            duplicates += 1
            continue  # 2B roots precede the 4B catalog.
        by_id[pid] = item
    rows = []
    for pid, item in by_id.items():
        record = dataset[pid]
        reasons = []
        if int(record["level"]) not in (4, 5):
            reasons.append("outside_level_4_5")
        if not item["model"].endswith(("Qwen3.5-2B-Q4_K_M.gguf", "Qwen3.5-4B-Q4_K_M.gguf")):
            reasons.append("incompatible_model_provenance")
        eligibility = checkpoint_eligibility(item["checkpoint"])
        if not eligibility["eligible"]:
            reasons.extend(eligibility["violations"])
        if str(item["payload"].get("final_content") or item["payload"].get("checkpoint_final_content") or "").strip():
            reasons.append("final_content_present")
        injection = inject_rejected_error(item["checkpoint"], reference_answer=str(record["answer"])) if not reasons else None
        if injection and not injection["valid"]:
            reasons.append(injection["reason"])
        if injection and injection["valid"]:
            spans = segment_checkpoint(record["problem"], item["checkpoint"])
            later_math = [s for s in spans if s.source_start > injection["injection_location"]
                          and not s.is_meta and re.search(r"[=<>^]|\\frac|\\sqrt|\d", s.text)]
            if len(later_math) < 3:
                reasons.append("insufficient_remaining_math_spans")
            if injection["injection_location"] > len(item["checkpoint"]) * 0.75:
                reasons.append("correction_too_late")
        prefix = derive_unfinished_prefix(item["checkpoint"], str(record["answer"])) if not reasons else None
        rows.append({"problem_id": pid, "level": record["level"], "subject": record["subject"],
                     "source_path": item["path"], "source_sha256": item["sha256"],
                     "checkpoint_model": item["model"], "checkpoint_chars": len(item["checkpoint"]),
                     "mechanical_eligibility": eligibility,
                     "supported_expression_types": dict(Counter(x["kind"] for x in
                         (_identity_candidates(item["checkpoint"]) or _transformation_candidates(item["checkpoint"])))),
                     "injection_valid": bool(injection and injection["valid"]),
                     "injection_type": injection.get("error_type") if injection else None,
                     "injection_location": injection.get("injection_location") if injection else None,
                     "rejection_reasons": reasons, "screen_pass": not reasons,
                     "prefix_valid": bool(prefix and prefix["valid"]),
                     "prefix_reason": prefix.get("reason") if prefix else None,
                     "prefix_chars": prefix.get("source_prefix_chars") if prefix else None,
                     "prefix_sha256": hashlib.sha256(prefix["prefix"].encode()).hexdigest() if prefix and prefix["valid"] else None})
    report = {"screen_version": "saved_natural_sources_v6_all_saved", "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
              "sources_seen": len(source_paths()), "unique_problems": len(by_id), "duplicates_skipped": duplicates,
              "level_4_5": sum(int(r["level"]) in (4, 5) for r in rows),
              "mechanically_eligible": sum(r["mechanical_eligibility"]["eligible"] and int(r["level"]) in (4, 5) for r in rows),
              "valid_injections": sum(r["injection_valid"] and int(r["level"]) in (4, 5) for r in rows),
              "screen_pass": sum(r["screen_pass"] for r in rows),
              "valid_unfinished_prefixes": sum(r["prefix_valid"] for r in rows),
              "expression_types": dict(Counter(k for r in rows if int(r["level"]) in (4, 5)
                                               for k, v in r["supported_expression_types"].items() for _ in range(v))),
              "rejections": dict(Counter(reason for r in rows for reason in r["rejection_reasons"])),
              "prefix_rejections": dict(Counter(r["prefix_reason"] for r in rows if r["screen_pass"] and not r["prefix_valid"])),
              "rows": rows}
    write_json(DEST, report)
    return report


if __name__ == "__main__":
    report = screen()
    print({key: report[key] for key in ("sources_seen", "unique_problems", "level_4_5",
                                    "mechanically_eligible", "valid_injections", "screen_pass",
                                    "valid_unfinished_prefixes", "prefix_rejections", "rejections")})
