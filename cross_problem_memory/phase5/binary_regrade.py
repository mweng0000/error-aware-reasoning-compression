"""Regrade cached Phase 5 calibration responses offline without touching raw files."""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from .binary_grade import REVIEW_PATH, VERSION, grade_response
from .workflow import checked_run, existing_or_write, read


def regrade_binary(run: Path) -> Path:
    manifest, calibration, _ = checked_run(run)
    review = read(REVIEW_PATH)
    identified = {item["id"]: item for item in review["identified"]}
    absent = {rid for ids in review["not_identified"].values() for rid in ids}
    if len(identified) != len(review["identified"]) or identified.keys() & absent:
        raise ValueError("Duplicate or contradictory unknown-response review entries")
    source_regrade = run / "calibration_regrade_v3.json"
    old = read(source_regrade) if source_regrade.exists() else None
    if old is not None and old.get("dataset_fingerprint") != manifest["fingerprint"]:
        raise ValueError("Prior regrade belongs to another dataset")
    if manifest["fingerprint"] == review["dataset_fingerprint"]:
        if old is None:
            raise ValueError("The 120-response review requires its prior offline regrade")
        unknown = {item["id"] for item in old["records"] if item["regraded"]["correctness"] == "unknown"}
        if unknown != identified.keys() | absent or len(unknown) != 44:
            raise ValueError("The frozen 44-response review does not cover every unknown")
    records = []
    per_family = defaultdict(Counter)
    for row in calibration:
        path = run / "calibration_responses" / (row["id"] + ".json")
        if not path.exists():
            raise ValueError(f"Missing cached response: {path}")
        saved = read(path)
        if (saved.get("id") != row["id"] or saved.get("family") != row["family"]
                or saved.get("dataset_fingerprint") != manifest["fingerprint"]
                or "qwen3.5-2b-q4_k_m" not in str(saved.get("model", "")).casefold()):
            raise ValueError(f"Response does not match frozen calibration: {path}")
        original = saved.get("answer_evaluation") or {}
        reviewed = identified.get(row["id"])
        if reviewed and reviewed["evidence"] not in (saved.get("response") or {}).get("final_content", ""):
            if manifest["fingerprint"] == review["dataset_fingerprint"]:
                raise ValueError(f"Frozen answer excerpt is absent: {row['id']}")
            reviewed = None  # A different run may have a different response for this ID.
        if manifest["fingerprint"] == review["dataset_fingerprint"] and row["id"] in absent:
            response = saved.get("response")
            if response is None:
                grade = grade_response(None, row["answer"], row["question"])
            else:
                grade = {"score": "FAIL", "failure_category":
                         "truncated_without_correct_final_answer" if response.get("truncated") else "missing_final_answer",
                         "final_answer": None, "method": "reviewed_no_identifiable_final"}
        else:
            grade = grade_response(saved.get("response"), row["answer"], row["question"], reviewed)
        records.append({"id": row["id"], "family": row["family"],
                        "response_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "original_grade": original, "binary_grade": grade})
        per_family[row["family"]][grade["score"]] += 1
        if grade["failure_category"]:
            per_family[row["family"]][grade["failure_category"]] += 1
    summary = {family: {"PASS": counts["PASS"], "FAIL": counts["FAIL"],
                        "failure_categories": {name: n for name, n in counts.items()
                                               if name not in ("PASS", "FAIL")}}
               for family, counts in sorted(per_family.items())}
    output = {"dataset_fingerprint": manifest["fingerprint"], "evaluation_version": VERSION,
              "source_regrade_sha256": hashlib.sha256(source_regrade.read_bytes()).hexdigest() if old else None,
              "unknown_review_sha256": hashlib.sha256(REVIEW_PATH.read_bytes()).hexdigest(),
              "method": "offline pass/fail grading of cached responses; no inference or conceptual-error labels",
              "totals": {"PASS": sum(x["PASS"] for x in summary.values()),
                         "FAIL": sum(x["FAIL"] for x in summary.values())},
              "by_family": summary, "records": records}
    target = run / "calibration_binary_regrade_v2.json"
    existing_or_write(target, output)
    print(f"Offline binary regrade written: {target}")
    return target
