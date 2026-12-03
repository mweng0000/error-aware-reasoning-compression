"""Build review-only Phase 5 memories from the expanded calibration run.

This command makes no inference requests and never creates approved_memories.json.
"""
from __future__ import annotations

import argparse
import hashlib
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

from inference import LlamaCppClient
from cross_problem_memory.run_calibration import atomic_json, preflight
from . import dataset
from .workflow import CONDITIONS, MODEL_REQUIRED, checked_run, memory_texts, read, sha

FAMILIES = ("conditional_probability", "rate_problems", "combinatorics")
SOURCE_SPANS = {
    "conditional_probability": [("conditional_probability_04", "2.  **Identify the Given Information:**", "3.  **Define the Events:**")],
    "rate_problems": [("rate_problems_02", "4.  **Analyze Phase 1", "8.  **Double Check")],
    "combinatorics": [("combinatorics_11", "Let's analyze the case where **P is in**", "So, regardless of which P or Q is chosen")],
}

CONTENT = {
    "conditional_probability": {
        "reconstructed_correction": "For this calibration problem, A has 100(9/10) + 1900(1/10) = 90 + 190 = 280 expected positive tests. B has 300(9/10) + 700(1/10) = 270 + 70 = 340. Among all 620 expected positives, 280 are from A, so P(A | positive) = 280/620 = 14/31. The 9/10 sensitivity and 1/10 false-positive rate apply within each community according to disease status; neither rate is P(positive | community).",
        "compressed_correction": "Community and disease status are distinct. Within each community, count positives among residents with the disease and among residents without it. To find the probability of A given a positive test, divide A's positive count by the positive counts from A and B combined.",
        "compressed_rejected": "Rejected previous mistake: treating test sensitivity as the positive-test probability for all of A, and the false-positive rate as that probability for all of B. Both communities contain people with and without the disease.",
        "compressed_error_only": "Previous mistake: test probabilities conditional on disease status were used as though they were conditional on community membership. That identification is invalid.",
        "compressed_conceptual": "Keep community membership and disease status as separate attributes. A positive result can occur for people with or without the disease in either community.",
        "rejected_mistake": "The sensitivity and false-positive rate condition on disease status, not community membership. Neither rate alone describes all members of one community.",
        "removed_correction": "Calibration-specific population and test-rate numbers, the reconstructed 280/620 solution, event labels, and step-by-step setup were removed; the two-status decomposition and positive-count denominator remain.",
        "removed_error_aware": "Calibration-specific population and test-rate numbers, the reconstructed 280/620 solution, and exact erroneous numerical substitutions were removed; the rejected conditioning swap remains.",
        "trivial_substitution_risk": "All ten held-out questions share a two-community diagnostic-test structure. The level-3 memory gives the general counting method, but each question still requires two disease-status counts per community and normalization. Review solution assistance carefully.",
    },
    "rate_problems": {
        "reconstructed_correction": "In this calibration problem, x in the quoted equation is the time worked by A and C after the initial 2 hours, not time from the start. The trace correctly finds x = (29/45)/(7/36) = 116/35 hours for that second phase. Total elapsed time is 2 + x = 186/35 hours.",
        "compressed_correction": "For consecutive work phases, compute work completed in the first phase, then remaining work divided by the second-phase rate. That quotient is only the second-phase duration. Add the already elapsed first-phase duration to obtain total time from the start.",
        "compressed_rejected": "Rejected previous mistake: reporting the remaining-work quotient as total elapsed time, thereby omitting the first phase.",
        "compressed_error_only": "Previous mistake: a duration computed for the later stage was reported as total time from the start. The earlier elapsed stage was omitted.",
        "compressed_conceptual": "A timeline has successive segments. Distinguish a duration measured within one segment from elapsed time measured from the beginning.",
        "rejected_mistake": "The remaining-work quotient measures only the later phase; labeling it total time discards an already elapsed phase.",
        "removed_correction": "The calibration workers' individual rates, exact work fractions, algebraic substitutions, and reconstructed 186/35 total were removed; the phase distinction and final addition remain.",
        "removed_error_aware": "The calibration-specific arithmetic, reconstructed 186/35 total, and verbatim incorrect final durations were removed; the rejected omitted-phase interpretation remains.",
        "trivial_substitution_risk": "Four of ten held-out questions are directly analogous changing-worker problems, and six are travel or relative-speed timelines. The level-3 memory substantially guides the four work problems; evaluate those separately.",
    },
    "combinatorics": {
        "reconstructed_correction": "The quoted size-five calculation assumes exactly one of P and Q is selected: either choice occupies one slot, so the X and Y counts sum to four. This exactly-one argument does not cover an at-least-one constraint, which also permits both P and Q. This is a scope distinction, not a new counting method.",
        "compressed_correction": "For a committee of size n containing exactly one of P and Q, the selected special member occupies one place: X-count plus Y-count equals n-1. Count the two distinct P/Q choices once, then count valid X/Y selections subject to their restrictions.",
        "compressed_rejected": "Rejected previous mistake: using X-count plus Y-count equal to n after a P/Q member had already been selected; this creates oversized committees.",
        "compressed_error_only": "Previous mistake: a selected special member was treated as outside the stated committee size, so some counted committees were too large.",
        "compressed_conceptual": "When counting a restricted committee, each selected person contributes to its stated size. Check that each case represents a committee with exactly that many people.",
        "rejected_mistake": "After selecting exactly one of P and Q in a size-n committee, only n-1 places remain for X and Y. The x+y=n branch counts an extra member.",
        "removed_correction": "The calibration case narrative, specific group sizes, and committee-size-five equations were removed; the general exactly-one slot constraint and one-time special-member choice remain. The at-least-one scope warning is not in the compact text.",
        "removed_error_aware": "The calibration-specific erroneous committee counts and exact bad branch were removed; the rejected extra-slot rule remains. The at-least-one scope warning is not in the compact text.",
        "trivial_substitution_risk": "Six of ten held-out questions require exactly one of P/Q; four ask for at least one and require extra case handling. The level-3 memory directly supplies the size constraint for the six exact-one cases, so report them separately.",
    },
}


