"""Offline Phase 5 regrading; never modifies cached inference responses."""
from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from evaluation import EVALUATION_VERSION, evaluate_answer
from .workflow import checked_run, existing_or_write, read


def regrade(run: Path) -> None:
    manifest, calibration, _ = checked_run(run)
    records = []
    for row in calibration:
        path = run / "calibration_responses" / (row["id"] + ".json")
        if not path.exists():
            raise ValueError(f"Missing cached response: {row['id']}")
        saved = read(path)
        if (saved.get("id") != row["id"] or saved.get("family") != row["family"]
                or saved.get("dataset_fingerprint") != manifest["fingerprint"]
                or "qwen3.5-2b-q4_k_m" not in str(saved.get("model", "")).casefold()):
            raise ValueError(f"Response does not match the frozen calibration row: {path}")
        response = saved.get("response")
        if response is None:
            new_grade = {"extracted_answer": None, "correctness": "unknown",
                         "evaluation_method": None, "unknown_reason": "request failure"}
        else:
            final = response.get("final_content") or ""
            visible = (response.get("reasoning_content") or "") + "\n" + final
            new_grade = evaluate_answer(final, row["answer"], bool(response.get("truncated"))).as_dict()
            if new_grade["correctness"] == "unknown" and "\\boxed{" in visible:
                new_grade = evaluate_answer(visible, row["answer"], bool(response.get("truncated"))).as_dict()
        records.append({"id": row["id"], "family": row["family"],
                        "reference_answer": row["answer"],
                        "response_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "original_grade": saved.get("answer_evaluation"),
                        "regraded": new_grade})
    before = Counter((x["original_grade"] or {}).get("correctness", "unknown") for x in records)
    after = Counter(x["regraded"]["correctness"] for x in records)
    output = {"dataset_fingerprint": manifest["fingerprint"],
              "evaluation_version": EVALUATION_VERSION,
              "method": "offline read-only regrade of saved final answers; no inference",
              "original_counts": dict(before), "regraded_counts": dict(after),
              "changed_ids": [x["id"] for x in records if (x["original_grade"] or {}).get("correctness") != x["regraded"]["correctness"]],
              "records": records}
    target = run / "calibration_regrade_v3.json"
    existing_or_write(target, output)
    print(f"Offline regrade written: {target}")
