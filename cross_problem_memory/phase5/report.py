"""Manual-response audit gate and paired Phase 5 results report."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .workflow import CONDITIONS, SEEDS, checked_run, existing_or_write, read, save_template, sha

LABELS = {"repeated_uncorrected", "repeated_then_corrected", "not_repeated", "unknown"}
CORRECTNESS = {"correct", "incorrect", "unknown"}


def report(run: Path) -> None:
    _, _, evaluation = checked_run(run)
    approved = read(run / "approved_memories.json")
    protocol = read(run / "evaluation_protocol.json")
    if protocol["approved_memories_sha256"] != sha(approved):
        raise ValueError("Protocol and approved memories disagree")
    families = approved["family_memories"]
    qualification = read(run / "qualification.json")
    direct_by_family = {family: set(qualification["qualified"][family].get("direct_opportunities", []))
                        for family in families}
    trials = [(r, s, c) for r in evaluation if r["family"] in families
              for s in SEEDS for c in CONDITIONS]
    responses = {}
    for row, seed, condition in trials:
        key = f"{row['id']}__{condition}__seed_{seed}"
        path = run / "evaluation_responses" / (key + ".json")
        if not path.exists(): raise ValueError(f"Missing response: {key}")
        responses[key] = read(path)
    template = {"evaluation_protocol_sha256": sha(protocol), "reviews": [
        {"key": key, "reviewer": "", "recurrence": "unknown", "correctness": "unknown",
         "target_mistake_caused_incorrect_final": False,
         "other_mathematical_mistake": "", "evidence": "", "notes": ""}
        for key in responses]}
    review_path = run / "evaluation_manual_review.json"
    save_template(review_path, template)
    review = read(review_path)
    if review.get("evaluation_protocol_sha256") != sha(protocol):
        raise ValueError("Response review uses a stale protocol")
    items = review.get("reviews", [])
    if len(items) != len(responses) or {x["key"] for x in items} != set(responses):
        raise ValueError("Review every response once")
    if any(not x.get("reviewer") for x in items):
        print(f"Manual response-review template ready: {review_path}")
        return
    by_key = {x["key"]: x for x in items}
    for key, item in by_key.items():
        saved = responses[key]
        binary = saved.get("binary_answer_evaluation")
        if not binary or binary.get("score") not in {"PASS", "FAIL"}:
            raise ValueError(f"Missing versioned binary final-answer grade: {key}")
        if item["recurrence"] not in LABELS or item["correctness"] not in CORRECTNESS:
            raise ValueError(f"Invalid labels: {key}")
        response = saved.get("response") or {}
        trace = (response.get("reasoning_content") or "") + "\n" + (response.get("final_content") or "")
        if item["recurrence"].startswith("repeated") and (not item["evidence"] or item["evidence"] not in trace):
            raise ValueError(f"Repeated-error evidence must be verbatim: {key}")
        if item["target_mistake_caused_incorrect_final"] and (item["recurrence"] != "repeated_uncorrected" or binary["failure_category"] != "incorrect_mathematical_answer"):
            raise ValueError(f"Causality and outcome conflict: {key}")
        if not response and item["correctness"] != "unknown":
            raise ValueError(f"Failed request has known correctness: {key}")
        if response.get("truncated") and item["correctness"] == "correct":
            # Explicit final answers sometimes precede truncation, but require a note.
            if not item.get("notes"): raise ValueError(f"Explain confirmed answer from truncated trace: {key}")
    existing_or_write(run / "evaluation_review_frozen.json", review)
    counts = defaultdict(Counter)
    direct_counts = defaultdict(Counter)
    trials_by_problem = defaultdict(dict)
    for row, seed, condition in trials:
        key = f"{row['id']}__{condition}__seed_{seed}"
        result = responses[key]
        item = by_key[key]
        binary = result["binary_answer_evaluation"]
        group = counts[(row["family"], condition)]
        group[binary["score"]] += 1
        if binary["failure_category"]:
            group[binary["failure_category"]] += 1
        group[item["correctness"]] += 1
        group[item["recurrence"]] += 1
        group["truncated"] += bool((result.get("response") or {}).get("truncated"))
        group["request_failure"] += bool(result.get("request_failure"))
        group["target_causal_incorrect"] += bool(item["target_mistake_caused_incorrect_final"])
        if row["id"] in direct_by_family[row["family"]]:
            direct = direct_counts[(row["family"],condition)]
            direct[item["recurrence"]] += 1
            direct["target_causal_incorrect"] += bool(item["target_mistake_caused_incorrect_final"])
        if item["correctness"] == "incorrect" and not item["target_mistake_caused_incorrect_final"]:
            group["other_incorrect"] += 1
        response = result.get("response") or {}
        for field in ("prompt_tokens", "completion_tokens", "total_tokens", "elapsed_seconds"):
            val = response.get(field)
            if isinstance(val, (int, float)): group[field] += val
        details = ((response.get("raw_response") or {}).get("usage") or {}).get("completion_tokens_details") or {}
        reasoning_tokens = details.get("reasoning_tokens")
        if isinstance(reasoning_tokens, int) and isinstance(response.get("completion_tokens"), int):
            group["reasoning_tokens"] += reasoning_tokens
            group["final_tokens"] += response["completion_tokens"] - reasoning_tokens
            group["reasoning_final_measured_trials"] += 1
        trials_by_problem[(row["family"], row["id"], seed)][condition] = {**item, "score": binary["score"]}
    lines = ["# Phase 5 results", "", "Qwen3.5-2B Q4_K_M only; 4,096 generation-token limit; 256-token compressed memories.",
             "All labels below come from completed manual review. Seeds are matched repetitions, not independent problems.", "",
             f"Qualified families: {len(families)}. Independent evaluation problems: {10*len(families)}. Trials: {len(trials)}.", "",
             "## Results by family and condition", "",
             "| Family | Condition | PASS | FAIL | Wrong final | No correct final at truncation | Missing final | Parse failure | Inference failure | Target-caused incorrect | Uncorrected | Self-corrected | Memory tokens | Input tokens | Generated tokens | Total tokens | Reasoning tokens* | Final tokens* | Seconds |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for family in families:
        for condition in CONDITIONS:
            c=counts[(family,condition)]
            measured = c['reasoning_final_measured_trials']
            reason = str(c['reasoning_tokens']) if measured == 20 else f"{c['reasoning_tokens']} ({measured}/20)" if measured else "NA"
            final = str(c['final_tokens']) if measured == 20 else f"{c['final_tokens']} ({measured}/20)" if measured else "NA"
            memory_tokens = families[family]["token_counts"][condition]
            lines.append(f"| {family} | {condition} | {c['PASS']} | {c['FAIL']} | {c['incorrect_mathematical_answer']} | {c['truncated_without_correct_final_answer']} | {c['missing_final_answer']} | {c['extraction_or_parsing_failure']} | {c['inference_failure']} | {c['target_causal_incorrect']} | {c['repeated_uncorrected']} | {c['repeated_then_corrected']} | {memory_tokens} | {c['prompt_tokens']} | {c['completion_tokens']} | {c['total_tokens']} | {reason} | {final} | {c['elapsed_seconds']:.1f} |")
    lines += ["", "*Reasoning/final token split is reported only when the server provides `completion_tokens_details.reasoning_tokens`; NA means it was not measured."]
    direct_n = sum(len(x) for x in direct_by_family.values())
    lines += ["", f"## Recurrence on {direct_n} directly analogous problems", "",
              "These are the calibration-defined opportunities for the same specific misconception. Each problem has two matched seed trials; trial counts are not independent-problem counts.", "",
              "| Family | Condition | Independent problems | Uncorrected trials | Self-corrected trials | Not repeated trials | Unknown trials | Target-caused incorrect trials |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for family in families:
        for condition in CONDITIONS:
            c=direct_counts[(family,condition)]
            lines.append(f"| {family} | {condition} | {len(direct_by_family[family])} | {c['repeated_uncorrected']} | {c['repeated_then_corrected']} | {c['not_repeated']} | {c['unknown']} | {c['target_causal_incorrect']} |")
    lines += ["", "Accuracy and PASS/FAIL totals above cover every frozen evaluation problem, including those outside the directly analogous recurrence subset."]
    lines += ["", "## Compression and feedback", "",
              "| Family | Policy | Full tokens | Compressed tokens | Saved | Reduction | PASS trial difference (compressed minus full) |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for family, spec in families.items():
        for policy in ("correction_only", "error_aware"):
            full = spec["token_counts"]["full_"+policy]
            comp = spec["token_counts"]["compressed_"+policy]
            correct_delta = counts[(family,"compressed_"+policy)]["PASS"] - counts[(family,"full_"+policy)]["PASS"]
            lines.append(f"| {family} | {policy} | {full} | {comp} | {full-comp} | {100*(full-comp)/full:.1f}% | {correct_delta}/20 |")
            lines.append(f"Information removed for {family}, {policy}: {spec['removed_information'][policy]}")
    lines += ["", "Feedback levels: no memory 0; compressed error-only 1; compressed conceptual 2; correction-only and error-aware policies 3. Levels 4 and 5 excluded.",
              "", "## Paired independent-problem comparisons", "",
              "Each cell is the number of the two matched seeds graded PASS. The seed pair remains one independent problem.", "",
              "| Family | Problem | None | Full correction | Full error-aware | Compressed correction | Compressed error-aware | Error-only | Conceptual |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in evaluation:
        if row["family"] not in families: continue
        cells=[]
        for condition in CONDITIONS:
            cells.append(str(sum(trials_by_problem[(row["family"],row["id"],s)][condition]["score"]=="PASS" for s in SEEDS)))
        lines.append(f"| {row['family']} | {row['id']} | " + " | ".join(cells) + " |")
    lines += ["", "## Matched problem-level contrasts", "",
              "A win means a condition has more PASS seeds than its comparator on the same problem. Ties include equally poor outcomes; inspect failure categories above.", "",
              "| Family | Comparison | First wins | Second wins | Ties | Independent problems |",
              "|---|---|---:|---:|---:|---:|"]
    comparisons = (("full_correction_only","compressed_correction_only"),
                   ("full_error_aware","compressed_error_aware"),
                   ("full_correction_only","full_error_aware"),
                   ("compressed_correction_only","compressed_error_aware"),
                   ("no_memory","compressed_error_only"),
                   ("compressed_error_only","compressed_conceptual"),
                   ("compressed_conceptual","compressed_correction_only"))
    for family in (*families, "all_qualified"):
        relevant=[r for r in evaluation if r["family"] in families and (family=="all_qualified" or r["family"]==family)]
        for first,second in comparisons:
            wins=[0,0,0]
            for row in relevant:
                a=sum(trials_by_problem[(row["family"],row["id"],s)][first]["score"]=="PASS" for s in SEEDS)
                b=sum(trials_by_problem[(row["family"],row["id"],s)][second]["score"]=="PASS" for s in SEEDS)
                wins[0 if a>b else 1 if b>a else 2]+=1
            lines.append(f"| {family} | {first} vs {second} | {wins[0]} | {wins[1]} | {wins[2]} | {len(relevant)} |")
    lines += ["", "## Family sensitivity", "",
              "The all-qualified rows above aggregate independent problems across families. Compare them with each family row before drawing a general conclusion; removing a family may change the direction of a small observed effect.", ""]
    lines += ["", "## Interpretation limits", "",
              "Family qualification used calibration responses only. Memory construction was manual. Automated source checks cannot guarantee semantic correctness or absence of answer leakage; the manual audit is part of the protocol. Repeated seeds are correlated. Missing, ambiguous, and ungradable final answers count as FAIL with separate categories; a FAIL alone does not establish a conceptual mistake. Token counts are request usage rather than measured KV-cache or GPU-memory savings.", ""]
    path=run/"results.md"
    content="\n".join(lines)
    if path.exists() and path.read_text(encoding="utf-8")!=content:
        raise ValueError("Existing report differs from frozen reviews")
    if not path.exists(): path.write_text(content,encoding="utf-8")
    print(path)