def source_text(run: Path, rid: str) -> str:
    raw = read(run / "calibration_responses" / (rid + ".json"))
    response = raw.get("response") or {}
    return (response.get("reasoning_content") or "") + "\n" + (response.get("final_content") or "")


def span(text: str, start: str, end: str) -> str:
    a = text.index(start)
    b = text.index(end, a)
    result = text[a:b].strip()
    if not result:
        raise ValueError("Empty source span")
    return result


def independent_checks() -> dict:
    bayes = [
        (Fraction(80)*Fraction(3,4)+Fraction(720,10), Fraction(240)*Fraction(3,4)+Fraction(960,10), Fraction(11,34)),
        (Fraction(150)*Fraction(4,5)+Fraction(1350,20), Fraction(200)*Fraction(4,5)+Fraction(300,20), Fraction(15,29)),
        (Fraction(180)*Fraction(7,10)+Fraction(720)*Fraction(2,25), Fraction(210)*Fraction(7,10)+Fraction(1890)*Fraction(2,25), Fraction(306,803)),
    ]
    for a,b,expected in bayes:
        assert a/(a+b) == expected
    assert (Fraction(100)*Fraction(9,10)+Fraction(1900,10))/(Fraction(100)*Fraction(9,10)+Fraction(1900,10)+Fraction(300)*Fraction(9,10)+Fraction(700,10)) == Fraction(14,31)
    assert 2 + (1-2*(Fraction(1,9)+Fraction(1,15)))/(Fraction(1,9)+Fraction(1,12)) == Fraction(186,35)
    assert 3 + (1-3*(Fraction(1,11)+Fraction(1,15)))/(Fraction(1,11)+Fraction(1,13)) == Fraction(737,120)
    assert 2*(comb(5,2)*comb(6,2)+comb(5,3)*comb(6,1)) == 420
    assert 2*(comb(7,2)*comb(6,2)+comb(7,3)*comb(6,1)) == 1050
    for nx,ny,expected in ((5,6,420),(7,6,1050)):
        people=[("X",i) for i in range(nx)]+[("Y",i) for i in range(ny)]+[("S",i) for i in range(2)]
        actual=sum(1 for committee in combinations(people,5)
                   if sum(group=="X" for group,_ in committee)>=2
                   and sum(group=="Y" for group,_ in committee)>=1
                   and sum(group=="S" for group,_ in committee)==1)
        assert actual==expected
    return {"method": "Fraction exact arithmetic and exhaustive committee enumeration", "calibration_answers_checked": 8}


