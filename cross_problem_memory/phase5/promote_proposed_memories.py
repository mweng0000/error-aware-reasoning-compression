"""Transfer manually reviewed proposed Phase 5 records into official audit inputs.

No model inference is performed. This command never approves memories.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from .workflow import checked_run, existing_or_write, read, sha

REQUIRED = ("mathematically_correct", "feedback_specificity_correct", "source_grounded",
            "no_evaluation_answer_leakage", "no_level_4_or_5_feedback",
            "useful_information_matched", "compression_no_new_claims",
            "evaluation_opportunity_verified")


def promote(run: Path) -> None:
    manifest, calibration, _ = checked_run(run)
    proposed = read(run / "qualification_review_proposed_v5.json")
    drafts = read(run / "memory_drafts_proposed_v3.json")
    audited = read(run / "memory_audit_proposed_v3.json")
    review = read(run / "memory_manual_review_proposed_v3.json")
    if hashlib.sha256((run/"calibration_binary_regrade_v2.json").read_bytes()).hexdigest() != proposed["binary_regrade_sha256"]:
        raise ValueError("Binary regrade v2 file changed")
    if any(x["dataset_fingerprint"] != manifest["fingerprint"] for x in (proposed,drafts,audited)):
        raise ValueError("Frozen dataset fingerprint mismatch")
    if proposed["binary_regrade_sha256"] != drafts["binary_regrade_sha256"] or proposed["binary_regrade_sha256"] != audited["binary_regrade_sha256"]:
        raise ValueError("Binary regrade provenance mismatch")
    if review.get("memory_audit_sha256") != sha(audited):
        raise ValueError("Manual review refers to stale proposed memories")
    approval_path = run / "memory_user_approval_v3.json"
    if not approval_path.exists():
        raise ValueError("Explicit user approval is required before promoting v3 memories")
    approval = read(approval_path)
    if (approval.get("memory_audit_sha256") != sha(audited)
            or approval.get("ai_review_sha256") != sha(review)
            or approval.get("approval_scope") != "promote Phase 5 v3 memories, audit, and approve; no evaluation inference"
            or not approval.get("approved_by")):
        raise ValueError("User approval does not match these reviewed v3 memories")
    if set(proposed["families"]) != set(drafts["families"]) or set(proposed["families"]) != set(audited["family_memories"]):
        raise ValueError("Family set differs across proposed records")
    items = review.get("reviews",[])
    if len(items) != len(proposed["families"]) or {x["family"] for x in items} != set(proposed["families"]):
        raise ValueError("Exactly one manual review required per family")
    for item in items:
        if not item.get("reviewer") or not item.get("trivial_substitution_risk_review") or any(item.get(f) is not True for f in REQUIRED):
            raise ValueError(f"Human review incomplete: {item['family']}")
    calibration_ids={r["id"]:r for r in calibration}
    qualified={}
    for family,record in proposed["families"].items():
        evidence=record["evidence"]
        if len({x["id"] for x in evidence}) < 2 or not any(x["wrong_final_caused_by_mistake"] for x in evidence):
            raise ValueError(f"Qualification rule not met: {family}")
        if any(calibration_ids[x["id"]]["family"] != family for x in evidence):
            raise ValueError("Evidence is not from this family's calibration")
        qualified[family]={"misconception_id":record["misconception_id"],
                           "evidence_ids":[x["id"] for x in evidence],
                           "causal_ids":[x["id"] for x in evidence if x["wrong_final_caused_by_mistake"]],
                           "verified_corrections":[record["verified_correction"]],
                           "derivations":[x["derivation"] for x in evidence],
                           "direct_opportunities":record["direct_opportunities"]}
    qualification={"dataset_fingerprint":manifest["fingerprint"],
                   "binary_regrade_sha256":proposed["binary_regrade_sha256"],
                   "manual_review_sha256":sha(review), "qualified":qualified,
                   "qualification_rate":f"{len(qualified)}/10",
                   "user_approval_sha256":sha(approval),
                   "status":"user-approved AI-assisted qualification proposal; official memory audit pending"}
    official_drafts={"dataset_fingerprint":manifest["fingerprint"],
                     "qualification_sha256":sha(qualification),"families":drafts["families"]}
    existing_or_write(run/"qualification.json", qualification)
    existing_or_write(run/"memory_drafts.json", official_drafts)
    print("Human-reviewed proposals transferred; run official memory audit, then complete its separate approval review")


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,required=True)
    a=p.parse_args()
    promote(a.run.resolve())


if __name__=="__main__": main()
