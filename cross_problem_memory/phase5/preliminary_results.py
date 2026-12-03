"""Offline preliminary summary of the frozen Phase 5 evaluation responses.

This is a descriptive report. It never calls the model or changes response files.
Recurrence remains unknown unless an evidence-backed review file is supplied.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .workflow import (CONDITIONS, EVALUATION_PROMPT_VERSION, GENERATION, SEEDS,
                       checked_run, evaluation_prompt_for, read, sha)

RECURRENCE = {"repeated_uncorrected", "repeated_then_corrected", "not_repeated", "unknown"}


def summarize(run: Path) -> str:
    manifest, _, evaluation = checked_run(run)
    approved = read(run/"approved_memories.json")
    protocol = read(run/"evaluation_protocol.json")
    if protocol["approved_memories_sha256"] != sha(approved) or protocol["planned_requests"] != 420:
        raise ValueError("Approved protocol differs from frozen 420-request design")
    families = approved["family_memories"]
    rows = [r for r in evaluation if r["family"] in families]
    if len(rows) != 30 or len(families) != 3:
        raise ValueError("Unexpected evaluation family/problem count")
    review_path = run/"preliminary_recurrence_review.json"
    reviews = read(review_path) if review_path.exists() else {"records":{}}
    seen, wrong_keys, counts, pairs, rec_counts = set(),set(),defaultdict(Counter),defaultdict(dict),defaultdict(Counter)
    for row in rows:
        for seed in SEEDS:
            for condition in CONDITIONS:
                key=f"{row['id']}__{condition}__seed_{seed}"
                path=run/"evaluation_responses"/(key+".json")
                if not path.exists(): raise ValueError(f"Missing response {key}")
                x=read(path)
                if x["key"] != key or x["dataset_fingerprint"] != manifest["fingerprint"] or x["generation"] != GENERATION[seed]:
                    raise ValueError(f"Protocol mismatch: {key}")
                expected_memory=families[row["family"]]["texts"][condition]
                if (x["model"] != approved["model"] or x["memory"] != expected_memory
                        or x.get("prompt_version") != EVALUATION_PROMPT_VERSION
                        or x.get("prompt") != evaluation_prompt_for(row["question"],expected_memory)):
                    raise ValueError(f"Model/memory mismatch: {key}")
                score=x["binary_answer_evaluation"]["score"]
                if score not in ("PASS","FAIL"): raise ValueError(f"Invalid binary grade: {key}")
                group=counts[(row["family"],condition)]
                group[score]+=1
                group[x["binary_answer_evaluation"].get("failure_category") or "no_failure"]+=1
                if x["binary_answer_evaluation"].get("failure_category")=="incorrect_mathematical_answer": wrong_keys.add(key)
                response=x.get("response") or {}
                group["truncated"]+=bool(response.get("truncated"))
                group["request_failure"]+=bool(x.get("request_failure"))
                for field in ("prompt_tokens","completion_tokens","total_tokens","elapsed_seconds"):
                    value=response.get(field)
                    if isinstance(value,(int,float)): group[field]+=value
                item=reviews.get("records",{}).get(key,{"recurrence":"unknown"})
                label=item.get("recurrence","unknown")
                if label not in RECURRENCE: raise ValueError(f"Invalid recurrence label: {key}")
                if label.startswith("repeated"):
                    trace=(response.get("reasoning_content") or "")+"\n"+(response.get("final_content") or "")
                    if not item.get("evidence") or item["evidence"] not in trace:
                        raise ValueError(f"Repeated-error claim lacks verbatim evidence: {key}")
                if item.get("target_caused_incorrect_final") and (label != "repeated_uncorrected" or
                    x["binary_answer_evaluation"].get("failure_category") != "incorrect_mathematical_answer"):
                    raise ValueError(f"Causal-error claim conflicts with binary grade: {key}")
                rec_counts[(row["family"],condition)][label]+=1
                pairs[(row["family"],row["id"])][(condition,seed)]=score
                seen.add(key)
    if len(seen)!=420: raise ValueError("Incomplete response set")
    if wrong_keys - set(reviews.get("records",{})):
        raise ValueError("Preliminary review lacks one or more explicitly wrong final answers")
    lines=["# Phase 5 preliminary results", "", "Qwen3.5-2B Q4_K_M; 30 independent problems, seven conditions, two matched seeds; 420 saved requests. Binary PASS/FAIL is the final-answer measure. Seeds are repeated trials, not independent problems.", "",
           "The requested 2,048-token thinking budget was sent with each request; actual server enforcement is unverified. Seconds below are summed per-request inference durations, not wall-clock runtime; two requests can run concurrently.", "",
           f"All {len(wrong_keys)} responses with an explicitly incorrect final mathematical answer received an AI-assisted trace review. {sum(bool(reviews['records'][key].get('target_caused_incorrect_final')) for key in wrong_keys)} of those wrong finals are attributable to the calibrated target misconception. Other recurrence classifications remain unknown unless separately supported by an inspected trace; this is a preliminary audit, not human verification.", "",
           "## Accuracy, truncation, and computation by family and condition", "",
           "| Family | Condition | PASS | FAIL | Wrong final | Truncated without correct final | Missing final | Parse failure | Inference failure | Truncated | Input tokens | Generated tokens | Total tokens | Seconds | Memory tokens |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for family in families:
        for condition in CONDITIONS:
            c=counts[(family,condition)]
            mt=families[family]["token_counts"][condition]
            lines.append(f"| {family} | {condition} | {c['PASS']} | {c['FAIL']} | {c['incorrect_mathematical_answer']} | {c['truncated_without_correct_final_answer']} | {c['missing_final_answer']} | {c['extraction_or_parsing_failure']} | {c['inference_failure']} | {c['truncated']} | {c['prompt_tokens']} | {c['completion_tokens']} | {c['total_tokens']} | {c['elapsed_seconds']:.1f} | {mt} |")
    lines += ["", "## Aggregate condition totals", "", "Each condition has 60 trials across 30 independent problems. Family-level results above remain the primary descriptive comparison.", "",
              "| Condition | PASS | FAIL | Truncated | Input tokens | Generated tokens | Total tokens | Seconds |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for condition in CONDITIONS:
        c=Counter()
        for family in families: c.update(counts[(family,condition)])
        lines.append(f"| {condition} | {c['PASS']} | {c['FAIL']} | {c['truncated']} | {c['prompt_tokens']} | {c['completion_tokens']} | {c['total_tokens']} | {c['elapsed_seconds']:.1f} |")
    lines += ["", "## Paired compressed-policy comparison", "", "For each independent problem, compare the number of PASS outcomes across its two matched seeds. Ties include problems where both policies fail both seeds.", "",
              "| Family | Correction-only better | Error-aware better | Tied |",
              "|---|---:|---:|---:|"]
    for family in families:
        better=Counter()
        for row in rows:
            if row["family"]!=family: continue
            pair=pairs[(family,row["id"])]
            correction=sum(pair[("compressed_correction_only",seed)]=="PASS" for seed in SEEDS)
            error=sum(pair[("compressed_error_aware",seed)]=="PASS" for seed in SEEDS)
            better["correction" if correction>error else "error" if error>correction else "tie"]+=1
        lines.append(f"| {family} | {better['correction']} | {better['error']} | {better['tie']} |")
    lines += ["", "## Directly analogous problem recurrence", "", "The designated direct subset has 20 independent problems: 10 conditional probability, 4 rate, and 6 combinatorics. Counts below are seed trials. Unknown means recurrence has not been established from a complete trace audit.", "",
              "| Family | Condition | Direct problems | Repeated uncorrected | Repeated then corrected | Not repeated | Unknown | Target-caused wrong finals |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    qualification=read(run/"qualification.json")
    for family in families:
        direct=set(qualification["qualified"][family]["direct_opportunities"])
        for condition in CONDITIONS:
            # A separate review is needed to claim a recurrence on the direct subset.
            c=Counter()
            for row in rows:
                if row["id"] not in direct: continue
                for seed in SEEDS:
                    key=f"{row['id']}__{condition}__seed_{seed}"
                    reviewed=reviews.get("records",{}).get(key,{})
                    c[reviewed.get("recurrence","unknown")]+=1
                    c["target_causal_incorrect"]+=bool(reviewed.get("target_caused_incorrect_final"))
            lines.append(f"| {family} | {condition} | {len(direct)} | {c['repeated_uncorrected']} | {c['repeated_then_corrected']} | {c['not_repeated']} | {c['unknown']} | {c['target_causal_incorrect']} |")
    lines += ["", "## Memory compression", "", "| Family | Policy | Full tokens | Compressed tokens | Saved | Reduction |", "|---|---|---:|---:|---:|---:|"]
    for family, spec in families.items():
        for policy in ("correction_only","error_aware"):
            full=spec["token_counts"]["full_"+policy]
            compressed=spec["token_counts"]["compressed_"+policy]
            lines.append(f"| {family} | {policy} | {full} | {compressed} | {full-compressed} | {100*(full-compressed)/full:.2f}% |")
    lines += ["", "## Independent problem-level accuracy", "", "Each cell is the number of PASS outcomes across the two matched seeds (0–2).", "",
              "| Family | Problem | No memory | Full correction | Full error-aware | Compressed correction | Compressed error-aware | Error-only | Conceptual |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        pair=pairs[(row["family"],row["id"])]
        cells=[str(sum(pair[(condition,seed)]=="PASS" for seed in SEEDS)) for condition in CONDITIONS]
        lines.append(f"| {row['family']} | {row['id']} | "+" | ".join(cells)+" |")
    lines += ["", "## Interpretation", "", "This is a small, family-stratified pilot. Full and compressed conditions differ in both retained information and prompt length; compressed memories were manually curated. A binary FAIL due to truncation is not a confirmed mathematical misconception. Recurrence is reported only where trace evidence supports it; no keyword-only claim is accepted. The two seeds must remain paired within each independent problem.", ""]
    return "\n".join(lines)


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,required=True)
    a=p.parse_args()
    content=summarize(a.run)
    output=a.run/"preliminary_results.md"
    if output.exists() and output.read_text(encoding="utf-8")!=content:
        raise ValueError("Existing preliminary report differs; preserve prior report")
    if not output.exists(): output.write_text(content,encoding="utf-8")
    print(output)


if __name__=="__main__": main()