def build(run: Path, base_url: str, timeout: float) -> None:
    manifest, calibration, evaluation = checked_run(run)
    proposed = read(run / "proposed_binary_qualification_v2.json")
    regrade = read(run / "calibration_binary_regrade_v2.json")
    regrade_file_sha = hashlib.sha256((run / "calibration_binary_regrade_v2.json").read_bytes()).hexdigest()
    if proposed["binary_regrade_sha256"] != regrade_file_sha:
        raise ValueError("Proposed qualification is not tied to binary regrade v2")
    if proposed["dataset_fingerprint"] != manifest["fingerprint"]:
        raise ValueError("Dataset fingerprint changed")
    if set(proposed["proposed_qualifying_families"]) != set(FAMILIES):
        raise ValueError("Qualification family set changed")
    math_checks = independent_checks()
    client = LlamaCppClient(base_url, timeout)
    model, _ = preflight(base_url, client)
    if MODEL_REQUIRED.casefold() not in model.casefold():
        raise ValueError("Expected Qwen3.5-2B tokenizer")
    calibration_ids = {r["id"]: r for r in calibration}
    binary_by_id = {r["id"]: r for r in regrade["records"]}
    drafts, entries, qualification = {}, {}, {}
    for family in FAMILIES:
        finding = proposed["proposed_qualifying_families"][family]
        evidence = finding["evidence"]
        if len(evidence) < 2 or not any(e["wrong_final_caused_by_mistake"] for e in evidence):
            raise ValueError("Qualification rule not met")
        for e in evidence:
            if calibration_ids[e["id"]]["family"] != family or e["excerpt"] not in source_text(run,e["id"]):
                raise ValueError(f"Evidence not verbatim: {e['id']}")
            binary_row = binary_by_id[e["id"]]
            raw_sha = hashlib.sha256((run/"calibration_responses"/(e["id"]+".json")).read_bytes()).hexdigest()
            if binary_row["response_sha256"] != raw_sha:
                raise ValueError(f"Calibration trace changed: {e['id']}")
            if e["wrong_final_caused_by_mistake"] and (binary_row["binary_grade"]["score"] != "FAIL" or
                binary_row["binary_grade"]["failure_category"] != "incorrect_mathematical_answer"):
                raise ValueError(f"Causal wrong final conflicts with binary grade: {e['id']}")
        correct_source = [{"calibration_id": rid, "excerpt": span(source_text(run,rid), a,b)} for rid,a,b in SOURCE_SPANS[family]]
        rejected_source = [{"calibration_id": e["id"], "excerpt": e["excerpt"]} for e in evidence if family != "conditional_probability" or e["id"] != "conditional_probability_03"]
        spec = {"correct_source":correct_source, "rejected_source":rejected_source,
                "verified_correction":finding["verified_correction"], **CONTENT[family]}
        texts = memory_texts(spec)
        for text in texts.values():
            if any(row["question"] in text for row in evaluation):
                raise ValueError("Evaluation question disclosed in memory")
            if any(row["family"] == family and len(row["answer"]) > 3 and row["answer"] in text
                   for row in evaluation):
                raise ValueError("Held-out answer string appears in memory")
        counts = {name: (0 if not text else client.count_tokens(text).token_count) for name,text in texts.items()}
        if any(counts[c] is None for c in counts):
            raise ValueError("Tokenizer unavailable")
        if any(counts[c] > 256 for c in CONDITIONS if c.startswith("compressed")):
            raise ValueError(f"Compressed budget exceeded in {family}")
        for suffix in ("correction_only", "error_aware"):
            if counts["compressed_"+suffix] >= counts["full_"+suffix]:
                raise ValueError(f"Not genuine compression: {family}, {suffix}")
        assert texts["full_error_aware"].startswith(texts["full_correction_only"])
        assert texts["compressed_error_aware"].startswith(texts["compressed_correction_only"])
        opportunities = [r["id"] for r in evaluation if r["family"] == family]
        direct = ([r["id"] for r in evaluation if r["family"] == family and "exactly one of P and Q" in r["question"]] if family == "combinatorics" else
                  [r["id"] for r in evaluation if r["family"] == family and "work for" in r["question"]] if family == "rate_problems" else opportunities)
        if len(direct) != finding["direct_evaluation_opportunities"]:
            raise ValueError("Frozen evaluation opportunity count differs")
        qualification[family] = {"misconception_id": finding["misconception_id"], "evidence": evidence,
                                 "verified_correction": finding["verified_correction"],
                                 "held_out_opportunities":opportunities, "direct_opportunities":direct,
                                 "status":"proposed; requires human review"}
        drafts[family] = spec
        entries[family] = {"texts":texts, "token_counts":counts,
                           "compression": {p:{"original_tokens":counts["full_"+p],
                                               "compressed_tokens":counts["compressed_"+p],
                                               "saved_tokens":counts["full_"+p]-counts["compressed_"+p],
                                               "saved_percent":round(100*(1-counts["compressed_"+p]/counts["full_"+p]),2)} for p in ("correction_only","error_aware")},
                           "feedback_levels":{"no_memory":0,"full_correction_only":3,"full_error_aware":3,
                                              "compressed_correction_only":3,"compressed_error_aware":3,
                                              "compressed_error_only":1,"compressed_conceptual":2},
                           "source_spans":correct_source,"rejected_source":rejected_source,
                           "removed_information":{"correction_only":spec["removed_correction"],"error_aware":spec["removed_error_aware"]},
                           "trivial_substitution_risk":spec["trivial_substitution_risk"],
                           "held_out_opportunities":opportunities,"direct_opportunities":direct}
    meta = {"status":"proposed; no human approval", "model":model,
            "dataset_fingerprint":manifest["fingerprint"], "proposed_qualification_sha256":sha(proposed),
            "binary_regrade_sha256":regrade_file_sha, "math_checks":math_checks,
            "calibration_only_sources":True, "semantic_review_required":True}
    artifact = {**meta, "family_memories":entries}
    review = {"memory_audit_sha256":sha(artifact), "reviews":[{"family":f,"reviewer":"",
              "mathematically_correct":False,"feedback_specificity_correct":False,"source_grounded":False,
              "no_evaluation_answer_leakage":False,"no_level_4_or_5_feedback":False,
              "useful_information_matched":False,"compression_no_new_claims":False,
              "evaluation_opportunity_verified":False,"trivial_substitution_risk_review":"","notes":""} for f in FAMILIES]}
    outputs = {"qualification_review_proposed_v5.json":{**meta,"families":qualification},
               "memory_drafts_proposed_v3.json":{**meta,"families":drafts},
               "memory_audit_proposed_v3.json":artifact}
    for name,obj in outputs.items():
        path = run/name
        if path.exists() and read(path) != obj:
            raise ValueError(f"Existing artifact differs; refusing overwrite: {path}")
        if not path.exists(): atomic_json(path,obj)
    review_path = run/"memory_manual_review_proposed_v3.json"
    if review_path.exists():
        current_review=read(review_path)
        if (current_review.get("memory_audit_sha256") != sha(artifact)
                or {r["family"] for r in current_review.get("reviews",[])} != set(FAMILIES)):
            raise ValueError("Proposed review is stale; refusing overwrite")
    else:
        atomic_json(review_path,review)
    report = render_report(meta,qualification,entries)
    report_path = run/"memory_review_report_proposed_v3.md"
    if report_path.exists() and report_path.read_text(encoding="utf-8") != report:
        raise ValueError("Existing report differs; refusing overwrite")
    if not report_path.exists(): report_path.write_text(report,encoding="utf-8")
    print(f"Prepared proposed memories for {len(FAMILIES)} families using {model}; human approval remains pending")


def render_report(meta:dict, qualification:dict, entries:dict) -> str:
    lines = ["# Phase 5 final proposed memory review", "", "Status: **assistant-prepared; human approval pending**. No inference was run.",
             "", f"Dataset fingerprint: `{meta['dataset_fingerprint']}`", f"Model tokenizer: `{meta['model']}`", "",
             "The correction-only and error-aware pairs have identical correct information; the error-aware member adds explicitly rejected prior reasoning. Correction-only guidance can implicitly discourage a wrong approach, while error-aware memory explicitly records rejected reasoning. Full sources label verbatim calibration excerpts separately from reconstructed, independently checked correction. Token counts use the loaded Qwen3.5-2B tokenizer. Automated checks do not establish semantic approval.", ""]
    for family in FAMILIES:
        q,e = qualification[family],entries[family]
        lines += [f"## {family}", "", f"Misconception: `{q['misconception_id']}`", "",
                  f"Held-out opportunities: {len(q['held_out_opportunities'])}; direct analogues: {len(q['direct_opportunities'])} ({', '.join(q['direct_opportunities'])}).", "",
                  "### Calibration evidence", ""]
        for x in q["evidence"]:
            lines += [f"- `{x['id']}`: “{x['excerpt']}” Final `{x['final_answer']}`; verified `{x['correct_answer']}`. Causal incorrect final: {x['wrong_final_caused_by_mistake']}. {x['derivation']}"]
        lines += ["", "Verified transferable correction: " + q["verified_correction"], "", "### Source provenance", ""]
        for s in e["source_spans"]: lines += [f"- Correct reasoning from `{s['calibration_id']}`: verbatim excerpt included in full memories below."]
        for s in e["rejected_source"]: lines += [f"- Rejected reasoning from `{s['calibration_id']}`: “{s['excerpt']}”"]
        lines += ["", "### Complete memory texts", ""]
        for condition in CONDITIONS:
            if condition == "no_memory": continue
            lines += [f"#### {condition} — {e['token_counts'][condition]} tokens, feedback level {e['feedback_levels'][condition]}", "", "```text",e["texts"][condition],"```",""]
        lines += ["### Compression and review concerns", ""]
        for policy,stats in e["compression"].items():
            lines += [f"- {policy}: {stats['original_tokens']} → {stats['compressed_tokens']} tokens; saved {stats['saved_tokens']} ({stats['saved_percent']}%). Removed: {e['removed_information'][policy]}"]
        if family == "conditional_probability":
            lines += ["- Source limitation: the calibration trace supplies accurate community and disease-status extraction, but no complete correct Bayes calculation. The worked 14/31 solution is independently reconstructed from that calibration problem and explicitly labeled as such; it is not model-generated reasoning."]
        lines += [f"- Assistance risk: {e['trivial_substitution_risk']}",
                  "- Leakage audit: no exact frozen evaluation question or held-out answer string longer than three characters appears in a memory. No held-out answer was used to write a memory. Short numeric coincidences and semantic solution disclosure require human review.",
                  "- Feedback specificity: error-only identifies the earlier wrong approach without a replacement formula; conceptual gives a general invariant without an explicit calculation; correction-only and error-aware supply a transferable method (level 3).", ""]
    lines += ["## Analysis plan", "", "Report final-answer accuracy for all 30 frozen evaluation problems (10 per family). Report conceptual-error recurrence separately for the 20 directly analogous problems (10 conditional probability, 4 rate problems, 6 combinatorics). Keep binary PASS/FAIL grading and pair seeds within each independent problem.", "", "## Approval gate", "", "Review `memory_manual_review_proposed_v3.json` and the source traces. This file is a blank template. The official `approved_memories.json` is intentionally absent; evaluation remains gated.", ""]
    return "\n".join(lines)


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:8080")
    p.add_argument("--timeout",type=float,default=30)
    a=p.parse_args()
    build(a.run,a.base_url,a.timeout)


if __name__ == "__main__": main()
